# `#37` — Rerank the Retrieved Chunks (`ps_037_rerank_retrieved_chunks`)

- **Semana:** `week_04_advanced_retrieval` · **Modo:** `implement` · **Stack:** `live` *(live+mock)* · **Dificultad:** `medium`

## Objetivo (En 2 líneas)
Construir un pipeline de recuperación en dos etapas (`Retrieve Top-M -> Rerank Top-K`) con presupuesto de candidatos, preservación de metadatos de procedencia y deduplicación opcional por documento padre.

## ¿Qué se rompe en producción sin esto?
Un recuperador de primera etapa (*bi-encoder* o BM25) devuelve 50 candidatos baratos donde el documento correcto quedó en la posición #18, o donde 4 chunks casi idénticos del mismo PDF monopolizan el Top-5 desplazando evidencia crítica de otros archivos.

```text
  Query ──► First-Stage (Top-50 barato)
                 │ (recorta a max_candidates)
                 ▼
            Reranker (modelo fino)
                 │ (ordena por relevance_score, dedup doc_id opcional)
                 ▼
            Top-K limpio + Provenance intacta
```

## Contrato de Funciones (`starter.py`)
- `RetrievedChunk` (`dataclass`): `chunk_id`, `doc_id`, `text`, `initial_score`, `metadata`.
- `RerankedChunk` (`dataclass`): `chunk_id`, `doc_id`, `text`, `initial_score`, `rerank_score`, `final_rank`, `metadata`.
- `ChunkRerankerProtocol` (`Protocol`): `score_pairs(query, texts) -> Sequence[float]`.
- `rerank_chunks(query, candidates, reranker, *, top_k=5, max_candidates=25, deduplicate_by_doc=False) -> list[RerankedChunk]`

## Casos Borde que tu Código Debe Resistir
- `score_pairs` devuelve cantidad distinta de scores o valores no finitos (`NaN`/`inf`) -> `ValueError`.
- `deduplicate_by_doc=True` debe conservar el chunk de mayor `rerank_score` por cada `doc_id`.
- `candidates` vacío o `top_k == 0` -> retorna `[]` sin llamar innecesariamente al reranker.

## Cómo Probar tu Solución

```bash
uv run pytest week_04_advanced_retrieval/ps_037_rerank_retrieved_chunks/test_solution.py -v -m "not live"
CS480_TEST_SOLUTION=1 uv run pytest week_04_advanced_retrieval/ps_037_rerank_retrieved_chunks/test_solution.py -v -m "not live"
```
