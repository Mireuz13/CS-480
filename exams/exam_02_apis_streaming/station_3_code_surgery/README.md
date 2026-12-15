# Estación 3 — Cirugía de Código (15 min)

- **Prueba:** `exam_02_apis_streaming` (Módulo 0C + Semana 1)
- **Archivo a reparar:** [`starter.py`](./starter.py)
- **Suite de verificación:** [`test_surgery.py`](./test_surgery.py)

## Objetivo (En 2 líneas)
Reparar la función crítica `assemble_sse_stream(chunks)` en `starter.py` para reconstruir texto, `tool_calls`, `finish_reason` y `usage` desde un flujo crudo de chunks `bytes` SSE sin pérdidas ni corrupción silenciosa.

## Contexto del Incidente
Un *gateway* de streaming LLM recibe chunks TCP arbitrarios (`Iterable[bytes]`) de una API estilo OpenAI. La implementación actual en `starter.py` aprueba pruebas básicas de 1 evento ASCII por chunk, pero en producción **pierde fragmentos partidos entre paquetes TCP, corrompe caracteres UTF-8 multi-byte, explota en el chunk final de `usage` (`choices: []`), duplica nombres de herramientas y sigue leyendo chunks después de `[DONE]`**.

## Contrato de `assemble_sse_stream`

1. **Decodificación UTF-8 y framing SSE incremental:** Acepta cualquier `Iterable[bytes]` (incluidos generadores de un solo uso). Decodifica UTF-8 incrementalmente (`codecs.getincrementaldecoder("utf-8")("strict")`), normaliza `\r\n` $\rightarrow$ `\n` incluso si se parte entre chunks, y procesa eventos únicamente cuando se cierran con línea vacía (`\n\n`). Un fragmento final truncado sin `\n\n` al cerrar el stream se descarta sin lanzar `JSONDecodeError` ni `UnicodeDecodeError`, dejando `done_seen=False`.
2. **Sintaxis SSE estándar:** Ignora comentarios (`:`) y campos distintos de `data:` (ej. `event:`, `id:`). Acepta tanto `data: <payload>` como `data:<payload>` (eliminando como máximo un espacio inicial tras `:`), y une múltiples líneas `data:` dentro del mismo bloque con `"\n"`.
3. **Parada limpia en `[DONE]`:** Al recibir un bloque cuyo payload (`.strip()`) es `"[DONE]"`, fija `done_seen=True` y detiene de inmediato la iteración sin consumir ni procesar chunks posteriores.
4. **Métricas `usage` con `choices` vacío:** Si un evento JSON trae `"usage"` (`prompt_tokens`, `completion_tokens`), actualiza los contadores **incluso si `"choices"` es `[]` o está ausente** (patrón estándar de `include_usage=True`).
5. **Ensamblaje de `content` y `tool_calls`:** Concatena `delta["content"]` no vacío en `text` y registra `finish_reason` cuando no es `None`. Para cada item de `delta.get("tool_calls")` indexado por `index`, conserva el primer `call_id` y `name` no vacíos (sin duplicarlos si el proveedor los repite en deltas siguientes) y concatena `function.arguments` en orden.
6. **Orden determinista:** `StreamAssembly.tool_calls` devuelve una `tuple[ToolCallAssembly, ...]` ordenada ascendentemente por `index`.

## Ejemplo Rápido

```text
Chunks de entrada:
  b'data:{"choices":[{"delta":{"content":"Se\xc3'
  b'\xb1al"}}]}\r\n\r\n'
  b'data: {"choices":[],"usage":{"prompt_tokens":90,"completion_tokens":12}}\n\n'
  b'data: [DONE]\n\n'
  b'data: {"choices":[{"delta":{"content":"NO_LEER"}}]}\n\n'

Salida esperada:
  StreamAssembly(
    text="Señal",
    tool_calls=(),
    finish_reason=None,
    prompt_tokens=90,
    completion_tokens=12,
    done_seen=True,
  )
```

## Cómo Probar tu Cirugía

```bash
uv run pytest exams/exam_02_apis_streaming/station_3_code_surgery/test_surgery.py -v
```
