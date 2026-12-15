"""MP6 (Project 01): Complete Agent From Scratch reference solution."""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, Literal, Protocol

StopReason = Literal["completed", "budget_exceeded", "max_steps_reached"]

_SECRET_RE = re.compile(
    r"(?:\b(?:sk|pk|rk|ghp)-[A-Za-z0-9_\-]{6,}\b|\bBearer\s+\S{6,}|\b(?:password|api\s*key|secret)\s*(?:=|:|is|es)\s*\S+)",
    re.I,
)


@dataclass(frozen=True, slots=True)
class PricingConfig:
    """USD rates per 1,000,000 tokens plus per-tool overhead."""

    input_per_1m: float
    cached_per_1m: float
    output_per_1m: float
    per_tool_usd: float = 0.0


@dataclass(frozen=True, slots=True)
class StepUsage:
    """Actual or estimated token usage."""

    input_tokens: int
    cached_tokens: int
    output_tokens: int
    tool_calls: int = 0


@dataclass(frozen=True, slots=True)
class ToolRequest:
    """Model-emitted tool invocation."""

    call_id: str
    name: str
    arguments: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class AgentStepReply:
    """Response from one model turn."""

    content: str
    usage: StepUsage
    tool_calls: tuple[ToolRequest, ...] = ()


@dataclass(frozen=True, slots=True)
class ToolSpec:
    """Registered handler plus HITL safety requirement."""

    name: str
    handler: Callable[[Mapping[str, Any]], Any]
    requires_approval: bool = False


@dataclass(frozen=True, slots=True)
class MemoryFact:
    """Durable non-secret memory fact indexed by optional slot key."""

    memory_key: str | None
    content: str
    importance: float
    active: bool = True


class ScratchModelProtocol(Protocol):
    """Protocol for offline/live step decisions."""

    def estimate_usage(self, step: int, context_tokens: int) -> StepUsage:
        """Estimate minimum pre-flight token usage for step."""
        ...

    def step(
        self,
        system_prompt: str,
        working_memory: Sequence[MemoryFact],
        messages: Sequence[dict[str, Any]],
        pressure_warning: str | None,
    ) -> AgentStepReply:
        """Emit assistant answer and optional tool_calls."""
        ...


class ApprovalCallbackProtocol(Protocol):
    """Protocol for human confirmation of destructive tool calls."""

    def approve(self, tool_name: str, args: Mapping[str, Any], digest: str) -> bool:
        """Return True iff operator approves exact ``tool_name(args)`` call."""
        ...


@dataclass(frozen=True, slots=True)
class ScratchAgentResult:
    """Complete execution trace and state output of ScratchAgent.run."""

    stop_reason: StopReason
    final_answer: str
    steps_executed: int
    total_spent_usd: float
    max_budget_usd: float
    memory_evictions: int
    pressure_warnings_issued: int
    executed_tool_ids: tuple[str, ...]
    denied_tool_ids: tuple[str, ...]
    active_memories: tuple[MemoryFact, ...]
    recursive_summary: str


def _non_neg_int(val: int, name: str) -> None:
    if isinstance(val, bool) or not isinstance(val, int) or val < 0:
        raise ValueError(f"{name} must be non-negative int, got {val!r}")


def _non_neg_float(val: float, name: str) -> None:
    if isinstance(val, bool) or not math.isfinite(val) or val < 0.0:
        raise ValueError(f"{name} must be non-negative finite float, got {val!r}")


def compute_step_cost(usage: StepUsage, rates: PricingConfig) -> float:
    """Compute exact USD cost for ``usage`` checking cached <= input invariants."""
    _non_neg_int(usage.input_tokens, "input_tokens")
    _non_neg_int(usage.cached_tokens, "cached_tokens")
    _non_neg_int(usage.output_tokens, "output_tokens")
    _non_neg_int(usage.tool_calls, "tool_calls")
    if usage.cached_tokens > usage.input_tokens:
        raise ValueError("cached_tokens cannot exceed input_tokens")

    _non_neg_float(rates.input_per_1m, "input_per_1m")
    _non_neg_float(rates.cached_per_1m, "cached_per_1m")
    _non_neg_float(rates.output_per_1m, "output_per_1m")
    _non_neg_float(rates.per_tool_usd, "per_tool_usd")

    uncached = usage.input_tokens - usage.cached_tokens
    tok_cost = (
        uncached * rates.input_per_1m
        + usage.cached_tokens * rates.cached_per_1m
        + usage.output_tokens * rates.output_per_1m
    ) / 1_000_000.0
    return float(tok_cost + usage.tool_calls * rates.per_tool_usd)


def canonical_digest(tool_name: str, args: Mapping[str, Any]) -> str:
    """Compute order-independent SHA-256 hex digest of tool invocation."""
    canon = json.dumps(dict(args), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(f"{tool_name.strip()}:{canon}".encode()).hexdigest()


def contains_secret(text: str) -> bool:
    """Return True if ``text`` embeds API keys, bearer tokens, or explicit credentials."""
    return bool(_SECRET_RE.search(text))


class ContextQueueManager:
    """MemGPT-inspired rolling context manager tracking 70% pressure warnings and 100% flushes."""

    def __init__(
        self,
        context_limit_tokens: int,
        *,
        warning_ratio: float = 0.70,
        chars_per_token: int = 4,
    ) -> None:
        if isinstance(context_limit_tokens, bool) or context_limit_tokens <= 0:
            raise ValueError("context_limit_tokens must be positive int")
        if not (0.0 < warning_ratio < 1.0):
            raise ValueError("warning_ratio must lie strictly in (0, 1)")
        if isinstance(chars_per_token, bool) or chars_per_token <= 0:
            raise ValueError("chars_per_token must be positive int")

        self.limit = context_limit_tokens
        self.warning_ratio = warning_ratio
        self.chars_per_token = chars_per_token
        self.messages: list[dict[str, Any]] = []
        self.recursive_summary: str = ""
        self.evictions: int = 0
        self.warnings_issued: int = 0

    def _msg_tokens(self, msg: dict[str, Any]) -> int:
        raw = json.dumps(msg, sort_keys=True, ensure_ascii=False)
        return max(1, math.ceil(len(raw) / self.chars_per_token))

    @property
    def current_tokens(self) -> int:
        """Return current estimated context token usage."""
        sum_tok = (
            max(1, math.ceil(len(self.recursive_summary) / self.chars_per_token))
            if self.recursive_summary
            else 0
        )
        return sum_tok + sum(self._msg_tokens(m) for m in self.messages)

    def push_message(self, msg: dict[str, Any]) -> str | None:
        """Append message, evict oldest ~50% into recursive summary if >=100%, or emit 70% warning."""
        self.messages.append(dict(msg))
        warning: str | None = None

        if self.current_tokens >= self.limit and len(self.messages) >= 2:
            evict_n = max(1, len(self.messages) // 2)
            evicted = self.messages[:evict_n]
            self.messages = self.messages[evict_n:]
            snippet_parts = [
                f"{m.get('role', '?')}: {str(m.get('content', ''))[:40]}"
                for m in evicted
            ]
            new_piece = "; ".join(snippet_parts)
            self.recursive_summary = (
                f"{self.recursive_summary} | {new_piece}" if self.recursive_summary else new_piece
            )[-300:]
            self.evictions += 1
            warning = (
                f"MEMORY_FLUSHED: evicted {evict_n} older turns to recall; "
                f"occupancy={self.current_tokens}/{self.limit}"
            )
            self.warnings_issued += 1
        elif (self.current_tokens / self.limit) >= self.warning_ratio:
            warning = (
                f"MEMORY_PRESSURE_WARNING: context at {self.current_tokens}/{self.limit} tokens (>= {int(self.warning_ratio * 100)}%)"
            )
            self.warnings_issued += 1

        return warning


class ScratchAgent:
    """End-to-end stateful agent built from scratch with memory, HITL, tools, and USD bounds."""

    def __init__(
        self,
        *,
        system_prompt: str,
        tools: Mapping[str, ToolSpec],
        rates: PricingConfig,
        context_limit_tokens: int = 600,
        min_memory_importance: float = 0.6,
    ) -> None:
        if isinstance(min_memory_importance, bool) or not (0.0 <= min_memory_importance <= 1.0):
            raise ValueError("min_memory_importance must be in [0.0, 1.0]")
        self.system_prompt = system_prompt.strip()
        self.tools = dict(tools)
        self.rates = rates
        self.min_memory_importance = float(min_memory_importance)
        self.queue = ContextQueueManager(context_limit_tokens)
        self._memories: list[MemoryFact] = []

    def remember(self, memory_key: str | None, content: str, importance: float) -> bool:
        """Selectively store durable non-secret fact, superseding matching memory_key."""
        txt = content.strip()
        if not txt or importance < self.min_memory_importance or contains_secret(txt):
            return False

        norm_key = memory_key.strip().lower() if memory_key and memory_key.strip() else None
        if norm_key is not None:
            for idx, prev in enumerate(self._memories):
                if prev.active and prev.memory_key == norm_key:
                    self._memories[idx] = replace(prev, active=False)

        self._memories.append(MemoryFact(norm_key, txt, float(importance), active=True))
        return True

    def _active_memories(self) -> tuple[MemoryFact, ...]:
        return tuple(m for m in self._memories if m.active)

    def _execute_tool(
        self,
        req: ToolRequest,
        approver: ApprovalCallbackProtocol,
        executed_ids: list[str],
        denied_ids: list[str],
    ) -> dict[str, Any]:
        spec = self.tools.get(req.name)
        if spec is None:
            return {
                "role": "tool",
                "tool_call_id": req.call_id,
                "content": json.dumps({"ok": False, "error": f"unknown_tool:{req.name}"}),
            }
        if spec.requires_approval:
            digest = canonical_digest(req.name, req.arguments)
            if not approver.approve(req.name, dict(req.arguments), digest):
                denied_ids.append(req.call_id)
                return {
                    "role": "tool",
                    "tool_call_id": req.call_id,
                    "content": json.dumps({"ok": False, "error": "rejected_by_human"}),
                }
        try:
            res = spec.handler(dict(req.arguments))
            executed_ids.append(req.call_id)
            return {
                "role": "tool",
                "tool_call_id": req.call_id,
                "content": json.dumps({"ok": True, "output": res}, sort_keys=True),
            }
        except Exception as exc:
            return {
                "role": "tool",
                "tool_call_id": req.call_id,
                "content": json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"}),
            }

    def run(
        self,
        user_prompt: str,
        model: ScratchModelProtocol,
        approver: ApprovalCallbackProtocol,
        *,
        max_budget_usd: float,
        max_steps: int = 8,
    ) -> ScratchAgentResult:
        """Run complete bounded agent loop from scratch."""
        if not isinstance(user_prompt, str) or not user_prompt.strip():
            raise ValueError("user_prompt must not be empty")
        _non_neg_float(max_budget_usd, "max_budget_usd")
        if isinstance(max_steps, bool) or max_steps <= 0:
            raise ValueError("max_steps must be positive int")

        last_warning = self.queue.push_message({"role": "user", "content": user_prompt.strip()})
        spent = 0.0
        steps_executed = 0
        executed_ids: list[str] = []
        denied_ids: list[str] = []

        for step_idx in range(1, max_steps + 1):
            est_usage = model.estimate_usage(step_idx, self.queue.current_tokens)
            est_cost = compute_step_cost(est_usage, self.rates)
            if spent + est_cost > max_budget_usd + 1e-12:
                return ScratchAgentResult(
                    stop_reason="budget_exceeded",
                    final_answer="Stopped pre-flight before exceeding USD budget.",
                    steps_executed=steps_executed,
                    total_spent_usd=spent,
                    max_budget_usd=max_budget_usd,
                    memory_evictions=self.queue.evictions,
                    pressure_warnings_issued=self.queue.warnings_issued,
                    executed_tool_ids=tuple(executed_ids),
                    denied_tool_ids=tuple(denied_ids),
                    active_memories=self._active_memories(),
                    recursive_summary=self.queue.recursive_summary,
                )

            reply = model.step(
                self.system_prompt,
                self._active_memories(),
                tuple(self.queue.messages),
                last_warning,
            )
            spent += compute_step_cost(reply.usage, self.rates)
            steps_executed += 1

            assistant_msg: dict[str, Any] = {"role": "assistant", "content": reply.content}
            if reply.tool_calls:
                assistant_msg["tool_calls"] = [
                    {"id": tc.call_id, "name": tc.name} for tc in reply.tool_calls
                ]
            last_warning = self.queue.push_message(assistant_msg)

            if not reply.tool_calls:
                return ScratchAgentResult(
                    stop_reason="completed",
                    final_answer=reply.content.strip(),
                    steps_executed=steps_executed,
                    total_spent_usd=spent,
                    max_budget_usd=max_budget_usd,
                    memory_evictions=self.queue.evictions,
                    pressure_warnings_issued=self.queue.warnings_issued,
                    executed_tool_ids=tuple(executed_ids),
                    denied_tool_ids=tuple(denied_ids),
                    active_memories=self._active_memories(),
                    recursive_summary=self.queue.recursive_summary,
                )

            for tc in reply.tool_calls:
                tool_msg = self._execute_tool(tc, approver, executed_ids, denied_ids)
                w = self.queue.push_message(tool_msg)
                if w is not None:
                    last_warning = w

        return ScratchAgentResult(
            stop_reason="max_steps_reached",
            final_answer="Reached max_steps limit before final response.",
            steps_executed=steps_executed,
            total_spent_usd=spent,
            max_budget_usd=max_budget_usd,
            memory_evictions=self.queue.evictions,
            pressure_warnings_issued=self.queue.warnings_issued,
            executed_tool_ids=tuple(executed_ids),
            denied_tool_ids=tuple(denied_ids),
            active_memories=self._active_memories(),
            recursive_summary=self.queue.recursive_summary,
        )
