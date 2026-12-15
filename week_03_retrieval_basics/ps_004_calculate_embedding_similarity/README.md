# `#04` — Calculate Embedding Similarity (`ps_004_calculate_embedding_similarity`)

- **Semana:** `week_03_retrieval_basics` · **Modo:** `implement` · **Stack:** `numpy` · **Dificultad:** `easy`

## Objetivo (En 2 líneas)
Implementar `dot_product`, `cosine_similarity` y `pairwise_cosine_matrix` vectorizados con NumPy para comparar embeddings de consulta y documentos. Proteger el cálculo frente a vectores de norma cero (retornando `0.0` sin `NaN`) y validar dimensiones incompatibles lanzando `ValueError`.

## ¿Qué se rompe en producción sin esto?
En el paper fundador de **RAG (Lewis et al., 2020)**, el retriever DPR calcula *Maximum Inner Product Search* (`d(z)^T q(x)`). Si usas producto punto sobre embeddings **sin normalizar** o dejas pasar vectores nulos sin protección:

```text
query = [1.0, 0.0]
  doc_largo = [10.0, 10.0]  (ángulo 45°) ──► dot = 10.0  | cosine = 0.707
  doc_exact = [ 2.0,  0.0]  (ángulo  0°) ──► dot =  2.0  | cosine = 1.000 ✅
  doc_vacio = [ 0.0,  0.0]  (norma  0.0) ──► 0 / 0 = NaN 💥 (rompe np.argmax / ordenamiento)
```

Solo cuando los vectores están normalizados L2 (norma `1.0`) coincide el producto punto con la similitud coseno; y todo vector de norma cero debe devolver `0.0` sin emitir `RuntimeWarning` ni `NaN`.

## Contrato de Funciones (`starter.py`)

1. `dot_product(a: npt.ArrayLike, b: npt.ArrayLike) -> float`
   - Valida que `a` y `b` sean vectores 1D no vacíos, de igual longitud y con valores finitos (`ValueError` en caso contrario).
   - Retorna el producto escalar como `float`.

2. `cosine_similarity(a: npt.ArrayLike, b: npt.ArrayLike) -> float`
   - Valida las mismas invariantes 1D no vacías y finitas (`ValueError`).
   - Si `||a||_2 == 0` o `||b||_2 == 0`, retorna `0.0` sin dividir por cero ni generar `NaN`.
   - En otro caso retorna `clip(dot(a, b) / (||a||_2 * ||b||_2), -1.0, 1.0)`.

3. `pairwise_cosine_matrix(queries: npt.ArrayLike, documents: npt.ArrayLike) -> npt.NDArray[np.float64]`
   - Recibe matrices 2D `queries` de forma `(Q, D)` y `documents` de forma `(N, D)` con `D > 0` y valores finitos (`ValueError` si difieren en `D`, no son 2D o contienen `NaN`/`Inf`).
   - Calcula **de forma 100% vectorizada** (sin bucles Python) la matriz `(Q, N)` de similitud coseno en `np.float64`, retornando `0.0` donde cualquier fila tenga norma cero.

## Casos Borde que tu Código Debe Resistir
- Vector nulo (`[0.0, 0.0, 0.0]`) en `a`, en `b`, o filas nulas dentro de `queries`/`documents` sin `NaN` ni `RuntimeWarning`.
- Vectores paralelos que por precisión flotante arrojan `1.0000000000000002`: deben acotarse a `[-1.0, 1.0]`.
- Lotes vacíos `(0, D)` o `(Q, 0)` con `D > 0`: deben retornar arreglo vacío `(0, N)` o `(Q, 0)` sin fallar.
- Dimensiones incompatibles (`len(a) != len(b)` o `queries.shape[1] != documents.shape[1]`), rangos incorrectos (1D donde se espera 2D o viceversa) y valores `NaN`/`Inf`: todos deben lanzar `ValueError`.

## Cómo Probar tu Solución

```bash
uv run pytest week_03_retrieval_basics/ps_004_calculate_embedding_similarity/test_solution.py -v
```
