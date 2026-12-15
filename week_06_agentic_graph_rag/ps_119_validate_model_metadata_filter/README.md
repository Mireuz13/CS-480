# #119 — Check the Filter the Model Wrote

- **Semana:** `week_06_agentic_graph_rag` (Semana 6: RAG Agéntico, Estructural y Grafos)
- **Modo:** `implement` | **Stack:** `stdlib` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_01_agentic_retrieval_rag_fusion`](../lectures/session_01_agentic_retrieval_rag_fusion/slides_and_whiteboard.md)

## Objetivo
Implementar un **validador estricto de filtros de metadatos generados por el LLM** antes de ejecutar consultas contra el almacén vectorial: verificar **allowlist** de campos y operadores (`eq`, `ne`, `gt`, `gte`, `lt`, `lte`, `in`), validar tipos estrictos (`bool` no pasa como `int`), validar rangos/enums permitidos e imponer **siempre el aislamiento del `tenant` autenticado en sesión** bloqueando cualquier intento del modelo de suplantarlo.

## Contrato Técnico
En [`starter.py`](./starter.py) debes completar:
1. `validate_model_filter(raw_filter, schema, *, session_tenant) -> ValidatedFilter`: valida que `raw_filter` sea un `Mapping`, rechaza claves prohibidas (`unknown_field`), rechaza `tenant`/`tenant_id` falsificado si difiere de `session_tenant`, valida operador y tipo exacto contra `FieldSpec` y retorna `ValidatedFilter` compilado con `tenant=session_tenant`.
2. `filter_records(records, validated_filter)`: evalúa determinísticamente los predicados compilados garantizando aislamiento de tenant.

## Ejecución de pruebas
```bash
uv run pytest week_06_agentic_graph_rag/ps_119_validate_model_metadata_filter/test_solution.py -v
```
