# `w00_07` — Cliente Asíncrono `httpx` y Manejo de Errores HTTP (`w00_07_httpx_async_client`)

- **Semana:** `week_00c_stack_warmup` · **Modo:** `implement` · **Stack:** `stack` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Construir `AsyncLLMClient` sobre `httpx.AsyncClient` con cabecera `Authorization: Bearer <api_key>`, soporte de `transport` inyectable (`httpx.MockTransport`) y clasificación explícita de respuestas `200`, `400`, `429` y `500`.

## ¿Qué se rompe en producción sin esto?
Llamar `response.raise_for_status()` a ciegas trata igual un `400 Bad Request` (bug de tu payload que **jamás** debe reintentarse) que un `429 Rate Limit` (transitorio con cabecera `Retry-After`) o un `500 Server Error`. Además, no reutilizar `httpx.AsyncClient` dentro de `async with` agota descriptores TCP/TLS y acoplar el cliente impide testearlo offline con `MockTransport`.

```text
  POST /chat/completions  (Authorization: Bearer <api_key>)
        │
        ├── 2xx (200) ──▶ dict JSON parseado
        ├── 400 / 4xx ──▶ BadRequestError (retryable=False)
        ├── 429       ──▶ RateLimitError  (retryable=True, retry_after=float | None)
        └── 5xx (500) ──▶ ServerError     (retryable=True)
```

## Contrato de Clases (`starter.py`)

1. Jerarquía de excepciones (*ya definidas en `starter.py`*):
   - `LLMClientError(status_code: int, detail: str, retryable: bool = False)`
   - `BadRequestError(status_code: int, detail: str)` (`retryable=False`)
   - `RateLimitError(detail: str, retry_after: float | None = None, status_code: int = 429)` (`retryable=True`)
   - `ServerError(status_code: int, detail: str)` (`retryable=True`)

2. `AsyncLLMClient`:
   - `__init__(api_key: str, base_url: str = "https://api.example.com/v1", *, timeout: float = 10.0, transport: httpx.AsyncBaseTransport | None = None)`
     - Valida que `api_key` no esté vacío/espacios y `timeout > 0` (`ValueError`).
     - Configura `httpx.AsyncClient` con `base_url`, `headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}`, `timeout` y `transport`.
   - Soporte completo de *async context manager* (`__aenter__`, `__aexit__`) y `aclose()`.
   - `async def post_json(self, endpoint: str, payload: dict[str, Any]) -> dict[str, Any]`:
     - Envía `POST` con `json=payload`.
     - En `2xx`, retorna el `dict` JSON (o lanza `LLMClientError` si el cuerpo no es JSON objeto válido).
     - En `429`, parsea `Retry-After` numérico como `float` (o `None` si falta/no es numérico) y lanza `RateLimitError`.
     - En otros `4xx` (`400`, `401`, `403`, `404`), lanza `BadRequestError`.
     - En `5xx` (`500`, `502`, `503`), lanza `ServerError`.

## Casos Borde que tu Código Debe Resistir
- Inyección de `httpx.MockTransport` para ejecutar toda la suite 100% offline.
- Verificación exacta del header `Authorization: Bearer <api_key>`.
- Cabecera `Retry-After` en `429`: entero (`"3"` -> `3.0`), decimal (`"1.5"` -> `1.5`), ausente (`None`) o fecha HTTP no numérica (`None` sin crashear).
- Cuerpo de error en JSON (`{"error": {"message": "..."}}` o `{"detail": "..."}`) o texto plano.
- Respuesta `200` con cuerpo no-JSON o JSON no-objeto (`[1, 2]`): lanza `LLMClientError`.

## Cómo Probar tu Solución

```bash
uv run pytest week_00c_stack_warmup/w00_07_httpx_async_client/test_solution.py -v
```
