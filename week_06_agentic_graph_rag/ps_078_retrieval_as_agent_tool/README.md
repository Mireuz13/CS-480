# #78 — Hand Retrieval to the Model as a Tool

- **Semana:** `week_06_agentic_graph_rag` (Semana 6: RAG Agéntico, Estructural y Grafos)
- **Modo:** `implement` | **Stack:** `live` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_01_agentic_retrieval_rag_fusion`](../lectures/session_01_agentic_retrieval_rag_fusion/slides_and_whiteboard.md)

## Objetivo
Convertir la recuperación en una **herramienta controlada invocada por el modelo** dentro de un bucle acotado: el agente decide qué subconsulta buscar según la evidencia ya reunida, el controlador deduplica resultados entre múltiples búsquedas, **rechaza consultas duplicadas** para impedir bucles infinitos sin nueva señal y respeta un presupuesto duro `max_tool_calls`.

## Contrato Técnico
En [`starter.py`](./starter.py) debes completar `run_tool_retrieval_agent(...)`:
- Invoca `planner.next_step(user_query, accumulated_docs, history)` hasta completar la respuesta o alcanzar `max_steps`.
- Ante `action == "search"`:
  - Normaliza la consulta (`" ".join(q.lower().split())`) + `top_k`; si la consulta ya fue ejecutada exactamente igual antes, **NO llama** a `retriever.search(...)` y agrega aviso explícito en `history` (`duplicate_query_blocked`).
  - Si excedería `max_tool_calls`, rechaza la llamada y registra el bloqueo.
  - Deduplica los documentos devueltos por `doc_id` conservando la mayor puntuación.
- Ante `action == "final"`: valida que las citas referenciadas `[doc_id]` pertenezcan a los documentos realmente recuperados antes de concluir.

## Ejecución de pruebas
```bash
uv run pytest week_06_agentic_graph_rag/ps_078_retrieval_as_agent_tool/test_solution.py -v -m "not live"
```
