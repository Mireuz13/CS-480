"""MP7 (Project 02): Modular Observable & Fault-Tolerant Agent Harness."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

CircuitState = Literal["closed", "open", "half_open"]
StepOutcomeStatus = Literal["ok", "timeout", "error", "circuit_open"]


class TransientToolError(RuntimeError):
    """Retryable transient infrastructure error (e.g. 503, rate limit)."""


class PermanentToolError(RuntimeError):
    """Non-retryable permanent error (e.g. 403 forbidden, bad contract)."""


@dataclass(frozen=True, slots=True)
class HarnessStepInput:
    """Single task/tool invocation queued inside the agent harness."""

    step_id: str
    target_name: str
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class TraceSpan:
    """Structured telemetry event captured during harness execution."""

    step_id: str
    target_name: str
    status: StepOutcomeStatus
    attempts: int
    latency_ms: float
    error: str | None = None


@dataclass(frozen=True, slots=True)
class HarnessStepOutcome:
    """Isolated execution outcome aligned 1-to-1 with HarnessStepInput."""

    step_id: str
    target_name: str
    status: StepOutcomeStatus
    output: Any = None
    attempts: int = 0
    error: str | None = None


@dataclass(frozen=True, slots=True)
class HarnessRunReport:
    """Complete execution summary and telemetry trace from AgentHarness."""

    outcomes: tuple[HarnessStepOutcome, ...]
    spans: tuple[TraceSpan, ...]
    total_ok: int
    total_failed: int
    circuit_trips: int


class CircuitBreaker:
    """Closed/Open/Half-Open fault-isolation state machine using injectable monotonic clock."""

    def __init__(
        self,
        *,
        failure_threshold: int = 3,
        recovery_timeout_s: float = 5.0,
        clock: Callable[[], float] | None = None,
    ) -> None:
        """Initialize CircuitBreaker thresholds and clock."""
        raise NotImplementedError("Initialize CircuitBreaker.")

    @property
    def state(self) -> CircuitState:
        """Evaluate current state including open -> half_open transition after recovery_timeout_s."""
        raise NotImplementedError("Implement dynamic CircuitBreaker state evaluation.")

    def allow_request(self) -> bool:
        """Return True if call may proceed under current breaker state."""
        raise NotImplementedError("Implement CircuitBreaker gate check.")

    def record_success(self) -> None:
        """Reset failure count and close breaker."""
        raise NotImplementedError("Implement success state reset.")

    def record_failure(self) -> bool:
        """Increment failure count and open breaker at threshold. Returns True if newly tripped."""
        raise NotImplementedError("Implement failure tracking and breaker trip.")


class AgentHarness:
    """Production runtime wrapper providing retries, timeouts, concurrency caps, breakers, and traces."""

    def __init__(
        self,
        *,
        timeout_s: float = 0.5,
        max_concurrency: int = 4,
        max_retries: int = 2,
        failure_threshold: int = 3,
        recovery_timeout_s: float = 1.0,
        clock: Callable[[], float] | None = None,
    ) -> None:
        """Configure harness resilience policies."""
        raise NotImplementedError("Initialize AgentHarness.")

    def get_breaker(self, target_name: str) -> CircuitBreaker:
        """Return per-target CircuitBreaker."""
        raise NotImplementedError("Return per-target CircuitBreaker.")

    async def execute_batch(
        self,
        steps: Sequence[HarnessStepInput],
        runner: Callable[[HarnessStepInput], Awaitable[Any]],
    ) -> HarnessRunReport:
        """Run ``steps`` concurrently capturing ordered outcomes, telemetry spans, and breaker states."""
        raise NotImplementedError("Implement observable fault-tolerant harness batch runner.")
