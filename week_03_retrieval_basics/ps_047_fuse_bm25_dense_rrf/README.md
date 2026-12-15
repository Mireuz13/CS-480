# `#47` — Fuse BM25 and Dense Search With RRF (`ps_047_fuse_bm25_dense_rrf`)

- **Semana:** `week_03_retrieval_basics` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `medium`

## Objetivo (En 2 líneas)
Combinar múltiples listas de recuperación rankeadas (por ejemplo, léxica BM25 y densa por embeddings) mediante **Reciprocal Rank Fusion (RRF)**: $\text{score}(d) = \sum_r \frac{w_r}{k + \text{rank}_r(d)}$ con rango 1-based. Implementar deduplicación por lista, desempate determinista y contrastar por qué RRF supera a la suma cruda sin calibración.

## ¿Qué se rompe en producción sin esto?
Sumar puntajes crudos de motores distintos (`bm25 + cosine`) destruye la rama densa por incompatibilidad de escalas, y normalizar Min-Max falla ante empates (`max == min` -> `0/0`) o outliers extremos:

```text
Doc A (exacto + semántico):  BM25 = 12.0 (#2)  |  Coseno = 0.88 (#1)
Doc B (spam de término):     BM25 = 18.5 (#1)  |  Coseno = 0.20 (#3)

❌ Suma cruda (bm25 + cos):  Doc B = 18.70 > Doc A = 12.88   💥 ¡BM25 aplasta al coseno!
✅ RRF (1 / (60 + rank)):    Doc A = 1/62 + 1/61 = 0.03252 > Doc B = 1/61 + 1/63 = 0.03227 ✅
```

RRF ignora magnitudes arbitrarias, no requiere calibración por dominio, conserva documentos que solo aparecieron en una de las listas y premia el **consenso ordinal** en los primeros puestos.

## Contrato de Funciones y Clases (`starter.py`)

1. `@dataclass(frozen=True, slots=True) class FusedResult`
   - `doc_id: str`
   - `rrf_score: float`
   - `rank: int` (1-indexed)
   - `list_ranks: tuple[int | None, ...]` (posición 1-indexed en cada ranking tras deduplicar, o `None` si no apareció en esa lista)

2. `reciprocal_rank_fusion(rankings: Sequence[Sequence[str]], *, k: int = 60, weights: Sequence[float] | None = None, top_k: int | None = None) -> list[FusedResult]`
   - Fusiona `2+` (o `1+`) listas rankeadas de `doc_id`s aplicando $\sum_i \frac{w_i}{k + \text{rank}_i(d)}$ con `rank` **1-based**.
   - Deduplica cada lista de entrada preservando el orden de primera aparición (conserva el mejor rango y evita que chunks repetidos auto-inflen un documento).
   - Ordena por `(-rrf_score, doc_id)` ascendente para empates deterministas.
   - Valida `len(rankings) >= 1`, `k > 0`, pesos finitos `>= 0` con `len(weights) == len(rankings)`, y `top_k >= 0` si se indica.

3. `fuse_bm25_and_dense(bm25_results: Sequence[tuple[str, float]], dense_results: Sequence[tuple[str, float]], *, k: int = 60, bm25_weight: float = 1.0, dense_weight: float = 1.0, top_k: int | None = None) -> list[FusedResult]`
   - Colapsa posibles `doc_id` repetidos conservando su máximo score por motor, ordena por `(-score, doc_id)` y delega a `reciprocal_rank_fusion`.

4. `naive_raw_sum_fusion(bm25_scores: Sequence[tuple[str, float]], dense_scores: Sequence[tuple[str, float]], *, top_k: int | None = None) -> list[tuple[str, float]]`
   - Línea base ingenua (`bm25 + cosine`) incluida para demostrar empíricamente en tests por qué las escalas sin calibrar rompen el ranking frente a RRF.

## Casos Borde que tu Código Debe Resistir
- Documento presente solo en BM25 o solo en Denso: **no** debe descartarse; recibe `None` en `list_ranks` para la lista ausente y suma solo los rankings donde aparece.
- Duplicados dentro de la misma lista (ej. `["d1", "d1", "d2"]`): deduplicar conservando primer rango (`d1 -> #1`, `d2 -> #2`) antes de sumar RRF.
- Empates exactos de puntaje RRF (`d1` en `(1, 3)` y `d2` en `(3, 1)`): desempate determinista por `doc_id` ascendente.
- Listas vacías `[ [], [] ]` o `top_k == 0`: retornan `[]`.

## Cómo Probar tu Solución

```bash
uv run pytest week_03_retrieval_basics/ps_047_fuse_bm25_dense_rrf/test_solution.py -v
```
