"""Suite determinista pytest para w00_12: Persistencia de Historial en SQLite.

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import os
import sqlite3
import sys
from pathlib import Path
from types import ModuleType

import pytest


def _load_target_module() -> ModuleType:
    here = Path(__file__).resolve().parent
    target_file = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"{here.name}_{target_file[:-3]}"
    spec = importlib.util.spec_from_file_location(module_name, here / target_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
ChatMessage = mod.ChatMessage
SQLiteChatHistory = mod.SQLiteChatHistory


def test_schema_creates_expected_messages_columns(tmp_path: Path) -> None:
    db_file = tmp_path / "schema.db"
    with SQLiteChatHistory(db_file):
        pass

    with sqlite3.connect(db_file) as conn:
        columns = [row[1] for row in conn.execute("PRAGMA table_info(messages)").fetchall()]
    assert columns == ["id", "session_id", "role", "content", "created_at"]


def test_add_and_persist_across_reopen_on_disk(tmp_path: Path) -> None:
    db_file = tmp_path / "chat.db"
    with SQLiteChatHistory(db_file) as store:
        msg = store.add_message("sess-1", "user", "Hola agente", created_at="2026-12-14T10:00:00Z")
        assert isinstance(msg, ChatMessage)
        assert msg.id == 1
        assert msg.session_id == "sess-1"
        assert msg.role == "user"
        assert msg.content == "Hola agente"
        assert msg.created_at == "2026-12-14T10:00:00Z"

    with SQLiteChatHistory(db_file) as reopened:
        turns = reopened.get_recent_turns("sess-1", limit=5)
        assert len(turns) == 1
        assert turns[0].content == "Hola agente"


def test_get_recent_turns_returns_last_n_in_chronological_order() -> None:
    with SQLiteChatHistory(":memory:") as store:
        for idx in range(1, 7):
            role = "user" if idx % 2 == 1 else "assistant"
            store.add_message("sess-order", role, f"turn-{idx}")

        recent = store.get_recent_turns("sess-order", limit=3)
        assert [m.content for m in recent] == ["turn-4", "turn-5", "turn-6"]
        assert [m.id for m in recent] == [4, 5, 6]


def test_sessions_are_isolated_and_clear_session_only_removes_target() -> None:
    with SQLiteChatHistory(":memory:") as store:
        store.add_message("alpha", "user", "A1")
        store.add_message("beta", "user", "B1")
        store.add_message("alpha", "assistant", "A2")

        assert store.count_messages() == 3
        assert store.count_messages("alpha") == 2
        assert store.count_messages("beta") == 1

        deleted = store.clear_session("alpha")
        assert deleted == 2
        assert store.get_recent_turns("alpha") == []
        assert [m.content for m in store.get_recent_turns("beta")] == ["B1"]


def test_parameterized_queries_resist_sql_injection() -> None:
    with SQLiteChatHistory(":memory:") as store:
        evil_session = "s1' OR '1'='1"
        evil_content = "'); DROP TABLE messages; --"
        store.add_message(evil_session, "user", evil_content)
        store.add_message("normal", "user", "hola")

        assert store.count_messages() == 2
        turns = store.get_recent_turns(evil_session, limit=5)
        assert len(turns) == 1
        assert turns[0].content == evil_content


def test_add_messages_batch_rolls_back_atomically_on_failure() -> None:
    with SQLiteChatHistory(":memory:") as store:
        inserted = store.add_messages_batch(
            "sess-ok",
            [("system", "Sé breve."), ("user", "2+2?"), ("assistant", "4")],
        )
        assert len(inserted) == 3
        assert store.count_messages("sess-ok") == 3

        with pytest.raises(ValueError):
            store.add_messages_batch(
                "sess-rollback",
                [
                    ("user", "Este primer turno NO debe persistir"),
                    ("invalid_role", "Dispara rollback"),
                ],
            )

        assert store.count_messages("sess-rollback") == 0
        assert store.get_recent_turns("sess-rollback") == []


def test_limit_zero_and_validation_errors() -> None:
    with SQLiteChatHistory(":memory:") as store:
        store.add_message("s1", "user", "hola")
        assert store.get_recent_turns("s1", limit=0) == []

        with pytest.raises(ValueError):
            store.get_recent_turns("s1", limit=-1)
        with pytest.raises(ValueError):
            store.add_message("   ", "user", "hola")
        with pytest.raises(ValueError):
            store.add_message("s1", "moderator", "hola")
        with pytest.raises(TypeError):
            store.add_message("s1", "user", 123)  # type: ignore[arg-type]


def test_all_allowed_roles_are_supported() -> None:
    with SQLiteChatHistory(":memory:") as store:
        batch = store.add_messages_batch(
            "roles-test",
            [
                ("system", "sys"),
                ("user", "usr"),
                ("assistant", "asst"),
                ("tool", '{"ok": true}'),
            ],
        )
        assert [m.role for m in batch] == ["system", "user", "assistant", "tool"]
