# Notas de Solución y Rúbrica — Prueba Quincenal 07

## Estación 1 — Autopsia de Bugs (10 pts)
1. **TOCTOU de Presupuesto (4 pts):**
   - Todas las 4 corrutinas evalúan `700 + 300 <= 1000` antes del primer `await` (`spent` aún es `700`) y **las 4 entran**, gastando `700 + 4*300 = 1900` (sobrepasando `max_budget` en `+900`).
   - Fix: **two-phase reservation** bajo `asyncio.Lock` descontando `reserved += cost` *antes* del `await` y reconciliando al volver.
2. **Lost Update en Scratchpad (3 pts):**
   - Todas copian `pad["notes"]` al arrancar, hacen `await normalize_with_llm`, y luego sobrescriben `pad["notes"] = prev_notes` pisándose mutuamente (solo sobrevive la última escritura).
   - El **GIL NO protege** transacciones multi-paso entre `read` y `write` intercaladas en `await` (ni entre hilos sin lock). Fix: `Lock` transaccional o `compare_and_set` por versión con reintento.
3. **Resiliencia y Determinismo (3 pts):**
   - `asyncio.gather` sin captura por worker aborta al primer error/timeout tirando el trabajo de los demás workers sanos.
   - `results.append` ordena según latencia de llegada en red (*no determinista*); debe indexarse por `task_id`/`index`.

## Estación 2 — Trade-offs (10 pts)
1. **Flujo A:** Self-Consistency brilla cuando hay múltiples rutas hacia una respuesta única verificable/canonicalizable (`GSM8K +17.9%`), pero en migraciones/patches donde existe un verificador determinista (`pytest` + `ruff`), un **Ralph Loop** con contexto limpio en disco + edición quirúrgica anclada es más preciso y barato que muestrear 5 reescrituras enteras ciegas; además unnormalized logprobs sesgan hacia patches incompletos cortos.
2. **Flujo B (Handoff):** `HandoffPacket` mínimo con redacción evita fuga de secretos/PII a subagentes menos privilegiados, reduce latencia/tokens y previene *Lost in the Middle*, conservando IDs críticos y punteros bajo demanda.
3. **Abstención y Gate de Citas:** Con blackout de telemetría no existe causalidad limpia: el detector debe emitir `inconclusive` y el sintetizador debe bloquear afirmaciones sin `doc_id` existente y respaldado por el contenido fuente.

## Estación 3 — Cirugía de Código (`apply_patch_and_aggregate`)
- Causas raíz en `starter.py`:
  1. `patch_file` reemplaza todas las ocurrencias con `.replace(...)` aunque `count > 1` (corrupción silenciosa de código duplicado) y silencia `count == 0`.
  2. `aggregate_worker_votes` promedia directamente strings/floats incluyendo outliers extremos en lugar de canonicalizar/filtrar con mediana robusta o votación canónica.
