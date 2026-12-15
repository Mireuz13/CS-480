# Semana 9: El Bucle Agéntico, Control y Frameworks (`week_09_agent_loop`)

> **Formato de estudio (20 / 35 / 15):** 20 min cápsula conceptual · 35 min live coding sobre `starter.py` · 15 min práctica inmediata con `pytest`.


## Cápsulas Teóricas OpenMAIC (20 min)

- Ver las **4 sesiones de 20 minutos** (slides, pizarra, prompt multi-agente y pregunta relámpago) en **[`lectures/`](./lectures/README.md)**.

## Ejercicios de la Semana

| Carpeta | ID | Tipo / Modo | Stack | Dificultad | Descripción |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [`ps_010_build_tool_calling_agent_loop`](./ps_010_build_tool_calling_agent_loop/) | `#10` | `agent loop` | `agent` | `medium` | Build a Tool-Calling Agent Loop (agent loop | agent | medium) |
| [`ps_113_plain_text_react_loop`](./ps_113_plain_text_react_loop/) | `#113` | `implement` | `stdlib` | `medium` | Run a ReAct Loop on Plain Text (implement | stdlib | medium) |
| [`ps_049_dollar_budget_loop_guard`](./ps_049_dollar_budget_loop_guard/) | `#49` | `implement` | `live` *(live+mock)* | `medium` | Stop the Loop Inside a Dollar Budget (implement | live | medium) |
| [`ps_057_human_approval_before_delete`](./ps_057_human_approval_before_delete/) | `#57` | `agent loop` | `agent` | `medium` | Ask Before You Delete (agent loop | agent | medium) |
| [`ps_044_selective_long_term_memory`](./ps_044_selective_long_term_memory/) | `#44` | `implement` | `live` *(live+mock)* | `medium` | Remember What Matters (implement | live | medium) |
| [`ps_011_openai_agents_sdk_loop`](./ps_011_openai_agents_sdk_loop/) | `#11` | `agent loop` | `live` *(live+mock)* | `medium` | Build an Agent with the OpenAI Agents SDK (agent loop | live | medium) |
| [`ps_029_langgraph_conditional_edge`](./ps_029_langgraph_conditional_edge/) | `#29` | `implement` | `langgraph` | `medium` | Build a LangGraph With a Conditional Edge (implement | langgraph | medium) |
| [`ps_030_fix_stateless_langgraph_bug`](./ps_030_fix_stateless_langgraph_bug/) | `#30` | `debug` | `langgraph` | `hard` | Fix a LangGraph That Forgets Everything (debug | langgraph | hard) |

## Machine Problems / Laboratorios Integradores

| Carpeta | Proyecto | Alcance |
| :--- | :--- | :--- |
| [`mp06_agent_from_scratch`](./mp06_agent_from_scratch/) | **MP6 (Proyecto 01): An Agent From Scratch, Step by Step** | 28 pasos · ~3h · Bucle agéntico completo con memoria, herramientas, aprobaciones y control de costos. |
| [`mp07_agent_harness`](./mp07_agent_harness/) | **MP7 (Proyecto 02): Build an Agent Harness** | 12 pasos · ~1h · Harness modular de ejecución, trazas, timeouts y recuperación de fallos. |

## Comandos Rápidos
```bash
# Correr todos los tests offline de esta semana
uv run pytest week_09_agent_loop -m 'not live'
```
