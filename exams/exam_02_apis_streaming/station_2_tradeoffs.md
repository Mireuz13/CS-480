# Estación 2 — Decisión de Arquitectura / Trade-offs (15 min)

- **Prueba:** `exam_02_apis_streaming` (Módulo 0C + Semana 1)
- **Foco:** Control de TPM/RPM en gateways streaming, presupuesto de latencia TTFT, *jitter* en reintentos, Structured Outputs y validación JSON estricta.

## Escenario de Producción

Estás diseñando un *gateway* de inferencia en Python (`FastAPI` + `httpx.AsyncClient`) para extraer entidades estructuradas en tiempo real hacia un frontend interactivo. El tráfico en horario laboral (**8 h/día, 22 días/mes = 5,280,000 req/mes**) es de **500 req/min sostenidas** (~**8.33 req/s** promedio, con ráfagas pico de **20 req/s**).

El proveedor upstream (Tier 3) impone dos límites duros por minuto en ventana deslizante:
- **RPM máximo:** `600 RPM`
- **TPM máximo estricto:** **`450,000 TPM`** (suma de tokens de entrada + salida; cualquier exceso dispara `429 Too Many Requests` con header `Retry-After: 5–15 s`).

Cada petición típica consume **650 tokens de entrada** (system prompt + JSON Schema + documento) y genera **200 tokens de salida JSON** (`max_tokens = 400`), es decir **850 tokens/req** en promedio.

**SLAs y Restricciones Duras:**
1. **TTFT p95 < 350 ms:** Tiempo desde que llega la petición al gateway hasta emitir el primer token/evento útil al cliente.
2. **Cero violaciones sostenidas de TPM (<= 450,000 TPM).**
3. **Presupuesto mensual LLM <= \$2,000 USD/mes.**
4. **Validación JSON estricta (Pydantic v2):** Ningún consumidor final debe recibir o aceptar un objeto JSON malformado como salida válida.

**Modelos disponibles del proveedor:**
- **Modelo Rápido (`tier-fast`):** \$0.15 / 1M input tokens, \$0.60 / 1M output tokens. TTFT p95 ~**240 ms**. Con `response_format={"type": "json_schema", "strict": true}`, su tasa de error de esquema es **< 0.1%**; sin `response_format` (solo prompt *"Responde únicamente JSON"*), el **6%** de respuestas rompe el esquema (Markdown extra, preámbulos o campos faltantes).
- **Modelo Frontier Razonador (`tier-frontier`):** \$2.50 / 1M input tokens, \$10.00 / 1M output tokens. TTFT p95 ~**1,100 ms** (~**1,800 ms** para respuesta completa). Emite ~**450 tokens internos de razonamiento** previos a los 200 tokens de JSON (**650 output tokens** totales), con tasa de error de esquema **< 0.2%**.

## Alternativas de Diseño a Evaluar

- **Diseño A — Streaming Passthrough Directo + Validación Post-Stream (`tier-fast`, solo prompt):**
  Usa `httpx.AsyncClient.stream()` hacia `tier-fast` sin `response_format` estricto (confiando en el system prompt). Reenvía cada delta SSE al cliente en cuanto llega, y al recibir `[DONE]` valida el JSON completo con `Model.model_validate_json()`. Si la validación falla (~6% de casos) o hay error de red (~2%), reintenta la petición completa desde cero con backoff fijo `1.0 s` (sin *jitter* ni lectura de `Retry-After`) y emite un evento de reemplazo al cliente.

- **Diseño B — Buffer Completo Non-Streaming (`stream=False`) en `tier-frontier` + Pydantic Guard:**
  Desactiva el streaming (`stream=False`) y enruta el 100% del tráfico a `tier-frontier` aprovechando su < 0.2% de error de esquema. Protege el pool `httpx.AsyncClient` con `asyncio.Semaphore(40)`, valida la respuesta completa con `Model.model_validate_json()` en memoria y recién entonces responde al cliente con HTTP `200 OK` (garantizando cero fugas de JSON corrupto).

- **Diseño C — Streaming con Structured Outputs Nativo + Rate Limiter Dual Local + Parser Incremental (`tier-fast`):**
  Enruta a `tier-fast` activando `response_format={"type": "json_schema", "strict": true}` (< 0.1% error de formato) sobre un único `httpx.AsyncClient` persistente. Incorpora un *token bucket* local dual (RPM + estimador conservador de TPM basado en tokens de entrada + reserva de `max_tokens`) con cola acotada, reintentos con **Exponential Backoff + Full Jitter respetando `Retry-After`** (abortando en `400`), y un parser SSE incremental que valida el payload final con `model_validate_json()` antes de emitir el evento terminal `validated` (o `error` explícito).

## Consigna (15 min)

Para **cada** diseño (**A**, **B** y **C**), responde exactamente en **3 bullets concisos** respaldados por cálculos numéricos (TPM, TTFT, costo mensual y comportamiento bajo fallos):

1. **Qué gana:** Ventaja concreta en latencia, simplicidad, costo o garantía de esquema.
2. **Qué sacrifica:** Costo oculto en TPM, presupuesto, latencia percibida, complejidad o fuga de errores.
3. **Cuándo falla:** Condición o umbral cuantitativo exacto bajo el cual rompe alguno de los 4 SLAs del escenario.

Cierra con una **recomendación cuantitativa** (3–4 líneas) justificando el diseño elegido y qué salvaguarda adicional requiere el margen de TPM disponible.
