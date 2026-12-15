# #11 — Build an Agent with the OpenAI Agents SDK

- **Semana:** `week_09_agent_loop` (Semana 9: El Bucle Agéntico, Control y Frameworks)
- **Modo:** `agent loop` | **Stack:** `live` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_04_sdk_and_langgraph_state`](../lectures/session_04_sdk_and_langgraph_state/slides_and_whiteboard.md)

## Objetivo
Modelar fielmente el motor de ejecución estilo **OpenAI Agents SDK** (*Agents + Tools + Handoffs + Guardrails + MaxTurns*):
1. Ejecutar **Input Guardrails** antes de consumir el primer turno de inferencia del modelo (si dispara tripwire, abortar con `model_calls == 0`).
2. Soportar **Handoffs entre agentes especializados** (`TriageAgent -> BillingAgent`) contabilizando todos los turnos y transferencias dentro de un **presupuesto compartido `max_turns`** para evitar ping-pong infinito entre agentes.
3. Validar **Output Guardrails** sobre el mensaje final antes de retornarlo al usuario.

## Ejecución de pruebas
```bash
uv run pytest week_09_agent_loop/ps_011_openai_agents_sdk_loop/test_solution.py -v -m "not live"
```
