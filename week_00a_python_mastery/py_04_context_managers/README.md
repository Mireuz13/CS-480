# `py_04` — Context Managers Síncronos y Asíncronos (`py_04_context_managers`)

- **Semana:** `week_00a_python_mastery` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Implementar context managers síncronos (`LatencyTimer` con `__enter__`/`__exit__`, `temporary_env` con `@contextmanager`) y asíncronos (`AsyncBudgetGuard` con `__aenter__`/`__aexit__`) garantizando medición determinista y limpieza de recursos ante excepciones.

## ¿Qué se rompe en producción sin esto?
Cuando una llamada a un LLM falla a mitad de ejecución (timeout o excepción de parsing), olvidar un `try ... finally` dentro de `__exit__` o `__aexit__` deja variables de entorno contaminadas (`OPENAI_API_KEY` de test), sesiones activas colgadas (`active_sessions` nunca vuelve a 0) y métricas de latencia perdidas.

```text
  with LatencyTimer(clock=...) as timer:         ──▶ __enter__(): guarda t0
      ...                                         ──▶ excepción o retorno normal
                                                  ──▶ __exit__(): elapsed = clock() - t0 (SIEMPRE)

  async with AsyncBudgetGuard(ledger) as guard:   ──▶ __aenter__(): valida límite, +1 sesión activa
      guard.spend(0.25)                           ──▶ controla presupuesto en tiempo real
                                                  ──▶ __aexit__(): -1 activa, +1 cleaned_up, on_cleanup()
```

## Contrato de Clases y Funciones (`starter.py`)

1. **`BudgetExceededError(RuntimeError)`** y **`BudgetLedger`** *(definidos en `starter.py`)*:
   - `BudgetLedger(limit_usd: float, spent_usd: float = 0.0, active_sessions: int = 0, cleaned_up_sessions: int = 0)`.

2. **`LatencyTimer`**:
   - `__init__(clock: Callable[[], float] = time.perf_counter)`
   - `__enter__() -> LatencyTimer`: toma el tiempo inicial llamando `clock()` una sola vez y reinicia `elapsed = None`.
   - `__exit__(exc_type, exc_val, exc_tb) -> Literal[False]`: calcula `self.elapsed = clock() - start` incluso si hubo excepción, y retorna `False` (nunca suprime excepciones).

3. **`temporary_env(overrides: Mapping[str, str | None], env: MutableMapping[str, str] | None = None)`** (`@contextmanager`):
   - Opera sobre `env` (o `os.environ` si `env is None`).
   - Aplica temporalmente cada par `(k, v)`: si `v is None`, elimina `k` del entorno; si `v` es `str`, asigna `target[k] = v`.
   - Al salir (incluso si ocurre una excepción dentro del `with`), restaura exactamente las claves previas y elimina las que fueron agregadas nuevas.

4. **`AsyncBudgetGuard`**:
   - `__init__(ledger: BudgetLedger, *, estimated_cost: float = 0.0, clock: Callable[[], float] = time.perf_counter, on_cleanup: Callable[[], Awaitable[None] | None] | None = None)`
   - `async def __aenter__() -> AsyncBudgetGuard`: valida `limit_usd >= 0` y `estimated_cost >= 0` (`ValueError`). Si `spent_usd + estimated_cost > limit_usd`, lanza `BudgetExceededError` **sin** incrementar `active_sessions`. Si entra, registra `start`, incrementa `active_sessions += 1` y retorna `self`.
   - `def spend(amount: float) -> float`: valida que el guard esté activo (`RuntimeError` si no) y `amount >= 0` (`ValueError`). Si `spent_usd + amount > limit_usd`, lanza `BudgetExceededError` sin modificar `spent_usd`. Si cabe, suma a `ledger.spent_usd` y retorna el nuevo total.
   - `async def __aexit__(exc_type, exc_val, exc_tb) -> Literal[False]`: mediante `try ... finally`, calcula `self.elapsed`, decrementa `active_sessions`, incrementa `cleaned_up_sessions` y ejecuta `on_cleanup()` (awaitándola si es corrutina/awaitable), sin suprimir excepciones (`return False`).

## Casos Borde que tu Código Debe Resistir
- Reloj determinista inyectable (`clock`) que se llama exactamente 1 vez al entrar y 1 vez al salir.
- Excepción lanzada dentro del bloque `with` / `async with`: `timer.elapsed`, restauración de `temporary_env` y limpieza de `AsyncBudgetGuard` deben ejecutarse igualmente y propagar la excepción original.
- Rechazo en `__aenter__` cuando `estimated_cost` excede el presupuesto restante: no debe dejar `active_sessions` incrementado.
- `temporary_env` eliminando temporalmente una clave existente (`{"API_KEY": None}`) y restaurando su valor previo al salir.

## Cómo Probar tu Solución

```bash
uv run pytest week_00a_python_mastery/py_04_context_managers/test_solution.py -v
```
