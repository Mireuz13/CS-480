from __future__ import annotations

from dataclasses import dataclass


class LeaseLostError(RuntimeError):
    """Raised when a leader attempts to renew an expired or superseded lease."""


class StaleFencingTokenError(PermissionError):
    """Raised when a zombie leader writes with a fencing token older than max seen."""


@dataclass(frozen=True, slots=True)
class LeaseRecord:
    """Active leader lease descriptor with monotonic fencing epoch."""

    holder_id: str
    fencing_token: int
    acquired_at: float
    expires_at: float


class LeaderLeaseStore:
    """Thread/clock-deterministic distributed lease manager with monotonic fencing epochs."""

    def try_acquire(self, candidate_id: str, *, now: float, ttl_seconds: float) -> LeaseRecord | None:
        """Acquire or hold active lease, advancing fencing_token monotonically on ownership change."""
        raise NotImplementedError("Implement atomic lease acquisition with monotonic fencing_token.")

    def renew(
        self, candidate_id: str, fencing_token: int, *, now: float, ttl_seconds: float
    ) -> LeaseRecord:
        """Extend expires_at iff candidate still holds current unexpired fencing_token."""
        raise NotImplementedError("Implement strict lease renewal verifying holder and epoch.")

    def release(self, candidate_id: str, fencing_token: int) -> bool:
        """Voluntarily vacate the active lease if holder and fencing_token match."""
        raise NotImplementedError("Implement clean lease release.")

    def current_leader(self, *, now: float) -> LeaseRecord | None:
        """Return currently unexpired lease, or None if vacant/expired."""
        raise NotImplementedError("Implement active leader getter.")


class FencedStateStore:
    """Downstream resource store enforcing monotonic fencing tokens to stop split-brain zombies."""

    def write(self, fencing_token: int, key: str, value: str) -> None:
        """Persist state iff fencing_token >= max_accepted_token, else raise StaleFencingTokenError."""
        raise NotImplementedError("Implement server-side fencing token validation.")

    def read(self, key: str) -> str | None:
        """Read stored value by key."""
        raise NotImplementedError("Implement key lookup.")
