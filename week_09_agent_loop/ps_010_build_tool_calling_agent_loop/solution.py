"""#10 — Native Tool-Calling Agent Loop reference solution."""

from __future__ import annotations

import inspect
import json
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


def _execute_single_call(tc: ToolCallSpec, tools: Mapping[str, ToolCallable]) -> str:
    handler = tools.get(tc.name)
    if handler is None:
        return json.dumps(
            {"ok": False, "error_code": "unknown_tool", "message": f"Unknown tool {tc.name!r}"},
            sort_keys=True,
        )

    raw_args = tc.arguments_json.strip()
    if not raw_args:
        parsed: Any = {}
    else:
        try:
            parsed = json.loads(raw_args)
        except json.JSONDecodeError as exc:
            return json.dumps(
                {"ok": False, "error_code": "invalid_json", "message": exc.msg},
                sort_keys=True,
            )

    if not isinstance(parsed, dict):
        return json.dumps(
            {
                "ok": False,
                "error_code": "invalid_arguments_shape",
                "message": "Arguments JSON must be an object/dict",
            },
            sort_keys=True,
        )

    try:
        inspect.signature(handler).bind(**parsed)
    except TypeError as exc:
        return json.dumps(
            {"ok": False, "error_code": "invalid_arguments", "message": str(exc)},
            sort_keys=True,
        )

    try:
        output = handler(**parsed)
    except Exception as exc:
        return json.dumps(
            {
                "ok": False,
                "error_code": "tool_execution_error",
                "message": f"{type(exc).__name__}: {exc}",
            },
            sort_keys=True,
        )

    return json.dumps({"ok": True, "output": output}, sort_keys=True)


def run_tool_calling_agent(
    user_prompt: str,
    model: ToolAgentModelProtocol,
    tools: Mapping[str, ToolCallable],
    *,
    system_prompt: str = "",
    max_steps: int = 6,
) -> AgentLoopOutcome:
    """Run bounded tool-calling agent loop preserving 1-to-1 tool_call_id pairing."""
    if not isinstance(user_prompt, str) or not user_prompt.strip():
        raise ValueError("user_prompt must not be empty")
    if isinstance(max_steps, bool) or not isinstance(max_steps, int) or max_steps <= 0:
        raise ValueError("max_steps must be positive int")

    transcript: list[ConversationMessage] = []
    if system_prompt.strip():
        transcript.append(ConversationMessage(role="system", content=system_prompt.strip()))
    transcript.append(ConversationMessage(role="user", content=user_prompt.strip()))

    tool_calls_count = 0
    for step in range(1, max_steps + 1):
        turn = model.generate(tuple(transcript))
        transcript.append(
            ConversationMessage(
                role="assistant",
                content=turn.content,
                tool_calls=turn.tool_calls,
            )
        )

        if not turn.tool_calls:
            return AgentLoopOutcome(
                terminated_reason="completed",
                final_answer=turn.content.strip(),
                steps_taken=step,
                tool_calls_executed=tool_calls_count,
                messages=tuple(transcript),
            )

        for tc in turn.tool_calls:
            tool_calls_count += 1
            obs_json = _execute_single_call(tc, tools)
            transcript.append(
                ConversationMessage(
                    role="tool",
                    content=obs_json,
                    tool_call_id=tc.call_id,
                )
            )

    return AgentLoopOutcome(
        terminated_reason="max_steps_reached",
        final_answer="Max agent steps reached before completing task.",
        steps_taken=max_steps,
        tool_calls_executed=tool_calls_count,
        messages=tuple(transcript),
    )
