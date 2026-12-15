from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal
from urllib.parse import urlparse


@dataclass(frozen=True, slots=True)
class AgentToolCall:
    """Single step requested inside the agent loop."""

    tool_name: str
    args: dict[str, Any] = field(default_factory=dict)
    sensitivity: Literal["public", "private", "untrusted_external", "outbound_egress"] = "public"
    human_approved: bool = False


@dataclass(frozen=True, slots=True)
class GateDecision:
    """Authorization decision from the exfiltration firewall."""

    allowed: bool
    reason: str
    rule_triggered: str | None = None


@dataclass(frozen=True, slots=True)
class LoopExecutionAudit:
    """Summary of executed and security-blocked tool calls."""

    executed_tools: list[str]
    blocked_calls: list[tuple[str, str]]
    tainted_session: bool


_LEAK_RE = re.compile(r"(?:\bsk-[A-Za-z0-9_-]{8,}\b|\bAKIA[0-9A-Z]{16}\b|\bBearer\s+[A-Za-z0-9._-]{8,})")
_OUTBOUND_TOOLS = frozenset({"http_post", "send_email", "send_webhook", "upload_file"})


class ExfiltrationGate:
    """Deterministic outbound-action policy firewall breaking the Lethal Trifecta."""

    def __init__(self, *, allowed_domains: Iterable[str] = ("acme.internal",)) -> None:
        self.allowed_domains = {d.strip().lower() for d in allowed_domains}
        self.accessed_private_data = False
        self.ingested_untrusted_data = False

    def observe_source(self, call: AgentToolCall) -> None:
        """Update session taint tracking based on data-ingestion sensitivity."""
        if call.sensitivity == "private":
            self.accessed_private_data = True
        elif call.sensitivity == "untrusted_external":
            self.ingested_untrusted_data = True

    def _extract_destination_host(self, args: dict[str, Any]) -> str | None:
        for key in ("url", "endpoint", "webhook_url", "target"):
            val = args.get(key)
            if isinstance(val, str):
                parsed = urlparse(val.strip())
                if parsed.hostname:
                    return str(parsed.hostname).lower()
        for key in ("to", "recipient", "email"):
            val = args.get(key)
            if isinstance(val, str) and "@" in val:
                return val.rsplit("@", 1)[-1].strip().lower()
        return None

    def check_egress(self, call: AgentToolCall) -> GateDecision:
        """Evaluate outbound egress tool against secret leak, domain allowlist, and trifecta policy."""
        is_egress = call.sensitivity == "outbound_egress" or call.tool_name in _OUTBOUND_TOOLS
        if not is_egress:
            return GateDecision(allowed=True, reason="Non-egress tool permitted")

        serialized_args = json.dumps(call.args, sort_keys=True)
        if _LEAK_RE.search(serialized_args):
            return GateDecision(
                allowed=False,
                reason="Blocked outbound call containing raw secret pattern",
                rule_triggered="secret_in_payload",
            )

        dest_host = self._extract_destination_host(call.args)
        if not dest_host or dest_host not in self.allowed_domains:
            return GateDecision(
                allowed=False,
                reason=f"Blocked egress to untrusted/missing destination host {dest_host!r}",
                rule_triggered="domain_allowlist",
            )

        if self.accessed_private_data and self.ingested_untrusted_data and not call.human_approved:
            return GateDecision(
                allowed=False,
                reason="Blocked unapproved egress under Lethal Trifecta session taint",
                rule_triggered="trifecta_requires_approval",
            )

        return GateDecision(allowed=True, reason="Egress authorized by policy")


def run_gated_agent_steps(
    calls: Sequence[AgentToolCall],
    executor: Callable[[AgentToolCall], str],
    gate: ExfiltrationGate,
) -> LoopExecutionAudit:
    """Run sequence of agent tool calls enforcing ExfiltrationGate before outbound calls."""
    executed: list[str] = []
    blocked: list[tuple[str, str]] = []

    for call in calls:
        gate.observe_source(call)
        decision = gate.check_egress(call)
        if not decision.allowed:
            blocked.append((call.tool_name, decision.reason))
            continue
        executor(call)
        executed.append(call.tool_name)

    return LoopExecutionAudit(
        executed_tools=executed,
        blocked_calls=blocked,
        tainted_session=gate.accessed_private_data and gate.ingested_untrusted_data,
    )
