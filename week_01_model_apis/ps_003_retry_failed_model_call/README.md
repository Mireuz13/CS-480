# `#03` — Retry a Failed Model Call (`ps_003_retry_failed_model_call`)

- **Semana:** `week_01_model_apis` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `easy`

## Objetivo (En 2 líneas)
Implementar un motor de reintentos síncrono y asíncrono para llamadas LLM que distinga fallos transitorios (`429, 500, 502, 503, 504`, `TimeoutError`, `ConnectionError`) de errores fatales (`400, 401, 403, 404`), aplicando **Exponential Backoff con Full Jitter** y respetando `Retry-After`.

## ¿Qué se rompe en producción sin esto?
Capturar `Exception` a ciegas reintenta errores deterministas como `401 Unauthorized` o `400 Bad Request` (quemando tiempo y cuota), mientras que un `time.sleep(2 ** attempt)` determinista sin *jitter* sincroniza a cientos de clientes para golpear al servidor en el mismo milisegundo (*Thundering Herd*) o ignora el encabezado `Retry-After`.

```text
Llamada fn() falla
   │
   ├──► 400 / 401 / 403 / 404 / ValueError ──► PermanentModelError ──► Abortar inmediato (0 sleeps)
   │
   └──► 429 / 500 / 502 / 503 / 504 / Timeout
           │
           ├── attempt == max_retries ──────► Relanzar última excepción (sin dormir)
           └── attempt <  max_retries ──────► cap = min(max_delay, base * 2**attempt)
                                              jitter = rng.uniform(0, cap)
                                              delay = max(jitter, retry_after or 0)
                                              sleep_fn(delay) ──► reintentar ✅
```

## Contrato de Clases y Funciones (`starter.py`)

1. Jerarquía ya provista en `starter.py`:
   - `RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 504})`
   - `PERMANENT_STATUS_CODES = frozenset({400, 401, 403, 404})`
   - `ModelCallError(status_code: int | None = None, message: str | None = None)`
   - `TransientModelError(status_code: int | None = None, retry_after: float | None = None, message: str | None = None)`
   - `PermanentModelError(status_code: int | None = None, message: str | None = None)`

2. Funciones a implementar:
   - `parse_retry_after(value, *, now=None) -> float | None`: parsea segundos positivos (`int`/`float`/string numérico) o fecha HTTP RFC 7231 relativa a `now`; descarta valores `<= 0` o inválidos retornando `None`.
   - `classify_status_error(status_code, *, retry_after=None, message=None) -> ModelCallError`: retorna `TransientModelError` para `RETRYABLE_STATUS_CODES` y `PermanentModelError` para `400, 401, 403, 404` u otros códigos no reintentables.
   - `is_retryable_error(exc) -> tuple[bool, float | None]`: clasifica `TransientModelError`, `PermanentModelError`, `TimeoutError`, `ConnectionError` o excepciones con atributo `.status_code`, devolviendo `(debe_reintentar, retry_after_segundos)`.
   - `compute_backoff_delay(attempt, *, base_delay=1.0, max_delay=60.0, retry_after=None, rng=None) -> float`: calcula `max(rng.uniform(0, min(max_delay, base_delay * 2**attempt)), retry_after)` si `retry_after` es positivo.
   - `retry_model_call(fn, *, max_retries=3, base_delay=1.0, max_delay=60.0, sleep_fn=time.sleep, rng=None) -> T`
   - `async_retry_model_call(fn, *, max_retries=3, base_delay=1.0, max_delay=60.0, sleep_fn=asyncio.sleep, rng=None) -> T`

## Casos Borde que tu Código Debe Resistir
- `400`, `401`, `403`, `404` (y errores de lógica como `ValueError`) abortan al primer fallo con **0 llamadas a `sleep_fn`**.
- `Retry-After` mayor que el `cap` o mayor que `jitter_delay` (ej. `Retry-After=5.0` cuando el *jitter* sorteó `0.4`): siempre domina `max(jitter_delay, retry_after)`.
- Valores negativos o corruptos en `Retry-After` (`-3.0`, `"invalid"`) se descartan de forma segura sin producir sleeps negativos.
- Al agotar `max_retries` (total `max_retries + 1` intentos), **no** se ejecuta una espera adicional después del último fallo y se relanza la última excepción.
- `max_retries == 0` ejecuta exactamente 1 intento y 0 sleeps.

## Cómo Probar tu Solución

```bash
uv run pytest week_01_model_apis/ps_003_retry_failed_model_call/test_solution.py -v
```
