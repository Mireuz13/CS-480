# `#38` — Batch Calls Without Tripping the Rate Limit (`ps_038_batch_calls_rate_limit`)

- **Semana:** `week_01_model_apis` · **Modo:** `implement` · **Stack:** `agent` · **Dificultad:** `medium`

## Objetivo (En 2 líneas)
Ejecutar un lote asíncrono de llamadas LLM respetando simultáneamente concurrencia máxima (`Semaphore`), límite de peticiones por ventana (**RPM**) y límite de tokens por ventana (**TPM**) con reloj/espera virtual inyectables, preservando el orden exacto de entrada y registrando métricas.

## ¿Qué se rompe en producción sin esto?
Limitar solo la concurrencia con `asyncio.Semaphore(10)` no controla ni RPM ni TPM: 10 prompts cortos respondiendo en `100ms` disparan `6,000 RPM`, y 4 prompts largos de `25K` tokens queman una cuota de `40K TPM` en el primer segundo provocando una cascada de errores `429`.

```text
prompts [0..N-1]
   │
   ├──► Validación previa: 0 <= tokens_i <= max_tpm (evita deadlock imposible)
   │
   ▼
asyncio.Semaphore(max_concurrency)   ──► limita max_in_flight
   │
   ▼
DualRateLimiter.acquire(tokens_i)    ──► ventana móvil [now - window, now]:
   │                                     (used_rpm + 1 <= max_rpm) AND
   │                                     (used_tpm + tokens_i <= max_tpm)
   ▼
results[idx] = await call_fn(prompt) ──► orden original preservado + BatchMetrics ✅
```

## Contrato de Clases y Funciones (`starter.py`)

1. Estructuras ya provistas en `starter.py`:
   - `BatchMetrics(total_calls: int, max_in_flight: int, throttled_waits: int, total_tokens: int = 0)`
   - `BatchResult[R](results: list[R], metrics: BatchMetrics)`

2. Funciones y clases a implementar:
   - `estimate_tokens(text: str) -> int`: estima tokens de `text` (`0` si está vacío; `(len(text) + 3) // 4` en caso contrario).
   - `DualRateLimiter(max_rpm, max_tpm, window_seconds=60.0, clock=time.monotonic, sleep_fn=asyncio.sleep)`:
     - Valida `max_rpm >= 1`, `max_tpm >= 1`, `window_seconds > 0`.
     - Expone `throttled_waits: int` y el método asíncrono `await acquire(tokens: int) -> None`, que:
       1. Valida `0 <= tokens <= max_tpm` (`ValueError` si un ítem supera todo el presupuesto TPM).
       2. Bajo un `asyncio.Lock`, limpia entradas expiradas (`now - ts >= window_seconds`), verifica si caben `+1` llamada y `+tokens`, y si no, incrementa `throttled_waits`, duerme exactamente hasta que expire el prefijo mínimo necesario de la ventana y reserva `(now, tokens)`.
   - `async batch_calls_with_rate_limit(prompts, call_fn, *, max_concurrency, max_rpm, max_tpm, window_seconds=60.0, token_estimator=None, clock=time.monotonic, sleep_fn=asyncio.sleep) -> BatchResult[R]`:
     - Valida parámetros y pre-valida el costo en tokens de cada prompt antes de lanzar tareas.
     - Adquiere primero `Semaphore(max_concurrency)` y luego `DualRateLimiter.acquire(tokens)`.
     - Devuelve `BatchResult` con los resultados en el **orden exacto de `prompts`** y sus `BatchMetrics`.

## Casos Borde que tu Código Debe Resistir
- Un único prompt con `tokens > max_tpm` debe fallar rápido con `ValueError` antes de encolar nada (evita bloqueo infinito).
- Cuota RPM suficiente pero cuota TPM saturada (ej. `max_rpm=60`, `max_tpm=40_000`, dos prompts de `25_000` tokens): el segundo debe esperar a que expire el primero.
- Tareas lentas mezcladas con rápidas (ej. el prompt `0` tarda más que el prompt `3`): `result.results` conserva el orden `[0, 1, 2, 3]`.
- Múltiples tareas concurrentes despertando con un reloj virtual (`FakeClock`): la serialización de admisión evita saltos dobles del reloj.
- Lote vacío `[]`: retorna inmediatamente `results=[]` con métricas en cero.

## Cómo Probar tu Solución

```bash
uv run pytest week_01_model_apis/ps_038_batch_calls_rate_limit/test_solution.py -v
```
