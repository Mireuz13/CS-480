# `alg_10` — LCS, Levenshtein y Parches Tolerantes a Drift (`alg_10_lcs_and_fuzzy_diff`)

- **Semana:** `week_00b_algorithms_dsa` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Implementar `lcs_length_and_sequence`, `levenshtein_distance` y `apply_fuzzy_patch` para calcular similitud de secuencias y aplicar parches de código tolerantes a pequeñas desviaciones (*drift*) sin corromper archivos ante ambigüedades.

## ¿Qué se rompe en producción sin esto?
Un agente de código que busca bloques de reemplazo por igualdad exacta falla cuando el archivo tiene 1 o 2 líneas con comentarios o espacios modificados (*drift*); por otro lado, un reemplazo difuso sin umbral máximo ni detección de empates aplica el parche en el lugar equivocado.

```text
  Archivo (lines):               target_block (con drift):
    0: "def retry(n):"             "def retry(attempts):"   <-- distancia 8
    1: "    return n + 1"          "    return attempts + 1"
    2: "def other(): pass"
                                        │
        apply_fuzzy_patch(..., max_distance=18)
                                        ▼
    Reemplaza únicamente la ventana única de distancia mínima (0:2)
```

## Contrato de Funciones (`starter.py`)

1. `lcs_length_and_sequence(a: Sequence[T], b: Sequence[T]) -> tuple[int, list[T]]`
   - Calcula la Subsecuencia Común Más Larga (*LCS*) entre dos secuencias (`str`, `list`, `tuple`, etc.).
   - Retorna `(longitud, subsecuencia_como_lista)` cumpliendo `longitud == len(subsecuencia)`.

2. `levenshtein_distance(s1: Sequence[T], s2: Sequence[T]) -> int`
   - Calcula la distancia de edición de Levenshtein (inserción, borrado y sustitución con costo 1) entre `s1` y `s2` en espacio $O(\min(|s_1|, |s_2|))$.

3. `apply_fuzzy_patch(lines: Sequence[str], target_block: Sequence[str], replacement_block: Sequence[str], max_distance: int) -> list[str]`
   - Busca entre todas las ventanas contiguas `lines[start:end]` (`0 <= start < end <= len(lines)`) la distancia de edición de Levenshtein entre `"\n".join(lines[start:end])` y `"\n".join(target_block)`.
   - Selecciona la ventana única con **menor distancia** `<= max_distance` y retorna una **nueva lista** con `lines[start:end]` sustituida por `replacement_block` (sin mutar `lines`).
   - Lanza `ValueError` si `max_distance < 0`, si `target_block` está vacío, si ninguna ventana tiene distancia `<= max_distance`, o si hay **ambigüedad** (más de una ventana empata en la distancia mínima).

## Casos Borde que tu Código Debe Resistir
- Secuencias vacías en `lcs_length_and_sequence` y `levenshtein_distance`, y uso indistinto con `str` y `list[str]`.
- Drift por línea agregada o eliminada dentro del bloque (la ventana ganadora puede tener `len(target_block) ± 1` líneas).
- Bloques repetidos o igualmente cercanos al `target_block` (ambigüedad debe lanzar `ValueError`, nunca parchear a ciegas).
- Parches de eliminación (`replacement_block = []`) y no mutación de la lista original `lines`.

## Cómo Probar tu Solución

```bash
uv run pytest week_00b_algorithms_dsa/alg_10_lcs_and_fuzzy_diff/test_solution.py -v
```
