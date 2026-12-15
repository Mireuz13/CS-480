from __future__ import annotations

import re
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
    match = re.match(r"^(\d+)", filename.strip())
    num = int(match.group(1)) if match else 10**9
    return (num, filename)


def _strip_sql_comments(sql: str) -> str:
    without_block = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    return re.sub(r"--[^\n]*", "", without_block)


def find_column_origin_migration(
    backend: MigrationToolBackend,
    table_name: str,
    column_name: str,
) -> MigrationMatch:
    """Locate the earliest migration that introduced column_name on table_name."""
    tbl = re.escape(table_name)
    col = re.escape(column_name)

    create_re = re.compile(
        rf"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(?:public\.)?\"?{tbl}\"?\s*\((?P<body>.*?)\)\s*;",
        flags=re.IGNORECASE | re.DOTALL,
    )
    alter_add_re = re.compile(
        rf"ALTER\s+TABLE\s+(?:ONLY\s+)?(?:public\.)?\"?{tbl}\"?\s+ADD\s+(?:COLUMN\s+)?(?:IF\s+NOT\s+EXISTS\s+)?\"?{col}\"?\b[^;]*;",
        flags=re.IGNORECASE | re.DOTALL,
    )
    col_def_re = re.compile(rf"(?im)^\s*\"?{col}\"?\s+[A-Z]")

    for fname in sorted(backend.list_migrations(), key=migration_sort_key):
        raw = backend.read_migration(fname)
        cleaned = _strip_sql_comments(raw)

        for cm in create_re.finditer(cleaned):
            for line in cm.group("body").splitlines():
                if col_def_re.match(line):
                    return MigrationMatch(
                        filename=fname,
                        statement_kind="CREATE_TABLE",
                        evidence=line.strip().rstrip(","),
                    )

        am = alter_add_re.search(cleaned)
        if am:
            evidence = " ".join(am.group(0).split())
            return MigrationMatch(
                filename=fname,
                statement_kind="ALTER_ADD_COLUMN",
                evidence=evidence,
            )

    raise LookupError(f"Column {table_name}.{column_name} not introduced in any migration")
