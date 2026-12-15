# Estación 1 — Autopsia de un Bug Silencioso (15 min)

- **Prueba:** `exam_06_loops_concurrency` (Semanas 8 + 9)
- **Foco:** Concurrencia segura (`asyncio.gather` + timeouts), confinamiento por symlinks, idempotencia JSON, presupuesto *pre-flight* y persistencia en State Graphs.

## Contexto de Producción

Un runtime agéntico con ejecución paralela de herramientas, aprobación humana (HITL), freno de presupuesto en dólares y checkpointer conversacional funciona en tests unitarios locales de 1 turno con rutas limpias. Al pasar a producción aparecen **cuatro fallos graves sin errores de sintaxis**:

1. Si una de tres llamadas paralelas lanza `ValueError` o tarda `30s`, el agente pierde **todas** las respuestas válidas del lote o deja el turno colgado.
2. En sesiones con presupuesto `max_budget_usd = $0.05`, el registro muestra **`total_spent = $0.062`** rebasando el tope en el último turno; además un cobro idempotente se ejecutó **dos veces** cuando las claves del JSON llegaron en distinto orden (`{"amount": 500, "id": "C1"}` vs `{"id": "C1", "amount": 500}`).
3. Un empleado aprobó `delete_file("tmp/old.log")`, pero el agente manipuló los argumentos a `delete_file("prod/db.sqlite")` y el runtime lo dejó borrar igual porque solo comprobó `tool_name`.
4. En el Turno 2 de una sesión con `thread_id="s-9"`, el asistente responde `"No tengo historial previo"` aunque el Turno 1 sí corrió.

```python
from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any


async def run_turn_and_tools(
    workspace: Path,
    rel_path: str,
    calls: list[dict[str, Any]],
    approved_tools: set[str],
    idempotency_cache: dict[str, Any],
    spent_usd: float,
    max_budget_usd: float,
    state_store: dict[str, dict[str, Any]],
    thread_id: str,
    user_msg: str,
) -> dict[str, Any]:
    target = workspace / rel_path
    if not str(target).startswith(str(workspace)):
        raise PermissionError("Escape!")

    # Presupuesto + carga de estado
    state = {"messages": [user_msg]}
    state["messages"] = [user_msg]  # Turno actual

    async def _exec(call: dict[str, Any]) -> Any:
        if call["requires_approval"] and call["name"] not in approved_tools:
            return {"rejected": True}
        key = f"{call['name']}:{call['args']!s}"
        if key in idempotency_cache:
            return idempotency_cache[key]
        res = await call["fn"](call["args"])
        idempotency_cache[key] = res
        return res

    outputs = await asyncio.gather(*(_exec(c) for c in calls))
    spent_usd += 0.025
    if spent_usd > max_budget_usd:
        return {"stopped": "over_budget", "spent_usd": spent_usd}

    state_store[thread_id] = state
    return {"outputs": outputs, "spent_usd": spent_usd, "state": state}
```

## Preguntas de Diagnóstico (15 min)

1. **Workspace, HITL e Idempotencia (`target`, `approved_tools`, `idempotency_cache`):**
   - **(a)** Explica qué dos ataques sobreviven al chequeo `str(target).startswith(str(workspace))` (`workspace="/app/ws"`).
   - **(b)** Muestra qué pasa cuando llega `{"charge": "C1", "amount": 500}` y luego `{"amount": 500, "charge": "C1"}` en `key = f"{call['name']}:{call['args']!s}"`. Además, ¿qué pasa si reutilizan una misma `idempotency_key` con `amount=900`?
   - **(c)** ¿Por qué validar `call["name"] in approved_tools` no protege ante `delete_file("prod/db.sqlite")` cuando el operador solo autorizó `delete_file("tmp/old.log")`?
2. **Concurrencia, Presupuesto y Amnesia (`asyncio.gather`, `spent_usd`, `state_store`):**
   - **(d)** Con `calls = [c0 (20ms ok), c1 (cuelga 30s), c2 (lanza ValueError)]`, ¿qué devuelve `asyncio.gather(*...)` sin `wait_for` ni captura aislada? ¿Cómo se rompe además el presupuesto (`spent_usd = $0.04` inicial, `max_budget = $0.05`, paso actual cuesta `$0.025`) y por qué `state` olvida los turnos previos de `thread_id`?
