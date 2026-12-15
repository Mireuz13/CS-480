# Notas de Solución y Rúbrica — Prueba Quincenal 5 (`exam_05_agentic_rag_tools`)

> **Uso exclusivo posterior al intento cronometrado:** Revisa estas notas solo después de completar los 45 minutos de las Estaciones 1–3.

---

## Estación 1 — Autopsia Resuelta (`station_1_bug_autopsy.md`)

### 1. Secuestro de `tenant` y fuga RBAC
- **(a) `effective_filter.update(raw_filter)`:** Sobrescribe la clave `"tenant"` con `"competitor_xyz"` enviada por el LLM, rompiendo silenciosamente el aislamiento multi-tenant sin lanzar error. Además deja colar cualquier campo fuera de allowlist (`"secret_tier"`), exponiendo metadatos internos o causando errores de índice. Siempre debe validarse una *allowlist* estricta e **inmutar `tenant = session_tenant` después (o rechazar cualquier override discrepante)**.
- **(b) Traza `scored[:2]` y `allowed_tools`:**
  - `scored[:2]` = `[delete_ticket (admin, score=2), purge_logs (admin, score=1)]` (ambas ocupan el Top-2 porque coinciden `"delete"` / `"logs"`).
  - Luego `[t for t in scored[:2] if "readonly" in t["roles"]]` evalúa a **`[]` (lista vacía!)**: el usuario `"readonly"` perdió su propia tool útil (`lookup_ticket`) por *tool starvation*. Peor aún si la ordenación fuera después sin filtro previo: si un rol distinto hubiera pasado, expondría tools administrativas. **Regla:** RBAC **siempre** antes del ranking/Top-K.

### 2. Coerción de `bool` y *Silent Drop*
- **(c) Traza sobre `args_json`:**
  - En Python `bool` hereda de `int`, por lo que `isinstance(True, int)` devuelve **`True`**. Python acepta `amount_cents = True` (`1` centavo en lugar de fallar o rechazar tipo).
  - El comprehension `{k: v for k, v in args.items() if k in allowed_keys}` descarta silenciosamente `"reazon": "service_outage"`!
  - Al llamar `handlers["refund_charge"](**cleaned)`, `reason` toma su valor por defecto **`"duplicate"`** (¡causando un reembolso de `1` centavo con motivo falso `"duplicate"` sin error alguno!).

### 3. Errores accionables y remediación
- **(d)** Tres fallos de `except`: (1) filtra `/srv/api.py` y posibles DSNs/stack traces al contexto LLM; (2) marca `PermissionError` y errores fatales como `retryable=True`; (3) omite `field`, `error_code`, `allowed_values` y `recovery_hint`.
- **Orden seguro:** RBAC filtro de catálogo -> parseo JSON -> validación estricta (`additionalProperties=False`, `not isinstance(v, bool) and isinstance(v, int)`, rangos/enums) -> handler -> catch con redacción + `retryable=False` en permisos.

### Rúbrica Estación 1 (10 pts)
- 3 pts: Identificar sobrescritura de `tenant` + trampa `scored[:2]` causando *tool starvation* en `readonly`.
- 3 pts: Explicar `isinstance(True, int) == True` (`1` centavo) y caída al default `"duplicate"` al descartar `"reazon"`.
- 4 pts: Remediación de fugas de ruta, `retryable=False` en permisos y pistas accionables por campo.

---

## Estación 2 — Matriz de Evaluación (`station_2_tradeoffs.md`)

1. **Tool Bloat vs. Dynamic Toolset Filtering (`<= 1,800 tokens`):**
   - Inyectar 70 tools (`15,500` tokens) excede en `8.6x` el presupuesto (`<= 1,800` tokens). Aunque el prefijo de 70 tools sea estático y aprovechara prompt cache en turnos 2–4, sigue pagando prefill enorme en turno 1 y **degrada la precisión de selección del LLM** por interferencia entre decenas de herramientas similares.
   - Con **RBAC primero -> Pinned core (`2` tools) -> Top-4 por relevancia** cabes bajo `~1,500 tokens` y `analyst` nunca ve `wire_transfer`. En cuanto a descripciones, **cláusulas contrastivas `DO NOT USE WHEN:`** desambiguan verbos compartidos (`refund` vs `void` vs `cancel`), mientras `additionalProperties=False` atrapa argumentos inventados antes de tocar DB.
2. **RAG Estructural + CRAG:**
   - **Vectorless (BM25 + heading boost)** y **Small-to-Big** evitan cortar cláusulas de runbooks y respetan códigos exactos (`ERR_PAY_502`) sin drift de embeddings ni GPU.
   - Si el evaluador CRAG marca **`max = 0.18 < 0.30` (`INCORRECT`)**, debe **purgar el 100% de los documentos locales** para no contaminar la respuesta, reescribir la query y consultar la fuente externa/alternativa.
3. **Errores e Idempotencia:**
   - (i) `refund_charge(amount=True, curreny="EUR")`: `retryable=True`, rechaza ambos (`type_mismatch` en `amount`, `unknown_argument` en `curreny` mostrando `["currency", ...]`).
   - (ii) `wire_transfer` como `analyst`: `error_code="permission_denied"`, **`retryable=False`**, indicando no reintentar y escalar/informar.
   - (iii) Reintento tras timeout en pago: exigir **`idempotency_key` generada por ejecución lógica** antes de enviar la petición HTTP para que un reintento no cobre doble si el primer request sí se completó del lado servidor (puente directo hacia Semana 8).

---

## Estación 3 — Solución de Referencia (`station_3_code_surgery/solution.py`)
1. `validate_search_filter`: impone `session_tenant`, prohíbe overrides discrepantes (`tenant` / `tenant_id`) y rechaza claves fuera de `allowed_fields`.
2. `select_crag_context`: en veredicto `incorrect` (`max < lower_threshold`), retorna exclusivamente `list(external_docs)` sin contaminar con pasajes locales.
3. `select_authorized_tools`: filtra `user_role in t.allowed_roles` **antes** de rankear y aplicar `max_tools` / `token_budget`.
4. `dispatch_tool_call`: verifica RBAC con `retryable=False`, rechaza claves extra sin descartar en silencio, bloquea `isinstance(val, bool)` en `int_args` y redacta DSNs y rutas en excepciones capturadas.
