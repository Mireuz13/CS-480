from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol


@dataclass(frozen=True, slots=True)
class DeployEvent:
    """Deployment record for a microservice."""

    deploy_id: str
    service: str
    deployed_at: str
    git_sha: str


@dataclass(frozen=True, slots=True)
class ServiceLogEntry:
    """Structured runtime log entry."""

    log_id: str
    service: str
    timestamp_iso: str
    event_type: str
    status_code: int
    message: str


@dataclass(frozen=True, slots=True)
class LogPage:
    """Paginated response of service logs."""

    entries: list[ServiceLogEntry]
    next_page: int | None


@dataclass(frozen=True, slots=True)
class TimeoutFinding:
    """First timeout chronologically occurring after the latest deployment."""

    deploy_id: str
    deploy_timestamp_utc: str
    log_id: str
    timeout_timestamp_utc: str
    message: str


class LogToolBackend(Protocol):
    """Tool backend querying deploy metadata and paginated service logs."""

    def list_deploys(self, service: str) -> list[DeployEvent]:
        """Return deployments for the requested service."""
        ...

    def query_logs(self, service: str, *, page: int = 1) -> LogPage:
        """Fetch one page of logs for service."""
        ...


class MockLogBackend:
    """Offline deterministic log and deploy store."""

    def __init__(
        self,
        deploys: list[DeployEvent],
        logs: list[ServiceLogEntry],
        *,
        page_size: int = 3,
    ) -> None:
        self._deploys = list(deploys)
        self._logs = list(logs)
        self._page_size = page_size

    def list_deploys(self, service: str) -> list[DeployEvent]:
        """Return deploys matching service."""
        return [d for d in self._deploys if d.service == service]

    def query_logs(self, service: str, *, page: int = 1) -> LogPage:
        """Paginate log entries for service."""
        rows = [e for e in self._logs if e.service == service]
        start = (page - 1) * self._page_size
        chunk = rows[start : start + self._page_size]
        next_p = page + 1 if start + self._page_size < len(rows) else None
        return LogPage(entries=chunk, next_page=next_p)


def _to_utc(iso_str: str) -> datetime:
    raw = iso_str.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    dt = datetime.fromisoformat(raw)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _is_timeout(entry: ServiceLogEntry) -> bool:
    return entry.event_type.lower() == "timeout" or entry.status_code == 504


def find_first_post_deploy_timeout(
    backend: LogToolBackend,
    service: str,
) -> TimeoutFinding | None:
    """Correlate deploys and paginated logs to locate the earliest post-deploy timeout."""
    deploys = backend.list_deploys(service)
    if not deploys:
        raise LookupError(f"No deployments found for service {service!r}")

    latest_deploy, latest_ts = max(
        ((d, _to_utc(d.deployed_at)) for d in deploys),
        key=lambda item: (item[1], item[0].deploy_id),
    )

    candidates: list[tuple[datetime, ServiceLogEntry]] = []
    page: int | None = 1
    while page is not None:
        resp = backend.query_logs(service, page=page)
        for entry in resp.entries:
            if entry.service != service or not _is_timeout(entry):
                continue
            ts = _to_utc(entry.timestamp_iso)
            if ts >= latest_ts:
                candidates.append((ts, entry))
        page = resp.next_page

    if not candidates:
        return None

    first_ts, first_entry = min(candidates, key=lambda item: (item[0], item[1].log_id))
    return TimeoutFinding(
        deploy_id=latest_deploy.deploy_id,
        deploy_timestamp_utc=latest_ts.isoformat().replace("+00:00", "Z"),
        log_id=first_entry.log_id,
        timeout_timestamp_utc=first_ts.isoformat().replace("+00:00", "Z"),
        message=first_entry.message,
    )
