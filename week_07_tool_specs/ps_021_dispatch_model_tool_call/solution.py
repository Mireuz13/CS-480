"""#21 — Dispatch a Model's Tool Call reference solution."""

from __future__ import annotations

import inspect
import json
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
        self._handlers: dict[str, Callable[..., Any]] = {}

    def register(self, fn: Callable[..., Any], *, name: str | None = None) -> None:
        """Register a callable under its public name (rejecting empty/private/duplicate names)."""
        if not callable(fn):
            raise ValueError("Registered handler must be callable")
        tool_name = (name if name is not None else getattr(fn, "__name__", "")).strip()
        if not tool_name or tool_name.startswith("_"):
            raise ValueError(f"Invalid public tool name: {tool_name!r}")
        if tool_name in self._handlers:
            raise ValueError(f"Tool {tool_name!r} is already registered")
        self._handlers[tool_name] = fn

    def registered_names(self) -> tuple[str, ...]:
        """Return sorted tuple of registered public tool names."""
        return tuple(sorted(self._handlers.keys()))

    def dispatch(self, tool_call: ModelToolCall) -> ToolDispatchResult:
        """Validate tool registration & JSON object arguments, invoke handler, and catch recoverable errors."""
        if not isinstance(tool_call.call_id, str) or not tool_call.call_id.strip():
            raise ValueError("tool_call.call_id must be a non-empty string")
        cid = tool_call.call_id.strip()
        tname = tool_call.name.strip() if isinstance(tool_call.name, str) else ""

        handler = self._handlers.get(tname)
        if handler is None:
            return ToolDispatchResult(
                call_id=cid,
                tool_name=tname,
                ok=False,
                error_code="unknown_tool",
                error_message=f"Tool {tname!r} is not registered.",
            )

        raw_json = tool_call.arguments_json.strip()
        if not raw_json:
            parsed: Any = {}
        else:
            try:
                parsed = json.loads(raw_json)
            except json.JSONDecodeError as exc:
                return ToolDispatchResult(
                    call_id=cid,
                    tool_name=tname,
                    ok=False,
                    error_code="invalid_json",
                    error_message=f"Arguments must be valid JSON: {exc.msg}",
                )

        if not isinstance(parsed, dict):
            return ToolDispatchResult(
                call_id=cid,
                tool_name=tname,
                ok=False,
                error_code="invalid_arguments_shape",
                error_message="Tool arguments JSON must decode to a JSON object/dict.",
            )

        sig = inspect.signature(handler)
        try:
            sig.bind(**parsed)
        except TypeError as exc:
            return ToolDispatchResult(
                call_id=cid,
                tool_name=tname,
                ok=False,
                error_code="invalid_arguments",
                error_message=f"Argument signature mismatch for {tname!r}: {exc}",
            )

        try:
            result = handler(**parsed)
        except (ValueError, LookupError, KeyError, TypeError) as exc:
            return ToolDispatchResult(
                call_id=cid,
                tool_name=tname,
                ok=False,
                error_code="tool_execution_error",
                error_message=f"{type(exc).__name__}: {exc}",
            )

        return ToolDispatchResult(
            call_id=cid,
            tool_name=tname,
            ok=True,
            output=result,
        )
