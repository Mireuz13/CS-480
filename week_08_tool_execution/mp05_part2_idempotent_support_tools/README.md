# MP5 Parte 2 (Proyecto 05): Idempotent & Concurrent Support Desk Tools

- **Semana:** `week_08_tool_execution` (Semana 8: Concurrencia, Idempotencia y Workspace)
- **Alcance:** Cierre de seguridad y ejecución del Support Desk integrando:
  1. Confinamiento estricto de herramientas de archivos/adjuntos dentro de `workspace_root` (`resolve()` + `is_relative_to()`).
  2. Ejecución idempotente segura bajo concurrencia para mutaciones financieras (`idempotency_key` + hash JSON canónico + `IdempotencyConflictError`).
  3. Ejecución paralela con timeouts aislados y semáforo (`async def run_parallel_desk_batch`).
  4. Deduplicación de lecturas coherente con mutaciones (`epoch` invalida lecturas cacheadas tras cambios) y truncamiento estricto de logs/búsquedas (`<= max_chars` con round-robin).

## Ejecución de pruebas
```bash
uv run pytest week_08_tool_execution/mp05_part2_idempotent_support_tools/ -v
```
