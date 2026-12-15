# Semana 2: Context Engineering y Prompt Caching (`week_02_context_engineering`)

> **Formato de estudio (20 / 35 / 15):** 20 min cápsula conceptual · 35 min live coding sobre `starter.py` · 15 min práctica inmediata con `pytest`.


## Cápsulas Teóricas OpenMAIC (20 min)

- Ver las **4 sesiones de 20 minutos** (slides, pizarra, prompt multi-agente y pregunta relámpago) en **[`lectures/`](./lectures/README.md)**.

## Ejercicios de la Semana

| Carpeta | ID | Tipo / Modo | Stack | Dificultad | Descripción |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [`ps_061_carry_conversation_state`](./ps_061_carry_conversation_state/) | `#61` | `debug` | `agent` | `easy` | Carry the Conversation Yourself (debug | agent | easy) |
| [`ps_062_reprompt_invalid_json`](./ps_062_reprompt_invalid_json/) | `#62` | `implement` | `agent` | `medium` | Ask Again When the JSON Is Wrong (implement | agent | medium) |
| [`ps_063_continue_truncated_reply`](./ps_063_continue_truncated_reply/) | `#63` | `implement` | `agent` | `medium` | Handle the Reply That Got Cut Off (implement | agent | medium) |
| [`ps_039_trim_conversation_keep_system`](./ps_039_trim_conversation_keep_system/) | `#39` | `implement` | `agent` | `medium` | Trim the Conversation, Keep the System Prompt (implement | agent | medium) |
| [`ps_035_stay_under_token_budget`](./ps_035_stay_under_token_budget/) | `#35` | `optimize` | `agent` | `medium` | Stay Under the Token Budget (optimize | agent | medium) |
| [`ps_069_compact_long_conversation`](./ps_069_compact_long_conversation/) | `#69` | `implement` | `live` *(live+mock)* | `medium` | Compact a Long Conversation Without Losing the Decision (implement | live | medium) |
| [`ps_068_select_dynamic_few_shot`](./ps_068_select_dynamic_few_shot/) | `#68` | `implement` | `live` *(live+mock)* | `medium` | Pick the Examples That Fit the Question (implement | live | medium) |
| [`ps_070_position_context_lost_in_middle`](./ps_070_position_context_lost_in_middle/) | `#70` | `implement` | `live` *(live+mock)* | `medium` | Put the Answer Where the Model Will Read It (implement | live | medium) |
| [`ps_071_layout_prompt_for_cache_hits`](./ps_071_layout_prompt_for_cache_hits/) | `#71` | `optimize` | `stdlib` | `medium` | Lay Out the Prompt So the Cache Hits (optimize | stdlib | medium) |
| [`ps_067_fix_leaking_system_prompt`](./ps_067_fix_leaking_system_prompt/) | `#67` | `debug` | `live` *(live+mock)* | `medium` | Fix the System Prompt That Leaks (debug | live | medium) |

## Machine Problems / Laboratorios Integradores

| Carpeta | Proyecto | Alcance |
| :--- | :--- | :--- |
| [`mp02_prompt_token_efficiency`](./mp02_prompt_token_efficiency/) | **MP2 (Proyecto 04): Make the Prompt Earn Its Tokens** | 20 pasos · ~2h · Optimización conjunta de accuracy, presupuesto de tokens y reutilización de prompt cache. |

## Comandos Rápidos
```bash
# Correr todos los tests offline de esta semana
uv run pytest week_02_context_engineering -m 'not live'
```
