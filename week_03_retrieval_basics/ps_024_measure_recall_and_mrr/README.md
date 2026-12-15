# `#24` — Measure Retrieval with Recall@k and MRR (`ps_024_measure_recall_and_mrr`)

- **Semana:** `week_03_retrieval_basics` · **Modo:** `implement` · **Stack:** `numpy` · **Dificultad:** `medium`

## Objetivo (En 2 líneas)
Implementar métricas científicas de evaluación de recuperación (`recall_at_k`, `reciprocal_rank`, `mrr` y `evaluate_retrieval`) con NumPy para comparar motores léxicos, densos e híbridos RRF. Manejar listas vacías, validar `k >= 1` y deduplicar `doc_id`s repetidos (chunks de un mismo documento) antes de cortar el Top-k.

## ¿Qué se rompe en producción sin esto?
Optimizar un retriever sin medir `Recall@k` y `MRR` juntos, o calcular mal el Top-k sobre chunks, produce diagnósticos falsos:

```text
1) Sin deduplicar chunks en top-k:
   retrieved = ["doc1", "doc1", "doc1", "doc2"], relevant = {"doc1", "doc2"}, k = 3
   ❌ Contando duplicados: Recall@3 = 3/2 = 1.50 (> 1.0!) o "doc2" queda fuera del corte!
   ✅ Deduplicado previo:  unique[:3] = ["doc1", "doc2"] ──► Recall@3 = 2/2 = 1.00 ✅

2) Solo Recall@10 = 1.00 con MRR = 0.35:
   El documento correcto llega enterrado en la posición #9-#10: por efecto Lost in the
   Middle (Paper 01) y truncamiento top-k en RAG (Paper 02), el LLM igual falla!

3) Query con relevant = set():
   0 / 0 = NaN o 1.0 artificial 💥 (debe rechazarse en consulta individual y excluirse del promedio).
```

## Contrato de Estructuras y Funciones (`starter.py`)

1. `@dataclass(frozen=True, slots=True) class RetrievalQueryResult`
   - `retrieved: Sequence[str]`
   - `relevant: AbstractSet[str]`

2. `@dataclass(frozen=True, slots=True) class RetrievalEvaluation`
   - `num_queries: int`, `evaluated_queries: int`, `skipped_empty_relevant: int`
   - `recall_at_k: dict[int, float]`, `mrr: float`, `mrr_at_k: dict[int, float]`

3. `deduplicate_doc_ids(doc_ids: Sequence[str]) -> list[str]`
   - Colapsa `doc_id`s repetidos preservando el orden de primera aparición.

4. `recall_at_k(retrieved: Sequence[str], relevant: AbstractSet[str], k: int) -> float`
   - Valida `k >= 1` y `len(relevant) > 0` (`ValueError` si no).
   - Deduplica `retrieved` preservando orden **antes** de recortar `[:k]`, y retorna `|unique_top_k ∩ relevant| / |relevant|`.

5. `reciprocal_rank(retrieved: Sequence[str], relevant: AbstractSet[str], k: int | None = None) -> float`
   - Valida `k >= 1` (si se especifica) y `len(relevant) > 0`.
   - Retorna `1.0 / rank` (1-based) del **primer** documento relevante en `unique_retrieved[:k]`, o `0.0` si no hay acierto.

6. `mrr(queries_results, k: int | None = None) -> float` y `evaluate_retrieval(queries_results, k_values=(1, 3, 5, 10)) -> RetrievalEvaluation`
   - Aceptan `RetrievalQueryResult` o tuplas `(retrieved, relevant)`.
   - Excluyen consultas con `relevant` vacío sin producir `NaN`/`ZeroDivisionError` y promedian con NumPy (`np.mean`).
   - Retornan `0.0` en todas las métricas si `queries_results` está vacío o todas las consultas tienen `relevant` vacío.

## Casos Borde que tu Código Debe Resistir
- Múltiples chunks del mismo documento en `retrieved[:k]`: nunca deben inflar `Recall@k` por encima de `1.0` ni expulsar al siguiente documento único del Top-k.
- Múltiples documentos relevantes dentro de `retrieved`: `RR` solo cuenta el **primer** acierto (`break`), nunca suma `1/r1 + 1/r2`.
- `k <= 0` (`0`, `-1`) o `k_values` vacío: deben lanzar `ValueError`.
- `queries_results = []`, `retrieved = []`, o consultas con `relevant = set()` dentro de un lote: cero `ZeroDivisionError` y cero `NaN`.

## Cómo Probar tu Solución

```bash
uv run pytest week_03_retrieval_basics/ps_024_measure_recall_and_mrr/test_solution.py -v
```
