# Módulo 0C: Stack Técnico del Curso (`week_00c_stack_warmup`)

> **Formato de estudio (20 / 35 / 15):** 20 min cápsula conceptual · 35 min live coding sobre `starter.py` · 15 min práctica inmediata con `pytest`.


## Cápsulas Teóricas OpenMAIC (20 min)

- Ver las **4 sesiones de 20 minutos** (slides, pizarra, prompt multi-agente y pregunta relámpago) en **[`lectures/`](./lectures/README.md)**.

## Ejercicios de la Semana

| Carpeta | ID | Tipo / Modo | Stack | Dificultad | Descripción |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [`w00_01_pydantic_typing`](./w00_01_pydantic_typing/) | `w00_01_pydantic_typing` | `implement` | `stack` | `warmup` | Tipado con `TypedDict`/`dataclass` y validación estricta con Pydantic v2 (`BaseModel`, `Field`, `model_validate_json`). |
| [`w00_02_token_generator`](./w00_02_token_generator/) | `w00_02_token_generator` | `implement` | `stack` | `warmup` | Generador con `yield` que emite palabras secuencialmente simulando *streaming* de tokens. |
| [`w00_03_async_timeouts`](./w00_03_async_timeouts/) | `w00_03_async_timeouts` | `implement` | `stack` | `warmup` | Lanzar 5 tareas concurrentes con `asyncio.gather` y `asyncio.wait_for` con *timeout* individual sin bloquear el resto. |
| [`w00_04_retry_decorator`](./w00_04_retry_decorator/) | `w00_04_retry_decorator` | `implement` | `stack` | `warmup` | Decorador `@retry` que captura excepciones específicas y reintenta 3 veces con *exponential backoff* (`1s`, `2s`, `4s`). |
| [`w00_05_dirty_json_parser`](./w00_05_dirty_json_parser/) | `w00_05_dirty_json_parser` | `implement` | `stack` | `warmup` | Extraer y parsear JSON envuelto en bloques Markdown o texto extra usando `json.loads` y `re`. |
| [`w00_06_manual_json_schema`](./w00_06_manual_json_schema/) | `w00_06_manual_json_schema` | `implement` | `stack` | `warmup` | Escribir a mano el JSON Schema de `buscar_orden(order_id: str, incluir_items: bool = False)` y compararlo contra `Pydantic.model_json_schema()`. |
| [`w00_07_httpx_async_client`](./w00_07_httpx_async_client/) | `w00_07_httpx_async_client` | `implement` | `stack` | `warmup` | Cliente `httpx.AsyncClient` con `Authorization: Bearer` y manejo diferenciado de `200`, `400`, `429` y `500`. |
| [`w00_08_sse_stream_reader`](./w00_08_sse_stream_reader/) | `w00_08_sse_stream_reader` | `implement` | `stack` | `warmup` | Consumir un stream *Server-Sent Events* (`data: {...}`) con `httpx.stream()` acumulando el texto en tiempo real. |
| [`w00_09_raw_llm_http_call`](./w00_09_raw_llm_http_call/) | `w00_09_raw_llm_http_call` | `implement` | `stack` *(live+mock)* | `warmup` | Petición `POST` cruda sin SDK a una API LLM para inspeccionar `usage`, `stop_reason` y `content` (`live`). |
| [`w00_10_cosine_similarity_numpy`](./w00_10_cosine_similarity_numpy/) | `w00_10_cosine_similarity_numpy` | `implement` | `stack` | `warmup` | Producto punto y similitud coseno vectorizada (`np.dot`, `np.linalg.norm`) entre 1 query y 100 documentos sin bucles `for`. |
| [`w00_11_hf_tokenizer_roundtrip`](./w00_11_hf_tokenizer_roundtrip/) | `w00_11_hf_tokenizer_roundtrip` | `implement` | `stack` | `warmup` | Cargar `transformers.AutoTokenizer`, codificar texto/código a IDs y verificar el *round-trip* de decodificación. |
| [`w00_12_sqlite_chat_history`](./w00_12_sqlite_chat_history/) | `w00_12_sqlite_chat_history` | `implement` | `stack` | `warmup` | Tabla `messages(session_id, role, content, created_at)` en `sqlite3`: inserción, consulta de últimos $N$ turnos y transacciones. |
| [`w00_13_pytest_mocking`](./w00_13_pytest_mocking/) | `w00_13_pytest_mocking` | `implement` | `stack` | `warmup` | 3 tests unitarios con `pytest` + `monkeypatch`/`unittest.mock` simulando respuestas HTTP sin red. |
| [`w00_14_frameworks_hello_world`](./w00_14_frameworks_hello_world/) | `w00_14_frameworks_hello_world` | `implement` | `stack` *(live+mock)* | `warmup` | Agente mínimo con 1 herramienta en OpenAI Agents SDK y LangGraph dentro de un entorno `uv` limpio (`live`). |

## Comandos Rápidos
```bash
# Correr todos los tests offline de esta semana
uv run pytest week_00c_stack_warmup -m 'not live'
```
