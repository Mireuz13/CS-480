"""MP6 (Project 01): Complete Agent From Scratch (Memory, Budget, HITL, Loop)."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

StopReason = Literal["completed", "budget_exceeded", "max_steps_reached"]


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


def compute_step_cost(usage: StepUsage, rates: PricingConfig) -> float:
    """Compute exact USD cost for ``usage`` checking cached <= input invariants."""
    raise NotImplementedError("Stage 1: Implement token & tool cost calculation.")


def canonical_digest(tool_name: str, args: Mapping[str, Any]) -> str:
    """Compute order-independent SHA-256 hex digest of tool invocation."""
    raise NotImplementedError("Stage 3: Implement canonical digest for HITL binding.")


def contains_secret(text: str) -> bool:
    """Return True if ``text`` embeds API keys, bearer tokens, or explicit credentials."""
    raise NotImplementedError("Stage 2: Implement secret leakage guard for long-term memory.")


class ContextQueueManager:
    """MemGPT-inspired rolling context manager tracking 70% pressure warnings and 100% flushes."""

    def __init__(
        self,
        context_limit_tokens: int,
        *,
        warning_ratio: float = 0.70,
        chars_per_token: int = 4,
    ) -> None:
        """Initialize context queue limits."""
        raise NotImplementedError("Stage 2: Initialize ContextQueueManager.")

    def push_message(self, msg: dict[str, Any]) -> str | None:
        """Append message, evict oldest ~50% into recursive summary if >=100%, or emit 70% warning."""
        raise NotImplementedError("Stage 2: Implement FIFO eviction and MemGPT warnings.")

    @property
    def current_tokens(self) -> int:
        """Return current estimated context token usage."""
        raise NotImplementedError("Return estimated current context tokens.")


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
        """Configure ScratchAgent components."""
        raise NotImplementedError("Stage 1-4: Initialize ScratchAgent.")

    def remember(self, memory_key: str | None, content: str, importance: float) -> bool:
        """Selectively store durable non-secret fact, superseding matching memory_key."""
        raise NotImplementedError("Stage 2: Implement selective slot-updating memory admission.")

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
        raise NotImplementedError("Stage 4: Implement full ScratchAgent run loop.")
