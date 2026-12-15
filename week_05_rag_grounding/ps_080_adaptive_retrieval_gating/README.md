# #80 — Know When Not to Retrieve *(Self-RAG Adaptive Gating)*

- **Semana:** `week_05_rag_grounding` (Semana 5: RAG Base, Grounding y Abstención)
- **Modo:** `implement` | **Stack:** `live` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_02_abstention_and_self_rag`](../lectures/session_02_abstention_and_self_rag/slides_and_whiteboard.md)

## Objetivo
Implementar el **gate adaptativo de recuperación de Self-RAG** (Asai et al., 2023 — Paper 03, Sección 3.2 y Figura 3c): decidir cuándo consultar el índice externo (`Retrieve=yes`) y cuándo responder directo sin búsqueda (`Retrieve=no`), calibrar el umbral $\delta$ según si el modo exige citas obligatorias ($\delta = 0$ como ALCE/ASQA en Paper 03 §4.3) y analizar la curva costo-precisión distinguiendo consultas generales frente a entidades de cola larga (*PopQA*, `<100` vistas/mes).

## Contrato Técnico
En [`starter.py`](./starter.py) debes completar:
1. `compute_retrieve_probability(logit_yes: float, logit_no: float) -> float`: softmax estable de 2 clases $p(\text{Retrieve}=\text{yes}) = \frac{1}{1 + e^{-(\ell_{\text{yes}} - \ell_{\text{no}})}}$ sin desbordamiento numérico.
2. `decide_retrieval(...)`:
   - Si `require_citations=True`, el umbral efectivo baja a `0.0` (como ALCE en Paper 03 §4.3).
   - De lo contrario compara `p_yes > delta`.
   - Devuelve `GateDecision` con `should_retrieve`, `p_retrieve_yes`, `effective_delta` y `route` (`"retrieve"` vs `"direct_generation"`).
3. `evaluate_threshold_sweep(samples, deltas)`: calcula tasa de recuperación, exactitud global y exactitud en entidades raras (`is_rare_entity=True`) por cada $\delta$.
4. `select_best_threshold(sweep, *, min_overall_accuracy, min_rare_accuracy)`: elige el $\delta$ más alto (menor costo de búsqueda) que respete ambos pisos de exactitud, evitando el colapso silencioso de entidades raras visto en la Figura 3c de Paper 03.

## Ejecución de pruebas
```bash
uv run pytest week_05_rag_grounding/ps_080_adaptive_retrieval_gating/test_solution.py -v -m "not live"
```
