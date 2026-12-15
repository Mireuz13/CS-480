# `w00_08` — Lector de Streams SSE con `httpx` (`w00_08_sse_stream_reader`)

- **Semana:** `week_00c_stack_warmup` · **Modo:** `implement` · **Stack:** `httpx` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Consumir un stream *Server-Sent Events* (`data: {...}`) usando `httpx.Client.stream()` con soporte para `transport` inyectable, parseando eventos JSON fragmentados entre chunks de red y acumulando el texto completo en tiempo real.

## ¿Qué se rompe en producción sin esto?
Las respuestas de red llegan en fragmentos TCP arbitrarios: un único evento `data: {"choices": ...}\n\n` puede partirse a la mitad de una palabra o de un carácter UTF-8 multibyte, o dos eventos pueden llegar pegados en el mismo paquete. Si haces `json.loads(chunk)` directamente sobre los bytes crudos del socket, el streaming explota aleatoriamente en producción.

```text
Chunks TCP fragmentados:
  Chunk 1: b'data: {"choices":[{"delta":{"cont'
  Chunk 2: b'ent":"Hola "}}]}\n\ndata: {"choices":[{"delta":{"content":"mundo"}}]}\n\n'
  Chunk 3: b'data: [DONE]\n\n'
                       │
                       ▼  response.iter_lines() + parse_sse_data_line()
  Events: [{"choices": ...}, {"choices": ...}]   +   on_text("Hola "), on_text("mundo")
  Result: SSEStreamResult(full_text="Hola mundo", events=[...], done_received=True)
```

## Contrato de Funciones y Tipos (`starter.py`)

1. `SSEStreamResult` (`dataclass(frozen=True, slots=True)`):
   - `full_text: str`
   - `events: list[dict[str, Any]]`
   - `finish_reason: str | None = None`
   - `done_received: bool = False`

2. `parse_sse_data_line(line: str) -> dict[str, Any] | Literal["[DONE]"] | None`
   - Ignora líneas vacías, comentarios (`: keep-alive`) y cabeceras SSE distintas de `data:` (`event:`, `id:`, `retry:`) devolviendo `None`.
   - Si la línea empieza por `data:`:
     - Si el payload tras `data:` está vacío, retorna `None`.
     - Si es `"[DONE]"`, retorna `"[DONE]"`.
     - Si es JSON válido de tipo `dict`, retorna el diccionario; si el JSON es inválido o no es un `dict`, lanza `ValueError`.

3. `extract_delta_text(event: dict[str, Any]) -> str`
   - Extrae el fragmento de texto incremental soportando:
     - Formato OpenAI Chat Completions: `choices[0]["delta"]["content"]` (cuando sea `str`).
     - Formato Anthropic SSE: `delta["text"]` cuando `delta` es `dict` y `text` es `str`.
     - Formato simplificado: `event["delta"]` o `event["text"]` si son `str`.
   - Si el evento no contiene texto incremental (ej. `delta: {"role": "assistant"}` o `content: None`), retorna `""`.

4. `read_sse_stream(url, *, payload=None, headers=None, timeout=10.0, transport=None, on_text=None) -> SSEStreamResult`
   - Usa `httpx.Client(transport=transport, timeout=timeout)` y `client.stream(method, url, json=payload, headers=headers)` (`"POST"` si `payload is not None`, `"GET"` si `payload is None`).
   - Llama a `response.raise_for_status()` antes de consumir líneas.
   - Itera con `response.iter_lines()`, acumula eventos JSON en `events`, invoca `on_text(delta)` inmediatamente para cada `delta` no vacío y captura `finish_reason` (`choices[0]["finish_reason"]`, `event["finish_reason"]` o `event["stop_reason"]`).
   - Al recibir `"[DONE]"`, marca `done_received=True` y detiene la lectura del stream.

## Casos Borde que tu Código Debe Resistir
- Un mismo evento JSON y un emoji UTF-8 (`"🚀"`) partidos entre dos chunks de bytes consecutivos.
- Múltiples eventos `data: {...}\n\n` pegados dentro de un solo chunk de red y terminadores `\r\n`.
- Líneas de *heartbeat* (`: ping`), `event: content_block_delta` o eventos posteriores a `data: [DONE]`.
- Respuestas HTTP de error (`429`, `500`) propagando `httpx.HTTPStatusError`, y JSON truncado lanzando `ValueError`.

## Cómo Probar tu Solución

```bash
uv run pytest week_00c_stack_warmup/w00_08_sse_stream_reader/test_solution.py -v
```
