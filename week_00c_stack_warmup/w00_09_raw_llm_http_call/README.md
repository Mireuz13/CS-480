# `w00_09` — Petición HTTP Cruda a una API LLM (`w00_09_raw_llm_http_call`)

- **Semana:** `week_00c_stack_warmup` · **Modo:** `implement` · **Stack:** `httpx` *(live+mock)* · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Realizar una petición `POST` cruda sin SDK usando `httpx.Client` (con `transport` inyectable) hacia un endpoint estilo OpenAI o Anthropic, extrayendo `content`, `stop_reason`, `input_tokens` y `output_tokens` en un dataclass `RawLLMReply`.

## ¿Qué se rompe en producción sin esto?
Cuando dependes ciegamente de un SDK sin entender la capa HTTP subyacente, no sabes depurar cabeceras `Authorization`/`x-api-key`, distinguir entre OpenAI (`finish_reason`, `prompt_tokens`) y Anthropic (`stop_reason`, `input_tokens`), ni detectar por qué un modelo se cortó a la mitad (`"length"` / `"max_tokens"`) o qué proveedor disparó el gasto de tokens.

```text
  call_llm_raw(prompt, provider="openai", transport=...)
        │
        ├──▶ POST /v1/chat/completions  (Authorization: Bearer <key>)
        │         └──▶ {"choices": [{"message": {"content": "..."}, "finish_reason": "stop"}],
        │               "usage": {"prompt_tokens": 12, "completion_tokens": 7}}
        ▼
  RawLLMReply(content="...", stop_reason="stop", input_tokens=12, output_tokens=7)
```

## Contrato de Funciones y Tipos (`starter.py`)

1. `RawLLMReply` (`dataclass(frozen=True, slots=True)`):
   - `content: str`
   - `stop_reason: str`
   - `input_tokens: int`
   - `output_tokens: int`

2. `build_openai_chat_request(model: str, prompt: str, *, system_prompt: str | None = None, max_tokens: int = 256, temperature: float = 0.0) -> dict[str, Any]`
   - Valida que `model` y `prompt` no estén vacíos y que `max_tokens > 0` (lanza `ValueError` si fallan).
   - Construye el diccionario JSON para `/v1/chat/completions` (`model`, `messages` con mensaje `"system"` opcional + `"user"`, `max_tokens`, `temperature`).

3. `parse_raw_llm_response(payload: dict[str, Any], *, provider: Literal["openai", "anthropic"] = "openai") -> RawLLMReply`
   - Para `"openai"`: extrae `choices[0]["message"]["content"]` (`""` si es `None`), `finish_reason` (default `"unknown"`) y `usage.prompt_tokens` / `usage.completion_tokens`.
   - Para `"anthropic"`: concatena los bloques `text` de `content` (`type == "text"`), lee `stop_reason` (default `"unknown"`) y `usage.input_tokens` / `usage.output_tokens`.
   - Lanza `ValueError` si `provider` no es soportado o faltan campos estructurales (`choices` vacío, `content` inválido).

4. `call_llm_raw(prompt, *, api_key, model="gpt-4o-mini", provider="openai", system_prompt=None, base_url=None, max_tokens=256, temperature=0.0, timeout=30.0, transport=None) -> RawLLMReply`
   - Valida `api_key` no vacía (`ValueError`).
   - Ejecuta `POST` con `httpx.Client(transport=transport, timeout=timeout)` hacia:
     - OpenAI: `{base_url or "https://api.openai.com/v1"}/chat/completions` con `Authorization: Bearer {api_key}`.
     - Anthropic: `{base_url or "https://api.anthropic.com/v1"}/messages` con `x-api-key: {api_key}` y `anthropic-version: 2023-06-01`.
   - Llama a `response.raise_for_status()`, decodifica JSON (`ValueError` si falla) y retorna `parse_raw_llm_response(...)`.

## Casos Borde que tu Código Debe Resistir
- `api_key` vacía o solo espacios: debe fallar antes de abrir cualquier petición HTTP.
- OpenAI con `message["content"] = None` o sin objeto `usage`, y Anthropic con múltiples bloques `{"type": "text", "text": ...}`.
- Errores HTTP (`401`, `429`, `500`) propagando `httpx.HTTPStatusError`, y respuestas HTTP `200` con HTML/texto no-JSON lanzando `ValueError`.
- Proveedor desconocido (`"bedrock"`) o payload sin `choices` lanzando `ValueError`.

## Cómo Probar tu Solución

```bash
# Tests deterministas offline (sin API key ni red):
uv run pytest week_00c_stack_warmup/w00_09_raw_llm_http_call/test_solution.py -v -m "not live"

# Opcional: incluir prueba real si tienes OPENAI_API_KEY o ANTHROPIC_API_KEY:
uv run pytest week_00c_stack_warmup/w00_09_raw_llm_http_call/test_solution.py -v
```
