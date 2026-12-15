# #118 — Ask Four Ways, Fuse the Rankings *(Multi-Query RAG-Fusion)*

- **Semana:** `week_06_agentic_graph_rag` (Semana 6: RAG Agéntico, Estructural y Grafos)
- **Modo:** `implement` | **Stack:** `stdlib` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_01_agentic_retrieval_rag_fusion`](../lectures/session_01_agentic_retrieval_rag_fusion/slides_and_whiteboard.md)

## Objetivo
Implementar **RAG-Fusion** en Python puro (`stdlib`): expandir una consulta en múltiples reformulaciones desde diferentes ángulos, **preservar siempre la consulta original en posición 0** y deduplicar variantes equivalentes antes de buscar, luego fusionar las listas de resultados mediante **Reciprocal Rank Fusion (RRF)** (`1 / (rrf_k + rank_1based)`).

## Reglas Clave
- Si el expansor devuelve variantes vacías o ignora la query original, `build_query_variants` coloca la consulta original primero y acota hasta `max_queries`.
- Dentro de la lista devuelta para una misma variante, si un `doc_id` aparece duplicado, solo suma su mejor rango dentro de esa variante.
- Empates en `rrf_score` se resuelven por número de variantes en que apareció (`hit_count` descendente) y luego `doc_id` ascendente.

## Ejecución de pruebas
```bash
uv run pytest week_06_agentic_graph_rag/ps_118_multi_query_rag_fusion/test_solution.py -v
```
