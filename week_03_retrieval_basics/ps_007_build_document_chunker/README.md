# `#07` — Build a Document Chunker (`ps_007_build_document_chunker`)

- **Semana:** `week_03_retrieval_basics` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `easy`

## Objetivo (En 2 líneas)
Implementar un troceador (*chunker*) determinista con ventana deslizante y solapamiento (`chunk_text` y `chunk_by_sentences`) que respete fronteras de palabras y oraciones. Validar estrictamente `0 <= overlap < chunk_size` y garantizar avance estricto del cursor sin bucles infinitos.

## ¿Qué se rompe en producción sin esto?
En **RAG (Lewis et al., 2020)** los artículos de Wikipedia se dividen en pasajes acotados (100 palabras) para indexarlos en FAISS. En documentos reales, un corte por *slicing* fijo rompe contratos y código:

```text
Corte fijo sin frontera:  "...el cargo es no " | "reembolsable..."  💥 ¡Invierte el sentido!
overlap >= chunk_size:    step = chunk_size - overlap <= 0          💥 ¡Bucle infinito / OOM!
URL larga > chunk_size:   retroceder hasta espacio devuelve <=start 💥 ¡Bucle infinito o chunk vacío!
```

## Contrato de Funciones (`starter.py`)

1. `chunk_text(text: str, chunk_size: int = 500, overlap: int = 50, *, respect_word_boundary: bool = True) -> list[str]`
   - Valida `chunk_size > 0` y `0 <= overlap < chunk_size` (lanza `ValueError` si no se cumple) y que `text` sea `str` (`TypeError` si no).
   - Si `text` está vacío o solo contiene espacios, retorna `[]`.
   - Si `respect_word_boundary=True`, ajusta el fin de cada ventana al último espacio previo para no partir palabras (salvo si una única palabra/URL supera `chunk_size`, donde hace *fallback* limpio al límite duro) y avanza el inicio del siguiente chunk con solapamiento `<= overlap` alineado a palabra sin emitir sub-chunks redundantes.
   - Si `respect_word_boundary=False`, realiza ventana deslizante exacta carácter a carácter con paso `chunk_size - overlap`.

2. `split_sentences(text: str) -> list[str]`
   - Divide `text` en oraciones no vacías preservando su puntuación terminal (`.`, `!`, `?`), sin romper decimales como `3.14` o dominios como `api.example.com`.

3. `chunk_by_sentences(text: str, max_chars: int = 500, overlap_sentences: int = 1) -> list[str]`
   - Valida `max_chars > 0` y `overlap_sentences >= 0` (`ValueError`).
   - Agrupa oraciones consecutivas sin superar `max_chars` (si una oración individual supera `max_chars`, la divide limpiamente usando `chunk_text(..., overlap=0)`).
   - Retrocede hasta `overlap_sentences` garantizando progreso estricto (`next_idx >= idx + 1`) para evitar bucles infinitos incluso cuando `overlap_sentences >= cantidad de oraciones en el chunk`.

## Casos Borde que tu Código Debe Resistir
- `overlap == chunk_size`, `overlap > chunk_size`, `overlap < 0` o `chunk_size <= 0`: todos deben lanzar `ValueError`.
- Palabra, token hash o URL continua más larga que `chunk_size` (ej. 300 chars con `chunk_size=80`): debe avanzar y terminar sin colgarse ni devolver chunks vacíos.
- `overlap_sentences` mayor que el número de oraciones que caben en `max_chars`: jamás debe retroceder a `idx` anterior.
- Texto vacío `""`, solo espacios `"   \n\t"`, o más corto que `chunk_size`.

## Cómo Probar tu Solución

```bash
uv run pytest week_03_retrieval_basics/ps_007_build_document_chunker/test_solution.py -v
```
