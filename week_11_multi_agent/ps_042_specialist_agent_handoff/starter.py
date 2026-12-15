from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True, slots=True)
class SpecialistReply:
    """Response produced by a specialist agent, optionally requesting handoff."""

    message: str
    handoff_to: str | None = None
    reason: str = ""


@dataclass(frozen=True, slots=True)
class HandoffStep:
    """Audit trace for one specialist turn."""

    agent: str
    hop: int
    message: str
    requested_handoff: str | None


@dataclass(frozen=True, slots=True)
class HandoffOutcome:
    """Final routing and resolution state for a customer ticket."""

    ticket_id: str
    final_agent: str
    final_message: str
    visited_agents: list[str]
    hop_count: int
    escalated_to_human: bool
    escalation_reason: str | None
    steps: list[HandoffStep] = field(default_factory=list)


class TicketRouter(Protocol):
    """Classifier choosing initial specialist name from user text."""

    def classify(self, ticket_id: str, user_message: str, candidates: list[str]) -> str:
        """Select initial specialist key."""
        ...


class SpecialistAgent(Protocol):
    """Domain specialist handling or redirecting a ticket."""

    def handle(self, ticket_id: str, user_message: str, visited_agents: tuple[str, ...]) -> SpecialistReply:
        """Process ticket and either finalize or request handoff_to."""
        ...


def route_with_specialists(
    ticket_id: str,
    user_message: str,
    router: TicketRouter,
    specialists: Mapping[str, SpecialistAgent],
    *,
    max_hops: int = 4,
    fallback_agent: str = "general",
) -> HandoffOutcome:
    """Route ticket cleanly across specialists while preventing ping-pong loops."""
    raise NotImplementedError("Implement cycle-safe specialist handoff routing.")
