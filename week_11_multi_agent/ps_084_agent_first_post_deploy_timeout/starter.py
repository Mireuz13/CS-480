from __future__ import annotations

from dataclasses import dataclass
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


def find_first_post_deploy_timeout(
    backend: LogToolBackend,
    service: str,
) -> TimeoutFinding | None:
    """Correlate deploys and paginated logs to locate the earliest post-deploy timeout."""
    raise NotImplementedError("Implement UTC-aware post-deploy timeout correlation agent.")
