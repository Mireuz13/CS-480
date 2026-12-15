# Estación 2 — Decisión de Arquitectura y Trade-offs (15 min)

- **Prueba:** `exam_06_loops_concurrency` (Semanas 8 + 9)
- **Escenario:** Orquestador Multi-Herramienta para Auditoría Financiera y Soporte Autónomo

## Restricciones Duras de Producción

Debes diseñar el plano de ejecución agéntico para un servicio que procesa **500 sesiones concurrentes**, cada una de hasta **40 turnos** con lotes de hasta **6 tool calls paralelas por turno**:

- **Límites financieros y de latencia:**
  1. Presupuesto duro por sesión: **`max_budget_usd = $0.08`** (jamás superar este techo, 0% tolerancia en facturación).
  2. Latencia máxima por lote de herramientas: **`<= 400 ms p95`** (un microservicio legacy de ERP ocasionalmente tarda `12s` o devuelve `503 Service Unavailable`).
  3. Herramientas disponibles: lectura en workspace (`read_file`, `search_code`), mutaciones financieras (`issue_refund` idempotente), y borrado de tablas temporales (`delete_table`, alto riesgo).
  4. Sesiones largas de 40 turnos llegan a `12,000` tokens y exceden el presupuesto de context window (`8,000` tokens) provocando olvido o costo desproporcionado.

## Preguntas de Diseño (15 min)

1. **Concurrencia, Semáforos y Resiliencia (`<= 400 ms`, ERP con fallos `503`):**
   - **(a)** Compara ejecución secuencial vs. `asyncio.gather` sin límite vs. **Agent Harness con `asyncio.wait_for(350ms)` individual + `Semaphore(max_concurrency=4)` + `CircuitBreaker` + reintento selectivo solo en `TransientToolError` (`503`)**. ¿Qué ocurre si el ERP externo cae por 30 segundos seguidos y cómo mantiene vivo el resto de herramientas del turno?
   - **(b)** ¿Por qué debes devolver **exactamente 1 mensaje `tool` por cada `tool_call_id`** en el orden esperado incluso cuando `legacy_erp` hace timeout, en vez de filtrar los resultados lentos?
2. **Control de Costos, Idempotencia y HITL:**
   - **(c)** Justifica la diferencia entre **comprobar presupuesto post-llamada** vs. **freno *pre-flight* diferenciando `cached_input` vs `uncached_input` vs `output`**.
   - **(d)** Un operador aprueba `delete_table("tmp_2024_cache")`. Diseña el mecanismo criptográfico/canónico para impedir **tanto** alteración de parámetros (`tmp -> prod`) como *replay* accidental en turnos posteriores.
3. **Memoria de Larga Duración (`12,000` tokens en ventana `8,000`) + State Graph:**
   - **(e)** Compara recorte FIFO ciego (`messages[-6:]`) vs. **gestión de memoria tipo MemGPT (alerta temprana `70%` -> flush `50%` + resumen recursivo en índice 0 + memoria selectiva libre de secretos)** y explica cómo previenes conflictos cuando el usuario cambia un dato mutable (`"ahora operamos en USD, no en EUR"`).
