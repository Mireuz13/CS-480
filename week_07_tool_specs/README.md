# Semana 7: Tool Specs, Validación y Routing (`week_07_tool_specs`)

> **Formato de estudio (20 / 35 / 15):** 20 min cápsula conceptual · 35 min live coding sobre `starter.py` · 15 min práctica inmediata con `pytest`.


## Cápsulas Teóricas OpenMAIC (20 min)

- Ver las **4 sesiones de 20 minutos** (slides, pizarra, prompt multi-agente y pregunta relámpago) en **[`lectures/`](./lectures/README.md)**.

## Ejercicios de la Semana

| Carpeta | ID | Tipo / Modo | Stack | Dificultad | Descripción |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [`ps_021_dispatch_model_tool_call`](./ps_021_dispatch_model_tool_call/) | `#21` | `implement` | `agent` | `easy` | Dispatch a Model's Tool Call (implement | agent | easy) |
| [`ps_101_function_to_tool_spec`](./ps_101_function_to_tool_spec/) | `#101` | `implement` | `stdlib` | `medium` | Turn a Function Into a Tool Spec (implement | stdlib | medium) |
| [`ps_022_refuse_hallucinated_tool_args`](./ps_022_refuse_hallucinated_tool_args/) | `#22` | `implement` | `agent` | `medium` | Refuse the Arguments a Model Invented (implement | agent | medium) |
| [`ps_025_route_question_to_tool`](./ps_025_route_question_to_tool/) | `#25` | `implement` | `live` *(live+mock)* | `medium` | Route a Question to the Right Tool (implement | live | medium) |
| [`ps_102_debug_tool_descriptions_routing`](./ps_102_debug_tool_descriptions_routing/) | `#102` | `debug` | `live` *(live+mock)* | `medium` | Rewrite the Descriptions Until Requests Route Right (debug | live | medium) |
| [`ps_103_dynamic_toolset_filtering`](./ps_103_dynamic_toolset_filtering/) | `#103` | `implement` | `live` *(live+mock)* | `medium` | Offer Only the Tools This Request Needs (implement | live | medium) |
| [`ps_104_actionable_tool_error_messages`](./ps_104_actionable_tool_error_messages/) | `#104` | `debug` | `live` *(live+mock)* | `medium` | Return an Error the Model Can Fix (debug | live | medium) |

## Machine Problems / Laboratorios Integradores

| Carpeta | Proyecto | Alcance |
| :--- | :--- | :--- |
| [`mp05_part1_support_desk_tools`](./mp05_part1_support_desk_tools/) | **MP5 Parte 1 (Proyecto 05): Build the Tools for a Support Desk** | 28 pasos · ~3h · Contratos JSON Schema, validación estricta, enrutamiento y errores recuperables. |

## Comandos Rápidos
```bash
# Correr todos los tests offline de esta semana
uv run pytest week_07_tool_specs -m 'not live'
```
