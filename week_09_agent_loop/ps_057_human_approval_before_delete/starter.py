"""#57 — Human-in-the-Loop (HITL) Approval Gate Before Destructive Tool Calls."""

from __future__ import annotations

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
    raise NotImplementedError("Implement canonical JSON digest for HITL binding.")


def run_hitl_agent_loop(
    prompt: str,
    model: HITLAgentModelProtocol,
    tools: Mapping[str, ToolActionSpec],
    approver: HumanApproverProtocol,
    *,
    max_steps: int = 6,
) -> HITLLoopResult:
    """Run bounded agent loop requiring fresh exact-arg human approval before destructive calls."""
    raise NotImplementedError("Implement HITL approval-gated agent loop.")
