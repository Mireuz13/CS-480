# MP1 (Proyecto 08): Build a Model Client (`mp01_model_client`)

- **Semana:** `week_01_model_apis` (Semana 1: Model APIs, Tokenización y Streaming)
- **Alcance:** 27 pasos · ~2h · Cliente LLM de producción con historial multi-turno aislado, auto-continuación por truncamiento, JSON validado con Pydantic, streaming SSE y cálculo de costos USD.

## Objetivo (En 2 líneas)
Construir `ResilientModelClient`, un cliente de modelos desacoplado de SDKs externos (`ModelTransport`) capaz de resistir errores transitorios, continuar respuestas truncadas, validar JSON con re-prompting automático, ensamblar streams SSE fragmentados y facturar tokens con precisión.

## ¿Qué se rompe en producción sin esto?
Un `client.post(...)` ingenuo funciona en tu notebook y colapsa en producción por cinco fallas silenciosas:
1. Un `429 Rate Limit` tumba todo el flujo o ignora `Retry-After`.
2. La lista de historial compartida muta entre llamadas o queda contaminada tras una excepción.
3. Una respuesta larga se corta a mitad de un párrafo o JSON (`finish_reason == "length"`).
4. Un modelo razonador envuelve el JSON en `<think>...</think>` o Markdown, o viola tu esquema.
5. Un chunk TCP parte un JSON o un emoji UTF-8 (`"🚀"`) a la mitad durante streaming SSE.

## Arquitectura de `ResilientModelClient`

```text
  Usuario / Agente
        │
        ├──▶ complete() / complete_json() / stream_text()
        │         │
        │         ├── [Etapa 3] Snapshot inmutable de history + Auto-continuación (max_continuations)
        │         ├── [Etapa 4] strip <think> -> fences -> raw_decode -> Pydantic + Reprompt
        │         └── [Etapa 5] iter_sse_events() (UTF-8 incremental + líneas partidas + [DONE])
        │                   │
        │                   ▼
        │             [Etapa 2] Retry Loop (TransientError: backoff + jitter + Retry-After | PermanentError: fail-fast)
        │                   │
        │                   ▼
        └───────▶ [Etapa 1] ModelTransport (generate / stream) ──▶ UsageStats + ModelPricing (USD)
```

---

## Ruta Incremental por Etapas (27 Pasos · ~2h)

Los contratos de datos, excepciones y el protocolo `ModelTransport` ya están definidos en [`starter.py`](./starter.py). Implementa etapa por etapa en orden:

### Etapa 1 (Pasos 1–6 · ~20 min): Transport & Modelos de Respuesta/Uso
Revisa y comprende los contratos inmutables (`@dataclass(frozen=True, slots=True)`) en `starter.py`:
1. **`ModelMessage`:** `role` (`"system" | "user" | "assistant" | "tool"`), `content`, `name`, método `to_dict()`.
2. **`UsageStats`:** `input_tokens`, `output_tokens`, `cached_tokens`, `reasoning_tokens`; propiedad `uncached_input_tokens = max(0, input_tokens - cached_tokens)` y suma `+`.
3. **`ModelPricing`:** tarifas por **1,000,000 tokens** (`input_per_million`, `output_per_million`, opcionales `cached_input_per_million` y `reasoning_per_million`).
4. **`ModelResponse` & `StreamEvent`:** `finish_reason` + propiedad `is_truncated` (`"length"` o `"max_tokens"`).
5. **Jerarquía de errores:** `ModelClientError` -> `TransientError(status_code, retry_after)`, `PermanentError(status_code)`, `StructuredValidationError(attempts, last_raw_text, last_error)`.
6. **`ModelTransport(Protocol)`:** interfaz desacoplada con `generate(...) -> ModelResponse` y `stream(...) -> Iterable[str | bytes]`.

### Etapa 2 (Pasos 7–12 · ~25 min): Retries & Cálculo de Costos
7. Implementa `calculate_cost_usd(usage, pricing)` evitando el doble cobro de `cached_tokens` y dividiendo entre `1_000_000.0`.
8. Implementa `compute_backoff_delay(...)` con crecimiento exponencial acotado por `max_delay`, *jitter* simétrico determinista vía `rng` y piso mínimo `retry_after`.
9. Implementa las propiedades `total_usage` y `total_cost_usd` en `ResilientModelClient`.
10. Crea el bucle de reintentos (`1 + max_retries` intentos totales) que reintenta solo sobre `TransientError` llamando a `self._sleep_fn(delay)`.
11. Asegura *fail-fast* inmediato (0 sleeps, 0 reintentos) ante `PermanentError` (ej. HTTP `400`).
12. Garantiza que los fallos agotados no ensucien `history` ni sumen tokens inexistentes.

### Etapa 3 (Pasos 13–18 · ~25 min): Historial & Continuación de Respuestas Truncadas
13. Implementa `@property def history` devolviendo `tuple[ModelMessage, ...]` (instantánea inmutable) y `@property def last_response`.
14. Implementa `clear_history(keep_system=True)` preservando el acumulador de costos de sesión.
15. Aísla cada llamada pasando `tuple(...)` al transporte para que llamadas futuras no muten snapshots previos.
16. Implementa `continue_if_truncated(response, *, context_messages, ...)`: si `response.is_truncated`, reenvía el texto acumulado + prompt de continuación hasta `max_continuations` veces, concatenando partes sin `.strip()` y sumando `usage` y `cost_usd` sin duplicar la llamada inicial.
17. Implementa `complete(prompt, ...)` integrando retries, auto-continuación y registro atómico del turno `[user, assistant]` en `self._history` (ocultando los prompts internos de continuación).
18. Valida que `auto_continue=False` o `max_continuations=0` detienen la continuación al primer turno.

### Etapa 4 (Pasos 19–22 · ~25 min): Salida JSON Validada con Pydantic
19. Implementa `strip_reasoning_blocks(text)` eliminando bloques `<think>...</think>` cerrados o truncados al final.
20. Implementa `extract_json_from_reply(reply)` siguiendo el orden: limpiar `<think>` -> bloques cercados Markdown -> `json.JSONDecoder().raw_decode` -> `ValueError` si no existe `dict` o `list`.
21. Implementa `complete_json(prompt, response_model, ...)` reutilizando retries + auto-continuación y validando con `response_model.model_validate(parsed)`.
22. Ante `ValueError` o `pydantic.ValidationError`, ejecuta re-prompting correctivo en un historial temporal (hasta `max_json_retries` reintentos):
    - Si tiene éxito: registra solo `[user(prompt), assistant(json_valido)]` en `self._history` y retorna el modelo tipado `ModelT`.
    - Si agota intentos: lanza `StructuredValidationError` **sin contaminar `self._history`**, manteniendo contabilizado el costo USD de todos los intentos facturados.

### Etapa 5 (Pasos 23–27 · ~25 min): Streaming SSE + Contratos Finales
23. Implementa `iter_sse_events(chunks)` usando `codecs.getincrementaldecoder("utf-8")` para ensamblar secuencias UTF-8 multibyte partidas entre chunks.
24. Soporta líneas partidas entre chunks, múltiples eventos por chunk (`\r\n` y `\n`), comentarios `: keep-alive`, cabeceras `event:`/`id:`, extracción de deltas OpenAI/Anthropic/simples, `finish_reason`, `usage` y marcador `data: [DONE]`.
25. Haz *flush* de la última línea si el stream termina sin `\n` final y lanza `ValueError` ante JSON truncado o corrupto.
26. Implementa `stream_text(prompt, ...)` validando argumentos de forma *eager* (antes de retornar el iterador), reintentando `TransientError` solo si aún no se emitió ningún delta, y auto-continuando si el stream termina con `finish_reason` truncado.
27. Commitea el turno completo en `self._history` y `self._last_response` únicamente al completarse el stream sin errores.

---

## Casos Borde Críticos que tu Código Debe Resistir
- `cached_tokens > input_tokens` en telemetría anómala no debe producir costos negativos (`max(0, input - cached)`).
- Fallar con `PermanentError` (`400`) o `StructuredValidationError` jamás debe dejar mensajes huérfanos en `client.history`.
- Un carácter UTF-8 de 4 bytes (`"🚀"`) partido entre dos chunks `bytes` de SSE debe decodificarse intacto.
- Un JSON truncado dentro de `data: {"delta": "ab` al EOF del stream debe lanzar `ValueError`.

## Cómo Probar tu Solución

```bash
# Ejecutar toda la suite determinista offline de MP1 sobre tu starter.py:
uv run pytest week_01_model_apis/mp01_model_client/ -v -m "not live"

# Auditar el estado completo con Ruff y Mypy:
uv run ruff check week_01_model_apis/mp01_model_client/
uv run mypy week_01_model_apis/mp01_model_client/starter.py
```