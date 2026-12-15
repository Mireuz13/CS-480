# `#65` — Assemble a Reply From a Stream (`ps_065_assemble_stream_reply`)

- **Semana:** `week_01_model_apis` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `medium`

## Objetivo (En 2 líneas)
Ensamblar una respuesta completa de LLM (`content`, `tool_calls` ordenados por `index`, `finish_reason` y `usage`) a partir de un flujo SSE fragmentado en `bytes`, `str` o `SSEChunk`, manejando cortes arbitrarios de línea/UTF-8 y detectando truncamientos sin `[DONE]`.

## ¿Qué se rompe en producción sin esto?
Un parser ingenuo que hace `chunk.decode("utf-8").splitlines()` falla con `UnicodeDecodeError` si un carácter multibyte (ej. `"🚀"`, `"á"`) queda partido entre dos paquetes TCP, pierde eventos cuando una línea `data: {...}` se corta a la mitad, corrompe `tool_calls` paralelos si no agrupa por `index`, y devuelve respuestas incompletas en silencio cuando el socket cae sin enviar `data: [DONE]`.

```text
Paquetes TCP crudos (bytes / str):
  pkt1: b'data: {"choices":[{"delta":{"content":"Hola \xf0\x9f'
  pkt2: b'\x9a\x80"}}]}\n\ndata: {"choices":[],"usage":{"total_tokens":9}}\n\n'
  pkt3: b'data: [DONE]\n\n'
           │
           ▼
  StreamAssembler (UTF-8 incremental + framing \n\n + índice tool_calls)
           │
           ├──► con [DONE]     ──► AssembledReply(content="Hola 🚀", usage=..., ...) ✅
           └──► EOF sin [DONE] ──► 💥 StreamTruncatedError
```

## Contrato de Clases y Funciones (`starter.py`)

1. Excepciones y modelos ya provistos en `starter.py`:
   - `StreamAssemblyError(ValueError)` y `StreamTruncatedError(StreamAssemblyError)`
   - `ToolCallDelta(index, id=None, name=None, arguments_delta="", type=None)`
   - `ToolCall(index, id, name, arguments, type="function")` (con método `parsed_arguments() -> dict[str, Any]`)
   - `TokenUsage(prompt_tokens=0, completion_tokens=0, total_tokens=0, cached_tokens=0, reasoning_tokens=0)`
   - `SSEChunk(content_delta="", tool_call_deltas=(), finish_reason=None, usage=None, is_done=False)`
   - `AssembledReply(content, tool_calls, finish_reason, usage, chunk_count=0)`

2. Funciones y clase a implementar:
   - `parse_sse_chunk(data_payload: str) -> SSEChunk`:
     - Si `data_payload.strip() == "[DONE]"`, retorna `SSEChunk(is_done=True)`.
     - Parsea el JSON de un evento OpenAI-compatible extrayendo `delta.content` (ignorando `None`), `delta.tool_calls` (por `index`), `finish_reason` y `usage` (incluyendo `cached_tokens` / `reasoning_tokens` planos o anidados en `*_tokens_details`).
     - Lanza `StreamAssemblyError` ante JSON inválido o evento `{"error": ...}`.
   - `StreamAssembler`:
     - `feed(chunk: bytes | str | SSEChunk) -> list[SSEChunk]`: decodifica UTF-8 incrementalmente, reensambla líneas SSE (`\n`, `\r\n`, `\r`, incluso si `\r\n` se parte entre chunks), ignora comentarios `: ...`, agrupa líneas `data:` hasta la línea en blanco separadora, acumula estado y retorna los `SSEChunk` parseados en ese fragmento.
     - `is_done -> bool`: `True` una vez recibido `[DONE]`.
     - `snapshot() -> AssembledReply`: vista acumulada actual (`tool_calls` ordenados por `index`).
     - `finalize() -> AssembledReply`: valida que no queden bytes UTF-8 incompletos ni buffer pendiente sin terminar y que se haya recibido `[DONE]`; de lo contrario lanza `StreamTruncatedError`.
   - `assemble_stream_reply(chunks) -> AssembledReply` y `async_assemble_stream_reply(chunks) -> AssembledReply`.

## Casos Borde que tu Código Debe Resistir
- Un carácter UTF-8 multibyte (ej. `"🚀"` de 4 bytes o `"ñ"` de 2 bytes) partido exactamente a la mitad entre dos chunks `bytes`.
- Una línea `data: {...}` o el par `\r\n` cortados entre dos chunks consecutivos.
- Comentarios keep-alive (`: ping\n\n`) y eventos `usage` finales con `choices: []` que llegan después de `finish_reason` y antes de `[DONE]`.
- `tool_calls` múltiples e intercalados (`index=0` e `index=1`) donde `name` y `id` llegan al inicio y `arguments` en múltiples fragmentos parciales.
- Stream cortado antes de `[DONE]` (incluso si ya hubo texto o `finish_reason`) o con buffer/UTF-8 incompleto al final -> lanza `StreamTruncatedError`.

## Cómo Probar tu Solución

```bash
uv run pytest week_01_model_apis/ps_065_assemble_stream_reply/test_solution.py -v
```
