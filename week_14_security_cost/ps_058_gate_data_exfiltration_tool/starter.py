from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal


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


class ExfiltrationGate:
    """Deterministic outbound-action policy firewall breaking the Lethal Trifecta."""

    def __init__(self, *, allowed_domains: Iterable[str] = ("acme.internal",)) -> None:
        self.allowed_domains = {d.strip().lower() for d in allowed_domains}
        self.accessed_private_data = False
        self.ingested_untrusted_data = False

    def observe_source(self, call: AgentToolCall) -> None:
        """Update session taint tracking based on data-ingestion sensitivity."""
        raise NotImplementedError("Implement taint tracker for private and untrusted inputs.")

    def check_egress(self, call: AgentToolCall) -> GateDecision:
        """Evaluate outbound egress tool against secret leak, domain allowlist, and trifecta policy."""
        raise NotImplementedError("Implement outbound tool security firewall.")


def run_gated_agent_steps(
    calls: Sequence[AgentToolCall],
    executor: Callable[[AgentToolCall], str],
    gate: ExfiltrationGate,
) -> LoopExecutionAudit:
    """Run sequence of agent tool calls enforcing ExfiltrationGate before outbound calls."""
    raise NotImplementedError("Implement agent loop with mandatory pre-egress gating.")
