"""Exam 05 Station 3 — Reference solution repairing all 4 silent bugs."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from typing import Any

_DSN_RE = re.compile(r"\b(?:postgres(?:ql)?|mysql|redis)://[^\s'\"]+", re.I)
_PATH_RE = re.compile(r"(?:/[a-zA-Z0-9._-]+){2,}(?:\.py|\.env)?")


@dataclass(frozen=True, slots=True)
class ToolItem:
    """Tool metadata for RBAC selection and dispatching."""

    name: str
    description: str
    token_cost: int
    allowed_roles: AbstractSet[str]
    required_args: tuple[str, ...]
    int_args: tuple[str, ...]
    allowed_args: AbstractSet[str]
    handler: Callable[..., Any]


def validate_search_filter(
    raw_filter: Mapping[str, Any],
    *,
    session_tenant: str,
    allowed_fields: AbstractSet[str],
) -> dict[str, Any]:
    """Enforce session_tenant lock and reject unauthorized filter keys."""
    if not isinstance(session_tenant, str) or not session_tenant.strip():
        raise ValueError("session_tenant must not be empty")
    if not isinstance(raw_filter, Mapping):
        raise ValueError("raw_filter must be a mapping")

    locked_tenant = session_tenant.strip()
    clean: dict[str, Any] = {"tenant": locked_tenant}
    for key, val in raw_filter.items():
        if key in ("tenant", "tenant_id"):
            if val != locked_tenant:
                raise ValueError(f"Tenant override forbidden: {val!r} != {locked_tenant!r}")
            continue
        if key not in allowed_fields:
            raise ValueError(f"Unauthorized filter field: {key!r}")
        clean[key] = val
    return clean


def select_crag_context(
    local_docs: Sequence[tuple[str, float]],
    external_docs: Sequence[str],
    *,
    lower_threshold: float = 0.30,
    upper_threshold: float = 0.70,
) -> tuple[str, list[str]]:
    """Apply CRAG verdict: 'correct', 'ambiguous', or 'incorrect' (purging bad local docs)."""
    if not local_docs or max(score for _, score in local_docs) < lower_threshold:
        # Incorrect retrieval: purge 100% of local stale/irrelevant docs cleanly.
        return "incorrect", list(external_docs)
    if max(score for _, score in local_docs) >= upper_threshold:
        return "correct", [txt for txt, score in local_docs if score >= lower_threshold]
    return "ambiguous", [txt for txt, score in local_docs if score >= lower_threshold] + list(
        external_docs
    )


def select_authorized_tools(
    query: str,
    tools: Sequence[ToolItem],
    *,
    user_role: str,
    max_tools: int = 2,
    token_budget: int = 300,
) -> list[ToolItem]:
    """Filter by RBAC first, then pick top matching tools within max_tools & token_budget."""
    q_words = set(query.lower().split())

    def _rel(t: ToolItem) -> int:
        return len(q_words & set(t.description.lower().split()))

    # RBAC filter BEFORE scoring and slicing!
    authorized = [t for t in tools if user_role in t.allowed_roles]
    ranked = sorted(authorized, key=lambda t: (-_rel(t), t.token_cost, t.name))

    selected: list[ToolItem] = []
    used = 0
    for t in ranked:
        if len(selected) >= max_tools or (used + t.token_cost) > token_budget:
            continue
        selected.append(t)
        used += t.token_cost
    return selected


def _redact(raw_text: str) -> str:
    txt = _DSN_RE.sub("[REDACTED_DSN]", raw_text)
    return _PATH_RE.sub("[REDACTED_PATH]", txt)


def dispatch_tool_call(
    tool: ToolItem,
    arguments_json: str,
    *,
    user_role: str,
) -> dict[str, Any]:
    """Validate role + strict args (no bool-as-int, no unknown args) and redact errors."""
    if user_role not in tool.allowed_roles:
        return {
            "ok": False,
            "retryable": False,
            "error_code": "permission_denied",
            "error": f"Role '{user_role}' cannot execute '{tool.name}'. Do not retry.",
        }

    try:
        raw = json.loads(arguments_json)
    except json.JSONDecodeError as exc:
        return {
            "ok": False,
            "retryable": True,
            "error_code": "invalid_json",
            "error": f"Invalid JSON arguments: {exc.msg}",
        }

    if not isinstance(raw, dict):
        return {
            "ok": False,
            "retryable": True,
            "error_code": "invalid_arguments_shape",
            "error": "Arguments must decode to a JSON object.",
        }

    unknown = [k for k in sorted(raw.keys()) if k not in tool.allowed_args]
    if unknown:
        return {
            "ok": False,
            "retryable": True,
            "error_code": "unknown_argument",
            "field": unknown[0],
            "error": f"Unknown parameter(s) {unknown}. Allowed: {sorted(tool.allowed_args)}.",
        }

    for req in tool.required_args:
        if req not in raw or raw[req] is None:
            return {
                "ok": False,
                "retryable": True,
                "error_code": "missing_required",
                "field": req,
                "error": f"Missing required parameter '{req}'.",
            }

    for int_k in tool.int_args:
        if int_k in raw:
            val = raw[int_k]
            if isinstance(val, bool) or not isinstance(val, int):
                return {
                    "ok": False,
                    "retryable": True,
                    "error_code": "type_mismatch",
                    "field": int_k,
                    "error": f"Parameter '{int_k}' expects strict integer (bool/string rejected).",
                }

    try:
        out = tool.handler(**raw)
    except PermissionError as exc:
        return {
            "ok": False,
            "retryable": False,
            "error_code": "permission_denied",
            "error": _redact(str(exc)),
        }
    except (ValueError, LookupError) as exc:
        return {
            "ok": False,
            "retryable": True,
            "error_code": "tool_execution_error",
            "error": _redact(str(exc)),
        }
    return {"ok": True, "output": out}
