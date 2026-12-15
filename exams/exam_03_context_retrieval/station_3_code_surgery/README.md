# Estación 3 — Cirugía de Código (15 min)

- **Prueba:** `exam_03_context_retrieval` (Semanas 2 + 3)
- **Archivo a reparar:** [`starter.py`](./starter.py)
- **Suite de verificación:** [`test_surgery.py`](./test_surgery.py)

## Objetivo (En 2 líneas)
Reparar la función crítica `fuse_and_pack_context(...)` en `starter.py` para fusionar listas rankeadas con **RRF (`k=60`, 1-based)**, deduplicar por `doc_id` bajo un `token_budget` estricto y empaquetar los chunks seleccionados en orden anti-*Lost in the Middle* (`[1, 3, 5, ..., 6, 4, 2]`).

## Contexto del Incidente
Un pipeline RAG híbrido (BM25 + búsqueda densa) arma el bloque de contexto final antes de llamar al LLM. La implementación heredada en `starter.py` aprueba pruebas triviales de 0–2 documentos alineados, pero en producción **mezcla scores crudos de escalas incompatibles, infla RRF con chunks repetidos dentro de una misma lista, desperdicia el presupuesto de tokens con múltiples chunks del mismo `doc_id`, aborta el empaquetado con `break` al ver un chunk grande y deja evidencia clave en el centro del contexto**.

## Contrato de `fuse_and_pack_context`

1. **Validación estricta e iterables de un solo uso:** Si `token_budget < 0`, `rrf_k <= 0` o `max_chunks_per_doc <= 0`, lanza `ValueError`. Acepta iterables/generadores de un solo uso tanto en `ranked_lists` como en cada lista interna, sin mutar entradas. Si `token_budget == 0` o no hay chunks, retorna `[]`.
2. **Fusión RRF 1-based con deduplicación intra-lista:** Cada lista interna viene ordenada del mejor (rango `1`) al peor candidato. Si un `chunk_id` aparece más de una vez dentro de la **misma** lista, solo cuenta su **primera aparición** (menor rango). Suma `1.0 / (rrf_k + rank)` sobre todas las listas donde aparece (ignorando `chunk.score` crudo) y ordena de forma determinista por `(-rrf_score, chunk.doc_id, chunk.chunk_id)`.
3. **Diversidad por `doc_id` y empaquetado greedy bajo `token_budget`:** Recorriendo los candidatos ordenados por RRF descendente:
   - Omite cualquier chunk cuyo `doc_id` ya haya alcanzado `max_chunks_per_doc` chunks **seleccionados** (`continue`).
   - Si `used_tokens + chunk.token_count > token_budget`, **omite ese chunk (`continue`, nunca `break`)** para permitir que chunks posteriores más compactos aprovechen el presupuesto restante.
4. **Ordenamiento anti-*Lost in the Middle* (Paper 01):** Reordena la lista seleccionada `[c1, c2, c3, c4, c5, c6]` colocando los índices pares (`0, 2, 4...`) al inicio en orden ascendente y los impares (`1, 3, 5...`) al final en orden invertido: `[c1, c3, c5, c6, c4, c2]`.

## Ejemplo Rápido

```text
Seleccionados por RRF dentro de token_budget (de mejor a peor): [c1, c2, c3, c4, c5]
Salida anti-Lost in the Middle:
  [c1, c3, c5, c4, c2]
   ▲           ▲   ▲
   └─ Primacy  │   └─ Recency (2.º mejor al final)
               └─ Peor chunk elegido en el centro
```

## Cómo Probar tu Cirugía

```bash
uv run pytest exams/exam_03_context_retrieval/station_3_code_surgery/test_surgery.py -v
```
