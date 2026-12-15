from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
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


def _utc(iso_str: str) -> datetime:
    raw = iso_str.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    dt = datetime.fromisoformat(raw)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _iso_z(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _is_signin_error(err: ErrorLogRecord) -> bool:
    return err.endpoint == "/signin" or err.service == "auth"


def diagnose_signin_regression(
    backend: IncidentToolBackend,
    *,
    window_minutes: int = 30,
) -> BlameDiagnosis:
    """Correlate deploys and sign-in errors, returning 'inconclusive' when causality fails."""
    if window_minutes <= 0:
        raise ValueError("window_minutes must be positive")

    deploys = sorted(backend.list_deploys(), key=lambda d: _utc(d.deployed_at))
    signin_errors = [(_utc(e.timestamp_iso), e) for e in backend.get_error_logs() if _is_signin_error(e)]

    if not deploys:
        return BlameDiagnosis(
            verdict="inconclusive",
            deploy_id=None,
            reason="No deploys recorded during incident timeline.",
            pre_deploy_errors=len(signin_errors),
            post_deploy_errors=0,
        )

    if not signin_errors:
        return BlameDiagnosis(
            verdict="inconclusive",
            deploy_id=None,
            reason="No sign-in errors found in telemetry logs.",
            pre_deploy_errors=0,
            post_deploy_errors=0,
        )

    delta = timedelta(minutes=window_minutes)
    strong_candidates: list[tuple[DeployMetadata, int, int]] = []
    saw_incomplete_coverage = False

    for dep in deploys:
        t_dep = _utc(dep.deployed_at)
        win_start = t_dep - delta
        win_end = t_dep + delta
        if not backend.has_complete_coverage(_iso_z(win_start), _iso_z(win_end)):
            saw_incomplete_coverage = True
            continue

        pre_count = sum(1 for ts, _ in signin_errors if win_start <= ts < t_dep)
        post_count = sum(1 for ts, _ in signin_errors if t_dep <= ts <= win_end)

        is_clean_onset = (pre_count == 0 and post_count >= 3) or (
            pre_count > 0 and post_count >= max(3, pre_count * 3)
        )
        # Only blame deploys whose post-deploy window shows an immediate step-change onset
        post_ts = sorted(ts for ts, _ in signin_errors if t_dep <= ts <= win_end)
        first_post_lag = (post_ts[0] - t_dep) if post_ts else delta
        if is_clean_onset and first_post_lag <= timedelta(minutes=5):
            # Guard against baseline preexisting flat rate across entire window
            strong_candidates.append((dep, pre_count, post_count))

    if saw_incomplete_coverage and len(strong_candidates) == 0:
        return BlameDiagnosis(
            verdict="inconclusive",
            deploy_id=None,
            reason="Telemetry log coverage incomplete around candidate deploy.",
            pre_deploy_errors=0,
            post_deploy_errors=len(signin_errors),
        )

    if len(strong_candidates) == 1:
        dep, pre_c, post_c = strong_candidates[0]
        return BlameDiagnosis(
            verdict="blamed",
            deploy_id=dep.deploy_id,
            reason=f"Clean post-deploy /signin spike after {dep.deploy_id} ({pre_c} -> {post_c} errors).",
            pre_deploy_errors=pre_c,
            post_deploy_errors=post_c,
        )

    if len(strong_candidates) > 1:
        ids = ", ".join(d.deploy_id for d, _, _ in strong_candidates)
        return BlameDiagnosis(
            verdict="inconclusive",
            deploy_id=None,
            reason=f"Multiple closely spaced candidate deploys ({ids}); causal attribution ambiguous.",
            pre_deploy_errors=strong_candidates[0][1],
            post_deploy_errors=strong_candidates[-1][2],
        )

    return BlameDiagnosis(
        verdict="inconclusive",
        deploy_id=None,
        reason="Pre-existing errors or insufficient post-deploy spike to establish causality.",
        pre_deploy_errors=len(signin_errors),
        post_deploy_errors=0,
    )
