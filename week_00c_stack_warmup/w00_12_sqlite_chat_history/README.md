# `w00_12` — Persistencia de Historial de Chat en SQLite (`w00_12_sqlite_chat_history`)

- **Semana:** `week_00c_stack_warmup` · **Modo:** `implement` · **Stack:** `sqlite3` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Persistir sesiones conversacionales en `sqlite3` usando una tabla `messages(id, session_id, role, content, created_at)` con consultas parametrizadas, transacciones atómicas (`with conn:`) y recuperación de los últimos $N$ turnos en estricto orden cronológico.

## ¿Qué se rompe en producción sin esto?
Dos bugs clásicos destruyen historiales reales: concatenar strings en SQL abre inyección SQL ante prompts maliciosos (`"'); DROP TABLE messages; --"`), y hacer `SELECT ... ORDER BY id DESC LIMIT N` devuelve los mensajes al revés (`assistant` antes que `user`), confundiendo por completo al LLM en el siguiente turno.

```text
  messages: [1:user, 2:assistant, 3:user, 4:assistant, 5:user, 6:assistant]
                                                               │
                 ORDER BY id DESC LIMIT 3 ──▶ [6, 5, 4]        │
                 reordenar ASC fuera      ──▶ [4, 5, 6] ◀──────┘
                                              (cronológico!)
```

## Contrato de la Clase (`starter.py`)

1. `ALLOWED_ROLES = ("system", "user", "assistant", "tool")`

2. `ChatMessage` (`dataclass(frozen=True, slots=True)`):
   - `id: int`, `session_id: str`, `role: str`, `content: str`, `created_at: str`

3. `SQLiteChatHistory(db_path: str | Path = ":memory:")`:
   - Soporta gestor de contexto (`__enter__`, `__exit__`) y `.close()`.
   - `init_schema() -> None`: crea la tabla `messages(id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL, role TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT NOT NULL)` e índice `(session_id, id)`.
   - `add_message(session_id, role, content, *, created_at=None) -> ChatMessage`: valida `session_id` no vacío y `role in ALLOWED_ROLES` (`ValueError`), inserta con SQL parametrizado dentro de `with self._conn:` y retorna `ChatMessage`.
   - `add_messages_batch(session_id, turns, *, created_at=None) -> list[ChatMessage]`: inserta todos los pares `(role, content)` en **una única transacción atómica** (`with self._conn:`); si falla cualquier turno a mitad del lote, hace *rollback* total sin dejar filas huérfanas.
   - `get_recent_turns(session_id, limit=10) -> list[ChatMessage]`: valida `limit >= 0` (`ValueError`), retorna los últimos `limit` mensajes de esa sesión **en orden cronológico (`id ASC`)**.
   - `clear_session(session_id) -> int`: elimina solo los mensajes de `session_id` y devuelve la cantidad borrada.
   - `count_messages(session_id=None) -> int`: cuenta mensajes totales o de una sesión específica.

## Casos Borde que tu Código Debe Resistir
- Recuperar `limit=3` de 6 turnos: debe devolver los turnos `[4, 5, 6]` en orden cronológico, nunca `[1, 2, 3]` ni `[6, 5, 4]`.
- Lote `add_messages_batch` donde el 1er turno es válido y el 2do tiene un `role` inválido: la transacción debe hacer *rollback* completo (0 filas insertadas).
- Payloads con comillas y SQL malicioso (`"s1' OR '1'='1"`, `"'); DROP TABLE messages; --"`) almacenados literalmente sin romper la base de datos.
- Aislamiento entre sesiones (`clear_session("a")` deja intacta la sesión `"b"`), `limit == 0` retornando `[]`, y persistencia real en archivo en disco (`tmp_path / "chat.db"`).

## Cómo Probar tu Solución

```bash
uv run pytest week_00c_stack_warmup/w00_12_sqlite_chat_history/test_solution.py -v
```
