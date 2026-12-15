"""#11 — OpenAI Agents SDK Loop Abstraction (Tools, Handoffs, Guardrails)."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

SDKStopReason = Literal[
    "completed",
    "input_guardrail_tripped",
    "output_guardrail_tripped",
    "max_turns_exceeded",
]


@dataclass(frozen=True, slots=True)
class GuardrailVerdict:
    """Result returned by an input or output guardrail check."""

    tripped: bool
    reason: str = ""


@dataclass(frozen=True, slots=True)
class SDKAgentSpec:
    """Declarative agent configuration analogous to openai-agents Agent."""

    name: str
    instructions: str
    tools: Mapping[str, Callable[..., Any]] = field(default_factory=dict)
    handoff_targets: tuple[str, ...] = ()
    input_guardrails: tuple[Callable[[str], GuardrailVerdict], ...] = ()
    output_guardrails: tuple[Callable[[str], GuardrailVerdict], ...] = ()


@dataclass(frozen=True, slots=True)
class SDKAgentTurn:
    """Single step produced by the underlying agent runtime."""

    action: Literal["tool", "handoff", "final"]
    tool_name: str | None = None
    tool_args: Mapping[str, Any] = field(default_factory=dict)
    handoff_to: str | None = None
    final_output: str = ""


class SDKModelBackendProtocol(Protocol):
    """Protocol abstracting model turn decisions per active SDKAgentSpec."""

    def step(
        self,
        agent: SDKAgentSpec,
        user_input: str,
        history: Sequence[str],
    ) -> SDKAgentTurn:
        """Choose a tool call, handoff to another agent, or final output."""
        ...


@dataclass(frozen=True, slots=True)
class SDKRunResult:
    """Audit result returned by Runner-style execution."""

    stop_reason: SDKStopReason
    final_agent_name: str
    final_output: str
    turns_used: int
    model_calls: int
    handoff_chain: tuple[str, ...]
    trace: tuple[str, ...]


def run_agents_sdk_loop(
    starting_agent_name: str,
    agents: Mapping[str, SDKAgentSpec],
    user_input: str,
    backend: SDKModelBackendProtocol,
    *,
    max_turns: int = 8,
) -> SDKRunResult:
    """Execute Agents SDK style loop with input/output guardrails and handoff turn cap."""
    raise NotImplementedError("Implement SDK Runner loop with guardrails and handoffs.")
