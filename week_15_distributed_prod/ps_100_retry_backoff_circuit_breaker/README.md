# PS-100 · Retry With Backoff Behind a Circuit Breaker (`retry_backoff_circuit_breaker`)

> **Modalidad:** `implement` · **Categoría:** `stdlib` · **Dificultad:** `hard`

## Problema
Reintentar sin pausa ni límite contra un proveedor caído genera un *retry storm* que impide su recuperación; reintentar un error determinista HTTP `400 Bad Request` o `401 Unauthorized` desperdicia latencia y cuota.

## Contrato Técnico
Implementa en `starter.py`:
1. `CircuitBreaker`:
   - Estados: `"closed"`, `"open"`, `"half_open"`.
   - `before_call(now)`: en `"open"` rechaza inmediatamente con `CircuitOpenError` si no pasó `recovery_timeout`; al expirar transiciona a `"half_open"` permitiendo hasta `half_open_max_calls` sondas.
   - `record_success()`: resetea fallos y en `"half_open"` cierra el circuito (`"closed"`).
   - `record_failure(now)`: incrementa contador y abre el circuito (`"open"`) al alcanzar `failure_threshold` o ante cualquier fallo en `"half_open"`.
2. `execute_with_resilience(op, breaker, *, max_retries=3, base_delay=0.1, max_delay=2.0, clock, sleep_fn, rng) -> Any`:
   - Reintenta únicamente `TransientUpstreamError` (`429/503/timeout`), **nunca** `NonRetryableClientError` (`400/401`).
   - Calcula backoff exponencial con *Full Jitter*: `delay in [0, min(max_delay, base_delay * 2**attempt)]` y lo aplica vía `sleep_fn(delay)`.
   - Notifica éxitos/fallos transitorios al `CircuitBreaker`, abortando sin llamar a `op()` mientras el circuito esté `OPEN`.
