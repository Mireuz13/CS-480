# `py_11` — Logging Estructurado JSON y Propagación de `ContextVar` (`py_11_logging_and_observability`)

- **Semana:** `week_00a_python_mastery` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Emitir logs JSON estructurados de una sola línea sin mutar el `LogRecord` original y propagar automáticamente `trace_id` / `span_id` entre corrutinas `asyncio` concurrentes usando `contextvars.ContextVar`.

## ¿Qué se rompe en producción sin esto?
Cuando 20 peticiones de usuario corren en paralelo dentro del mismo proceso `asyncio`, logs en texto plano mezclados sin `trace_id` hacen imposible depurar qué turno falló. Si guardas `trace_id` en una variable global o `threading.local()`, las corrutinas se sobrescriben entre sí (`race condition`), y si tu `Formatter` muta el `LogRecord`, corrompe la salida de otros handlers conectados al mismo logger.

```text
  Task A: with trace_context("tr-A"):          Task B: with trace_context("tr-B"):
    await sleep(0)  ── Context aislado ──►       await sleep(0)
    logger.info("ok", extra={"tokens": 50})      logger.info("ok", extra={"tokens": 80})
          │                                            │
          ▼ (JsonFormatter, sin mutar LogRecord)       ▼
  {"timestamp":...,"trace_id":"tr-A",...}      {"timestamp":...,"trace_id":"tr-B",...}
```

## Contrato de Clases y Funciones (`starter.py`)

1. Variables de contexto y dataclass:
   - `trace_id_var: ContextVar[str | None] = ContextVar("trace_id", default=None)`
   - `span_id_var: ContextVar[str | None] = ContextVar("span_id", default=None)`
   - `@dataclass(frozen=True, slots=True) class TraceContext`: campos `trace_id: str` y `span_id: str`.

2. `@contextmanager def trace_context(trace_id: str | None = None, span_id: str | None = None) -> Iterator[TraceContext]`
   - Si `trace_id is None`, hereda el valor actual de `trace_id_var.get()` si existe, o genera uno nuevo (`uuid.uuid4().hex[:16]`).
   - Si `span_id is None`, genera uno nuevo (`uuid.uuid4().hex[:12]`).
   - Guarda los tokens de `.set(...)` y los restaura en `finally:` mediante `.reset(token)`.

3. `class JsonFormatter(logging.Formatter)`
   - `format(self, record: logging.LogRecord) -> str`:
     - Retorna **exactamente una línea JSON válida** con llaves: `timestamp` (UTC ISO-8601 desde `record.created`), `level`, `logger`, `message` (`record.getMessage()`), `trace_id` y `span_id`.
     - Si el usuario pasó `extra={...}`, incluye `"extra": {...}` con los campos adicionales; si `record.exc_info` existe, incluye `"exception": self.formatException(record.exc_info)`.
     - **Nunca muta `record`** (`record.msg`, `record.args`, `record.exc_text` ni `record.__dict__`).
     - Serializa objetos no nativos JSON con `default=str`.

4. `configure_json_logger(name: str, *, level: int = logging.INFO, stream: TextIO | None = None) -> logging.Logger`
   - Obtiene el logger `name`, fija `level`, desactiva `propagate = False`, reemplaza handlers previos para evitar duplicados y adjunta un `logging.StreamHandler(stream)` con `JsonFormatter`.

## Casos Borde que tu Código Debe Resistir
- Dos o más tareas `asyncio` ejecutándose intercaladas (`await asyncio.sleep(...)`): el `trace_id` nunca debe cruzarse entre tareas.
- Spans anidados (`with trace_context("tr-1"):` -> `with trace_context(span_id="sp-child"):`): el hijo hereda `"tr-1"` y al salir restaura el `span_id` previo mediante `reset(token)`.
- Logger con dos handlers (uno `JsonFormatter` y otro `logging.Formatter` estándar): ambos deben recibir el `LogRecord` intacto sin mutaciones cruzadas.
- Mensajes multilínea o con objetos `Path`/excepciones en `extra={...}`: la salida sigue siendo una única línea JSON válida parseable con `json.loads`.

## Cómo Probar tu Solución

```bash
uv run pytest week_00a_python_mastery/py_11_logging_and_observability/test_solution.py -v
```
