"""MP7 (Project 02): Modular Observable & Fault-Tolerant Agent Harness solution."""

from __future__ import annotations

import asyncio
import math
import time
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
        if isinstance(failure_threshold, bool) or failure_threshold <= 0:
            raise ValueError("failure_threshold must be positive int")
        if isinstance(recovery_timeout_s, bool) or not math.isfinite(recovery_timeout_s) or recovery_timeout_s <= 0.0:
            raise ValueError("recovery_timeout_s must be finite > 0")
        self._threshold = failure_threshold
        self._recovery_timeout_s = float(recovery_timeout_s)
        self._clock = clock if clock is not None else time.monotonic
        self._state: CircuitState = "closed"
        self._failures = 0
        self._opened_at = 0.0
        self._half_open_probe_in_flight = False

    @property
    def state(self) -> CircuitState:
        """Evaluate current state including open -> half_open transition after recovery_timeout_s."""
        if self._state == "open":
            if (self._clock() - self._opened_at) >= self._recovery_timeout_s:
                self._state = "half_open"
                self._half_open_probe_in_flight = False
        return self._state

    def allow_request(self) -> bool:
        """Return True if call may proceed under current breaker state."""
        cur = self.state
        if cur == "closed":
            return True
        if cur == "open":
            return False
        # Allow a single probe while half-open
        if not self._half_open_probe_in_flight:
            self._half_open_probe_in_flight = True
            return True
        return False

    def record_success(self) -> None:
        """Reset failure count and close breaker."""
        self._failures = 0
        self._state = "closed"
        self._half_open_probe_in_flight = False

    def record_failure(self) -> bool:
        """Increment failure count and open breaker at threshold. Returns True if newly tripped."""
        cur = self.state
        if cur == "half_open":
            self._state = "open"
            self._opened_at = self._clock()
            self._half_open_probe_in_flight = False
            return True
        self._failures += 1
        if self._failures >= self._threshold and self._state != "open":
            self._state = "open"
            self._opened_at = self._clock()
            self._half_open_probe_in_flight = False
            return True
        return False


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
        if isinstance(timeout_s, bool) or not math.isfinite(timeout_s) or timeout_s <= 0.0:
            raise ValueError("timeout_s must be finite > 0")
        if isinstance(max_concurrency, bool) or max_concurrency <= 0:
            raise ValueError("max_concurrency must be positive int")
        if isinstance(max_retries, bool) or max_retries < 0:
            raise ValueError("max_retries must be non-negative int")

        self.timeout_s = float(timeout_s)
        self.max_concurrency = max_concurrency
        self.max_retries = max_retries
        self._failure_threshold = failure_threshold
        self._recovery_timeout_s = recovery_timeout_s
        self._clock = clock if clock is not None else time.monotonic
        self._breakers: dict[str, CircuitBreaker] = {}

    def get_breaker(self, target_name: str) -> CircuitBreaker:
        """Return per-target CircuitBreaker."""
        if target_name not in self._breakers:
            self._breakers[target_name] = CircuitBreaker(
                failure_threshold=self._failure_threshold,
                recovery_timeout_s=self._recovery_timeout_s,
                clock=self._clock,
            )
        return self._breakers[target_name]

    async def _run_single(
        self,
        step: HarnessStepInput,
        runner: Callable[[HarnessStepInput], Awaitable[Any]],
        semaphore: asyncio.Semaphore,
    ) -> tuple[HarnessStepOutcome, TraceSpan, int]:
        breaker = self.get_breaker(step.target_name)
        t_start = time.monotonic()

        if not breaker.allow_request():
            lat = (time.monotonic() - t_start) * 1000.0
            err = f"Circuit breaker OPEN for '{step.target_name}'"
            return (
                HarnessStepOutcome(step.step_id, step.target_name, "circuit_open", None, 0, err),
                TraceSpan(step.step_id, step.target_name, "circuit_open", 0, lat, err),
                0,
            )

        attempts = 0
        trips = 0
        last_err = ""
        last_status: StepOutcomeStatus = "error"

        for _attempt in range(self.max_retries + 1):
            attempts += 1
            try:
                async with semaphore:
                    out = await asyncio.wait_for(runner(step), timeout=self.timeout_s)
                breaker.record_success()
                lat = (time.monotonic() - t_start) * 1000.0
                return (
                    HarnessStepOutcome(step.step_id, step.target_name, "ok", out, attempts, None),
                    TraceSpan(step.step_id, step.target_name, "ok", attempts, lat, None),
                    trips,
                )
            except TimeoutError:
                last_status = "timeout"
                last_err = f"Timed out after {self.timeout_s:.3f}s"
                if breaker.record_failure():
                    trips += 1
                break
            except TransientToolError as exc:
                last_status = "error"
                last_err = f"TransientToolError: {exc}"
                if breaker.record_failure():
                    trips += 1
                if breaker.state == "open" or attempts > self.max_retries:
                    break
                continue
            except Exception as exc:
                # PermanentToolError / non-retryable exceptions DO NOT retry.
                last_status = "error"
                last_err = f"{type(exc).__name__}: {exc}"
                if breaker.record_failure():
                    trips += 1
                break

        lat = (time.monotonic() - t_start) * 1000.0
        return (
            HarnessStepOutcome(step.step_id, step.target_name, last_status, None, attempts, last_err),
            TraceSpan(step.step_id, step.target_name, last_status, attempts, lat, last_err),
            trips,
        )

    async def execute_batch(
        self,
        steps: Sequence[HarnessStepInput],
        runner: Callable[[HarnessStepInput], Awaitable[Any]],
    ) -> HarnessRunReport:
        """Run ``steps`` concurrently capturing ordered outcomes, telemetry spans, and breaker states."""
        if not steps:
            return HarnessRunReport(outcomes=(), spans=(), total_ok=0, total_failed=0, circuit_trips=0)

        sem = asyncio.Semaphore(self.max_concurrency)
        bundled = await asyncio.gather(*(self._run_single(s, runner, sem) for s in steps))
        outcomes = tuple(item[0] for item in bundled)
        spans = tuple(item[1] for item in bundled)
        trips = sum(item[2] for item in bundled)
        total_ok = sum(1 for o in outcomes if o.status == "ok")
        total_failed = len(outcomes) - total_ok
        return HarnessRunReport(
            outcomes=outcomes,
            spans=spans,
            total_ok=total_ok,
            total_failed=total_failed,
            circuit_trips=trips,
        )
