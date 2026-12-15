from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class CustomerProfile:
    """Support customer record."""

    customer_id: str
    email: str
    company: str


@dataclass(frozen=True, slots=True)
class SupportTicket:
    """Ticket opened by a customer."""

    ticket_id: str
    customer_id: str
    subject: str
    opened_at: str
    status: str


@dataclass(frozen=True, slots=True)
class TicketPage:
    """Paginated list of tickets."""

    items: list[SupportTicket]
    next_page: int | None


@dataclass(frozen=True, slots=True)
class TicketAssignment:
    """One chronological assignment event for a ticket."""

    ticket_id: str
    agent_id: str | None
    assigned_at: str


@dataclass(frozen=True, slots=True)
class AgentProfile:
    """Support engineer profile."""

    agent_id: str
    name: str
    email: str


@dataclass(frozen=True, slots=True)
class TicketOwnership:
    """Joined view of a customer's ticket and its current owner."""

    ticket_id: str
    subject: str
    opened_at: str
    status: str
    owner_id: str | None
    owner_name: str
    owner_email: str | None


class SupportToolBackend(Protocol):
    """Multi-table support CRM tool backend."""

    def find_customer_by_email(self, email: str) -> CustomerProfile | None:
        """Lookup customer profile by email."""
        ...

    def list_tickets(self, customer_id: str, *, page: int = 1) -> TicketPage:
        """Paginate tickets opened by customer_id."""
        ...

    def get_assignment_history(self, ticket_id: str) -> list[TicketAssignment]:
        """Return assignment events for ticket_id."""
        ...

    def get_agent_profile(self, agent_id: str) -> AgentProfile | None:
        """Fetch support engineer metadata by ID."""
        ...


class MockSupportBackend:
    """Deterministic paginated multi-table CRM double for offline testing."""

    def __init__(
        self,
        customers: list[CustomerProfile],
        tickets: list[SupportTicket],
        assignments: list[TicketAssignment],
        agents: list[AgentProfile],
        *,
        page_size: int = 2,
    ) -> None:
        self._customers = {c.email.lower(): c for c in customers}
        self._tickets = list(tickets)
        self._assignments = list(assignments)
        self._agents = {a.agent_id: a for a in agents}
        self._page_size = page_size

    def find_customer_by_email(self, email: str) -> CustomerProfile | None:
        """Return customer matching email case-insensitively."""
        return self._customers.get(email.strip().lower())

    def list_tickets(self, customer_id: str, *, page: int = 1) -> TicketPage:
        """Return paginated tickets belonging to customer_id."""
        rows = [t for t in self._tickets if t.customer_id == customer_id]
        start = (page - 1) * self._page_size
        chunk = rows[start : start + self._page_size]
        next_p = page + 1 if start + self._page_size < len(rows) else None
        return TicketPage(items=chunk, next_page=next_p)

    def get_assignment_history(self, ticket_id: str) -> list[TicketAssignment]:
        """Return assignment events for a single ticket."""
        return [a for a in self._assignments if a.ticket_id == ticket_id]

    def get_agent_profile(self, agent_id: str) -> AgentProfile | None:
        """Lookup agent profile by ID."""
        return self._agents.get(agent_id)


def collect_customer_ticket_owners(
    backend: SupportToolBackend,
    customer_email: str,
) -> list[TicketOwnership]:
    """Join paginated customer tickets with latest assignment owner profiles."""
    raise NotImplementedError("Implement multi-hop ticket and current-owner resolution.")
