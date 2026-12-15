# Semana 13: Evaluación, Jueces LLM y Tracing (`week_13_evals_tracing`)

> **Formato de estudio (20 / 35 / 15):** 20 min cápsula conceptual · 35 min live coding sobre `starter.py` · 15 min práctica inmediata con `pytest`.


## Cápsulas Teóricas OpenMAIC (20 min)

- Ver las **4 sesiones de 20 minutos** (slides, pizarra, prompt multi-agente y pregunta relámpago) en **[`lectures/`](./lectures/README.md)**.

## Ejercicios de la Semana

| Carpeta | ID | Tipo / Modo | Stack | Dificultad | Descripción |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [`ps_027_score_against_golden_set`](./ps_027_score_against_golden_set/) | `#27` | `implement` | `live` *(live+mock)* | `medium` | Score a Model Against a Golden Set (implement | live | medium) |
| [`ps_016_llm_as_a_judge_scorer`](./ps_016_llm_as_a_judge_scorer/) | `#16` | `implement` | `live` *(live+mock)* | `medium` | Score an Answer with an LLM Judge (implement | live | medium) |
| [`ps_110_position_bias_swap_judge`](./ps_110_position_bias_swap_judge/) | `#110` | `implement` | `stdlib` | `medium` | Swap the Answers Before You Trust the Judge (implement | stdlib | medium) |
| [`ps_111_calibrate_judge_against_humans`](./ps_111_calibrate_judge_against_humans/) | `#111` | `implement` | `stdlib` | `medium` | Measure the Judge Against People (implement | stdlib | medium) |
| [`ps_041_catch_version_regression`](./ps_041_catch_version_regression/) | `#41` | `implement` | `stdlib` | `medium` | Catch the Regression Between Two Versions (implement | stdlib | medium) |
| [`ps_043_write_bug_catching_eval_tests`](./ps_043_write_bug_catching_eval_tests/) | `#43` | `write tests` | `stdlib` | `medium` | Write the Tests That Catch the Bug (write tests | stdlib | medium) |
| [`ps_045_first_divergent_trace_turn`](./ps_045_first_divergent_trace_turn/) | `#45` | `implement` | `agent` | `medium` | Find the First Turn That Went Wrong (implement | agent | medium) |
| [`ps_046_detect_stuck_agent_loop`](./ps_046_detect_stuck_agent_loop/) | `#46` | `agent loop` | `agent` | `medium` | Detect an Agent Stuck in a Loop (agent loop | agent | medium) |

## Machine Problems / Laboratorios Integradores

| Carpeta | Proyecto | Alcance |
| :--- | :--- | :--- |
| [`mp10_eval_harness`](./mp10_eval_harness/) | **MP10 (Proyecto 06): Build an Eval Harness** | 26 pasos · ~3h · Golden set, scorers deterministas, juez LLM calibrado, análisis de trazas y CI gate. |

## Comandos Rápidos
```bash
# Correr todos los tests offline de esta semana
uv run pytest week_13_evals_tracing -m 'not live'
```
