# `alg_03` — Colas de Prioridad y Top-K en Streams (`alg_03_heaps_and_top_k`)

- **Semana:** `week_00b_algorithms_dsa` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Mantener los **K** documentos con mayor *score* de relevancia sobre un *stream* arbitrariamente largo en tiempo $O(N \log K)$ y memoria $O(K)$ usando un *min-heap* (`heapq`), con desempate determinista por `doc_id` ascendente.

## ¿Qué se rompe en producción sin esto?
Cuando tu *retriever* evalúa 500,000 fragmentos y haces `sorted(docs, key=..., reverse=True)[:k]`, materializas todo el *stream* en RAM y pagas $O(N \log N)$. Además, en Python un *min-heap* de tuplas `(score, doc_id)` desaloja por error al `doc_id` lexicográficamente **menor** durante empates porque `"a" < "b"` hace que `"a"` quede en la raíz del *min-heap*.

```text
  Stream de (doc_id, score) con k = 2:
    ("doc_c", 0.9) ─┐
    ("doc_a", 0.9) ─┼─▶ Min-Heap acotado (tamaño <= 2; raíz = PEOR del Top-K)
    ("doc_b", 0.9) ─┘     Raíz del heap = ("doc_b", 0.9)  [porque "b" > "a"]
                          Al llegar ("doc_c", 0.9): "c" es peor que "b" -> se descarta!
                          Resultado top(): [("doc_a", 0.9), ("doc_b", 0.9)]
```

## Contrato de API (`starter.py`)

1. `StreamingTopK(k: int)`
   - Valida que `k >= 0` (y no sea `bool`); de lo contrario lanza `ValueError`. Si `k == 0`, `push` no retiene elementos y `top()` retorna `[]`.
   - Propiedad `k -> int` y `__len__() -> int` (elementos actualmente retenidos en el heap, $\le k$).
   - `push(doc_id: str, score: float) -> None`:
     - Valida que `doc_id` no sea vacío, que `score` no sea `bool` y que `not math.isnan(score)` (si falla, lanza `ValueError`).
     - Mantiene un *min-heap* de tamaño máximo `k` en $O(\log K)$ donde la raíz es el candidato **más débil** del Top-K (menor `score`; ante empate de `score`, `doc_id` lexicográficamente **mayor**).
   - `top() -> list[tuple[str, float]]`:
     - Retorna una lista ordenada por `score` descendente y `doc_id` ascendente en $O(K \log K)$, sin destruir el estado interno del heap (se puede consultar múltiples veces).

2. `top_k_documents(stream: Iterable[tuple[str, float]], k: int) -> list[tuple[str, float]]`
   - Consume `stream` en una sola pasada ($O(N \log K)$ tiempo, $O(K)$ memoria) usando `StreamingTopK(k)` y retorna los Top-K ordenados por `(-score, doc_id)`.

## Casos Borde que tu Código Debe Resistir
- Empates de `score` con orden inverso de llegada (ej. llega `"doc_z"` primero y `"doc_a"` al último -> `"doc_a"` debe ganar el desempate).
- `stream` como generador de un solo uso (`(f"d{i}", s) for ...`), sin `len()` ni indexación.
- `k == 0` -> retorna `[]`; `k > N` -> retorna los $N$ elementos ordenados; `k < 0` -> `ValueError`.
- Scores negativos, iguales a `0.0` o `NaN` (`float("nan")` debe lanzar `ValueError`).
- Llamadas repetidas a `top()` antes y después de seguir haciendo `push()`.

## Cómo Probar tu Solución

```bash
uv run pytest week_00b_algorithms_dsa/alg_03_heaps_and_top_k/test_solution.py -v
```
