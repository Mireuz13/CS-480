# `#112` — Tell Each Chunk Where It Came From (`ps_112_chunk_provenance_metadata`)

- **Semana:** `week_03_retrieval_basics` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `medium`

## Objetivo (En 2 líneas)
Emitir chunks acompañados de metadatos forenses de procedencia (`ChunkProvenance`: `doc_id`, `chunk_index`, `char_start`, `char_end`, `source_path`, `section_title`) rastreando cursores reales sobre `raw_text`. Garantizar siempre el invariante exacto `raw_text[char_start:char_end] == chunk.text`, incluso con párrafos repetidos o espacios múltiples.

## ¿Qué se rompe en producción sin esto?
En sistemas RAG auditables (citas legales, soporte técnico, resaltado en UI), dos atajos comunes destruyen silenciosamente la trazabilidad:

```text
1) Normalizar espacios (' '.join(raw_text.split())) antes de chunkear:
   "A   B\n\nC" -> "A B C"   ──► 💥 Los offsets [start:end] ya NO coinciden con raw_text!

2) Buscar el chunk con raw_text.find(chunk_text):
   "# Sección 1\nSujeto a términos.\n# Sección 9\nSujeto a términos."
   Chunk bajo # Sección 9   ──► 💥 .find() devuelve el offset de # Sección 1!
```

## Contrato de Estructuras y Funciones (`starter.py`)

1. `@dataclass(frozen=True, slots=True) class ChunkProvenance`
   - `doc_id: str`
   - `chunk_index: int` (`0, 1, 2, ...` secuencial)
   - `char_start: int`
   - `char_end: int`
   - `source_path: str`
   - `section_title: str | None = None`

2. `@dataclass(frozen=True, slots=True) class DocumentChunk`
   - `text: str`
   - `provenance: ChunkProvenance`

3. `extract_markdown_sections(raw_text: str) -> list[tuple[int, str]]`
   - Detecta encabezados ATX Markdown (`# Título`, `## Subtítulo`, ..., `######`) fuera de bloques cercados ```` ``` ```` y retorna pares ordenados `(char_offset, section_title)`.

4. `chunk_with_provenance(raw_text, doc_id, source_path, *, chunk_size=500, overlap=50, respect_word_boundary=True) -> list[DocumentChunk]`
   - Valida `doc_id` no vacío, `source_path` no vacío, `chunk_size > 0`, `0 <= overlap < chunk_size`.
   - Corta directamente sobre los índices de `raw_text` (sin colapsar espacios internos ni usar `.find()`).
   - Asigna `section_title` usando el encabezado Markdown más reciente con `heading_offset <= char_start` (o `None` si el chunk empieza antes del primer encabezado).
   - Garantiza `raw_text[p.char_start:p.char_end] == chunk.text` para todo chunk.

5. `verify_provenance(raw_text: str, chunks: Sequence[DocumentChunk]) -> bool`
   - Verifica que `chunks` tenga índices secuenciales `0..N-1`, `0 <= char_start < char_end <= len(raw_text)`, `char_start` estrictamente creciente y `raw_text[char_start:char_end] == chunk.text`.

## Casos Borde que tu Código Debe Resistir
- Párrafos idénticos repetidos bajo distintas secciones: sus `char_start` deben crecer estrictamente y heredar su `section_title` real.
- Múltiples espacios consecutivos, tabuladores y saltos `\n\n`: `chunk.text` debe preservar el *slice* exacto de `raw_text`.
- Encabezados `# fake` dentro de un bloque de código cercado ```` ```python ````: no deben sobrescribir `section_title`.
- Documento vacío o solo espacios: retorna `[]` (y `verify_provenance(raw_text, [])` retorna `True`).

## Cómo Probar tu Solución

```bash
uv run pytest week_03_retrieval_basics/ps_112_chunk_provenance_metadata/test_solution.py -v
```
