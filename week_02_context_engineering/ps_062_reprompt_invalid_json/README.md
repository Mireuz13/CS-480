# `#62` — Ask Again When the JSON Is Wrong (`ps_062_reprompt_invalid_json`)

- **Semana:** `week_02_context_engineering` · **Modo:** `implement` · **Stack:** `agent` · **Dificultad:** `medium`

## Objetivo (En 2 líneas)
Implementar un bucle de auto-reparación estructurada que valide la respuesta JSON del modelo contra un esquema Pydantic v2 y, ante `JSONDecodeError` o `ValidationError`, reenvíe exactamente un mensaje de corrección citando el error sin contaminar el historial permanente del usuario.

## ¿Qué se rompe en producción sin esto?
A `temperature=0.0`, reintentar el mismo prompt a ciegas repite exactamente el mismo JSON inválido. Por otro lado, acumular borradores rotos y mensajes de error dentro de la conversación persistente del usuario dispara el consumo de tokens y confunde al modelo en turnos posteriores:

```text
Historial permanente del usuario: [system, user]  (INMUTABLE durante reparación)
   │
   ├──► Intento 0: model.generate([system, user])
   │       └─► '{"amount": "veinte"}' -> ValidationError en `amount`
   │
   ├──► Reprompt efímero (sin mutar historial original):
   │       [system, user, assistant(borrador fallido), user(1 mensaje con ValidationError exacto)]
   │       └─► '{"amount": 20, "currency": "USD"}' ✅
   │
   └──► Commit limpio:
           clean_history = [system, user, assistant(respuesta válida)] ✅
           (0 borradores rotos y 0 prompts de error en el historial final)
```

## Contrato de Clases y Funciones (`starter.py`)

1. `ModelProtocol`: interfaz con `generate(messages: list[dict[str, str]]) -> str`.
2. `JsonRepairResult[TModel]`: dataclass con `parsed`, `raw_reply`, `attempts`, `repairs_used`, `clean_history` y `error_history`.
3. `JsonRepairExhaustedError(ValueError)`: excepción lanzada al agotar `max_retries` sin obtener una salida válida (incluye `attempts`, `last_error` y `error_history`).
4. `extract_json_text(raw_reply: str) -> str`:
   - Elimina bloques `<think>...</think>` si existen y extrae el contenido del primer bloque cercado Markdown (```` ```json ... ``` ```` o ```` ``` ... ``` ````) si está presente; de lo contrario retorna el texto limpio.
5. `format_correction_message(error: json.JSONDecodeError | ValidationError, schema: type[BaseModel]) -> str`:
   - Construye **un único** mensaje de corrección citando explícitamente `"JSONDecodeError"` (con mensaje, línea y columna) o `"ValidationError"` (con el nombre del esquema, cada ruta de campo inválida y su razón).
6. `generate_validated_json(model, messages, schema, *, max_retries=2) -> JsonRepairResult[TModel]`:
   - Ejecuta hasta `1 + max_retries` llamadas al modelo.
   - Si la salida falla el parsing JSON o `schema.model_validate`, envía un payload temporal `[...base_messages, {"role": "assistant", "content": raw_reply}, {"role": "user", "content": correction_msg}]`.
   - Nunca muta la lista `messages` del llamador y entrega `clean_history` libre de borradores fallidos y prompts de reparación.

## Casos Borde que tu Código Debe Resistir
- `JSONDecodeError` por JSON truncado, coma final ilegal o texto conversacional sin JSON.
- `ValidationError` de Pydantic (tipo incorrecto, campo faltante, campo extra prohibido o restricción numérica/anidada).
- Reparación multi-paso: intento 1 falla con `JSONDecodeError`, intento 2 falla con `ValidationError`, intento 3 tiene éxito (`max_retries=2`).
- `max_retries=0`: ejecuta exactamente 1 llamada al modelo y lanza `JsonRepairExhaustedError` si falla.
- Entradas inválidas (`messages` vacío o `max_retries < 0`): lanzan `ValueError` sin llamar al modelo.

## Cómo Probar tu Solución

```bash
.venv/bin/pytest week_02_context_engineering/ps_062_reprompt_invalid_json -v -m "not live"
```
