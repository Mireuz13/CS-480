from __future__ import annotations

import threading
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

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._epoch = 0
        self._lease: LeaseRecord | None = None

    def try_acquire(self, candidate_id: str, *, now: float, ttl_seconds: float) -> LeaseRecord | None:
        """Acquire or hold active lease, advancing fencing_token monotonically on ownership change."""
        if not candidate_id.strip():
            raise ValueError("candidate_id must not be empty")
        if ttl_seconds <= 0.0:
            raise ValueError("ttl_seconds must be positive")
        with self._lock:
            if self._lease is None or now >= self._lease.expires_at:
                self._epoch += 1
                self._lease = LeaseRecord(
                    holder_id=candidate_id,
                    fencing_token=self._epoch,
                    acquired_at=now,
                    expires_at=now + ttl_seconds,
                )
                return self._lease
            if self._lease.holder_id == candidate_id:
                return self._lease
            return None

    def renew(
        self, candidate_id: str, fencing_token: int, *, now: float, ttl_seconds: float
    ) -> LeaseRecord:
        """Extend expires_at iff candidate still holds current unexpired fencing_token."""
        if ttl_seconds <= 0.0:
            raise ValueError("ttl_seconds must be positive")
        with self._lock:
            if self._lease is None or now >= self._lease.expires_at:
                raise LeaseLostError(f"Lease already expired before renewal for {candidate_id!r}")
            if self._lease.holder_id != candidate_id or self._lease.fencing_token != fencing_token:
                raise LeaseLostError(
                    f"Lease held by {self._lease.holder_id!r} (epoch {self._lease.fencing_token}), not {candidate_id!r}/{fencing_token}"
                )
            self._lease = LeaseRecord(
                holder_id=candidate_id,
                fencing_token=fencing_token,
                acquired_at=self._lease.acquired_at,
                expires_at=now + ttl_seconds,
            )
            return self._lease

    def release(self, candidate_id: str, fencing_token: int) -> bool:
        """Voluntarily vacate the active lease if holder and fencing_token match."""
        with self._lock:
            if (
                self._lease is not None
                and self._lease.holder_id == candidate_id
                and self._lease.fencing_token == fencing_token
            ):
                self._lease = None
                return True
            return False

    def current_leader(self, *, now: float) -> LeaseRecord | None:
        """Return currently unexpired lease, or None if vacant/expired."""
        with self._lock:
            if self._lease is None or now >= self._lease.expires_at:
                return None
            return self._lease


class FencedStateStore:
    """Downstream resource store enforcing monotonic fencing tokens to stop split-brain zombies."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._max_token = 0
        self._data: dict[str, str] = {}

    def write(self, fencing_token: int, key: str, value: str) -> None:
        """Persist state iff fencing_token >= max_accepted_token, else raise StaleFencingTokenError."""
        if fencing_token < 1:
            raise StaleFencingTokenError(f"Invalid fencing_token {fencing_token}")
        with self._lock:
            if fencing_token < self._max_token:
                raise StaleFencingTokenError(
                    f"Rejected stale zombie write with token={fencing_token} < active={self._max_token}"
                )
            self._max_token = fencing_token
            self._data[key] = value

    def read(self, key: str) -> str | None:
        """Read stored value by key."""
        with self._lock:
            return self._data.get(key)
