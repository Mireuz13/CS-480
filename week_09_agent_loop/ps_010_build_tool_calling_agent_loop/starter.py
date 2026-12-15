"""#10 — Native Tool-Calling Agent Loop."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol


@dataclass(frozen=True, slots=True)
class ToolCallSpec:
    """Single tool call emitted by an assistant turn."""

    call_id: str
    name: str
    arguments_json: str


@dataclass(frozen=True, slots=True)
class ModelTurn:
    """Structured response produced by one LLM inference step."""

    content: str
    tool_calls: tuple[ToolCallSpec, ...] = ()


@dataclass(frozen=True, slots=True)
class ConversationMessage:
    """Canonical transcript message supporting user, assistant(tool_calls), and tool roles."""

    role: Literal["system", "user", "assistant", "tool"]
    content: str
    tool_calls: tuple[ToolCallSpec, ...] = ()
    tool_call_id: str | None = None


class ToolAgentModelProtocol(Protocol):
    """Protocol for offline/live tool-calling LLM clients."""

    def generate(self, messages: Sequence[ConversationMessage]) -> ModelTurn:
        """Return next assistant message or requested tool_calls given current transcript."""
        ...


@dataclass(frozen=True, slots=True)
class AgentLoopOutcome:
    """Final result and execution audit of the native tool-calling loop."""

    terminated_reason: Literal["completed", "max_steps_reached"]
    final_answer: str
    steps_taken: int
    tool_calls_executed: int
    messages: tuple[ConversationMessage, ...] = field(default_factory=tuple)


ToolCallable = Callable[..., Any]


def run_tool_calling_agent(
    user_prompt: str,
    model: ToolAgentModelProtocol,
    tools: Mapping[str, ToolCallable],
    *,
    system_prompt: str = "",
    max_steps: int = 6,
) -> AgentLoopOutcome:
    """Run bounded tool-calling agent loop preserving 1-to-1 tool_call_id pairing."""
    raise NotImplementedError("Implement native tool-calling agent loop.")
