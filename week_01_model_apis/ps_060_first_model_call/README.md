# `#60` — Make Your First Model Call (`ps_060_first_model_call`)

- **Semana:** `week_01_model_apis` · **Modo:** `implement` · **Stack:** `live` (`httpx` + `MockTransport`) · **Dificultad:** `easy`

## Objetivo (En 2 líneas)
Construir un cliente HTTP mínimo sobre `httpx.Client` (inyectando `transport: httpx.BaseTransport | None`) para enviar `messages` multi-turno a endpoints estilo **Chat Completions** (`/chat/completions`) o **Responses** (`/responses`), normalizando `content`, `stop_reason`, `input_tokens` y `output_tokens`.

## ¿Qué se rompe en producción sin esto?
Depender de un SDK opaco oculta qué encabezados, URLs, roles y campos de uso viajan por la red; cuando falla un proxy, cambia de `chat/completions` a `responses`, llega un `429` o el modelo devuelve `content: null` o bloques de contenido estructurados, tu pipeline se cae con `KeyError` o `TypeError`. Además, sin aceptar `httpx.BaseTransport`, es imposible probar el cliente sin gastar créditos ni red.

```text
messages ([system, user, ...])
   │
   ▼  build_request_payload(..., api_style="chat_completions" | "responses")
   │
   ├──► POST /chat/completions  ──► choices[0].message.content + finish_reason + usage
   └──► POST /responses         ──► output_text / output[].content[] + status + usage
                                         │
                                         ▼
              ModelResponse(content, stop_reason, input_tokens, output_tokens, model)
```

## Contrato de Clases y Funciones (`starter.py`)

1. **Tipos y excepciones (ya definidos en `starter.py`):**
   - `ApiStyle = Literal["chat_completions", "responses"]`
   - `ModelResponse` (`@dataclass(frozen=True, slots=True)`): `content: str`, `stop_reason: str`, `input_tokens: int`, `output_tokens: int`, `model: str = ""`.
   - `ModelAPIError(RuntimeError)`: almacena `status_code: int | None` y `response_body: str`.

2. **Funciones y cliente a implementar:**
   - `build_request_payload(messages, *, model, api_style="chat_completions", max_tokens=256, temperature=0.0) -> dict[str, Any]`:
     - Valida `model` no vacío, `messages` no vacío (roles permitidos: `system`, `developer`, `user`, `assistant`; `content` debe ser `str`), `max_tokens > 0` y `0.0 <= temperature <= 2.0` (`ValueError`).
     - Para `"chat_completions"` devuelve `{"model": ..., "messages": [...], "max_tokens": ..., "temperature": ...}`.
     - Para `"responses"` extrae los mensajes `system`/`developer` a `"instructions"` (si hay) y envía el resto en `"input"`, usando `"max_output_tokens"` (exige al menos un mensaje no-sistema en `"input"`).
   - `parse_api_response(payload, *, api_style="chat_completions") -> ModelResponse`:
     - Extrae `content` (`str`, `None -> ""` o lista de partes `{type, text}`), `stop_reason` (`finish_reason` en chat completions; en responses `"completed" -> "stop"`, `"incomplete" -> incomplete_details.reason` o `"incomplete"`), `input_tokens` y `output_tokens`.
     - Lanza `ModelAPIError` si el payload no cumple la estructura esperada.
   - `MinimalModelClient`:
     - `__init__(*, api_key, model="gpt-4o-mini", base_url="https://api.openai.com/v1", api_style="chat_completions", timeout=30.0, transport: httpx.BaseTransport | None = None)`.
     - `complete(messages, *, max_tokens=256, temperature=0.0) -> ModelResponse`: ejecuta `POST` con `httpx.Client(transport=..., timeout=...)`, `Authorization: Bearer <api_key>`, valida status HTTP `< 400` y JSON válido (lanzando `ModelAPIError` ante errores HTTP, de transporte o JSON inválido).
   - `call_model(...) -> ModelResponse`: función de conveniencia que delega en `MinimalModelClient`.

## Casos Borde que tu Código Debe Resistir
- Respuestas `chat_completions` donde `message.content` es `None` (ej. rechazo/longitud) o una lista de fragmentos `[{"type": "text", "text": "..."}]`.
- Respuestas `responses` con `output_text` directo o con arreglo `output` conteniendo bloques `reasoning` + `message` (`output_text`).
- Errores HTTP `401`, `429` o `500` y respuestas `200` con cuerpo HTML no-JSON lanzando `ModelAPIError` con `status_code` preservado.
- Validación temprana de `api_key` vacío o `messages` vacío sin disparar ninguna petición HTTP.
- Test real `@pytest.mark.live` que hace `pytest.skip(...)` limpio si `OPENAI_API_KEY` no está definida.

## Cómo Probar tu Solución

```bash
# Pruebas deterministas offline con httpx.MockTransport (0 network):
uv run pytest week_01_model_apis/ps_060_first_model_call/test_solution.py -v -m "not live"

# Prueba real opcional (requiere OPENAI_API_KEY en el entorno):
OPENAI_API_KEY=sk-... uv run pytest week_01_model_apis/ps_060_first_model_call/test_solution.py -v -m "live"
```
