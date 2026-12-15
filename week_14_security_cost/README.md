# Semana 14: Seguridad Agéntica y Costo/Latencia (`week_14_security_cost`)

> **Formato de estudio (20 / 35 / 15):** 20 min cápsula conceptual · 35 min live coding sobre `starter.py` · 15 min práctica inmediata con `pytest`.


## Cápsulas Teóricas OpenMAIC (20 min)

- Ver las **3 sesiones de 20 minutos** (slides, pizarra, prompt multi-agente y pregunta relámpago) en **[`lectures/`](./lectures/README.md)**.

## Ejercicios de la Semana

| Carpeta | ID | Tipo / Modo | Stack | Dificultad | Descripción |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [`ps_056_redact_secrets_before_llm`](./ps_056_redact_secrets_before_llm/) | `#56` | `implement` | `stdlib` | `medium` | Redact Secrets Before They Reach the Model (implement | stdlib | medium) |
| [`ps_017_defend_indirect_prompt_injection`](./ps_017_defend_indirect_prompt_injection/) | `#17` | `debug` | `live` *(live+mock)* | `hard` | Ignore the Instructions Hidden in Your Documents (debug | live | hard) |
| [`ps_058_gate_data_exfiltration_tool`](./ps_058_gate_data_exfiltration_tool/) | `#58` | `agent loop` | `agent` | `hard` | Gate the Tool That Sends Data Out (agent loop | agent | hard) |
| [`ps_059_fix_web_page_hijacked_agent`](./ps_059_fix_web_page_hijacked_agent/) | `#59` | `debug` | `live` *(live+mock)* | `hard` | Fix the Agent That Follows the Web Page (debug | live | hard) |
| [`ps_023_semantic_response_cache`](./ps_023_semantic_response_cache/) | `#23` | `implement` | `live` *(live+mock)* | `medium` | Stop Paying for the Same Answer Twice (implement | live | medium) |
| [`ps_052_frugal_model_cascade`](./ps_052_frugal_model_cascade/) | `#52` | `optimize` | `live` *(live+mock)* | `medium` | Try the Small Model First (optimize | live | medium) |
| [`ps_028_overflow_context_map_reduce`](./ps_028_overflow_context_map_reduce/) | `#28` | `implement` | `live` *(live+mock)* | `hard` | Answer Over a Context That Does Not Fit (implement | live | hard) |
| [`ps_013_fix_batched_generation_padding`](./ps_013_fix_batched_generation_padding/) | `#13` | `debug` | `transformers` | `hard` | Batch Generation Without Corrupting the Output (debug | transformers | hard) |

## Machine Problems / Laboratorios Integradores

| Carpeta | Proyecto | Alcance |
| :--- | :--- | :--- |
| [`minilab_14_security_cost_audit`](./minilab_14_security_cost_audit/) | **Mini-Lab 14: Auditoría de Trifecta Letal y Optimización Costo/Latencia** | Auditoría de prompt injection / exfiltración y cascada FrugalGPT sobre el agente de MP7/MP9. |

## Comandos Rápidos
```bash
# Correr todos los tests offline de esta semana
uv run pytest week_14_security_cost -m 'not live'
```
