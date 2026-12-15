# `w00_13` — Testing Determinista sin Red con `pytest` y Mocking (`w00_13_pytest_mocking`)

- **Semana:** `week_00c_stack_warmup` · **Modo:** `implement` · **Stack:** `pytest` + `unittest.mock` + `httpx` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Implementar un cliente HTTP resiliente y utilidades de prueba verificables que dominen los 3 patrones esenciales de *mocking* en Python (`monkeypatch`, `unittest.mock.patch` / `AsyncMock`, y `httpx.MockTransport`) sin tocar la red.

## ¿Qué se rompe en producción sin esto?
Si tus tests unitarios hacen llamadas HTTP reales, fallan sin Wi-Fi, queman dinero en APIs y dependen de `time.sleep()` reales que vuelven lenta la CI. Por otro lado, si mockeas mal (`httpx.Response(200)` sin `request` asignado, o parchear en el módulo equivocado), tus tests pasan en falso o explotan con `RuntimeError: Cannot call raise_for_status() without request`.

```text
  3 Patrones de Mocking sobre el Cliente HTTP:
    1. monkeypatch           ──▶ LLM_API_KEY / LLM_BASE_URL + time.sleep sin espera real
    2. unittest.mock         ──▶ patch.object(httpx, "Client") / AsyncMock + build_mock_response
    3. httpx.MockTransport   ──▶ make_sequence_transport([500, 429, 200]) sin abrir sockets
```

## Contrato de Funciones y Tipos (`starter.py`)

1. `ServiceUnavailableError(RuntimeError)` y `ServiceResponse(status_code: int, payload: dict[str, Any], attempts: int)`

2. `load_api_config() -> tuple[str, str]`
   - Lee `LLM_BASE_URL` (default `"https://api.example.com"`) y `LLM_API_KEY` de `os.environ`.
   - Lanza `RuntimeError` si `LLM_API_KEY` no está definida o está en blanco. *(Probado con `monkeypatch.setenv` / `delenv`)*.

3. `build_mock_response(status_code: int, json_body: dict[str, Any] | None = None, *, url: str = "https://api.example.com/v1/health", method: str = "GET") -> httpx.Response`
   - Construye un `httpx.Response` completo con `request=httpx.Request(method, url)` adjunto, para que `.raise_for_status()` y `.json()` funcionen exactamente igual que en red real.

4. `make_sequence_transport(outcomes: Sequence[httpx.Response | Exception]) -> httpx.MockTransport`
   - Crea un `httpx.MockTransport` que reproduce en orden cada `Response` o lanza cada `Exception` de `outcomes` (útil para simular `503 -> 429 -> 200` o `httpx.ConnectError`).
   - Lanza `RuntimeError` si llegan más peticiones que elementos en `outcomes`.

5. `fetch_status_with_retry(endpoint: str, *, max_attempts: int = 3, transport: httpx.BaseTransport | None = None) -> ServiceResponse`
   - Obtiene `(base_url, api_key)` vía `load_api_config()` y ejecuta `GET` usando `httpx.Client(transport=transport, timeout=5.0)` con `Authorization: Bearer {api_key}`.
   - Reintenta **solo** ante `429`, `5xx` (`500..599`) o `httpx.TransportError`, esperando `time.sleep(0.1 * attempt)` entre intentos (usando `time.sleep` para permitir `monkeypatch`).
   - Errores `4xx` no reintentables (`400`, `401`, `404`) propagan `httpx.HTTPStatusError` inmediatamente sin reintentar.
   - Si agota `max_attempts`, lanza `ServiceUnavailableError`.

6. `async def async_fetch_completion(prompt: str, *, client: httpx.AsyncClient | None = None, transport: httpx.AsyncBaseTransport | None = None) -> dict[str, Any]`
   - Envía `POST {base_url}/v1/complete` con `{"prompt": prompt}` reutilizando `client` si se inyecta (o abriendo uno temporal con `transport`), valida `raise_for_status()` y retorna el `dict` JSON.

## Casos Borde que tu Código Debe Resistir
- `build_mock_response(503).raise_for_status()` debe lanzar `httpx.HTTPStatusError` (no `RuntimeError` por `request=None`).
- `401 Unauthorized` o `404 Not Found` debe abortar en el intento 1 sin invocar `time.sleep`.
- `make_sequence_transport` debe funcionar tanto con respuestas HTTP como con excepciones `httpx.ConnectError` y fallar explícitamente si se agota la secuencia.
- `async_fetch_completion` debe funcionar tanto con `unittest.mock.AsyncMock` como con `httpx.MockTransport` sin cerrar un `client` inyectado externamente.

## Cómo Probar tu Solución

```bash
uv run pytest week_00c_stack_warmup/w00_13_pytest_mocking/test_solution.py -v
```
