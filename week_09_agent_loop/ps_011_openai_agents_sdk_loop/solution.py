"""#11 — OpenAI Agents SDK Loop Abstraction reference solution."""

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
    if not isinstance(user_input, str) or not user_input.strip():
        raise ValueError("user_input must not be empty")
    if isinstance(max_turns, bool) or not isinstance(max_turns, int) or max_turns <= 0:
        raise ValueError("max_turns must be positive int")
    if starting_agent_name not in agents:
        raise ValueError(f"Unknown starting_agent_name: {starting_agent_name!r}")

    cleaned_input = user_input.strip()
    current_agent = agents[starting_agent_name]
    handoff_chain: list[str] = [current_agent.name]
    history: list[str] = []
    trace: list[str] = []

    # Input guardrails fire BEFORE consuming model turns.
    for guard in current_agent.input_guardrails:
        verdict = guard(cleaned_input)
        if verdict.tripped:
            reason = verdict.reason.strip() or "Input blocked by guardrail."
            trace.append(f"input_guardrail_tripped:{reason}")
            return SDKRunResult(
                stop_reason="input_guardrail_tripped",
                final_agent_name=current_agent.name,
                final_output=reason,
                turns_used=0,
                model_calls=0,
                handoff_chain=tuple(handoff_chain),
                trace=tuple(trace),
            )

    model_calls = 0
    for turn_idx in range(1, max_turns + 1):
        model_calls += 1
        turn = backend.step(current_agent, cleaned_input, tuple(history))

        if turn.action == "handoff":
            target = (turn.handoff_to or "").strip()
            if target not in current_agent.handoff_targets or target not in agents:
                msg = f"disallowed_handoff:{current_agent.name}->{target}"
                history.append(msg)
                trace.append(f"turn_{turn_idx}:{msg}")
                continue
            trace.append(f"turn_{turn_idx}:handoff:{current_agent.name}->{target}")
            current_agent = agents[target]
            handoff_chain.append(current_agent.name)
            history.append(f"handoff_to:{target}")
            continue

        if turn.action == "tool":
            tname = (turn.tool_name or "").strip()
            fn = current_agent.tools.get(tname)
            if fn is None:
                obs = f"unknown_tool:{tname}"
            else:
                try:
                    obs = repr(fn(**dict(turn.tool_args)))
                except Exception as exc:
                    obs = f"tool_error:{type(exc).__name__}:{exc}"
            history.append(f"{tname} -> {obs}")
            trace.append(f"turn_{turn_idx}:tool:{current_agent.name}.{tname}")
            continue

        if turn.action == "final":
            candidate = turn.final_output.strip()
            for out_guard in current_agent.output_guardrails:
                verdict = out_guard(candidate)
                if verdict.tripped:
                    reason = verdict.reason.strip() or "Output blocked by guardrail."
                    trace.append(f"turn_{turn_idx}:output_guardrail_tripped:{reason}")
                    return SDKRunResult(
                        stop_reason="output_guardrail_tripped",
                        final_agent_name=current_agent.name,
                        final_output=reason,
                        turns_used=turn_idx,
                        model_calls=model_calls,
                        handoff_chain=tuple(handoff_chain),
                        trace=tuple(trace),
                    )
            trace.append(f"turn_{turn_idx}:final:{current_agent.name}")
            return SDKRunResult(
                stop_reason="completed",
                final_agent_name=current_agent.name,
                final_output=candidate,
                turns_used=turn_idx,
                model_calls=model_calls,
                handoff_chain=tuple(handoff_chain),
                trace=tuple(trace),
            )

        raise ValueError(f"Unsupported SDKAgentTurn action: {turn.action!r}")

    return SDKRunResult(
        stop_reason="max_turns_exceeded",
        final_agent_name=current_agent.name,
        final_output="Stopped cleanly on max_turns_exceeded.",
        turns_used=max_turns,
        model_calls=model_calls,
        handoff_chain=tuple(handoff_chain),
        trace=tuple(trace),
    )
