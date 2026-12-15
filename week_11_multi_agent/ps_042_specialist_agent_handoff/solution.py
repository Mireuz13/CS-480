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
    if max_hops < 1:
        raise ValueError("max_hops must be at least 1")
    if not specialists:
        raise ValueError("specialists mapping must not be empty")

    candidates = sorted(specialists.keys())
    initial = router.classify(ticket_id, user_message, candidates)
    current = initial if initial in specialists else (
        fallback_agent if fallback_agent in specialists else candidates[0]
    )

    visited: list[str] = []
    steps: list[HandoffStep] = []

    for hop in range(1, max_hops + 1):
        visited.append(current)
        reply = specialists[current].handle(ticket_id, user_message, tuple(visited))
        steps.append(
            HandoffStep(
                agent=current,
                hop=hop,
                message=reply.message,
                requested_handoff=reply.handoff_to,
            )
        )
        if reply.handoff_to is None:
            return HandoffOutcome(
                ticket_id=ticket_id,
                final_agent=current,
                final_message=reply.message,
                visited_agents=visited,
                hop_count=hop,
                escalated_to_human=False,
                escalation_reason=None,
                steps=steps,
            )

        target = reply.handoff_to
        if target not in specialists:
            return HandoffOutcome(
                ticket_id=ticket_id,
                final_agent=current,
                final_message=reply.message,
                visited_agents=visited,
                hop_count=hop,
                escalated_to_human=True,
                escalation_reason=f"Unknown handoff target {target!r}",
                steps=steps,
            )
        if target in visited:
            return HandoffOutcome(
                ticket_id=ticket_id,
                final_agent=current,
                final_message=reply.message,
                visited_agents=visited,
                hop_count=hop,
                escalated_to_human=True,
                escalation_reason=f"Detected ping-pong cycle back to already-visited agent {target!r}",
                steps=steps,
            )
        if hop == max_hops:
            return HandoffOutcome(
                ticket_id=ticket_id,
                final_agent=current,
                final_message=reply.message,
                visited_agents=visited,
                hop_count=hop,
                escalated_to_human=True,
                escalation_reason=f"Exceeded max_hops={max_hops} before resolving ticket",
                steps=steps,
            )
        current = target

    raise AssertionError("Unreachable")
