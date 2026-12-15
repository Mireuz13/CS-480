from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol


@dataclass(frozen=True, slots=True)
class DeployMetadata:
    """Deployment metadata record."""

    deploy_id: str
    service: str
    deployed_at: str
    summary: str


@dataclass(frozen=True, slots=True)
class ErrorLogRecord:
    """Recorded production error entry."""

    timestamp_iso: str
    service: str
    endpoint: str
    status_code: int
    message: str


@dataclass(frozen=True, slots=True)
class BlameDiagnosis:
    """Forensic verdict identifying causal deploy or explicit abstention."""

    verdict: Literal["blamed", "inconclusive"]
    deploy_id: str | None
    reason: str
    pre_deploy_errors: int
    post_deploy_errors: int


class IncidentToolBackend(Protocol):
    """Telemetry backend inspected during incident root-cause triage."""

    def list_deploys(self) -> list[DeployMetadata]:
        """List recent deployments."""
        ...

    def get_error_logs(self) -> list[ErrorLogRecord]:
        """Return observed error logs."""
        ...

    def has_complete_coverage(self, window_start_iso: str, window_end_iso: str) -> bool:
        """Return True iff telemetry logs have no missing gaps in the requested UTC range."""
        ...


class MockIncidentBackend:
    """Deterministic offline incident store with optional log-coverage blackout windows."""

    def __init__(
        self,
        deploys: list[DeployMetadata],
        errors: list[ErrorLogRecord],
        *,
        missing_windows: list[tuple[str, str]] | None = None,
    ) -> None:
        self._deploys = list(deploys)
        self._errors = list(errors)
        self._missing_windows = list(missing_windows or [])

    def list_deploys(self) -> list[DeployMetadata]:
        """Return stored deployments."""
        return list(self._deploys)

    def get_error_logs(self) -> list[ErrorLogRecord]:
        """Return stored error log entries."""
        return list(self._errors)

    def has_complete_coverage(self, window_start_iso: str, window_end_iso: str) -> bool:
        """Check whether any missing blackout window overlaps [window_start_iso, window_end_iso]."""
        for miss_start, miss_end in self._missing_windows:
            if miss_start <= window_end_iso and miss_end >= window_start_iso:
                return False
        return True


def diagnose_signin_regression(
    backend: IncidentToolBackend,
    *,
    window_minutes: int = 30,
) -> BlameDiagnosis:
    """Correlate deploys and sign-in errors, returning 'inconclusive' when causality fails."""
    raise NotImplementedError("Implement calibrated causal blame vs inconclusive abstention.")
