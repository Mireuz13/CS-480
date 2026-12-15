# Notas de Solución y Rúbrica — Prueba Quincenal 6 (`exam_06_loops_concurrency`)

> **Uso exclusivo posterior al intento cronometrado:** Revisa estas notas solo después de completar los 45 minutos de las Estaciones 1–3.

---

## Estación 1 — Autopsia Resuelta (`station_1_bug_autopsy.md`)

### 1. Workspace, Idempotencia y HITL
- **(a) Ataques que burlan `.startswith()` sin `.resolve()`:**
  1. *Path traversal relativo (`"../../etc/passwd"`)*: `str(workspace / "../../etc/passwd")` comienza literalmente por `"/app/ws"`, aprobando la cadena sin normalizar `..`.
  2. *Sibling prefix attack y Symlinks*: `"/app/ws_secrets/key.pem"` empieza por `"/app/ws"`, y un symlink `ws/link -> /etc/hosts` ni siquiera contiene `..` ni `/`. La única defensa robusta es `resolved = (root.resolve() / cand).resolve()` y verificar `resolved.is_relative_to(root.resolve())`.
- **(b) Idempotencia por `str(dict)`:**
  - `{"charge": "C1", "amount": 500}` y `{"amount": 500, "charge": "C1"}` producen strings distintos -> miss de caché -> **doble cobro!** Se debe usar `json.dumps(args, sort_keys=True, separators=(",", ":"))` + SHA-256.
  - Además, al no comparar el digest almacenado, reutilizar una key con `amount=900` devuelve en silencio el recibo viejo de `500` en lugar de lanzar `IdempotencyConflictError`.
- **(c) HITL por `tool_name` solamente:** Autorizar `"delete_file"` sin vincular al hash canónico `(tool_name, args)` permite que el agente cambie `"tmp/old.log"` a `"prod/db.sqlite"` usando la misma aprobación.

### 2. Concurrencia, Presupuesto y Amnesia
- **(d)**
  - `asyncio.gather(*...)` sin `asyncio.wait_for` ni captura por corutina: la excepción de `c2` hace caer el `gather` entero perdiendo `c0`, y `c1` sin timeout deja colgada la sesión `30s`.
  - El check de presupuesto ocurre **después** de sumar `spent_usd += 0.025`, dejando `spent_usd = $0.065 > $0.05` (**gasto excedido**; debía verificarse *pre-flight* `spent + est_next <= max_budget`).
  - `state_store` nunca se consulta al iniciar el turno (`state = {"messages": [user_msg]}`) y luego `state["messages"] = ...` pisa en vez de acumular con reducer `add_messages`.

### Rúbrica Estación 1 (10 pts)
- 3 pts: Traversal / sibling-prefix / symlink bypass y solución con `.resolve().is_relative_to()`.
- 3 pts: Orden de claves JSON en idempotencia + conflicto de payload + digest HITL.
- 4 pts: `gather` sin aislamiento/timeouts, rebase de presupuesto post-check vs pre-flight, y amnesia por sobrescritura sin load checkpoint.

---

## Estación 2 — Matriz de Evaluación (`station_2_tradeoffs.md`)

1. **Concurrencia, Semáforos y Circuit Breaker:**
   - Explotarías con ejecución secuencial (latencia sumada $> 1\text{s}$), mientras que `gather` sin límites ni timeout satura pools (`max_concurrency`) o queda colgado `12s` esperando al ERP.
   - El **Harness (`wait_for(350ms)` + `Semaphore(4)` + `CircuitBreaker` + retry solo en `503` transitorios)** mantiene `p95 <= 400 ms`; cuando ERP cae 30s seguidos, el breaker pasa a `"open"` cortocircuitando al instante en `< 1 ms` mientras `read_file` y `search_code` siguen funcionando intactos.
   - Se debe devolver exactamente **1 mensaje `tool` por cada `tool_call_id`** (incluidos timeouts/errores) porque la API del LLM rechaza turnos (`400 Bad Request`) ante `tool_call_id` huérfanos.
2. **Pre-Flight USD y HITL Digest:**
   - Diferenciar `uncached_input`, `cached_input` y `output` pre-vuelo garantiza `total_spent_usd <= $0.08` estricto sin pasar del tope antes de ejecutar la última inferencia.
   - Aprobación HITL = token **de un solo uso (`one-shot`) ligado al SHA-256 canónico de `(tool_name, sorted_args)`**.
3. **Memoria MemGPT + Slot Superseding:**
   - Alerta al **`70%`** de `8,000` (`5,600` tokens) da oportunidad al agente de salvar preferencias/decisiones importantes en `Working Context` / memoria persistente antes de evictar **`50%`** de la cola al `100%` (resumiendo recursivamente en índice 0). Filtrar credenciales antes de persistir y marcar `active=False, superseded_by=...` al cambiar `"EUR"` -> `"USD"` elimina contradicciones.

---

## Estación 3 — Solución de Referencia (`station_3_code_surgery/solution.py`)
1. `safe_workspace_file`: valida vacío / `\x00` / absoluta, calcula `(root.resolve() / cand).resolve()` y verifica `is_relative_to(root.resolve())` sin tocar root.
2. `IdempotentRunner`: canonicaliza argumentos con `json.dumps(..., sort_keys=True)`, reutiliza respuesta solo ante digest idéntico y lanza `ValueError` ante conflicto.
3. `execute_budgeted_steps`: evalúa `spent + st.est_cost_usd > max_budget_usd` **antes** de ejecutar y cobrar `actual_cost_usd`.
4. `ThreadStateGraph`: lee historial existente del `thread_id`, agrega turno usuario + respuesta asistente de forma acumulativa y guarda copia limpia en `_checkpoints[tid]`.
