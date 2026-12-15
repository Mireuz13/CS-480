# PS-045 · Find the First Turn That Went Wrong (`first_divergent_trace_turn`)

> **Modalidad:** `implement` · **Categoría:** `agent` · **Dificultad:** `medium`

## Problema
Comparar un reporte final roto al final de 20 turnos te deja ciego ante dónde descarriló el agente. Implementa un comparador de trazas (*Trace Diff*) que ignore campos cosméticos (`timestamp`, `latency_ms`) y localice **exactamente el primer turno** donde la ejecución observada divergió de la trayectoria esperada.

## Contrato Técnico
Implementa en `starter.py`:
- `find_first_divergent_turn(expected_trace, observed_trace, *, compare_outcome=True) -> TraceDivergence | None`:
  1. Compara turno a turno ignorando `latency_ms` / `timestamp`.
  2. Detecta y clasifica en orden de prioridad en cada índice `i`:
     - `"tool_mismatch"` si `exp.tool_name != obs.tool_name`.
     - `"args_mismatch"` si `exp.args != obs.args` (independiente de orden de claves en diccionario).
     - `"outcome_mismatch"` (cuando `compare_outcome=True`) si `exp.status != obs.status`.
  3. Si el prefijo coincide completo pero difieren longitudes:
     - `len(obs) < len(exp)` -> `"missing_trailing_turn"` en índice `len(obs)`.
     - `len(obs) > len(exp)` -> `"extra_trailing_turn"` en índice `len(exp)`.
  4. Si ambas trazas son equivalentes paso a paso, devuelve `None`.
