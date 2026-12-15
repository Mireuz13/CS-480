# #121 — Cut Where the Meaning Changes *(Semantic Boundary Chunking)*

- **Semana:** `week_06_agentic_graph_rag` (Semana 6: RAG Agéntico, Estructural y Grafos)
- **Modo:** `implement` | **Stack:** `stdlib` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_02_small_to_big_semantic_cuts`](../lectures/session_02_small_to_big_semantic_cuts/slides_and_whiteboard.md)

## Objetivo
Implementar **chunking por frontera semántica** en Python puro (`stdlib`): dividir texto en oraciones protegiendo decimales/versiones (`v1.2`), comparar los embeddings entre oraciones adyacentes `cos(S_i, S_{i+1})`, insertar puntos de corte allí donde cae el significado (umbral explícito o percentil de valles), y combinarlo con cotas de seguridad (`min_sentences` para no crear micro-fragmentos ni `max_chars` para evitar mega-chunks en texto homogéneo).

## Ejecución de pruebas
```bash
uv run pytest week_06_agentic_graph_rag/ps_121_semantic_boundary_chunking/test_solution.py -v
```
