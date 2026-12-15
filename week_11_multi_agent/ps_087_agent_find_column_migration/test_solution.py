from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

_DIR = Path(__file__).resolve().parent


def _load_target_module():
    use_solution = os.getenv("CS480_TEST_SOLUTION") == "1"
    module_file = _DIR / ("solution.py" if use_solution else "starter.py")
    module_name = f"cs480_ps087_{'solution' if use_solution else 'starter'}"
    spec = importlib.util.spec_from_file_location(module_name, module_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
MockMigrationBackend = mod.MockMigrationBackend
migration_sort_key = mod.migration_sort_key
find_column_origin_migration = mod.find_column_origin_migration


def test_numeric_ordering_and_ignores_comments_and_other_tables() -> None:
    files = {
        "10_add_index_mfa.sql": "CREATE INDEX idx_users_mfa ON users(mfa_enabled);",
        "1_init.sql": """
            -- ALTER TABLE users ADD COLUMN mfa_enabled BOOLEAN;
            /* multi-line comment:
               ALTER TABLE users ADD COLUMN mfa_enabled BOOLEAN;
            */
            CREATE TABLE accounts (
                id INT PRIMARY KEY,
                mfa_enabled BOOLEAN DEFAULT FALSE
            );
            CREATE TABLE users (
                id INT PRIMARY KEY,
                email TEXT NOT NULL
            );
        """,
        "2_users_mfa.sql": "ALTER TABLE users ADD COLUMN mfa_enabled BOOLEAN NOT NULL DEFAULT FALSE;",
        "9_users_backfill.sql": "UPDATE users SET mfa_enabled = TRUE WHERE id = 1;",
    }
    backend = MockMigrationBackend(files)
    match = find_column_origin_migration(backend, "users", "mfa_enabled")
    assert match.filename == "2_users_mfa.sql"
    assert match.statement_kind == "ALTER_ADD_COLUMN"
    # Should inspect numerically: 1 -> 2, finding match before 9 or 10
    assert backend.reads_performed[:2] == ["1_init.sql", "2_users_mfa.sql"]


def test_create_table_origin_and_missing_raises() -> None:
    files = {"001_schema.sql": "CREATE TABLE sessions (\n  id TEXT,\n  expires_at TIMESTAMPTZ\n);"}
    backend = MockMigrationBackend(files)
    match = find_column_origin_migration(backend, "sessions", "expires_at")
    assert match.filename == "001_schema.sql"
    assert match.statement_kind == "CREATE_TABLE"

    assert sorted(["10_b.sql", "2_a.sql"], key=migration_sort_key) == ["2_a.sql", "10_b.sql"]
    with pytest.raises(LookupError):
        find_column_origin_migration(backend, "sessions", "nonexistent_col")
