# Semana 11: Investigación Autónoma y Multi-Agente (`week_11_multi_agent`)

> **Formato de estudio (20 / 35 / 15):** 20 min cápsula conceptual · 35 min live coding sobre `starter.py` · 15 min práctica inmediata con `pytest`.


## Cápsulas Teóricas OpenMAIC (20 min)

- Ver las **4 sesiones de 20 minutos** (slides, pizarra, prompt multi-agente y pregunta relámpago) en **[`lectures/`](./lectures/README.md)**.

## Ejercicios de la Semana

| Carpeta | ID | Tipo / Modo | Stack | Dificultad | Descripción |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [`ps_083_search_prod_signin_ttl`](./ps_083_search_prod_signin_ttl/) | `#83` | `search session` | `stdlib` | `medium` | Find: how long does a sign-in last in production? (search session | stdlib | medium) |
| [`ps_086_agent_customer_september_spend`](./ps_086_agent_customer_september_spend/) | `#86` | `your agent` | `stdlib` | `easy` | Agent: what one customer paid in September (your agent | stdlib | easy) |
| [`ps_087_agent_find_column_migration`](./ps_087_agent_find_column_migration/) | `#87` | `your agent` | `stdlib` | `easy` | Agent: which migration added the column (your agent | stdlib | easy) |
| [`ps_084_agent_first_post_deploy_timeout`](./ps_084_agent_first_post_deploy_timeout/) | `#84` | `your agent` | `stdlib` | `medium` | Agent: find the first timeout after the deploy (your agent | stdlib | medium) |
| [`ps_085_agent_customer_tickets_and_owners`](./ps_085_agent_customer_tickets_and_owners/) | `#85` | `your agent` | `stdlib` | `medium` | Agent: every ticket one customer opened, and who took them (your agent | stdlib | medium) |
| [`ps_088_agent_blame_broken_signin_deploy`](./ps_088_agent_blame_broken_signin_deploy/) | `#88` | `your agent` | `stdlib` | `medium` | Agent: which deploy broke sign-in, if the logs can say (your agent | stdlib | medium) |
| [`ps_042_specialist_agent_handoff`](./ps_042_specialist_agent_handoff/) | `#42` | `implement` | `live` *(live+mock)* | `medium` | Hand Off to a Specialist Agent (implement | live | medium) |
| [`ps_090_minimal_context_handoff`](./ps_090_minimal_context_handoff/) | `#90` | `implement` | `stdlib` | `easy` | Hand Off Only What the Next Agent Needs (implement | stdlib | easy) |
| [`ps_050_fan_out_workers_and_merge`](./ps_050_fan_out_workers_and_merge/) | `#50` | `implement` | `live` *(live+mock)* | `medium` | Fan Out to Workers and Merge (implement | live | medium) |
| [`ps_089_budgeted_subagent_fan_out`](./ps_089_budgeted_subagent_fan_out/) | `#89` | `implement` | `stdlib` | `medium` | Fan Out to Subagents Within a Budget (implement | stdlib | medium) |
| [`ps_091_consensus_with_faulty_subagent`](./ps_091_consensus_with_faulty_subagent/) | `#91` | `implement` | `stdlib` | `medium` | Pick the Answer When One Subagent Is Wrong (implement | stdlib | medium) |
| [`ps_092_fix_brittle_supervisor_crash`](./ps_092_fix_brittle_supervisor_crash/) | `#92` | `debug` | `stdlib` | `medium` | Fix the Supervisor That Dies With One Subagent (debug | stdlib | medium) |
| [`ps_093_concurrent_shared_scratchpad`](./ps_093_concurrent_shared_scratchpad/) | `#93` | `implement` | `stdlib` | `medium` | Share a Scratchpad Between Agents Without Losing Writes (implement | stdlib | medium) |

## Machine Problems / Laboratorios Integradores

| Carpeta | Proyecto | Alcance |
| :--- | :--- | :--- |
| [`mp08_cited_research_agent`](./mp08_cited_research_agent/) | **MP8 (Proyecto 12): Build a Research Agent That Writes a Cited Report** | 26 pasos · ~3h · Orquestación multi-agente, fan-out presupuestado y síntesis con citas verificadas. |

## Comandos Rápidos
```bash
# Correr todos los tests offline de esta semana
uv run pytest week_11_multi_agent -m 'not live'
```
