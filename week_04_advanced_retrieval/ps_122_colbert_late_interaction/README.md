# #122 — Late Interaction: Score Every Token *(ColBERT)*

- **Semana:** `week_04_advanced_retrieval` (Semana 4: Búsqueda Semántica Avanzada y Late Interaction)
- **Modo:** `implement` | **Stack:** `stdlib` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_04_colbert_late_interaction`](../lectures/session_04_colbert_late_interaction/slides_and_whiteboard.md)

## Objetivo
Implementar el operador **MaxSim** de **ColBERT** (Khattab & Zaharia, 2020) en Python puro (`stdlib`): mantener matrices de embeddings por token tanto para la consulta (`Q`) como para cada documento (`D`), normalizar L2 cada vector de token de forma independiente respetando máscaras `<pad>`, y calcular la suma sobre los tokens válidos de la consulta del máximo coseno alcanzado frente a cualquier token válido del documento.

## Ecuación Exacta
$$\text{MaxSim}(Q, D) = \sum_{i \in V_Q} \max_{j \in V_D} \cos(\hat{q}_i, \hat{d}_j)$$

## Contrato Técnico
En [`starter.py`](./starter.py) debes completar:
1. `normalize_token_matrix(vectors, mask=None)`: normaliza L2 cada fila activa (si `mask[idx]` es `False`, descarta el token `<pad>`; si un token activo tiene norma `0`, conserva vector nulo sin `ZeroDivisionError`), validando consistencia de dimensión.
2. `maxsim_score(query_tokens, doc_tokens, *, query_mask=None, doc_mask=None)`: devuelve `(total_score, per_query_max_sims, best_doc_indices)` siguiendo estrictamente $\sum_i \max_j \cos(\hat{q}_i, \hat{d}_j)$ (nunca `mean_j` y nunca sumando sobre los tokens del documento). Si no quedan tokens válidos en la consulta o en el documento, devuelve `(0.0, (), ())` sin lanzar `ValueError`.
3. `rank_colbert(query_tokens, documents, *, query_mask=None, top_k=5)`: puntúa todos los documentos de forma explicable y devuelve los `top_k` ordenados por `(-score, doc_id)`.

## Reglas de Casos Borde
- `top_k < 0` o `bool`, longitudes de máscara distintas a las secuencias de tokens, o dimensiones inconsistentes entre tokens deben lanzar `ValueError`.
- Tokens `<pad>` contaminados (por ejemplo, con valores enormes o copia exacta de la query) **jamás** deben participar en `max_j` cuando su máscara sea `False`.

## Ejecución de pruebas
```bash
uv run pytest week_04_advanced_retrieval/ps_122_colbert_late_interaction/test_solution.py -v
```
