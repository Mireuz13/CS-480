# `w00_10` — Similitud Coseno Vectorizada con NumPy (`w00_10_cosine_similarity_numpy`)

- **Semana:** `week_00c_stack_warmup` · **Modo:** `implement` · **Stack:** `numpy` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Calcular la similitud coseno entre 1 vector *query* `(D,)` y una matriz de `N` documentos `(N, D)` de forma 100% vectorizada con NumPy (sin bucles `for`), manejando vectores de norma cero sin `NaN` ni `ZeroDivisionError` y devolviendo el ranking `top_k`.

## ¿Qué se rompe en producción sin esto?
En un motor RAG con miles de *chunks*, iterar con `for doc in docs:` en Python puro multiplica la latencia por 50x–100x. Además, si un embedding corrupto o un texto vacío llega como vector nulo `[0.0, 0.0, ...]`, una división ingenua `dots / (doc_norms * q_norm)` produce `nan` y `nan` destruye el ordenamiento de `argsort` en el `top_k`.

```text
  query: (D,)          documents: (N, D)
      │                      │
      ├── dots = docs @ q ───┴──▶ shape (N,)
      ├── norms = ||docs||_2 * ||q||_2
      └── np.divide(dots, denom, out=zeros, where=denom > 0)
                                    │
                                    ▼
  scores: (N,) sin NaN  ──▶  top_k_cosine(..., k=3)  ──▶  [SearchMatch(index=42, score=0.98), ...]
```

## Contrato de Funciones y Clases (`starter.py`)

1. `SearchMatch` (`dataclass(frozen=True, slots=True)`):
   - `index: int` (índice de fila del documento en `documents`)
   - `score: float` (similitud coseno en `[-1.0, 1.0]`)

2. `cosine_similarities(query: npt.ArrayLike, documents: npt.ArrayLike) -> npt.NDArray[np.float64]`
   - Convierte `query` a `np.ndarray` (`float64`) de forma `(D,)` y `documents` a `(N, D)`.
   - Lanza `ValueError` si: `query.ndim != 1`, `query.size == 0`, `documents.ndim != 2`, `documents.shape[1] != query.shape[0]`, o existen valores no finitos (`NaN`/`Inf`).
   - Si `documents.shape[0] == 0`, retorna un arreglo vacío `float64` de forma `(0,)`.
   - Calcula **sin bucles `for` ni `while`** usando `@` / `np.dot` y `np.linalg.norm`.
   - Si la norma de `query` o de alguna fila de `documents` es `0.0`, su similitud resultante debe ser `0.0` (sin `NaN` ni `RuntimeWarning`).
   - Recorta errores numéricos al rango `[-1.0, 1.0]` con `np.clip`.

3. `top_k_cosine(query: npt.ArrayLike, documents: npt.ArrayLike, k: int = 5) -> list[SearchMatch]`
   - Valida `k >= 0` (`ValueError` si `k < 0`).
   - Calcula `cosine_similarities(query, documents)` y retorna los `min(k, N)` mejores `SearchMatch` ordenados de mayor a menor `score`.
   - En caso de empate exacto de `score`, desempata determinísticamente por **menor `index`** primero.

## Casos Borde que tu Código Debe Resistir
- Vector `query` nulo `[0.0, 0.0, 0.0]` o una fila nula intercalada en `documents`: cero `NaN` y cero `RuntimeWarning`.
- Matriz `documents` vacía de forma `(0, D)`, `k == 0`, y `k > N`.
- Vectores con magnitudes muy distintas (`[1, 0]` vs `[1000, 0]`), verificando invariancia a la escala (`score == 1.0`) y valores negativos (`-1.0`).
- Empates de similitud desempatados por menor `index` usando ordenamiento estable.

## Cómo Probar tu Solución

```bash
uv run pytest week_00c_stack_warmup/w00_10_cosine_similarity_numpy/test_solution.py -v
```
