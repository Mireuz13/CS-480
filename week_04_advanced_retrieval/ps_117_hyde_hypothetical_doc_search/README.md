# #117 — Search With the Answer You Hope to Find *(HyDE)*

- **Semana:** `week_04_advanced_retrieval` (Semana 4: Búsqueda Semántica Avanzada y Late Interaction)
- **Modo:** `implement` | **Stack:** `stdlib` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_03_hyde_hypothetical_documents`](../lectures/session_03_hyde_hypothetical_documents/slides_and_whiteboard.md)

## Objetivo
Implementar **HyDE (Hypothetical Document Embeddings)**: en lugar de buscar solo con el embedding de una pregunta corta del usuario (*asymmetric query-to-passage gap*), el sistema solicita a un generador **borradores hipotéticos** de respuesta, promedia sus embeddings con el embedding de la consulta original (ancla contra alucinaciones de entidades raras), **re-normaliza L2** el vector resultante y consulta el índice vectorial real **sin filtrar jamás** el documento hipotético hacia los resultados devueltos.

## Contrato Técnico
En [`starter.py`](./starter.py) debes completar:
1. `l2_normalize(vector: Sequence[float]) -> list[float]`: normalización L2 segura (si la norma es `0`, devuelve un vector de ceros de la misma longitud en lugar de dividir por cero).
2. `cosine_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> float`: similitud coseno en `[-1.0, 1.0]` con validación de dimensiones idénticas y protección ante norma cero.
3. `build_hyde_query_vector(...)`: genera los borradores hipotéticos con el protocolo `HypotheticalDocGenerator`, incrusta la consulta y los borradores no vacíos con `TextEmbedder`, mezcla el vector unitario de la consulta con peso `query_weight` y el centroide unitario de los borradores con peso `1 - query_weight`, y **re-normaliza L2** el vector combinado. Si no hay borradores válidos (lista vacía, solo espacios o norma cero), aplica fallback limpio al vector unitario de la consulta.
4. `hyde_search(...)`: ejecuta búsqueda top-$k$ sobre `corpus` (solo documentos reales) ordenando por `(-score, doc_id)` y devolviendo `HyDESearchResult` con `used_fallback` y los borradores en campo de auditoría separado (nunca dentro de `hits`).

## Reglas de Casos Borde
- `query` vacía o en blanco, `top_k < 0` (`bool` incluido), `num_hypothetical_docs < 0`, o `query_weight` fuera de `[0.0, 1.0]` deben lanzar `ValueError`.
- Vectores con dimensiones inconsistentes respecto a la consulta deben lanzar `ValueError`.
- Si el vector de la consulta original tiene norma cero, debe lanzar `ValueError` porque no existe dirección de ancla válida.

## Ejecución de pruebas
```bash
uv run pytest week_04_advanced_retrieval/ps_117_hyde_hypothetical_doc_search/test_solution.py -v
```
