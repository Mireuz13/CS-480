# `alg_11` — Token Bucket y Sliding Window Rate Limiter (`alg_11_token_bucket_rate_limiter`)

- **Semana:** `week_00b_algorithms_dsa` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Implementar `TokenBucketLimiter` y `SlidingWindowRateLimiter` con reloj inyectable determinista para controlar cuotas de peticiones por minuto (**RPM**) y tokens por minuto (**TPM**) sin llamadas reales a `time.sleep`.

## ¿Qué se rompe en producción sin esto?
Un agente que lanza ráfagas paralelas contra un proveedor LLM sin limitador local recibe errores `429 Too Many Requests` en cascada; por otro lado, usar un algoritmo de ventana fija por minuto calendario permite ráfagas dobles (`2x`) en el cambio de segundo (`00:59` + `01:00`), y acoplar el limitador a `time.sleep()` vuelve lentos e inestables los tests unitarios.

```text
  Reloj falso t=0.0s:  TokenBucket(capacity=1000, rate=100/s)  ──▶ consume(600) ✅ (quedan 400)
                       consume(500)                            ──▶ ❌ False (400 intactos!)
  Avanza reloj t=2.0s: +200 tokens recargados (total=600)      ──▶ consume(500) ✅ (quedan 100)
```

## Contrato de Clases (`starter.py`)

1. `TokenBucketLimiter(capacity: float, refill_rate_per_sec: float, clock: Callable[[], float] = time.monotonic)`
   - El balde inicia **lleno** (`capacity` tokens). Valida `capacity > 0` y `refill_rate_per_sec >= 0` finitos (sino `ValueError`).
   - `available_tokens` (`@property -> float`): actualiza la recarga según `clock()` (nunca excede `capacity` ni retrocede si el reloj retrocede) y retorna tokens disponibles.
   - `consume(tokens: float = 1) -> bool`: recarga perezosamente; si `tokens <= available`, descuenta y retorna `True`; si no alcanza, retorna `False` **sin descontar tokens**. Lanza `ValueError` si `tokens < 0`, `bool` o no finito.
   - `time_until_available(tokens: float = 1) -> float`: segundos que faltan para cubrir `tokens` (`0.0` si ya alcanza, `math.inf` si es imposible).

2. `SlidingWindowRateLimiter(max_requests: int, window_seconds: float, clock: Callable[[], float] = time.monotonic)`
   - Implementa un *Sliding Window Log* ponderado capaz de limitar tanto **RPM** (`consume(1)`) como **TPM** (`consume(tokens=N)`). Valida `max_requests > 0` (entero, no `bool`) y `window_seconds > 0` finito.
   - Expira eventos con antigüedad `>= window_seconds` (`now - ts >= window_seconds`).
   - `remaining() -> int`: capacidad restante en la ventana activa tras limpiar expirados.
   - `consume(tokens: int = 1) -> bool`: si `used + tokens <= max_requests`, registra `(now, tokens)` y retorna `True`; si excede, retorna `False` **sin registrar el intento fallido**.
   - `time_until_available(tokens: int = 1) -> float`: tiempo exacto hasta que expiren suficientes eventos antiguos (`0.0` si hay cupo, `math.inf` si `tokens > max_requests`).

## Casos Borde que tu Código Debe Resistir
- Rechazos que **no** consumen ni contaminan la ventana (un `consume` fallido no debe drenar el balde ni contar contra la cuota).
- Expiración exacta en el borde (`now - ts == window_seconds` libera el cupo inmediatamente).
- Peticiones con costo `tokens == 0` (permitidas) y `tokens > capacity` / `max_requests` (siempre `False` y espera `math.inf`).
- Combinación simultánea de RPM (`SlidingWindowRateLimiter`) y TPM (`TokenBucketLimiter`) con un único reloj falso inyectado.

## Cómo Probar tu Solución

```bash
uv run pytest week_00b_algorithms_dsa/alg_11_token_bucket_rate_limiter/test_solution.py -v
```
