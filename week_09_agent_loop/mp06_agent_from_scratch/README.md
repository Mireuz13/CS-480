# MP6 (Proyecto 01): An Agent From Scratch, Step by Step

- **Semana:** `week_09_agent_loop` (Semana 9: El Bucle Agéntico, Control y Frameworks)
- **Alcance:** 28 pasos · ~3h · Construir un agente completo desde cero sin cajas negras: bucle `assistant(tool_calls) <-> tool(tool_call_id)`, gestión de memoria estilo MemGPT (alerta 70%, flush 50% + resumen recursivo y memoria selectiva anti-secretos), freno financiero *pre-flight* en dólares y puerta Human-in-the-Loop ligada a argumentos exactos.

## Etapas en [`starter.py`](./starter.py)
1. **Etapa 1 — Contabilidad Financiera Pre-Vuelo (`compute_step_cost`, `check_preflight_budget`):** Diferencia entrada no cacheada, entrada cacheada y salida + herramientas, impidiendo exceder `max_budget_usd`.
2. **Etapa 2 — Memoria Jerárquica Tipo MemGPT (`ContextQueueManager` + `MemoryBank`):** Presión de memoria al `70%`, *eviction* del `50%` más antiguo al alcanzar `100%` actualizando resumen recursivo en índice 0, rechazo de credenciales y actualización de slots mutables (`memory_key`).
3. **Etapa 3 — Puerta HITL + Registro Seguro (`ScratchAgent.execute_tool`):** Aprobación ligada al digest SHA-256 canónico `(tool_name, args)`, aislamiento de excepciones recuperables por `tool_call_id` y protección de bucles repetidos.
4. **Etapa 4 — Orquestador End-to-End (`ScratchAgent.run`):** Une todo en un bucle observable con traza completa y terminación garantizada (`completed`, `budget_exceeded`, `max_steps_reached`).

## Ejecución de pruebas
```bash
uv run pytest week_09_agent_loop/mp06_agent_from_scratch/ -v
```
