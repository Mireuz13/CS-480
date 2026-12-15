# #125 — GraphRAG: Merge the Graph, Answer the Global Question

- **Semana:** `week_06_agentic_graph_rag` (Semana 6: RAG Agéntico, Estructural y Grafos)
- **Modo:** `implement` | **Stack:** `stdlib` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_04_raptor_and_graphrag`](../lectures/session_04_raptor_and_graphrag/slides_and_whiteboard.md)

## Objetivo
Implementar las primitivas esenciales de **GraphRAG** (Edge et al., 2024) en Python puro:
1. **Canonicalización y fusión del grafo (`merge_knowledge_graph`):** unificar alias duplicados (`"K8s"`, `"Kubernetes"`), fusionar aristas paralelas `(src, rel, dst)` sumando pesos y deduplicando descripciones, y purgar auto-bucles triviales (`src == dst`).
2. **Detección de comunidades conexas (`detect_communities`):** agrupar los subgrafos en comunidades deterministas ordenadas.
3. **Global Map-Reduce QA (`answer_global_question`):** mapear cada resumen de comunidad a respuestas parciales puntuadas, descartar aquellas con `helpfulness_score <= 0.0` y reducir las mejores en una síntesis global citada.

## Ejecución de pruebas
```bash
uv run pytest week_06_agentic_graph_rag/ps_125_graphrag_community_merge/test_solution.py -v
```
