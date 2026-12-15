# `#72` — Search by Meaning, Not by Words (`ps_072_semantic_vs_lexical_search`)

- **Semana:** `week_04_advanced_retrieval` · **Modo:** `implement` · **Stack:** `live` *(live+mock)* · **Dificultad:** `medium`

## Objetivo (En 2 líneas)
Implementar y comparar un recuperador **léxico (BM25/TF-IDF)** frente a un recuperador **semántico denso** (`Embedder` + similitud coseno en `numpy`) y fusionarlos con RRF para capturar tanto sinónimos conceptuales como códigos exactos.

## ¿Qué se rompe en producción sin esto?
- **Solo búsqueda léxica (BM25):** el usuario pregunta *"¿cómo evito que el agente entre en bucle infinito?"* y tu manual dice *"Mitigación de ciclos de ejecución y límites de iteración"* -> 0 coincidencias de palabras exactas (`Recall = 0`).
- **Solo búsqueda semántica (Embeddings):** el usuario busca `"ERR_QUOTA_429"` o `"RFC-9110"` y los vectores devuelven documentos genéricos sobre *"errores HTTP"* dejando el código exacto enterrado.

```text
  Query: "bucle infinito" ──► [Lexical BM25]  ──► ❌ 0 hits (sin palabras exactas)
                          └──► [Dense Cosine]  ──► ✅ "ciclos de ejecución"

  Query: "ERR_QUOTA_429"  ──► [Lexical BM25]  ──► ✅ match exacto de token
                          └──► [Dense Cosine]  ──► ⚠️ diluye ID técnico en contexto
                                      │
                                      ▼
                            [Hybrid RRF (k=60)] ──► ✅ ambos casos en Top-K
```

## Contrato de Funciones (`starter.py`)
- `CorpusDocument` (`dataclass`): `doc_id`, `title`, `content`.
- `SearchResult` (`dataclass`): `doc_id`, `score`, `rank`, `mode`.
- `EmbedderProtocol` (`Protocol`): `embed_documents(texts)` y `embed_query(query)`.
- `lexical_search(query, docs, *, top_k=5) -> list[SearchResult]`
- `semantic_search(query, docs, embedder, *, top_k=5) -> list[SearchResult]`
- `hybrid_search(query, docs, embedder, *, top_k=5, rrf_k=60) -> list[SearchResult]`
- `compare_lexical_vs_semantic(query, docs, embedder, *, top_k=3) -> dict[str, list[str]]`

## Casos Borde que tu Código Debe Resistir
- Corpus vacío o `top_k == 0` -> retorna `[]` (si `top_k < 0` o `bool`, lanza `ValueError`).
- Vectores con norma cero devueltos por un embedder -> coseno `0.0` sin `NaN`.
- Empates de score -> desempate determinista por `doc_id` ascendente.

## Cómo Probar tu Solución

```bash
uv run pytest week_04_advanced_retrieval/ps_072_semantic_vs_lexical_search/test_solution.py -v -m "not live"
CS480_TEST_SOLUTION=1 uv run pytest week_04_advanced_retrieval/ps_072_semantic_vs_lexical_search/test_solution.py -v -m "not live"
```
