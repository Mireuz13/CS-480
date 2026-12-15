# `py_06` — Pipelines de Streaming con Generadores O(1) (`py_06_generators_and_pipelines`)

- **Semana:** `week_00a_python_mastery` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Construir primitivas de procesamiento de texto en *streaming* encadenando generadores (`yield`, `yield from`, `itertools.islice`) que operan sobre iteradores infinitos o flujos enormes con consumo de memoria $O(1)$.

## ¿Qué se rompe en producción sin esto?
Cuando procesas un corpus de millones de logs o respuestas en *streaming* haciendo `[transform(x) for x in stream]` o `list(stream)` en pasos intermedios, el proceso dispara el consumo de RAM hasta morir por OOM, incluso si el consumidor final solo necesitaba los primeros 10 resultados (`take_n(..., 10)`).

```text
  stream infinito ─▶ filter_non_empty ─▶ stream_word_counts (yield from) ─▶ batch_stream (islice) ─▶ take_n
     (0 ítems           (lazy)               (lazy O(len(línea)))             (lotes de tamaño B)      (corta tras N)
      al iniciar)
```

## Contrato de Funciones (`starter.py`)

1. `iter_chunks(text: str, chunk_size: int) -> Iterator[str]`
   - Valida `chunk_size > 0` (`ValueError`) y que `text` sea `str` (`TypeError`) de forma **inmediata** al invocar la función.
   - Produce fragmentos consecutivos de hasta `chunk_size` caracteres sin construir una lista intermedia.

2. `filter_non_empty(lines: Iterable[str], *, strip: bool = True) -> Iterator[str]`
   - Filtra perezosamente cadenas vacías; si `strip=True`, limpia bordes con `.strip()` y omite cadenas compuestas solo de espacios.

3. `batch_stream(items: Iterable[T], batch_size: int) -> Iterator[tuple[T, ...]]`
   - Valida `batch_size > 0` (`ValueError`) de forma inmediata.
   - Agrupa perezosamente elementos en tuplas de longitud `batch_size` usando `itertools.islice` (el último lote puede ser más corto).

4. `take_n(items: Iterable[T], n: int) -> Iterator[T]`
   - Valida `n >= 0` (`ValueError`) de forma inmediata.
   - Produce a lo sumo `n` elementos usando `itertools.islice` sin consumir de más del iterador origen (`n == 0` no consume ningún elemento).

5. `stream_word_counts(lines: Iterable[str]) -> Iterator[tuple[str, int]]`
   - Para cada línea de entrada, delega mediante `yield from` a un sub-generador que emite pares `(palabra, conteo)` en orden de aparición por línea (`Counter(line.split()).items()`).

6. `run_streaming_pipeline(lines: Iterable[str], *, batch_size: int = 4, limit: int | None = None) -> Iterator[tuple[tuple[str, int], ...]]`
   - Encadena `filter_non_empty` → `stream_word_counts` → `batch_stream` → (y `take_n` si `limit is not None`), validando parámetros inmediatamente.

## Casos Borde que tu Código Debe Resistir
- Evaluación 100% perezosa (*lazy*): construir el pipeline sobre un generador infinito con contador no debe consumir ni 1 elemento hasta llamar a `next(...)`.
- Cortar un flujo infinito con `take_n` termina limpiamente consumiendo solo la cantidad mínima indispensable de líneas.
- Validación temprana (*eager*) de `chunk_size <= 0`, `batch_size <= 0` y `n < 0` sin necesidad de iterar el generador.
- Flujo de millones de elementos virtuales procesado con memoria acotada ($O(1)$ respecto al largo total del flujo).

## Cómo Probar tu Solución

```bash
uv run pytest week_00a_python_mastery/py_06_generators_and_pipelines/test_solution.py -v
```
