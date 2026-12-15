# `alg_02` — Ventana Deslizante y Dos Punteros (`alg_02_sliding_window_and_two_pointers`)

- **Semana:** `week_00b_algorithms_dsa` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Aplicar el patrón de **ventana deslizante** (*Sliding Window*) para fragmentar tokens con solapamiento sin duplicar colas redundantes, y el patrón de **dos punteros** en $O(N)$ para hallar el subarreglo contiguo más largo dentro de un presupuesto de tokens.

## ¿Qué se rompe en producción sin esto?
En ingesta RAG, si olvidas validar `overlap < window_size`, el paso `stride = window_size - overlap` cae en `<= 0` y congela el servidor en un bucle infinito hasta agotar la memoria. Por otro lado, buscar ventanas válidas dentro de un presupuesto usando fuerza bruta $O(N^2)$ dispara la latencia cuando los historiales crecen a miles de mensajes.

```text
  1. chunk_tokens_with_overlap(["t0","t1","t2","t3","t4"], window_size=3, overlap=1)
     stride = 3 - 1 = 2
     [t0, t1, t2]          ──▶ cubre hasta índice 2
           [t2, t3, t4]    ──▶ cubre hasta el final (t4): STOP (no emite [t4] redundante)

  2. longest_subarray_within_budget(costs=[10, 2, 2, 1, 5], max_budget=5)
              L        R
     [10,     2, 2, 1,   5]   sum([2, 2, 1]) = 5 <= 5  ──▶  (1, 4)  (costs[1:4])
```

## Contrato de Funciones (`starter.py`)

1. `chunk_tokens_with_overlap(tokens: Sequence[str], window_size: int, overlap: int = 0) -> list[list[str]]`
   - Valida que `window_size >= 1` y `0 <= overlap < window_size` (rechaza booleanos); si no se cumple, lanza `ValueError`.
   - Si `tokens` está vacío, retorna `[]`.
   - Avanza en pasos de `stride = window_size - overlap`, emitiendo cada ventana como `list[str]`.
   - Detiene el recorrido en cuanto la ventana actual alcanza o supera `len(tokens)` (`start + window_size >= len(tokens)`), evitando emitir un fragmento final estrictamente contenido en el anterior.

2. `longest_subarray_within_budget(costs: Sequence[int], max_budget: int) -> tuple[int, int] | None`
   - Valida que `max_budget >= 0` y que todos los costos en `costs` sean enteros `>= 0` (si hay valores negativos o booleanos, lanza `ValueError`).
   - Usa dos punteros (`left`, `right`) en tiempo $O(N)$ y espacio $O(1)$ para retornar la tupla semiabierta `(start, end)` tal que `costs[start:end]` es el subarreglo contiguo no vacío de **mayor longitud** con `sum(costs[start:end]) <= max_budget`.
   - En caso de empate en longitud máxima, retorna el rango más a la izquierda (`start` menor).
   - Si `costs` está vacío o ningún elemento individual cabe en `max_budget`, retorna `None`.

## Casos Borde que tu Código Debe Resistir
- `overlap == window_size`, `overlap > window_size`, `overlap < 0` o `window_size <= 0` -> `ValueError`.
- Secuencia más corta que `window_size` (ej. 2 tokens con `window_size=5`) -> retorna un único chunk `[tokens]`.
- Exactitud de parada en el borde: `tokens=["a","b","c","d","e"]`, `window_size=4`, `overlap=2` -> `[["a","b","c","d"], ["c","d","e"]]` (sin `["e"]` redundante).
- Costos en cero (`[0, 0, 10]`, `max_budget=0`) -> `(0, 2)` (el cero sí cabe en presupuesto cero).
- Ningún elemento cabe (`[12, 15]`, `max_budget=5`) o lista vacía -> `None`.

## Cómo Probar tu Solución

```bash
uv run pytest week_00b_algorithms_dsa/alg_02_sliding_window_and_two_pointers/test_solution.py -v
```
