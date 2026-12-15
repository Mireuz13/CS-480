# Semana 10: Patrones de Razonamiento, Ralph Loops y Coding (`week_10_coding_agents`)

> **Formato de estudio (20 / 35 / 15):** 20 min cápsula conceptual · 35 min live coding sobre `starter.py` · 15 min práctica inmediata con `pytest`.


## Cápsulas Teóricas OpenMAIC (20 min)

- Ver las **4 sesiones de 20 minutos** (slides, pizarra, prompt multi-agente y pregunta relámpago) en **[`lectures/`](./lectures/README.md)**.

## Ejercicios de la Semana

| Carpeta | ID | Tipo / Modo | Stack | Dificultad | Descripción |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [`ps_015_self_consistency_majority_vote`](./ps_015_self_consistency_majority_vote/) | `#15` | `implement` | `live` *(live+mock)* | `medium` | Ask Five Times, Keep the Majority (implement | live | medium) |
| [`ps_115_vote_on_answer_not_reasoning`](./ps_115_vote_on_answer_not_reasoning/) | `#115` | `implement` | `stdlib` | `medium` | Vote on the Answer, Not the Reasoning (implement | stdlib | medium) |
| [`ps_094_batch_into_single_model_call`](./ps_094_batch_into_single_model_call/) | `#94` | `optimize` | `stdlib` | `easy` | Answer In One Call, Not Five (optimize | stdlib | easy) |
| [`ps_031_ralph_loop_from_scratch`](./ps_031_ralph_loop_from_scratch/) | `#31` | `implement` | `live` *(live+mock)* | `medium` | Write a Ralph Loop From Scratch (implement | live | medium) |
| [`ps_114_ralph_loop_plan_file_driver`](./ps_114_ralph_loop_plan_file_driver/) | `#114` | `implement` | `stdlib` | `medium` | Work a Ralph Loop Through Its Plan File (implement | stdlib | medium) |
| [`ps_106_safe_code_edit_application`](./ps_106_safe_code_edit_application/) | `#106` | `implement` | `stdlib` | `medium` | Apply the Model's Edit Without Mangling the File (implement | stdlib | medium) |
| [`ps_032_repair_word_count_bug`](./ps_032_repair_word_count_bug/) | `#32` | `repair session` | `stdlib` | `medium` | Repair: `word_count` says every sentence is one word (repair session | stdlib | medium) |
| [`ps_033_repair_thousands_separator_totals`](./ps_033_repair_thousands_separator_totals/) | `#33` | `repair session` | `stdlib` | `medium` | Repair: totals are wrong for amounts over $999 (repair session | stdlib | medium) |
| [`ps_034_repair_slug_consecutive_dashes`](./ps_034_repair_slug_consecutive_dashes/) | `#34` | `repair session` | `stdlib` | `medium` | Repair: article URLs are full of dashes (repair session | stdlib | medium) |
| [`ps_082_repair_inverness_shipping_rate`](./ps_082_repair_inverness_shipping_rate/) | `#82` | `repair session` | `stdlib` | `hard` | Repair: Inverness is charged the mainland rate (repair session | stdlib | hard) |

## Machine Problems / Laboratorios Integradores

| Carpeta | Proyecto | Alcance |
| :--- | :--- | :--- |
| [`mp09_pi_style_coding_agent`](./mp09_pi_style_coding_agent/) | **MP9 (Proyecto 10): Build a Pi-Style Coding Agent** | 23 pasos · ~3h · Agente de programación con edición segura de archivos, compactación de contexto y sesiones persistentes. |

## Comandos Rápidos
```bash
# Correr todos los tests offline de esta semana
uv run pytest week_10_coding_agents -m 'not live'
```
