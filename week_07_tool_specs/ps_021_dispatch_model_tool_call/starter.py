"""#21 — Dispatch a Model's Tool Call safely using an explicit ToolRegistry."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class ModelToolCall:
    """Normalized representation of a model-emitted tool call."""

    call_id: str
    name: str
    arguments_json: str


@dataclass(frozen=True, slots=True)
class ToolDispatchResult:
    """Serialized tool execution observation tied back to call_id."""

    call_id: str
    tool_name: str
    ok: bool
    output: Any = None
    error_code: str | None = None
    error_message: str | None = None


class ToolRegistry:
    """Explicit allowlist registry mapping public tool names to callables."""

    def __init__(self) -> None:
        """Initialize an empty explicit tool registry."""
        raise NotImplementedError("Initialize ToolRegistry storage.")

    def register(self, fn: Callable[..., Any], *, name: str | None = None) -> None:
        """Register a callable under its public name (rejecting empty/private/duplicate names)."""
        raise NotImplementedError("Implement explicit tool registration.")

    def registered_names(self) -> tuple[str, ...]:
        """Return sorted tuple of registered public tool names."""
        raise NotImplementedError("Return registered tool names.")

    def dispatch(self, tool_call: ModelToolCall) -> ToolDispatchResult:
        """Validate tool registration & JSON object arguments, invoke handler, and catch recoverable errors."""
        raise NotImplementedError("Implement safe ToolCall dispatching.")
