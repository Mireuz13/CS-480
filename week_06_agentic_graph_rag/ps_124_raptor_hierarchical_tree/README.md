# #124 — Build a RAPTOR Tree and Search It Collapsed

- **Semana:** `week_06_agentic_graph_rag` (Semana 6: RAG Agéntico, Estructural y Grafos)
- **Modo:** `implement` | **Stack:** `stdlib` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_04_raptor_and_graphrag`](../lectures/session_04_raptor_and_graphrag/slides_and_whiteboard.md)

## Objetivo
Implementar **RAPTOR** (*Recursive Abstractive Processing for Tree-Organized Retrieval*, Sarthi et al.) en Python puro:
1. Construir recursivamente niveles jerárquicos de resúmenes sobre hojas `L0` agrupadas por similitud vectorial (`build_raptor_tree`), deteniendo la recursión sin bucles infinitos cuando los clusters dejan de reducirse.
2. Implementar **Collapsed Tree Retrieval** (`search_collapsed_tree`): aplanar todos los niveles (`L0 + L1 + L2...`) en un solo índice de similitud y seleccionar los nodos más relevantes sin exceder el presupuesto duro de `max_tokens`.

## Ejecución de pruebas
```bash
uv run pytest week_06_agentic_graph_rag/ps_124_raptor_hierarchical_tree/test_solution.py -v
```
