# MP7 (Proyecto 02): Build an Agent Harness

- **Semana:** `week_09_agent_loop` (Semana 9: El Bucle Agéntico, Control y Frameworks)
- **Alcance:** 12 pasos · ~1h · Harness modular de ejecución en producción alrededor del bucle agéntico:
  1. **Telemetría estructurada y trazas (`TraceSpan`):** Latencia, pasos, herramientas y resumen ejecutable de la corrida.
  2. **Circuit Breaker (`CircuitBreaker`):** Estados `"closed" -> "open" -> "half_open"` con `reset_after_calls` / reloj monótono para no golpear backends caídos.
  3. **Política de Reintentos Selectivos (`retry_async`):** Reintenta solo excepciones transitorias marcadas `retryable=True`; nunca reintenta errores fatales (`PermissionError`, `ValueError` irrecuperable).
  4. **Harness Runner Asíncrono (`AgentHarness.run_batch`):** Timeouts aislados por llamada + `Semaphore(max_concurrency)` + orden original garantizado + exportación de traza auditable.

## Ejecución de pruebas
```bash
uv run pytest week_09_agent_loop/mp07_agent_harness/ -v
```
