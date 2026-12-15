# #77 — Answer the Question That Needs Two Documents *(Multi-Hop QA)*

- **Semana:** `week_06_agentic_graph_rag` (Semana 6: RAG Agéntico, Estructural y Grafos)
- **Modo:** `implement` | **Stack:** `live` | **Dificultad:** `hard`
- **Cápsula asociada:** [`session_03_multihop_crag`](../lectures/session_03_multihop_crag/slides_and_whiteboard.md)

## Objetivo
Implementar un controlador **Multi-Hop QA** capaz de resolver preguntas donde ningún documento aislado contiene la respuesta completa:
1. En **Hop 1**, busca evidencia inicial y extrae la **entidad o pista puente** (*bridge entity*).
2. Formula una **subconsulta Hop 2 estrictamente distinta** centrada en la entidad puente para recuperar el **segundo documento**.
3. Bloquea búsquedas repetidas si Hop 2 repite exactamente Hop 1, exige evidencia de **múltiples documentos** antes de responder (evitando respuestas prematuras con solo Hop 1) y aplica abstención honesta si falta el segundo salto.

## Ejecución de pruebas
```bash
uv run pytest week_06_agentic_graph_rag/ps_077_multi_hop_two_doc_qa/test_solution.py -v -m "not live"
```
