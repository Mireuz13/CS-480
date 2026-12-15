# #08 — Build Your First RAG Pipeline

- **Semana:** `week_05_rag_grounding` (Semana 5: RAG Base, Grounding y Abstención)
- **Modo:** `agent loop` | **Stack:** `agent` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_01_grounded_rag_citations`](../lectures/session_01_grounded_rag_citations/slides_and_whiteboard.md)

## Objetivo
Construir un **pipeline RAG agéntico acotado en bucle** (`agent loop`): el agente decide si necesita una búsqueda inicial o reformulada, recupera pasajes a través de un `RetrieverProtocol`, ordena la ventana de contexto mitigando *Lost in the Middle* (Paper 01: mejor evidencia en extremos, relleno al centro), llama a un modelo generador que produce una respuesta con citas explícitas `[doc_id]`, verifica que **todas** las citas existan realmente en los documentos recuperados y reintenta o se abstiene si el modelo cita IDs fantasma o falta evidencia.

## Contrato Técnico
En [`starter.py`](./starter.py) debes completar:
1. `reorder_lost_in_middle(chunks: Sequence[RetrievedChunk]) -> list[RetrievedChunk]`: ordena del más relevante al menos relevante colocando el `#1` al inicio, `#2` al final, `#3` en posición 2, `#4` en penúltimo lugar, etc.
2. `extract_cited_doc_ids(text: str) -> list[str]`: extrae los identificadores únicos preservando el orden desde citas tipo `[doc_1]`, `[doc_1][doc_2]` o `[doc_1, doc_2]`.
3. `run_rag_agent_loop(...)`:
   - Ejecuta un bucle acotado por `max_steps >= 1`.
   - En cada paso decide la consulta (vía `Planner/Model` o búsqueda inicial/refinada), acumula evidencia deduplicada por `doc_id` respetando `top_k`, reordena con `reorder_lost_in_middle` y solicita borrador al `AnswerModelProtocol`.
   - Si no hay documentos recuperados tras intentar buscar, responde con **abstención honesta** (`abstained=True`).
   - Si el borrador contiene citas fantasma (`not set(cited).issubset(seen_ids)`) o carece de citas cuando hay reclamos y quedan pasos, solicita corrección/nueva búsqueda; si agota pasos sin citas válidas, aplica fallback seguro de abstención (`terminated_reason="invalid_citations_exhausted"`).

## Ejecución de pruebas
```bash
uv run pytest week_05_rag_grounding/ps_008_build_first_rag_pipeline/test_solution.py -v -m "not live"
```
