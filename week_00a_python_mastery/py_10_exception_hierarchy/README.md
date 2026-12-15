# `py_10` — Jerarquía de Excepciones, Encadenamiento y `ExceptionGroup` (`py_10_exception_hierarchy`)

- **Semana:** `week_00a_python_mastery` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Diseñar una jerarquía de excepciones orientada a sistemas agénticos (`AgentError` -> `TransientError` / `PermanentError` -> `BudgetExceededError`), encadenar causas con `raise ... from exc` y separar fallos paralelos usando `ExceptionGroup` + `except*`.

## ¿Qué se rompe en producción sin esto?
Si un agente captura `except Exception:` de forma plana, termina reintentando un `BudgetExceededError` o un `ValueError` de esquema inválido (quemando dinero y latencia) mientras pierde la causa raíz del traceback. En ejecuciones paralelas con `TaskGroup`, sin `except*` es imposible distinguir si un lote falló solo por *rate limits* transitorios o si contiene un error fatal.

```text
  AgentError (Exception, retryable=False)
   ├── TransientError (retryable=True, retry_after: float | None)
   └── PermanentError (retryable=False)
        └── BudgetExceededError (used: float, limit: float)

  ExceptionGroup([TransientError, PermanentError])
         │
         ├── except* TransientError  ──► PartitionedErrors.transient
         └── except* PermanentError  ──► PartitionedErrors.permanent
```

## Contrato de Clases y Funciones (`starter.py`)

1. Jerarquía de Excepciones:
   - `AgentError(Exception)`: atributo `retryable: bool = False`, `__init__(self, message: str = "", *, retryable: bool | None = None)`.
   - `TransientError(AgentError)`: `retryable: bool = True`, `__init__(self, message: str = "", *, retry_after: float | None = None)`.
   - `PermanentError(AgentError)`: `retryable: bool = False`.
   - `BudgetExceededError(PermanentError)`: atributos `used: float`, `limit: float`, `__init__(self, message: str | None = None, *, used: float, limit: float)` (si `message is None`, genera mensaje descriptivo con `used` y `limit`).

2. `@dataclass(frozen=True, slots=True) class PartitionedErrors`
   - Campos: `transient: tuple[TransientError, ...]`, `permanent: tuple[PermanentError, ...]`, `other: tuple[BaseException, ...]`.

3. `classify_and_reraise(exc: BaseException, *, context: str = "") -> NoReturn`
   - Si `exc` ya es `AgentError`, añade nota con `exc.add_note(context)` (si `context` no es vacío) y la re-lanza preservando su tipo exacto y atributos (`used`, `limit`, `retry_after`).
   - Si `exc` es `TimeoutError` o `ConnectionError`, lanza `TransientError(...) from exc`.
   - Si `exc` es cualquier otro `Exception` (`ValueError`, `PermissionError`, `FileNotFoundError`, `KeyError`, etc.), lanza `PermanentError(...) from exc`.
   - Si `exc` es un `BaseException` de control (ej. `KeyboardInterrupt`), lo re-lanza intacto.

4. `execute_with_error_group(tasks: Sequence[Callable[[], T]]) -> list[T]`
   - Ejecuta todas las tareas de `tasks`. Cada `Exception` se clasifica con `classify_and_reraise` (preservando `__cause__`).
   - Si falla al menos una tarea, lanza `ExceptionGroup("Parallel execution failed", errors)`; si todas tienen éxito, retorna `list[T]`.

5. `partition_exception_group(exc_group: BaseExceptionGroup[BaseException]) -> PartitionedErrors` y `should_retry_group(exc_group: BaseExceptionGroup[BaseException]) -> bool`
   - `partition_exception_group`: usa `except* TransientError`, `except* PermanentError` y `except* Exception` (soportando grupos anidados).
   - `should_retry_group`: retorna `True` únicamente si hay al menos un `TransientError` y **cero** errores en `permanent` u `other`.

## Casos Borde que tu Código Debe Resistir
- `FileNotFoundError` y `PermissionError` heredan de `OSError`, pero deben clasificarse como `PermanentError` (no reintentables).
- `ExceptionGroup` anidados (`ExceptionGroup("root", [ExceptionGroup("sub", [...]), ...])`) particionados correctamente por `except*`.
- Preservación estricta de `err.__cause__ is original_exc` al usar `raise ... from exc`.
- `BudgetExceededError` pasado a `classify_and_reraise` no debe degradarse a un `PermanentError` genérico ni perder `used`/`limit`.

## Cómo Probar tu Solución

```bash
uv run pytest week_00a_python_mastery/py_10_exception_hierarchy/test_solution.py -v
```
