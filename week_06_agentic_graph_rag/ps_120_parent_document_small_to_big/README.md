# #120 — Search Small, Return Big *(Parent-Document Retrieval)*

- **Semana:** `week_06_agentic_graph_rag` (Semana 6: RAG Agéntico, Estructural y Grafos)
- **Modo:** `implement` | **Stack:** `stdlib` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_02_small_to_big_semantic_cuts`](../lectures/session_02_small_to_big_semantic_cuts/slides_and_whiteboard.md)

## Objetivo
Implementar **Parent-Document Retrieval (Small-to-Big)** en Python puro: indexar **child chunks pequeños** con vectores nítidos de alta precisión, recuperarlos frente a la consulta y **mapear hacia los documentos padre completos** usando la mejor coincidencia por padre (`max` score, nunca `sum`), **deduplicando estrictamente por `parent_id`** y manejando de forma segura chunks huérfanos cuyo padre haya sido eliminado del almacén.

## Ejecución de pruebas
```bash
uv run pytest week_06_agentic_graph_rag/ps_120_parent_document_small_to_big/test_solution.py -v
```
