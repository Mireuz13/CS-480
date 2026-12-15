"""Solución de referencia para w00_12: Persistencia de Historial de Chat en SQLite."""
from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from types import TracebackType

ALLOWED_ROLES: tuple[str, ...] = ("system", "user", "assistant", "tool")


@dataclass(frozen=True, slots=True)
class ChatMessage:
    """Registro persistido de un turno en la tabla `messages`."""

    id: int
    session_id: str
    role: str
    content: str
    created_at: str


def _validate_session_id(session_id: str) -> None:
    if not isinstance(session_id, str) or not session_id.strip():
        raise ValueError("`session_id` must be a non-empty string.")


def _validate_turn(role: str, content: str) -> None:
    if role not in ALLOWED_ROLES:
        raise ValueError(f"Invalid role {role!r}; expected one of {ALLOWED_ROLES}.")
    if not isinstance(content, str):
        raise TypeError(f"`content` must be a str, got {type(content).__name__}.")


class SQLiteChatHistory:
    """Almacén transaccional de historiales de chat respaldado por `sqlite3`."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self._conn = sqlite3.connect(str(db_path))
        self._conn.row_factory = sqlite3.Row
        self.init_schema()

    def __enter__(self) -> SQLiteChatHistory:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self.close()

    def close(self) -> None:
        """Cierra la conexión SQLite subyacente."""
        self._conn.close()

    def init_schema(self) -> None:
        """Crea la tabla `messages` y su índice si no existen."""
        with self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            self._conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_messages_session_id
                ON messages (session_id, id)
                """
            )

    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        *,
        created_at: str | None = None,
    ) -> ChatMessage:
        """Inserta un mensaje de forma parametrizada y atómica, devolviendo `ChatMessage`."""
        _validate_session_id(session_id)
        _validate_turn(role, content)
        timestamp = created_at or datetime.now(UTC).isoformat()

        with self._conn:
            cursor = self._conn.execute(
                """
                INSERT INTO messages (session_id, role, content, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (session_id, role, content, timestamp),
            )
            row_id = cursor.lastrowid
            if row_id is None:
                raise RuntimeError("SQLite did not return a row ID after insert.")

        return ChatMessage(
            id=int(row_id),
            session_id=session_id,
            role=role,
            content=content,
            created_at=timestamp,
        )

    def add_messages_batch(
        self,
        session_id: str,
        turns: Sequence[tuple[str, str]],
        *,
        created_at: str | None = None,
    ) -> list[ChatMessage]:
        """Inserta múltiples pares `(role, content)` dentro de una única transacción atómica."""
        _validate_session_id(session_id)
        base_timestamp = created_at or datetime.now(UTC).isoformat()
        inserted: list[ChatMessage] = []

        with self._conn:
            for role, content in turns:
                _validate_turn(role, content)
                cursor = self._conn.execute(
                    """
                    INSERT INTO messages (session_id, role, content, created_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (session_id, role, content, base_timestamp),
                )
                row_id = cursor.lastrowid
                if row_id is None:
                    raise RuntimeError("SQLite did not return a row ID after batch insert.")
                inserted.append(
                    ChatMessage(
                        id=int(row_id),
                        session_id=session_id,
                        role=role,
                        content=content,
                        created_at=base_timestamp,
                    )
                )

        return inserted

    def get_recent_turns(self, session_id: str, limit: int = 10) -> list[ChatMessage]:
        """Retorna los últimos `limit` turnos de `session_id` en orden cronológico (`id ASC`)."""
        _validate_session_id(session_id)
        if limit < 0:
            raise ValueError(f"`limit` must be non-negative, got {limit}.")
        if limit == 0:
            return []

        rows = self._conn.execute(
            """
            SELECT id, session_id, role, content, created_at
            FROM (
                SELECT id, session_id, role, content, created_at
                FROM messages
                WHERE session_id = ?
                ORDER BY id DESC
                LIMIT ?
            )
            ORDER BY id ASC
            """,
            (session_id, limit),
        ).fetchall()

        return [
            ChatMessage(
                id=int(row["id"]),
                session_id=str(row["session_id"]),
                role=str(row["role"]),
                content=str(row["content"]),
                created_at=str(row["created_at"]),
            )
            for row in rows
        ]

    def clear_session(self, session_id: str) -> int:
        """Elimina los mensajes de `session_id` y devuelve la cantidad de filas borradas."""
        _validate_session_id(session_id)
        with self._conn:
            cursor = self._conn.execute(
                "DELETE FROM messages WHERE session_id = ?",
                (session_id,),
            )
            return int(cursor.rowcount)

    def count_messages(self, session_id: str | None = None) -> int:
        """Cuenta el total de mensajes (global o filtrado por `session_id`)."""
        if session_id is None:
            row = self._conn.execute("SELECT COUNT(*) AS cnt FROM messages").fetchone()
        else:
            _validate_session_id(session_id)
            row = self._conn.execute(
                "SELECT COUNT(*) AS cnt FROM messages WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        assert row is not None
        return int(row["cnt"])
