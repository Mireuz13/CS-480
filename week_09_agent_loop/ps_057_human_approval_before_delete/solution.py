"""#57 — Human-in-the-Loop (HITL) Approval Gate reference solution."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol


@dataclass(frozen=True, slots=True)
class ToolActionSpec:
    """Registered tool handler paired with safety tier."""

    name: str
    requires_approval: bool
    handler: Callable[[Mapping[str, Any]], Any]


@dataclass(frozen=True, slots=True)
class HITLToolRequest:
    """Tool invocation proposed by the model."""

    call_id: str
    tool_name: str
    arguments: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class HITLModelTurn:
    """Assistant step either requesting a tool call or returning final answer."""

    action: Literal["tool", "final"]
    tool_request: HITLToolRequest | None = None
    answer: str = ""


@dataclass(frozen=True, slots=True)
class ApprovalDecision:
    """Explicit human confirmation bound to exact tool_name + canonical arguments."""

    approved: bool
    reason: str = ""


class HITLAgentModelProtocol(Protocol):
    """Protocol for offline/live agent deciding next step from tool observations."""

    def next_turn(self, prompt: str, history: Sequence[str]) -> HITLModelTurn:
        """Return next tool request or final answer."""
        ...


class HumanApproverProtocol(Protocol):
    """Protocol for human confirmation callback on destructive operations."""

    def confirm(
        self,
        tool_name: str,
        arguments: Mapping[str, Any],
        args_digest: str,
    ) -> ApprovalDecision:
        """Ask human whether to allow executing ``tool_name(arguments)``."""
        ...


@dataclass(frozen=True, slots=True)
class HITLLoopResult:
    """Final audit trace summarizing executed, blocked, and denied actions."""

    completed: bool
    final_answer: str
    executed_calls: tuple[str, ...]
    denied_calls: tuple[str, ...]
    history: tuple[str, ...]


def canonical_args_digest(tool_name: str, arguments: Mapping[str, Any]) -> str:
    """Return SHA-256 hex digest binding approval to exact tool + arguments."""
    canon = json.dumps(dict(arguments), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(f"{tool_name.strip()}:{canon}".encode()).hexdigest()


def run_hitl_agent_loop(
    prompt: str,
    model: HITLAgentModelProtocol,
    tools: Mapping[str, ToolActionSpec],
    approver: HumanApproverProtocol,
    *,
    max_steps: int = 6,
) -> HITLLoopResult:
    """Run bounded agent loop requiring fresh exact-arg human approval before destructive calls."""
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("prompt must not be empty")
    if isinstance(max_steps, bool) or not isinstance(max_steps, int) or max_steps <= 0:
        raise ValueError("max_steps must be positive int")

    cleaned_prompt = prompt.strip()
    history: list[str] = []
    executed_calls: list[str] = []
    denied_calls: list[str] = []

    for _step in range(1, max_steps + 1):
        turn = model.next_turn(cleaned_prompt, tuple(history))
        if turn.action == "final":
            return HITLLoopResult(
                completed=True,
                final_answer=turn.answer.strip(),
                executed_calls=tuple(executed_calls),
                denied_calls=tuple(denied_calls),
                history=tuple(history),
            )

        if turn.action != "tool" or turn.tool_request is None:
            raise ValueError("Invalid HITLModelTurn: tool action requires tool_request")

        req = turn.tool_request
        spec = tools.get(req.tool_name)
        if spec is None:
            history.append(f"[{req.call_id}] unknown_tool:{req.tool_name}")
            continue

        if spec.requires_approval:
            digest = canonical_args_digest(req.tool_name, req.arguments)
            decision = approver.confirm(req.tool_name, dict(req.arguments), digest)
            if not decision.approved:
                denied_calls.append(req.call_id)
                why = decision.reason.strip() or "Action denied by human approver."
                history.append(f"[{req.call_id}] rejected_by_human({req.tool_name}): {why}")
                continue

        try:
            out = spec.handler(dict(req.arguments))
            executed_calls.append(req.call_id)
            history.append(f"[{req.call_id}] ok({req.tool_name}): {out}")
        except Exception as exc:
            history.append(f"[{req.call_id}] error({req.tool_name}): {type(exc).__name__}: {exc}")

    return HITLLoopResult(
        completed=False,
        final_answer="Agent hit max_steps limit awaiting completion.",
        executed_calls=tuple(executed_calls),
        denied_calls=tuple(denied_calls),
        history=tuple(history),
    )
