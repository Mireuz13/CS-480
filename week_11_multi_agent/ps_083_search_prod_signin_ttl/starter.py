from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True, slots=True)
class TTLFinding:
    """Resolved production sign-in session TTL and exact source provenance."""

    ttl_seconds: int
    source_file: str
    evidence_line: str


class WorkspaceSearchTools(Protocol):
    """Read-only repository search primitives available to the search agent."""

    def list_files(self) -> list[str]:
        """List relative paths of all non-hidden/text config and source files."""
        ...

    def read_file(self, rel_path: str) -> str:
        """Read full contents of a repository file."""
        ...

    def grep_text(self, query: str) -> list[tuple[str, int, str]]:
        """Case-insensitive substring search returning (rel_path, line_no, line_text)."""
        ...


class DiskSearchTools:
    """Offline deterministic implementation backed by a temporary workspace directory."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.queries_made: list[str] = []

    def list_files(self) -> list[str]:
        """Return sorted relative file paths inside root."""
        return sorted(
            str(p.relative_to(self.root))
            for p in self.root.rglob("*")
            if p.is_file()
        )

    def read_file(self, rel_path: str) -> str:
        """Read file relative to root."""
        target = (self.root / rel_path).resolve()
        target.relative_to(self.root)
        return target.read_text(encoding="utf-8")

    def grep_text(self, query: str) -> list[tuple[str, int, str]]:
        """Record search query and return matching (path, 1-based line_no, text) tuples."""
        self.queries_made.append(query)
        needle = query.lower()
        hits: list[tuple[str, int, str]] = []
        for rel in self.list_files():
            for idx, line in enumerate(self.read_file(rel).splitlines(), start=1):
                if needle in line.lower():
                    hits.append((rel, idx, line))
        return hits


def parse_duration_to_seconds(raw_value: str) -> int:
    """Parse integer seconds or duration suffix ('15m', '2h', '900s') into seconds."""
    raise NotImplementedError("Implement duration parser to integer seconds.")


def find_prod_signin_ttl(tools: WorkspaceSearchTools) -> TTLFinding:
    """Search repository files for active production sign-in TTL avoiding dev/staging decoys."""
    raise NotImplementedError("Implement environment-aware production TTL forensic search.")
