# `#40` — Build BM25 From Scratch (`ps_040_build_bm25_from_scratch`)

- **Semana:** `week_03_retrieval_basics` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `medium`

## Objetivo (En 2 líneas)
Implementar un motor de búsqueda léxica **Okapi BM25** (`BM25Index`) desde cero en `stdlib`, con tokenización normalizada, saturación de frecuencia `TF`, normalización por longitud de documento (`dl / avgdl`) e IDF estabilizado de Robertson–Sparck Jones. Resistir corpus vacío, documentos de longitud cero y términos fuera de vocabulario (OOV).

## ¿Qué se rompe en producción sin esto?
En el **Paper 02 (RAG, Lewis et al., 2020)**, las ablaciones de la Tabla 6 demuestran que en claims centrados en entidades exactas como **FEVER**, **RAG-BM25 supera a RAG denso** (`75.1%` vs `74.5%`). Los embeddings densos difuminan códigos literales (`ERR_AUTH_409` vs `ERR_AUTH_401`), mientras que un conteo ingenuo de TF sin BM25 falla así:

```text
1) Sin saturación TF (k1):  un log gigante que repite "timeout" 80 veces gana el Top-1 💥
2) Sin ajuste de longitud b: documentos largos siempre vencen a runbooks concisos 💥
3) IDF clásico sin "+ 1":   ln((N - df + 0.5)/(df + 0.5)) < 0 cuando df > N/2 💥
```

Fórmula exacta:
$$\text{score}(D, Q) = \sum_{t \in Q} \text{IDF}(t) \cdot \frac{tf \cdot (k_1 + 1)}{tf + k_1 \cdot \left(1 - b + b \cdot \frac{dl}{\text{avgdl}}\right)}, \qquad \text{IDF}(t) = \ln\!\left(1 + \frac{N - df(t) + 0.5}{df(t) + 0.5}\right)$$

## Contrato de Funciones y Clases (`starter.py`)

1. `tokenize(text: str) -> list[str]`
   - Convierte a minúsculas y extrae tokens alfanuméricos/guion bajo (`\w+`), eliminando puntuación.

2. `@dataclass(frozen=True, slots=True) class BM25Result`
   - `doc_id: str`, `score: float`, `rank: int` (1-indexed).

3. `class BM25Index`
   - `__init__(self, k1: float = 1.5, b: float = 0.75) -> None`: valida `k1 >= 0` y `0 <= b <= 1`.
   - `fit(self, documents: Sequence[tuple[str, str]] | Mapping[str, str]) -> BM25Index`: indexa pares `(doc_id, text)` validando unicidad y precalculando `df`, `dl`, `avgdl` e `IDF` estabilizado.
   - `idf(self, term: str) -> float`: retorna el IDF del término normalizado (o `0.0` si es OOV o el corpus está vacío).
   - `score(self, doc_id: str, query: str) -> float`: calcula el puntaje BM25 exacto del documento frente a `query` (retornando `0.0` si `dl == 0`, `avgdl == 0` o `query` sin tokens coincidentes; `KeyError` si `doc_id` no existe).
   - `search(self, query: str, k: int = 5, *, include_zero_scores: bool = False) -> list[BM25Result]`: retorna Top-K ordenado descendentemente por `score` con desempate determinista por `doc_id` ascendente.

## Casos Borde que tu Código Debe Resistir
- Término frecuente en más de la mitad del corpus (ej. `N = 10, df = 8`): el IDF estabilizado con `ln(1 + ...)` **jamás** puede ser negativo.
- Documento vacío (`""` -> `dl == 0`) o corpus donde todos los documentos están vacíos (`avgdl == 0`): cero `ZeroDivisionError`, score seguro `0.0`.
- Corpus vacío (`[]` / `{}`) y términos OOV: `search()` retorna `[]` y `score()` retorna `0.0`.
- `k <= 0` y `k > N`, más empates exactos desempatados por `doc_id` ascendente.

## Cómo Probar tu Solución

```bash
uv run pytest week_03_retrieval_basics/ps_040_build_bm25_from_scratch/test_solution.py -v
```
