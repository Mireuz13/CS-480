"""MP5 Part 1 (Project 05): Safe Support Desk Tooling Framework solution."""

from __future__ import annotations

import inspect
import json
import math
import re
import types
from collections.abc import Callable, Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass, field
from typing import Any, Literal, Union, get_args, get_origin, get_type_hints

_WORD_RE = re.compile(r"[a-z0-9_]+")
_NEG_SPLIT_RE = re.compile(r"\bDO NOT USE WHEN\s*:\s*", re.IGNORECASE)
_DSN_RE = re.compile(r"\b(?:postgres(?:ql)?|mysql|redis|mongodb)://[^\s'\"`]+", re.I)
_BEARER_RE = re.compile(r"\bBearer\s+[A-Za-z0-9._\-+/=]+", re.I)
_API_KEY_RE = re.compile(r"\b(?:sk|pk|rk)-[A-Za-z0-9_\-]{6,}\b")
_POSIX_PATH_RE = re.compile(r"(?:/[a-zA-Z0-9._-]+){2,}(?:\.py|\.json|\.env)?")


@dataclass(frozen=True, slots=True)
class SupportToolDefinition:
    """Complete registered support-desk tool definition and security metadata."""

    name: str
    handler: Callable[..., Any]
    description: str
    tags: tuple[str, ...]
    allowed_roles: AbstractSet[str]
    token_cost: int
    pinned: bool = False
    numeric_bounds: Mapping[str, tuple[float | None, float | None]] = field(default_factory=dict)
    min_str_lengths: Mapping[str, int] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class DeskToolCall:
    """Incoming model tool invocation with session user_role context."""

    call_id: str
    name: str
    arguments_json: str
    user_role: str


@dataclass(frozen=True, slots=True)
class ActionableDeskError:
    """Sanitized self-healing error payload returned on validation/policy/runtime failure."""

    error_code: str
    retryable: bool
    field: str | None
    message: str
    recovery_hint: str
    allowed_values: tuple[str, ...] = ()
    expected_format: str | None = None


@dataclass(frozen=True, slots=True)
class DeskExecutionResult:
    """Outcome of dispatching a DeskToolCall."""

    call_id: str
    tool_name: str
    ok: bool
    output: Any = None
    error: ActionableDeskError | None = None


def redact_secrets_and_paths(text: str) -> str:
    """Redact credentials, API/bearer tokens, DSNs, and internal server paths."""
    cleaned = _DSN_RE.sub("[REDACTED_DSN]", text)
    cleaned = _BEARER_RE.sub("Bearer [REDACTED_TOKEN]", cleaned)
    cleaned = _API_KEY_RE.sub("[REDACTED_KEY]", cleaned)
    cleaned = _POSIX_PATH_RE.sub("[REDACTED_PATH]", cleaned)
    return " ".join(cleaned.strip().split())


def _type_to_schema(ann: Any) -> dict[str, Any]:
    if ann is bool:
        return {"type": "boolean"}
    if ann is int:
        return {"type": "integer"}
    if ann is float:
        return {"type": "number"}
    if ann is str:
        return {"type": "string"}
    if ann is type(None):
        return {"type": "null"}

    origin = get_origin(ann)
    args = get_args(ann)

    if origin is Literal:
        vals = list(args)
        if not vals:
            raise ValueError("Empty Literal is unsupported")
        tname = "boolean" if isinstance(vals[0], bool) else (
            "integer" if isinstance(vals[0], int) else (
                "number" if isinstance(vals[0], float) else "string"
            )
        )
        return {"type": tname, "enum": vals}

    if origin is list:
        return (
            {"type": "array", "items": _type_to_schema(args[0])}
            if args
            else {"type": "array"}
        )

    if origin in (Union, types.UnionType):
        non_none = [a for a in args if a is not type(None)]
        if len(non_none) == 1 and len(non_none) < len(args):
            base = _type_to_schema(non_none[0])
            if isinstance(base.get("type"), str):
                out = dict(base)
                out["type"] = [base["type"], "null"]
                return out
            return {"anyOf": [base, {"type": "null"}]}
        return {"anyOf": [_type_to_schema(a) for a in args]}

    raise ValueError(f"Unsupported type annotation in support tool: {ann!r}")


def build_strict_tool_spec(tool_def: SupportToolDefinition) -> dict[str, Any]:
    """Generate strict JSON Schema function specification from SupportToolDefinition."""
    if not tool_def.name.strip() or tool_def.name.startswith("_"):
        raise ValueError(f"Invalid tool name: {tool_def.name!r}")
    if not tool_def.description.strip():
        raise ValueError(f"Tool {tool_def.name!r} requires non-empty description")

    sig = inspect.signature(tool_def.handler)
    try:
        hints = get_type_hints(tool_def.handler)
    except Exception:
        hints = {}

    props: dict[str, dict[str, Any]] = {}
    required: list[str] = []

    for pname, param in sig.parameters.items():
        if param.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD):
            raise ValueError(f"Tool {tool_def.name!r} cannot use *args or **kwargs")
        ann = hints.get(pname, param.annotation)
        if ann is inspect.Parameter.empty:
            raise ValueError(f"Tool {tool_def.name!r} parameter {pname!r} lacks type hint")
        p_schema = _type_to_schema(ann)
        if pname in tool_def.numeric_bounds:
            lo, hi = tool_def.numeric_bounds[pname]
            if lo is not None:
                p_schema["minimum"] = lo
            if hi is not None:
                p_schema["maximum"] = hi
        if pname in tool_def.min_str_lengths:
            p_schema["minLength"] = tool_def.min_str_lengths[pname]
        if param.default is inspect.Parameter.empty:
            required.append(pname)
        elif param.default is not None:
            p_schema["default"] = param.default
        props[pname] = p_schema

    return {
        "type": "function",
        "function": {
            "name": tool_def.name,
            "description": tool_def.description.strip(),
            "strict": True,
            "parameters": {
                "type": "object",
                "properties": props,
                "required": required,
                "additionalProperties": False,
            },
        },
    }


def _check_scalar(
    field_name: str,
    val: Any,
    prop_schema: Mapping[str, Any],
    schema_type: str,
    bounds: Mapping[str, tuple[float | None, float | None]],
    min_lens: Mapping[str, int],
) -> ActionableDeskError | None:
    if schema_type == "boolean":
        if not isinstance(val, bool):
            return ActionableDeskError(
                "type_mismatch",
                True,
                field_name,
                f"Field '{field_name}' expects boolean.",
                f"Pass true or false for '{field_name}'.",
            )
    elif schema_type == "integer":
        if isinstance(val, bool) or not isinstance(val, int):
            return ActionableDeskError(
                "type_mismatch",
                True,
                field_name,
                f"Field '{field_name}' expects strict integer (not bool/string).",
                f"Provide an unquoted integer for '{field_name}'.",
            )
    elif schema_type == "number":
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
            return ActionableDeskError(
                "type_mismatch",
                True,
                field_name,
                f"Field '{field_name}' expects finite number.",
                f"Provide a finite number for '{field_name}'.",
            )
    elif schema_type == "string":
        if not isinstance(val, str):
            return ActionableDeskError(
                "type_mismatch",
                True,
                field_name,
                f"Field '{field_name}' expects string.",
                f"Provide a quoted string for '{field_name}'.",
            )
        req_len = min_lens.get(field_name, prop_schema.get("minLength", 1))
        if not val.strip() or len(val.strip()) < int(req_len):
            return ActionableDeskError(
                "invalid_length",
                True,
                field_name,
                f"Field '{field_name}' must have at least {req_len} non-space chars.",
                f"Supply a valid non-empty value for '{field_name}'.",
            )

    if schema_type in ("integer", "number"):
        num = float(val)
        lo, hi = bounds.get(field_name, (prop_schema.get("minimum"), prop_schema.get("maximum")))
        if lo is not None and num < float(lo):
            return ActionableDeskError(
                "out_of_range",
                True,
                field_name,
                f"Field '{field_name}'={num} is below minimum {lo}.",
                f"Provide '{field_name}' >= {lo}.",
            )
        if hi is not None and num > float(hi):
            return ActionableDeskError(
                "out_of_range",
                True,
                field_name,
                f"Field '{field_name}'={num} exceeds maximum {hi}.",
                f"Provide '{field_name}' <= {hi}.",
            )

    enum_vals = prop_schema.get("enum")
    if enum_vals is not None and val not in enum_vals:
        allowed_tuple = tuple(str(v) for v in enum_vals)
        return ActionableDeskError(
            "invalid_enum",
            True,
            field_name,
            f"Invalid value {val!r} for '{field_name}'. Must be one of: {', '.join(allowed_tuple)}.",
            f"Choose one of {list(allowed_tuple)} for '{field_name}'.",
            allowed_values=allowed_tuple,
        )

    return None


def validate_against_spec(
    raw_args: Mapping[str, Any],
    spec: Mapping[str, Any],
    *,
    numeric_bounds: Mapping[str, tuple[float | None, float | None]] | None = None,
    min_str_lengths: Mapping[str, int] | None = None,
) -> tuple[dict[str, Any] | None, ActionableDeskError | None]:
    """Strictly validate args against generated schema without lax coercion."""
    bounds = numeric_bounds or {}
    min_lens = min_str_lengths or {}
    params = spec["function"]["parameters"]
    props: Mapping[str, Mapping[str, Any]] = params["properties"]
    required: Sequence[str] = params["required"]

    if not params.get("additionalProperties", True):
        for key in sorted(raw_args.keys()):
            if key not in props:
                valid_keys = tuple(sorted(props.keys()))
                return None, ActionableDeskError(
                    "unknown_argument",
                    True,
                    key,
                    f"Unknown parameter '{key}'. Allowed parameters: {', '.join(valid_keys)}.",
                    f"Remove '{key}' and use only declared parameters {list(valid_keys)}.",
                    allowed_values=valid_keys,
                )

    for req in required:
        if req not in raw_args or raw_args[req] is None:
            return None, ActionableDeskError(
                "missing_required",
                True,
                req,
                f"Required argument '{req}' is missing.",
                f"Include '{req}' in tool arguments.",
            )

    clean: dict[str, Any] = {}
    for key, val in raw_args.items():
        p_schema = props[key]
        raw_t = p_schema.get("type")
        allowed_types = [raw_t] if isinstance(raw_t, str) else list(raw_t or ())
        if val is None:
            if "null" in allowed_types:
                clean[key] = None
                continue
            return None, ActionableDeskError(
                "null_not_allowed",
                True,
                key,
                f"Field '{key}' cannot be null.",
                f"Supply a non-null value for '{key}'.",
            )

        non_null = [t for t in allowed_types if t != "null"]
        if len(non_null) == 1:
            t = non_null[0]
            if t == "array":
                if not isinstance(val, list):
                    return None, ActionableDeskError(
                        "type_mismatch",
                        True,
                        key,
                        f"Field '{key}' expects a list.",
                        f"Provide a JSON array for '{key}'.",
                    )
            else:
                err = _check_scalar(key, val, p_schema, t, bounds, min_lens)
                if err is not None:
                    return None, err

        clean[key] = val.strip() if isinstance(val, str) else val

    return clean, None


def _score_tool(query: str, tool: SupportToolDefinition) -> float:
    q_toks = set(_WORD_RE.findall(query.lower()))
    if not q_toks:
        return 0.0
    parts = _NEG_SPLIT_RE.split(tool.description, maxsplit=1)
    pos_txt = parts[0]
    neg_txt = parts[1] if len(parts) > 1 else ""
    tag_toks = {t for tag in tool.tags for t in _WORD_RE.findall(tag.lower())}
    pos_toks = set(_WORD_RE.findall(pos_txt.lower())) | set(
        _WORD_RE.findall(tool.name.lower().replace("_", " "))
    )
    neg_toks = set(_WORD_RE.findall(neg_txt.lower())) - tag_toks

    score = (
        len(q_toks & pos_toks)
        + 1.5 * len(q_toks & tag_toks)
        - 1.2 * len(q_toks & neg_toks)
    ) / len(q_toks)
    return max(0.0, score)


class SupportToolPlatform:
    """End-to-end tool platform managing registration, RBAC filtering, routing, and dispatch."""

    def __init__(self) -> None:
        self._tools: dict[str, SupportToolDefinition] = {}
        self._specs: dict[str, dict[str, Any]] = {}

    def register_tool(self, tool_def: SupportToolDefinition) -> None:
        """Register a validated SupportToolDefinition checking empty/private/duplicate names."""
        if not callable(tool_def.handler):
            raise ValueError("tool_def.handler must be callable")
        if isinstance(tool_def.token_cost, bool) or tool_def.token_cost <= 0:
            raise ValueError("token_cost must be positive int")
        if tool_def.name in self._tools:
            raise ValueError(f"Tool {tool_def.name!r} is already registered")
        spec = build_strict_tool_spec(tool_def)
        self._tools[tool_def.name] = tool_def
        self._specs[tool_def.name] = spec

    def list_specs(self) -> list[dict[str, Any]]:
        """Return sorted strict JSON schemas for all registered tools."""
        return [self._specs[name] for name in sorted(self._specs.keys())]

    def select_tools(
        self,
        query: str,
        *,
        user_role: str,
        token_budget: int,
        max_tools: int = 6,
    ) -> list[SupportToolDefinition]:
        """Apply RBAC first, reserve pinned core tools, and fill token_budget by relevance."""
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query must not be empty")
        if not isinstance(user_role, str) or not user_role.strip():
            raise ValueError("user_role must not be empty")
        if isinstance(token_budget, bool) or token_budget <= 0:
            raise ValueError("token_budget must be positive int")
        if isinstance(max_tools, bool) or max_tools <= 0:
            raise ValueError("max_tools must be positive int")

        role = user_role.strip()
        authorized = [t for t in self._tools.values() if role in t.allowed_roles]
        scores = {t.name: _score_tool(query, t) for t in authorized}

        pinned = sorted(
            (t for t in authorized if t.pinned),
            key=lambda t: (-scores[t.name], t.token_cost, t.name),
        )
        optional = sorted(
            (t for t in authorized if not t.pinned),
            key=lambda t: (-scores[t.name], t.token_cost, t.name),
        )

        pinned_cost = sum(t.token_cost for t in pinned)
        if pinned_cost > token_budget or len(pinned) > max_tools:
            raise ValueError("Pinned core tools exceed token_budget or max_tools")

        selected = list(pinned)
        used = pinned_cost
        for tool in optional:
            if len(selected) >= max_tools or (used + tool.token_cost) > token_budget:
                continue
            selected.append(tool)
            used += tool.token_cost
        return selected

    def route_query(
        self,
        query: str,
        *,
        user_role: str,
        min_score: float = 0.25,
        ambiguity_margin: float = 0.05,
    ) -> str | None:
        """Route query across role-authorized tools respecting DO NOT USE WHEN boundaries."""
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query must not be empty")
        role = user_role.strip()
        authorized = [t for t in self._tools.values() if role in t.allowed_roles]
        if not authorized:
            return None

        scored = sorted(
            ((_score_tool(query, t), t.name) for t in authorized),
            key=lambda item: (-item[0], item[1]),
        )
        top_score, top_name = scored[0]
        if top_score < min_score:
            return None
        if len(scored) >= 2 and scored[1][0] >= min_score:
            if (top_score - scored[1][0]) < ambiguity_margin:
                return None
        return top_name

    def execute_call(self, call: DeskToolCall) -> DeskExecutionResult:
        """Authorize role, parse JSON, strictly validate args, invoke handler, and return sanitized result."""
        if not isinstance(call.call_id, str) or not call.call_id.strip():
            raise ValueError("call.call_id must not be empty")
        cid = call.call_id.strip()
        tname = call.name.strip()
        role = call.user_role.strip()

        tool_def = self._tools.get(tname)
        if tool_def is None:
            return DeskExecutionResult(
                call_id=cid,
                tool_name=tname,
                ok=False,
                error=ActionableDeskError(
                    "unknown_tool",
                    True,
                    None,
                    f"Tool '{tname}' is not registered.",
                    f"Choose one of the available tools: {sorted(self._tools.keys())}.",
                    allowed_values=tuple(sorted(self._tools.keys())),
                ),
            )

        if role not in tool_def.allowed_roles:
            return DeskExecutionResult(
                call_id=cid,
                tool_name=tname,
                ok=False,
                error=ActionableDeskError(
                    "permission_denied",
                    False,
                    None,
                    f"Role '{role}' is not authorized to invoke '{tname}'.",
                    "Do not retry this privileged tool; inform the user or escalate.",
                ),
            )

        raw_txt = call.arguments_json.strip()
        if not raw_txt:
            parsed: Any = {}
        else:
            try:
                parsed = json.loads(raw_txt)
            except json.JSONDecodeError as exc:
                return DeskExecutionResult(
                    call_id=cid,
                    tool_name=tname,
                    ok=False,
                    error=ActionableDeskError(
                        "invalid_json",
                        True,
                        None,
                        f"Malformed JSON arguments: {exc.msg}.",
                        "Emit a valid JSON object matching the tool schema.",
                    ),
                )

        if not isinstance(parsed, dict):
            return DeskExecutionResult(
                call_id=cid,
                tool_name=tname,
                ok=False,
                error=ActionableDeskError(
                    "invalid_arguments_shape",
                    True,
                    None,
                    "Tool arguments must decode to a JSON object.",
                    "Wrap parameters inside a JSON object {...}.",
                ),
            )

        clean_args, val_err = validate_against_spec(
            parsed,
            self._specs[tname],
            numeric_bounds=tool_def.numeric_bounds,
            min_str_lengths=tool_def.min_str_lengths,
        )
        if val_err is not None or clean_args is None:
            return DeskExecutionResult(
                call_id=cid,
                tool_name=tname,
                ok=False,
                error=val_err,
            )

        try:
            out = tool_def.handler(**clean_args)
        except LookupError as exc:
            safe_msg = redact_secrets_and_paths(str(exc))
            return DeskExecutionResult(
                call_id=cid,
                tool_name=tname,
                ok=False,
                error=ActionableDeskError(
                    "not_found",
                    True,
                    None,
                    safe_msg,
                    "Verify the ID format (e.g. TKT-1001 or CHG-501) and retry.",
                ),
            )
        except (ValueError, RuntimeError) as exc:
            safe_msg = redact_secrets_and_paths(str(exc))
            return DeskExecutionResult(
                call_id=cid,
                tool_name=tname,
                ok=False,
                error=ActionableDeskError(
                    "tool_runtime_error",
                    False,
                    None,
                    safe_msg,
                    "Do not retry with identical parameters; report safe status.",
                ),
            )

        return DeskExecutionResult(
            call_id=cid,
            tool_name=tname,
            ok=True,
            output=out,
        )


def create_default_support_desk_platform() -> tuple[SupportToolPlatform, dict[str, dict[str, Any]]]:
    """Build a ready-to-test Support Desk platform with backing in-memory store."""
    store: dict[str, dict[str, Any]] = {
        "tickets": {
            "TKT-1001": {"status": "open", "priority": "high", "customer": "acme"},
        },
        "charges": {
            "CHG-501": {"amount_cents": 4900, "refunded": False},
        },
        "refunds": {},
        "escalations": {},
    }

    def lookup_ticket(ticket_id: str) -> dict[str, Any]:
        tkt = store["tickets"].get(ticket_id)
        if tkt is None:
            raise LookupError(f"Ticket {ticket_id} not found in /srv/db.py postgres://app:pw@db/desk")
        return {"ticket_id": ticket_id, **tkt}

    def update_ticket_priority(
        ticket_id: str,
        priority: Literal["low", "medium", "high", "urgent"],
    ) -> dict[str, Any]:
        tkt = store["tickets"].get(ticket_id)
        if tkt is None:
            raise LookupError(f"Ticket {ticket_id} not found")
        tkt["priority"] = priority
        return {"ticket_id": ticket_id, "priority": priority}

    def refund_charge(
        charge_id: str,
        amount_cents: int,
        reason: Literal["duplicate", "outage", "billing_error"],
    ) -> dict[str, Any]:
        chg = store["charges"].get(charge_id)
        if chg is None:
            raise LookupError(f"Charge {charge_id} does not exist")
        if amount_cents > int(chg["amount_cents"]):
            raise ValueError("Refund exceeds original charge amount")
        chg["refunded"] = True
        store["refunds"][charge_id] = {"amount_cents": amount_cents, "reason": reason}
        return {"charge_id": charge_id, "refunded_cents": amount_cents, "reason": reason}

    def escalate_ticket(ticket_id: str, team: Literal["tier2", "security", "billing"]) -> dict[str, Any]:
        if ticket_id not in store["tickets"]:
            raise LookupError(f"Ticket {ticket_id} not found")
        store["escalations"][ticket_id] = team
        return {"ticket_id": ticket_id, "escalated_to": team}

    platform = SupportToolPlatform()
    platform.register_tool(
        SupportToolDefinition(
            name="lookup_ticket",
            handler=lookup_ticket,
            description=(
                "Read-only status lookup of a support ticket by ticket_id. "
                "DO NOT USE WHEN: issuing refunds, changing priority, or escalating tickets."
            ),
            tags=("ticket", "status", "lookup", "read"),
            allowed_roles=frozenset({"readonly", "agent_l1", "admin"}),
            token_cost=120,
            pinned=True,
            min_str_lengths={"ticket_id": 4},
        )
    )
    platform.register_tool(
        SupportToolDefinition(
            name="update_ticket_priority",
            handler=update_ticket_priority,
            description=(
                "Change urgency priority tier on an open ticket. "
                "DO NOT USE WHEN: refunding charges, inspecting ticket status, or escalating teams."
            ),
            tags=("priority", "urgency", "update", "urgent"),
            allowed_roles=frozenset({"agent_l1", "admin"}),
            token_cost=140,
            min_str_lengths={"ticket_id": 4},
        )
    )
    platform.register_tool(
        SupportToolDefinition(
            name="refund_charge",
            handler=refund_charge,
            description=(
                "Issue a monetary refund for an existing settled charge_id. "
                "DO NOT USE WHEN: looking up tickets, changing ticket priority, or escalating incidents."
            ),
            tags=("refund", "charge", "reimburse", "money", "duplicate"),
            allowed_roles=frozenset({"admin"}),
            token_cost=180,
            numeric_bounds={"amount_cents": (1, 100_000)},
            min_str_lengths={"charge_id": 4},
        )
    )
    platform.register_tool(
        SupportToolDefinition(
            name="escalate_ticket",
            handler=escalate_ticket,
            description=(
                "Escalate a blocking support ticket to tier2 security or billing engineering team. "
                "DO NOT USE WHEN: issuing refunds or merely checking ticket status."
            ),
            tags=("escalate", "handoff", "security", "tier2"),
            allowed_roles=frozenset({"agent_l1", "admin"}),
            token_cost=130,
            min_str_lengths={"ticket_id": 4},
        )
    )
    return platform, store
