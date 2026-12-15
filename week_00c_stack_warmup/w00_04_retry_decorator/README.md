# `w00_04` — Decorador `@retry` con Backoff Exponencial (`w00_04_retry_decorator`)

- **Semana:** `week_00c_stack_warmup` · **Modo:** `implement` · **Stack:** `stack` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Construir el decorador parametrizado `@retry` que reintenta únicamente ante excepciones configuradas usando *exponential backoff* (`1s`, `2s`, `4s`), con `sleep_fn` inyectable y preservando los metadatos de la función mediante `@functools.wraps`.

## ¿Qué se rompe en producción sin esto?
Un pico transitorio (`429 Too Many Requests` o `TimeoutError`) no debe abortar un agente al primer fallo, pero reintentar sin pausa satura la API y reintentar ante un `400 BadRequest` o `ValueError` quema presupuesto inútilmente. Además, olvidar `@functools.wraps` borra `__name__`, `__doc__` y `__wrapped__`, rompiendo herramientas y tests.

```text
  Llamada ──▶ intento 0 falla (retry_on) ──▶ sleep(base * 2^0 = 1s)
          ──▶ intento 1 falla (retry_on) ──▶ sleep(base * 2^1 = 2s)
          ──▶ intento 2 falla (retry_on) ──▶ sleep(base * 2^2 = 4s)   (si max_attempts=4)
          ──▶ intento 3 falla (retry_on) ──▶ re-lanza excepción sin esperar más

  Cualquier excepción FUERA de retry_on ──▶ se propaga de inmediato (0 reintentos, 0 sleeps)
```

## Contrato del Decorador (`starter.py`)

`retry(max_attempts: int = 3, backoff_base: float = 1.0, retry_on: tuple[type[BaseException], ...] = (Exception,), sleep_fn: Callable[[float], None] = time.sleep)`

- Validación al construir el decorador:
  - `max_attempts`: entero `>= 1` (rechaza `bool` o `< 1` con `ValueError`).
  - `backoff_base`: `>= 0.0` y no `NaN` (rechaza `bool` o negativos con `ValueError`).
  - `retry_on`: tupla no vacía de clases que heredan de `BaseException` (`ValueError` si está vacía o contiene tipos inválidos).
  - `sleep_fn`: callable (`TypeError` si no es invocable).
- Comportamiento en ejecución:
  - Ejecuta `func(*args, **kwargs)` hasta `max_attempts` veces totales (`max_attempts=4` = 1 intento inicial + 3 reintentos con esperas `1s, 2s, 4s` cuando `backoff_base=1.0`).
  - Ante una excepción dentro de `retry_on`, espera `backoff_base * (2 ** intento_actual)` solo si quedan intentos restantes; en el último intento re-lanza la excepción original sin dormir.
  - Ante cualquier excepción fuera de `retry_on`, la propaga inmediatamente sin llamar a `sleep_fn`.
  - Preserva `__name__`, `__doc__`, `__wrapped__` y firma usando `@functools.wraps(func)`.

## Casos Borde que tu Código Debe Resistir
- Inyección de `sleep_fn` simulado para probar la secuencia exacta `[1.0, 2.0, 4.0]` en milisegundos sin dormir 7 segundos reales.
- Éxito en el primer intento: `sleep_fn` nunca se invoca (`[]`).
- Excepción no incluida en `retry_on`: falla inmediata en el primer intento sin reintentos.
- Subclase de excepción incluida en `retry_on` (ej. `ConnectionResetError` capturada por `OSError`).
- Múltiples invocaciones independientes a la misma función decorada no comparten contadores de intentos.

## Cómo Probar tu Solución

```bash
uv run pytest week_00c_stack_warmup/w00_04_retry_decorator/test_solution.py -v
```
