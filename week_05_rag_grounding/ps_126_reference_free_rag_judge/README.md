# #126 — Judge a RAG Answer Without an Answer Key *(Tríada RAG)*

- **Semana:** `week_05_rag_grounding` (Semana 5: RAG Base, Grounding y Abstención)
- **Modo:** `implement` | **Stack:** `stdlib` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_04_reference_free_rag_eval`](../lectures/session_04_reference_free_rag_eval/slides_and_whiteboard.md)

## Objetivo
Construir un **juez de calidad RAG sin respuesta de referencia (*reference-free RAG Triad*)** que evalúe tres ejes ortogonales:
1. **Context Relevance (`CR`):** proporción de chunks recuperados que realmente aportan evidencia útil para la consulta (detectando *Context Bloat*).
2. **Groundedness (`GR`):** descomposición atómica oración por oración verificando soporte exclusivo en el contexto $C$ (penalizando fugas paramétricas aunque el hecho sea verdadero en el mundo real, pero premiando con `GR=1.0` la abstención honesta cuando $C$ no contiene la respuesta).
3. **Answer Relevance (`AR`):** grado en que la respuesta realmente contesta la pregunta formulada (detectando respuestas fieles al contexto pero inútiles o desfasadas temporalmente).

Finalmente, **agregar los 3 ejes sin promedio aritmético ingenuo**: aplicar un *veto gate* estricto si `GR` cae bajo umbral y combinar por media armónica / ponderada.

## Contrato Técnico
En [`starter.py`](./starter.py) debes completar `evaluate_rag_triad(query, retrieved_chunks, answer, judge, *, ...)` utilizando `TriadJudgeProtocol`.

## Ejecución de pruebas
```bash
uv run pytest week_05_rag_grounding/ps_126_reference_free_rag_judge/test_solution.py -v
```
