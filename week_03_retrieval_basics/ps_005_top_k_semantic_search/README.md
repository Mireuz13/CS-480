# `#05` — Build Top-K Semantic Search (`ps_005_top_k_semantic_search`)

- **Semana:** `week_03_retrieval_basics` · **Modo:** `implement` · **Stack:** `numpy` · **Dificultad:** `easy`

## Objetivo (En 2 líneas)
Construir un buscador semántico Top-K vectorizado (`top_k_search` y `SemanticIndex`) con similitud coseno en NumPy, filtro opcional `min_score` y desempate determinista por `doc_id` ascendente. Soportar reemplazo en caliente (*hot-swap*) del índice y resistir `k <= 0`, `k > N`, corpus vacío y vectores de norma cero.

## ¿Qué se rompe en producción sin esto?
En **RAG (Lewis et al., 2020)**, el índice no paramétrico (DPR + FAISS) recupera los `top-k` documentos que condicionan al generador y se actualiza mediante *hot-swapping* (e.g., cambiar el índice de Wikipedia 2016 a 2018 sin reentrenar pesos). En producción, un Top-K ingenuo falla por tres causas silenciosas:

```text
1) doc_vectors con vector nulo [0,0,...] ─► score = NaN ─► np.argsort pone NaN como Top-1! 💥
2) Empate exacto de score entre "doc_b" y "doc_a"      ─► orden depende del orden de inserción 💥
3) k <= 0 o k > N o corpus vacío                       ─► IndexError o slice inesperado 💥
```

## Contrato de Funciones y Clases (`starter.py`)

1. `@dataclass(frozen=True, slots=True) class SearchResult`
   - `doc_id: str`, `score: float`, `rank: int` (1-indexed: `1, 2, ...`).

2. `top_k_search(query_vec, doc_vectors, doc_ids, k=5, min_score=None) -> list[SearchResult]`
   - Calcula la similitud coseno vectorizada de `query_vec` `(D,)` contra `doc_vectors` `(N, D)`.
   - Vectores de norma cero producen `score = 0.0` (sin `NaN` ni advertencias).
   - Si `min_score is not None`, descarta resultados con `score < min_score`.
   - Ordena descendentemente por `score` y desempata determinísticamente por `doc_id` ascendente (`(-score, doc_id)`).
   - Retorna `[]` si `k <= 0` o el corpus está vacío (`N == 0`); si `k > N`, retorna todos los resultados que pasen `min_score`.
   - Lanza `ValueError` ante dimensiones incompatibles, `len(doc_ids) != N`, `doc_ids` duplicados o valores no finitos.

3. `class SemanticIndex`
   - `__init__(self, dimension: int | None = None) -> None`
   - `add(self, doc_ids: Sequence[str], vectors: npt.ArrayLike) -> None`: agrega documentos e indexa sus vectores L2-normalizados (preservando `0.0` en vectores nulos).
   - `clear(self) -> None`: limpia el índice para permitir *hot-swap* sin reconstruir el objeto.
   - `search(self, query_vec: npt.ArrayLike, k: int = 5, min_score: float | None = None) -> list[SearchResult]`: consulta por producto punto sobre vectores unitarios (`MIPS == cosine`).
   - `__len__(self) -> int`: cantidad de documentos indexados.

## Casos Borde que tu Código Debe Resistir
- `k <= 0` (`k=0`, `k=-3`) y `k > len(doc_ids)`: deben devolver `[]` y todos los válidos respectivamente, sin error.
- Corpus vacío (`doc_ids=[]` y `doc_vectors=np.empty((0, D))` o `[]`): retorna `[]` tras validar `query_vec`.
- Empates de similitud (`score` idéntico): `"doc_a"` siempre precede a `"doc_b"` sin importar el orden en `doc_ids`.
- Vectores de norma cero en query o documentos: `score == 0.0`, respetando `min_score` (ej. `min_score=0.1` los filtra, `min_score=0.0` los conserva).

## Cómo Probar tu Solución

```bash
uv run pytest week_03_retrieval_basics/ps_005_top_k_semantic_search/test_solution.py -v
```
