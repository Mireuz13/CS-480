from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol


@dataclass(frozen=True, slots=True)
class CustomerRecord:
    """Customer identity record."""

    customer_id: str
    email: str
    name: str


@dataclass(frozen=True, slots=True)
class LedgerTransaction:
    """Single ledger entry in integer cents."""

    tx_id: str
    customer_id: str
    timestamp_iso: str
    kind: Literal["charge", "refund"]
    status: Literal["settled", "pending", "failed"]
    amount_cents: int
    currency: str = "USD"


@dataclass(frozen=True, slots=True)
class TransactionPage:
    """Paginated ledger response."""

    items: list[LedgerTransaction]
    next_page: int | None


@dataclass(frozen=True, slots=True)
class SpendSummary:
    """Exact net September spend for a customer."""

    customer_id: str
    currency: str
    gross_charges_cents: int
    refunds_cents: int
    net_spend_cents: int
    transaction_count: int
    included_tx_ids: list[str]


class LedgerToolBackend(Protocol):
    """Tool backend exposed to the ledger investigator agent."""

    def find_customer(self, query: str) -> CustomerRecord | None:
        """Resolve a customer by email or ID."""
        ...

    def list_transactions(self, customer_id: str, *, page: int = 1) -> TransactionPage:
        """Fetch one page of transactions for customer_id."""
        ...


class MockLedgerBackend:
    """Deterministic paginated ledger backend for offline testing."""

    def __init__(
        self,
        customers: list[CustomerRecord],
        transactions: list[LedgerTransaction],
        *,
        page_size: int = 2,
    ) -> None:
        self._customers = list(customers)
        self._transactions = list(transactions)
        self._page_size = page_size

    def find_customer(self, query: str) -> CustomerRecord | None:
        """Lookup exact match by customer_id or case-insensitive email."""
        q = query.strip().lower()
        for cust in self._customers:
            if cust.customer_id.lower() == q or cust.email.lower() == q:
                return cust
        return None

    def list_transactions(self, customer_id: str, *, page: int = 1) -> TransactionPage:
        """Return paginated slice of customer transactions."""
        if page < 1:
            raise ValueError("page must be >= 1")
        rows = [tx for tx in self._transactions if tx.customer_id == customer_id]
        start = (page - 1) * self._page_size
        chunk = rows[start : start + self._page_size]
        next_p = page + 1 if start + self._page_size < len(rows) else None
        return TransactionPage(items=chunk, next_page=next_p)


def calculate_september_spend(
    backend: LedgerToolBackend,
    customer_query: str,
    *,
    year: int = 2025,
) -> SpendSummary:
    """Query paginated ledger tools and compute settled net September UTC spend."""
    raise NotImplementedError("Implement paginated UTC-accurate September spend agent.")
