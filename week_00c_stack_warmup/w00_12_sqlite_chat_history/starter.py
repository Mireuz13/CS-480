"""w00_12: Persistencia de Historial de Chat en SQLite (w00_12_sqlite_chat_history).

Semana: week_00c_stack_warmup
Modo: implement | Stack: sqlite3 | Dificultad: warmup

Implementa la clase `SQLiteChatHistory` respetando las firmas y type hints.
Ejecuta:
    uv run pytest week_00c_stack_warmup/w00_12_sqlite_chat_history/test_solution.py -v
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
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


class SQLiteChatHistory:
    """Almacén transaccional de historiales de chat respaldado por `sqlite3`."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        """Abre la conexión SQLite e inicializa el esquema (`init_schema`)."""
        raise NotImplementedError("TODO: Implementa SQLiteChatHistory.__init__ en starter.py")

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
        raise NotImplementedError("TODO: Implementa SQLiteChatHistory.close en starter.py")

    def init_schema(self) -> None:
        """Crea la tabla `messages` y su índice si no existen."""
        raise NotImplementedError("TODO: Implementa SQLiteChatHistory.init_schema en starter.py")

    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        *,
        created_at: str | None = None,
    ) -> ChatMessage:
        """Inserta un mensaje de forma parametrizada y atómica, devolviendo `ChatMessage`.

        Valida:
        - `session_id` no vacío (`ValueError`).
        - `role in ALLOWED_ROLES` (`ValueError`).
        - `isinstance(content, str)` (`TypeError`).
        """
        raise NotImplementedError("TODO: Implementa SQLiteChatHistory.add_message en starter.py")

    def add_messages_batch(
        self,
        session_id: str,
        turns: Sequence[tuple[str, str]],
        *,
        created_at: str | None = None,
    ) -> list[ChatMessage]:
        """Inserta múltiples pares `(role, content)` dentro de una única transacción atómica.

        Si cualquier elemento falla la validación o inserción, toda la transacción debe
        revertirse (`ROLLBACK`) sin dejar mensajes parciales guardados.
        """
        raise NotImplementedError(
            "TODO: Implementa SQLiteChatHistory.add_messages_batch en starter.py"
        )

    def get_recent_turns(self, session_id: str, limit: int = 10) -> list[ChatMessage]:
        """Retorna los últimos `limit` turnos de `session_id` en orden cronológico (`id ASC`).

        Lanza `ValueError` si `limit < 0` o `session_id` está vacío. Si `limit == 0`, retorna `[]`.
        """
        raise NotImplementedError(
            "TODO: Implementa SQLiteChatHistory.get_recent_turns en starter.py"
        )

    def clear_session(self, session_id: str) -> int:
        """Elimina los mensajes de `session_id` y devuelve la cantidad de filas borradas."""
        raise NotImplementedError("TODO: Implementa SQLiteChatHistory.clear_session en starter.py")

    def count_messages(self, session_id: str | None = None) -> int:
        """Cuenta el total de mensajes (global o filtrado por `session_id`)."""
        raise NotImplementedError("TODO: Implementa SQLiteChatHistory.count_messages en starter.py")
