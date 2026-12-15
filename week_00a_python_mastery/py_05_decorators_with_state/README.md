# `py_05` — Decoradores Parametrizados con Estado (`py_05_decorators_with_state`)

- **Semana:** `week_00a_python_mastery` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Implementar tres decoradores parametrizados con estado interno preservando metadatos (`functools.wraps`): una caché LRU con expiración TTL (`ttl_lru_cache`), un logger estructurado de llamadas (`log_calls`) y un limitador de tasa por ventana deslizante (`rate_limit`) con reloj determinista inyectable.

## ¿Qué se rompe en producción sin esto?
Un decorador ingenuo que olvida `@functools.wraps` borra `__name__`, `__doc__` y `__wrapped__` (rompiendo generadores automáticos de *Tool Specs* y depuración). Además, cachear respuestas sin TTL sirve datos obsoletos eternamente, y probar *rate limiters* usando `time.sleep` vuelve los tests lentos e inestables.

```text
  call ──▶ [ rate_limit(max_calls, period, clock) ]  ──▶ ¿cuota llena? ──▶ RateLimitExceededError
                 │ ok
                 ▼
           [ log_calls(sink) ]                       ──▶ registra CallLogEntry (éxito o error)
                 │
                 ▼
           [ ttl_lru_cache(maxsize, ttl, clock) ]    ──▶ hit fresco (move_to_end) | miss/expirado
```

## Contrato de Decoradores (`starter.py`)

1. **Tipos y errores base** *(ya provistos en `starter.py`)*:
   - `RateLimitExceededError(RuntimeError)`
   - `CacheStats(hits: int, misses: int, maxsize: int, currsize: int)`
   - `CallLogEntry(function_name: str, args: tuple[Any, ...], kwargs: dict[str, Any], result: Any = None, error: str | None = None)`

2. **`ttl_lru_cache(maxsize: int = 128, ttl_seconds: float = 60.0, clock: Callable[[], float] = time.monotonic)`**:
   - Valida `maxsize >= 0` y `ttl_seconds > 0` al construir el decorador (`ValueError`).
   - Preserva `__name__`, `__doc__` y `__wrapped__` mediante `@functools.wraps`.
   - Expone `.cache_info() -> CacheStats` y `.cache_clear() -> None` en la función decorada.
   - Una entrada expira si `clock() - created_at >= ttl_seconds`. Al acertar un hit fresco, actualiza orden LRU (`OrderedDict.move_to_end`); al exceder `maxsize`, expulsa la entrada menos usada recientemente (`popitem(last=False)`). Si `maxsize == 0`, no almacena entradas (siempre miss).

3. **`log_calls(sink: list[CallLogEntry])`**:
   - Preserva metadatos con `@functools.wraps`.
   - En llamadas exitosas añade `CallLogEntry(..., result=res, error=None)` a `sink` y retorna `res`.
   - Si la función lanza una excepción `exc`, añade `CallLogEntry(..., result=None, error=f"{type(exc).__name__}: {exc}")` a `sink` y re-lanza `exc`.

4. **`rate_limit(max_calls: int, period_seconds: float, clock: Callable[[], float] = time.monotonic)`**:
   - Valida `max_calls > 0` y `period_seconds > 0` (`ValueError`).
   - Mantiene una ventana deslizante (`collections.deque[float]`) eliminando timestamps con `now - ts >= period_seconds`.
   - Si existen `>= max_calls` timestamps en la ventana activa, lanza `RateLimitExceededError` con mensaje descriptivo.

## Casos Borde que tu Código Debe Resistir
- Preservar `__name__`, `__doc__` y `__wrapped__` en los 3 decoradores (y al apilarlos).
- Diferenciar llamadas con argumentos posicionales vs. *keyword args* (`fn(1, b=2)` vs `fn(1, ("b", 2))`) sin colisiones de clave en caché.
- Si la función cacheada lanza una excepción, no se guarda en caché ni expulsa entradas válidas existentes.
- Avance determinista de tiempo mediante reloj falso (`clock`) sin usar `time.sleep`.

## Cómo Probar tu Solución

```bash
uv run pytest week_00a_python_mastery/py_05_decorators_with_state/test_solution.py -v
```
