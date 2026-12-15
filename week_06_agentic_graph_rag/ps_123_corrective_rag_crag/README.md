# #123 — Grade the Retrieval, Then Correct It *(Corrective RAG / CRAG)*

- **Semana:** `week_06_agentic_graph_rag` (Semana 6: RAG Agéntico, Estructural y Grafos)
- **Modo:** `implement` | **Stack:** `stdlib` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_03_multihop_crag`](../lectures/session_03_multihop_crag/slides_and_whiteboard.md)

## Objetivo
Implementar **CRAG (Corrective Retrieval-Augmented Generation)** en Python puro (`stdlib`):
1. Evaluar cada pasaje recuperado localmente en `[0.0, 1.0]` y emitir el veredicto (`"correct"`, `"ambiguous"`, `"incorrect"`) según `upper_threshold` y `lower_threshold`.
2. **`"correct"`:** Sin búsqueda web; descomponer en tiras (*knowledge strips*) los pasajes válidos y filtrar las tiras por debajo de `strip_threshold`.
3. **`"incorrect"`:** **Purgar el 100% de los documentos locales** para no envenenar el contexto, reescribir la consulta, consultar `ExternalFallbackProtocol` y refinar solo las tiras externas.
4. **`"ambiguous"`:** Combinar tiras refinadas locales (`score >= lower_threshold`) + búsqueda externa reescrita.

## Ejecución de pruebas
```bash
uv run pytest week_06_agentic_graph_rag/ps_123_corrective_rag_crag/test_solution.py -v
```
