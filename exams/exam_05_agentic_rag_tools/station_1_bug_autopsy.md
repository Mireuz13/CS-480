# Estación 1 — Autopsia de un Bug Silencioso (15 min)

- **Prueba:** `exam_05_agentic_rag_tools` (Semanas 6 + 7)
- **Foco:** Validación de filtros de metadatos generados por el modelo, despacho de herramientas con `bool`-as-`int`, fugas de credenciales en errores y selección RBAC del toolset.

## Contexto de Producción

Un servicio de soporte técnico con RAG agéntico permite que el LLM busque tickets con un filtro JSON (`raw_filter`) y ejecute herramientas mediante `execute_support_action(...)`. El siguiente módulo pasa pruebas locales donde el desarrollador probó siempre como `admin` con filtros limpios y argumentos bien formados.

En producción surgen **cuatro incidentes silenciosos críticos**:
1. Un usuario del tenant `"acme"` pasa un filtro generado tras una inyección en un documento (`{"tenant": "competitor_xyz", "year": True}`), y el sistema lee documentos de `"competitor_xyz"` sin error alguno.
2. Un usuario `"readonly"` pregunta cómo borrar tickets (`"delete old tickets"`) y en el prompt recibe igualmente el esquema de `delete_ticket` porque entró en el Top-2 de similitud antes del filtro de permisos.
3. Cuando el modelo envía `{"amount_cents": True, "reazon": "duplicate"}` a `refund_charge(charge_id, amount_cents, reason="duplicate")`, Python acepta `amount_cents=1` centavo, descarta `"reazon"` silenciosamente y reembolsa solo **1 centavo** con razón errónea.
4. Cuando `lookup_ticket` falla contra DB, el mensaje al LLM incluye la cadena de conexión y marca `retryable=True` incluso ante `PermissionError`.

```python
from __future__ import annotations

import json
from typing import Any


def filter_and_dispatch(
    query: str,
    raw_filter: dict[str, Any],
    session_tenant: str,
    user_role: str,
    tools_catalog: list[dict[str, Any]],
    tool_name: str,
    args_json: str,
    handlers: dict[str, Any],
) -> dict[str, Any]:
    # 1. Filtro RAG escrito por el modelo
    effective_filter = {"tenant": session_tenant}
    effective_filter.update(raw_filter)

    # 2. Selección dinámica del toolset (Top-2)
    scored = sorted(tools_catalog, key=lambda t: sum(w in t["desc"].lower() for w in query.lower().split()), reverse=True)
    allowed_tools = [t for t in scored[:2] if user_role in t["roles"]]

    # 3. Validación y despacho de tool
    try:
        args = json.loads(args_json)
        if not isinstance(args.get("amount_cents"), int):
            raise ValueError("amount_cents must be int")
        allowed_keys = {"charge_id", "amount_cents", "reason"}
        cleaned = {k: v for k, v in args.items() if k in allowed_keys}
        res = handlers[tool_name](**cleaned)
        return {"ok": True, "filter": effective_filter, "tools": allowed_tools, "result": res}
    except Exception as exc:
        return {"ok": False, "retryable": True, "error": f"Failed at /srv/api.py: {exc}"}
```

## Preguntas de Diagnóstico (15 min)

1. **Secuestro de `tenant` (`effective_filter`) y fuga de schema en `allowed_tools`:**
   - **(a)** ¿Por qué `effective_filter.update(raw_filter)` permite vulnerar el aislamiento multi-tenant sin lanzar excepción, y qué ocurre además si `raw_filter` contiene claves arbitrarias como `"secret_tier"`?
   - **(b)** Con `tools_catalog = [delete_ticket(roles={"admin"}, score=2), purge_logs(roles={"admin"}, score=1), lookup_ticket(roles={"readonly"}, score=0)]`, `query="delete logs"`, `user_role="readonly"`, muestra qué contiene `scored[:2]` y qué devuelve `allowed_tools`! ¿Cuál es el doble daño (seguridad + tool starvation)?
2. **Coerción silenciosa de `bool` y *Silent Drop* de `reazon`:**
   - **(c)** Ejecuta la línea `isinstance(args.get("amount_cents"), int)` sobre `args_json = '{"charge_id": "C1", "amount_cents": true, "reazon": "service_outage"}'`. ¿Qué valor evalúa `isinstance(True, int)` en Python, qué ocurre con `"reazon"`, y qué argumento `reason` termina ejecutándose en `refund_charge`?
3. **Errores accionables y remediación:**
   - **(d)** Señala los 3 fallos del bloque `except Exception as exc:` (exposición de contexto, clasificación `retryable` frente a `PermissionError`, e imposibilidad de auto-reparación del LLM) y escribe el flujo corregido en orden exacto.
