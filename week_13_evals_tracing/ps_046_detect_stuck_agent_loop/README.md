# PS-046 · Detect an Agent Stuck in a Loop (`detect_stuck_agent_loop`)

> **Modalidad:** `agent loop` · **Categoría:** `agent` · **Dificultad:** `medium`

## Problema
Un agente puede quedar girando en círculos llamando la misma herramienta con los mismos argumentos, alternando `read <-> test` sin progreso real, o golpeando el mismo error 4 veces seguidas. Al mismo tiempo, **NO** debe confundirse con un agente legítimo que llama `read_file` sobre 5 archivos diferentes.

## Contrato Técnico
Implementa `detect_stuck_loop(steps, *, repeat_threshold=3, max_cycle_period=3, error_streak_threshold=3) -> LoopDetectionResult` en `starter.py`:
1. Normaliza cada paso como firma canónica `(tool_name, canonical_json_args)`.
2. Detecta tres modos reales de estancamiento:
   - `"identical_repeat"`: misma firma `(tool, args)` y misma observación/error repetidos `>= repeat_threshold` veces consecutivas.
   - `"periodic_cycle"`: oscilación repetida de periodo $p \in [2, \text{max\_cycle\_period}]$ (ej. `A -> B -> A -> B`) al final de la trayectoria con observaciones estancadas.
   - `"error_streak"`: `>= error_streak_threshold` pasos consecutivos con `status == "error"` y mismo mensaje/firma de error sin resolver.
3. Retorna `stuck=False` cuando las llamadas usan argumentos distintos (`read_file(a.py)`, `read_file(b.py)`, `read_file(c.py)`).
