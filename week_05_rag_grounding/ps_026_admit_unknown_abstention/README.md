# #26 — Make the Model Admit It Doesn't Know

- **Semana:** `week_05_rag_grounding` (Semana 5: RAG Base, Grounding y Abstención)
- **Modo:** `implement` | **Stack:** `live` | **Dificultad:** `hard`
- **Cápsula asociada:** [`session_02_abstention_and_self_rag`](../lectures/session_02_abstention_and_self_rag/slides_and_whiteboard.md)

## Objetivo
Construir un **controlador de abstención calibrada inspirado en Self-RAG** (Asai et al., 2023 — Paper 03): distinguir cuándo una consulta **no requiere búsqueda externa** (`Retrieve=no`, por ejemplo redactar un haiku o traducir texto dado) frente a consultas dependientes de evidencia (`Retrieve=yes`) donde devolver `ISREL=irrelevant` o `ISSUP=no_support` (o `partially_supported` bajo restricción estricta) **obliga a abstenerse** en lugar de inventar desde los pesos paramétricos del LLM.

## Contrato Técnico
En [`starter.py`](./starter.py) debes completar:
1. `compute_segment_score(candidate, weights)`: implementa exactamente la Ecuación 3–4 de Self-RAG:
   $$f(y_t, d, \text{Critique}) = p_{\text{base}}(y_t) + w_{\text{rel}} \cdot s_{\text{rel}} + w_{\text{sup}} \cdot s_{\text{sup}} + w_{\text{use}} \cdot s_{\text{use}}$$
2. `filter_and_rank_candidates(candidates, weights, *, strict_support=True)`:
   - Rechaza explícitamente todo candidato con `isrel == "irrelevant"` o `issup == "no_support"`.
   - Si `strict_support=True`, rechaza también `issup == "partially_supported"`.
   - Ordena los sobrevivientes por `(-segment_score, doc_id)`.
3. `decide_with_abstention(query, retriever, critic, generator, *, delta=0.2, strict_support=True)`:
   - Evalúa `p_retrieve_yes = critic.retrieval_probability(query)`.
   - Si `p_retrieve_yes <= delta` (`Retrieve=no`): genera la respuesta directa sin consultar el retriever ni sobre-abstenerse (`retrieved_used=False`, `abstained=False`).
   - Si `p_retrieve_yes > delta` (`Retrieve=yes`): recupera pasajes; si la lista está vacía o ningún candidato sobrevive `filter_and_rank_candidates` (por ejemplo, trampa de entidad adyacente de Paper 03 Tabla 10 o solo respuestas sin soporte), **ejecuta abstención calibrada** (`abstained=True`) sin recurrir jamás a pesos paramétricos.

## Ejecución de pruebas
```bash
uv run pytest week_05_rag_grounding/ps_026_admit_unknown_abstention/test_solution.py -v -m "not live"
```
