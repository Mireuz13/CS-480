# `#63` — Handle the Reply That Got Cut Off (`ps_063_continue_truncated_reply`)

- **Semana:** `week_02_context_engineering` · **Modo:** `implement` · **Stack:** `agent` · **Dificultad:** `medium`

## Objetivo (En 2 líneas)
Detectar respuestas truncadas (`finish_reason == "length"`), solicitar continuaciones automáticas hasta `max_continuations`, empalmar fragmentos eliminando solapamientos sufijo-prefijo y consolidar el uso total de tokens.

## ¿Qué se rompe en producción sin esto?
Cuando `max_tokens` corta una respuesta a mitad de una palabra o clave JSON, ignorar `finish_reason == "length"` entrega respuestas mutiladas; y unir los fragmentos con `" ".join(...)` o concatenación directa parte palabras (`"cincu enta"`) o duplica el borde repetido por el modelo (`"cincucincuenta"`):

```text
Chunk 1 (finish_reason="length", usage=100+50): "El límite aprobado es de cincu"
Chunk 2 (finish_reason="stop",   usage=120+12): "cincuenta millones de tokens."
                                                    └─ overlap sufijo-prefijo = "cincu" (5 chars)
Empalme limpio:
  "El límite aprobado es de cincuenta millones de tokens."
  Uso consolidado: input=220, output=62, total=282 ✅
```

## Contrato de Clases y Funciones (`starter.py`)

1. `TokenUsage(input_tokens=0, output_tokens=0)`: dataclass con propiedad `total_tokens` y soporte para sumar consumos entre llamadas (`+`).
2. `ModelChunk(content: str, finish_reason: str, usage: TokenUsage = TokenUsage())`: respuesta parcial/completa de una invocación.
3. `ContinuationModelProtocol`: protocolo con `generate(messages: list[dict[str, str]]) -> ModelChunk`.
4. `ContinuedReply`: dataclass final con `content`, `finish_reason`, `continuations`, `total_calls`, `was_truncated`, `usage` y `chunks`.
5. `find_boundary_overlap(existing: str, continuation: str, *, max_overlap: int | None = None) -> int`:
   - Calcula la longitud del mayor sufijo de `existing` que coincide exactamente con un prefijo de `continuation` (*longest suffix-prefix overlap*).
6. `merge_reply_chunks(existing: str, continuation: str, *, max_overlap: int = 200) -> tuple[str, str]`:
   - Retorna `(texto_unido, delta_nuevo)` eliminando el solapamiento en la frontera.
7. `complete_truncated_reply(model, messages, *, max_continuations=3, continuation_prompt=..., max_overlap=200) -> ContinuedReply`:
   - Si `finish_reason != "length"`, retorna inmediatamente (`continuations=0`, `was_truncated=False`).
   - Mientras `finish_reason == "length"` y `continuations < max_continuations`, envía `[...base_messages, {"role": "assistant", "content": accumulated}, {"role": "user", "content": continuation_prompt}]`.
   - Aborta de inmediato si la continuación bajo `finish_reason == "length"` no agrega progreso nuevo (`added_delta == ""`), evitando bucles infinitos.
   - Consolida el `TokenUsage` acumulado de **todas** las llamadas realizadas sin mutar `messages`.

## Casos Borde que tu Código Debe Resistir
- Corte limpio en mitad de una clave/string JSON sin overlap (`'{"stat'` + `'us": "ok"}'` -> `'{"status": "ok"}'`, sin insertar espacios).
- Solapamiento parcial o total (`"abcde"` + `"cdefg"`, o modelo que repite el sufijo completo).
- Múltiples continuaciones consecutivas (`length -> length -> stop`) consolidando `input_tokens`, `output_tokens` y `total_tokens`.
- Límite alcanzado (`max_continuations` agotado o `max_continuations=0`): `was_truncated=True`, `finish_reason="length"`.
- Progreso nulo (`""` o repetición pura) con `finish_reason="length"`: corte temprano antes de agotar `max_continuations`.

## Cómo Probar tu Solución

```bash
.venv/bin/pytest week_02_context_engineering/ps_063_continue_truncated_reply -v -m "not live"
```
