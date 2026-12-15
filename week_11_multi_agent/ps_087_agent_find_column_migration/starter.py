from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class MigrationMatch:
    """Identified schema migration introducing the requested table column."""

    filename: str
    statement_kind: str
    evidence: str


class MigrationToolBackend(Protocol):
    """Tool backend allowing chronological inspection of migration files."""

    def list_migrations(self) -> list[str]:
        """Return unordered migration filenames."""
        ...

    def read_migration(self, filename: str) -> str:
        """Return SQL text of one migration file."""
        ...


class MockMigrationBackend:
    """Deterministic in-memory migration store."""

    def __init__(self, files: dict[str, str]) -> None:
        self._files = dict(files)
        self.reads_performed: list[str] = []

    def list_migrations(self) -> list[str]:
        """Return migration filenames."""
        return list(self._files.keys())

    def read_migration(self, filename: str) -> str:
        """Read one migration file and trace access."""
        self.reads_performed.append(filename)
        return self._files[filename]


def migration_sort_key(filename: str) -> tuple[int, str]:
    """Extract numeric migration prefix so '2_...' sorts before '10_...'."""
    raise NotImplementedError("Implement numeric migration version ordering.")


def find_column_origin_migration(
    backend: MigrationToolBackend,
    table_name: str,
    column_name: str,
) -> MigrationMatch:
    """Locate the earliest migration that introduced column_name on table_name."""
    raise NotImplementedError("Implement SQL comment-aware column origin search.")
