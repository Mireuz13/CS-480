# Semana 8: Concurrencia, Idempotencia y Workspace (`week_08_tool_execution`)

> **Formato de estudio (20 / 35 / 15):** 20 min cápsula conceptual · 35 min live coding sobre `starter.py` · 15 min práctica inmediata con `pytest`.


## Cápsulas Teóricas OpenMAIC (20 min)

- Ver las **4 sesiones de 20 minutos** (slides, pizarra, prompt multi-agente y pregunta relámpago) en **[`lectures/`](./lectures/README.md)**.

## Ejercicios de la Semana

| Carpeta | ID | Tipo / Modo | Stack | Dificultad | Descripción |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [`ps_054_confine_file_tools_to_workspace`](./ps_054_confine_file_tools_to_workspace/) | `#54` | `implement` | `stdlib` | `easy` | Keep the File Tools Inside the Workspace (implement | stdlib | easy) |
| [`ps_048_parallel_tools_with_timeouts`](./ps_048_parallel_tools_with_timeouts/) | `#48` | `implement` | `stdlib` | `medium` | Run Tools In Parallel, With Timeouts (implement | stdlib | medium) |
| [`ps_105_idempotent_tool_execution`](./ps_105_idempotent_tool_execution/) | `#105` | `debug` | `stdlib` | `medium` | Make the Tool Safe to Call Twice (debug | stdlib | medium) |
| [`ps_107_deduplicate_repeated_tool_calls`](./ps_107_deduplicate_repeated_tool_calls/) | `#107` | `implement` | `stdlib` | `medium` | Catch the Tool Call the Model Already Made (implement | stdlib | medium) |
| [`ps_116_truncate_search_tool_output`](./ps_116_truncate_search_tool_output/) | `#116` | `implement` | `stdlib` | `medium` | Return a Search Reply That Fits the Context (implement | stdlib | medium) |
| [`ps_109_minimal_directory_tree_diff`](./ps_109_minimal_directory_tree_diff/) | `#109` | `implement` | `stdlib` | `medium` | Diff Two Directory Trees Into the Fewest Edits (implement | stdlib | medium) |

## Machine Problems / Laboratorios Integradores

| Carpeta | Proyecto | Alcance |
| :--- | :--- | :--- |
| [`mp05_part2_idempotent_support_tools`](./mp05_part2_idempotent_support_tools/) | **MP5 Parte 2 (Proyecto 05): Idempotent & Concurrent Support Desk Tools** | Cierre de concurrencia, confinamiento de workspace e idempotencia (ej. reembolsos no duplicables). |

## Comandos Rápidos
```bash
# Correr todos los tests offline de esta semana
uv run pytest week_08_tool_execution -m 'not live'
```
