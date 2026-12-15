# Notas de Solución y Rúbrica — Prueba Quincenal 2 (`exam_02_apis_streaming`)

> **Uso exclusivo posterior al intento cronometrado:** Revisa estas notas solo después de completar los 45 minutos de las Estaciones 1–3.

---

## Estación 1 — Autopsia Resuelta (`station_1_bug_autopsy.md`)

### 1. Causa raíz (Framing TCP/SSE + Supresión de excepciones)
- **TCP es un flujo de bytes, no de mensajes SSE:** En la línea `async for raw_chunk in resp.aiter_bytes():` seguida de `raw_chunk.decode("utf-8", errors="ignore").split("\n\n")` (`L40–L41`), el código asume que cada chunk entregado por el socket contiene secuencias UTF-8 completas y bloques SSE completos terminados en `\n\n`.
- **Pérdida silenciosa de UTF-8:** Si un carácter multi-byte (`"á"`, `"€"`, `"🚀"`) queda partido entre dos paquetes TCP, `decode("utf-8", errors="ignore")` **borra silenciosamente** los bytes huérfanos en ambos bordes sin lanzar `UnicodeDecodeError`.
- **Pérdida silenciosa de eventos partidos:** Cuando un JSON queda partido entre `chunk_1` y `chunk_2`, `.split("\n\n")` produce dos cadenas truncadas; `json.loads(...)` falla en ambas, pero `except json.JSONDecodeError: continue` (`L47–L48`) **traga la excepción** y descarta ambas mitades.
- **Violación de sintaxis SSE (`L42–L43`):** `line = block.strip()` + `if not line.startswith("data:")` descarta bloques completos que comienzan con un comentario `: keepalive\n` o una cabecera `event: delta\n` antes de `data: {...}`, y no concatena múltiples líneas `data:` dentro del mismo bloque.

### 2. Traza de falla silenciosa (Estado en retries + `400` / `429`)
- **(a) Traza de `attempt=0` $\rightarrow$ `httpx.ReadError` $\rightarrow$ `attempt=1`:**
  1. `text_parts` y `tool_calls` se inicializan **fuera** del bucle `for attempt in range(max_attempts):` (`L31–L32`).
  2. En `attempt=0`, la función lee el primer evento completo y muta el estado compartido: `text_parts = ["Hola "]` y `tool_calls = {0: {"name": "lookup", "args": "{\"id\":"}}`.
  3. Al lanzarse `httpx.ReadError`, el bloque `except httpx.TransportError:` (`L57–L58`) duerme `0.5 s` y pasa a `attempt=1` **sin limpiar** `text_parts` ni `tool_calls`.
  4. En `attempt=1`, el servidor reenvía la generación completa y la función concatena encima del estado sucio:
     - `text`: `"Hola Hola mundo"`
     - `tool_calls[0]["name"]`: `"lookuplookup"`
     - `tool_calls[0]["args"]`: `'{"id":{"id": 42}'` (JSON inválido silencioso sin lanzar excepción).
- **(b) Comportamiento ante `400` y `429`:**
  - **`400 Bad Request` (`{"error": "invalid_model"}`):** No entra al `if resp.status_code in (429, 500, 502, 503):` (`L37`) ni existe `raise_for_status()`. El body JSON no empieza por `data:`, así que el bucle termina en 0 eventos y `L56` retorna `{"text": "", "tool_calls": {}}` como si fuera una respuesta exitosa vacía (durmiendo `0 s`).
  - **`429` con `Retry-After: 10` (3 veces):** Ignora el header `Retry-After`; duerme exactamente `0.5 + 1.0 + 2.0 = 3.5 s` en total (sin *jitter*), agota el `for` y `L60` retorna silenciosamente `{"text": "", "tool_calls": {}}` en lugar de lanzar una excepción.

### 3. Impacto del "hotfix" ingenuo
Eliminar `except json.JSONDecodeError` y agregar `text_parts.clear()` en `except httpx.TransportError` **no** arregla el cliente y deja al menos 4 fallos graves en producción:
1. **Crash por framing TCP:** Cualquier evento SSE legítimo partido entre dos chunks TCP ahora lanza `json.JSONDecodeError` no capturado y aborta peticiones sanas porque sigue sin existir un buffer incremental hasta `\n\n`.
2. **Fuga de `tool_calls` y retries `429`/`5xx`:** `tool_calls.clear()` no se añadió (y un reintento disparado por `continue` tras `503`/`429` o error en `except` sin resetear ambos contenedores conserva estado previo); además, `text_parts.clear()` sigue sin proteger `400` ni el retorno silencioso tras agotar `max_attempts`.
3. **Truncamiento silencioso y crash en `usage`:** No verifica si llegó `data: [DONE]` ni `finish_reason`, y `event["choices"][0]` (`L49`) lanza `IndexError` si el proveedor envía el chunk final de `usage` con `"choices": []`.
4. **Tormenta sincronizada (`429`):** Ignora `Retry-After` y usa backoff determinista sin *jitter*, sincronizando reintentos de múltiples workers contra el límite del proveedor.

### 4. Corrección estructural (Núcleo de solución)
```python
import codecs
import random

RETRYABLE_STATUS = {429, 500, 502, 503, 504}


def _retry_delay(resp: httpx.Response | None, attempt: int, base: float = 0.5, cap: float = 10.0) -> float:
    jitter_delay = random.uniform(0.0, min(cap, base * (2**attempt)))
    if resp is not None and (ra := resp.headers.get("Retry-After")):
        try:
            return max(jitter_delay, float(ra))
        except ValueError:
            pass
    return jitter_delay


async def stream_completion_resilient(
    client: httpx.AsyncClient,
    url: str,
    payload: dict[str, Any],
    max_attempts: int = 3,
) -> dict[str, Any]:
    last_exc: Exception | None = None
    for attempt in range(max_attempts):
        # Estado aislado por intento
        text_parts: list[str] = []
        tool_calls: dict[int, dict[str, str]] = {}
        decoder = codecs.getincrementaldecoder("utf-8")("strict")
        buffer, done_seen, finish_reason = "", False, None

        try:
            async with client.stream("POST", url, json=payload) as resp:
                if resp.status_code in RETRYABLE_STATUS:
                    if attempt == max_attempts - 1:
                        resp.raise_for_status()
                    await asyncio.sleep(_retry_delay(resp, attempt))
                    continue
                if 400 <= resp.status_code < 500:
                    resp.raise_for_status()  # Aborto inmediato en 400/401/403/404

                async for raw_chunk in resp.aiter_bytes():
                    buffer = (buffer + decoder.decode(raw_chunk, final=False)).replace("\r\n", "\n")
                    while "\n\n" in buffer:
                        block, buffer = buffer.split("\n\n", 1)
                        data = "\n".join(
                            (ln[6:] if ln.startswith("data: ") else ln[5:])
                            for ln in block.split("\n")
                            if ln.startswith("data:")
                        )
                        if not data:
                            continue
                        if data.strip() == "[DONE]":
                            done_seen = True
                            break
                        event = json.loads(data)
                        choices = event.get("choices") or []
                        if not choices:
                            continue
                        choice = choices[0]
                        if choice.get("finish_reason") is not None:
                            finish_reason = choice["finish_reason"]
                        delta = choice.get("delta") or {}
                        if content := delta.get("content"):
                            text_parts.append(content)
                        for tc in delta.get("tool_calls") or []:
                            slot = tool_calls.setdefault(tc["index"], {"name": "", "args": ""})
                            fn = tc.get("function") or {}
                            if fn.get("name") and not slot["name"]:
                                slot["name"] = fn["name"]
                            if fn.get("arguments"):
                                slot["args"] += fn["arguments"]
                    if done_seen:
                        break
                if not done_seen:
                    raise httpx.RemoteProtocolError("SSE stream closed before [DONE]")
                return {
                    "text": "".join(text_parts),
                    "tool_calls": tool_calls,
                    "finish_reason": finish_reason,
                }
        except (httpx.TransportError, json.JSONDecodeError, UnicodeDecodeError) as exc:
            last_exc = exc
            if attempt == max_attempts - 1:
                raise
            await asyncio.sleep(_retry_delay(None, attempt))

    raise RuntimeError("Retries exhausted") from last_exc
```

### Rúbrica Estación 1 (10 pts)
| Criterio | Puntos |
| :--- | :---: |
| Explica fragmentación UTF-8 (`errors="ignore"`) + framing `\n\n` + supresión `JSONDecodeError` + líneas `:`/`event:` | 3 |
| Traza exacta de duplicación de `text`/`tool_calls` en retry y comportamiento silencioso ante `400` y `429` | 3 |
| Identifica por qué el "hotfix" ingenuo rompe chunks partidos legítimos, mantiene fugas y sufre sin *jitter* | 2 |
| Propone corrección estructural (decoder/buffer incremental, estado aislado, `[DONE]`, `400` vs `429` con `Retry-After` + jitter) | 2 |

---

## Estación 2 — Cálculos Cuantitativos y Matriz (`station_2_tradeoffs.md`)

### Cálculos de Referencia (Back-of-the-Envelope)

1. **Volumen base (TPM y requests mensuales):**
   - Peticiones por mes ($8\text{ h/día} \times 22\text{ días}$): $500 \times 60 \times 8 \times 22 = \mathbf{5{,}280{,}000\text{ req/mes}}$.
   - Tokens base por petición (`tier-fast`): $650\text{ in} + 200\text{ out} = \mathbf{850\text{ tokens/req}}$.
   - **Consumo TPM base a 500 req/min:** $500 \times 850 = \mathbf{425{,}000\text{ TPM}}$ (utilización del **94.4%** del límite de **450,000 TPM**; margen libre de apenas **25,000 TPM = 5.56%**).

2. **Impacto de reintentos sobre TPM (Diseño A vs Diseño C):**
   - **Diseño A:** 6% errores de JSON + 2% red $\approx 8\%$ reintentos completos ($1.08\times$, o $1/(1-0.08) = 1.087\times$ en serie geométrica):
     $$425{,}000 \times 1.08 = \mathbf{459{,}000\text{ TPM}} > 450{,}000\text{ TPM}$$
     Cruza el techo de TPM en operación normal, disparando `429` con `Retry-After: 5–15 s` y retroalimentando una tormenta de cola por usar backoff fijo `1.0 s` sin *jitter*.
   - **Diseño C:** Con `response_format` (`strict: true`), los errores de esquema bajan de 6% a < 0.1% ($\sim 0.6\%\text{–}1.0\%$ de reintentos totales con red):
     $$425{,}000 \times 1.01 = \mathbf{429{,}250\text{ TPM}} < 450{,}000\text{ TPM}$$

3. **Consumo TPM de Diseño B (`tier-frontier`):**
   - Tokens/req con 450 tokens de razonamiento: $650\text{ in} + (450 + 200)\text{ out} = \mathbf{1{,}300\text{ tokens/req}}$.
   - TPM a 500 req/min: $500 \times 1{,}300 = \mathbf{650{,}000\text{ TPM}}$ (**+44.4%** sobre el límite de 450,000 TPM).
   - TTFT percibido con `stream=False`: equivale a la latencia de respuesta completa (**~1,800 ms** $\gg$ **350 ms**).

4. **Presupuesto mensual LLM (5.28M req/mes):**
   - **Diseño C (`tier-fast`, ~1% overhead de red):**
     - Input: $5.28\text{M} \times 1.01 \times 650 = 3{,}466.3\text{ M tokens} \times \$0.15\text{/1M} = \$519.95$.
     - Output: $5.28\text{M} \times 1.01 \times 200 = 1{,}066.6\text{ M tokens} \times \$0.60\text{/1M} = \$639.94$.
     - **Total Diseño C:** **~\$1,160 / mes** (cumple $\le \$2,000$).
   - **Diseño A (`tier-fast`, ~8% reintentos):** **~\$1,240 / mes** (cumple presupuesto, pero viola TPM y fuga JSON inválido).
   - **Diseño B (`tier-frontier`):**
     - Input: $5.28\text{M} \times 650 \times \$2.50\text{/1M} = \$8{,}580.00$.
     - Output: $5.28\text{M} \times 650 \times \$10.00\text{/1M} = \$34{,}320.00$.
     - **Total Diseño B:** **\$42,900 / mes** (**21.45x** el presupuesto).

5. **TTFT y *Full Jitter*:**
   - En Diseño C, el *token bucket* local toma microsegundos en memoria cuando hay cuota y el parser SSE incremental no bloquea esperando `[DONE]`, manteniendo el TTFT p95 en **~260–280 ms** (< 350 ms).
   - Ante `429`, `sleep = max(retry_after, random.uniform(0, min(cap, base * 2**attempt)))` desincroniza las ráfagas de 20 req/s evitando rebotar contra la ventana deslizante de 450,000 TPM.

### Matriz Comparativa de los 3 Diseños

| Diseño | Qué gana | Qué sacrifica | Cuándo falla |
| :--- | :--- | :--- | :--- |
| **A (Passthrough + prompt-only + retry fijo)** | TTFT p95 mínimo (~240 ms) y código mínimo sin *token bucket* ni parser incremental. | Reintentos del 6% + 2% elevan TPM a **~459,000**; filtra JSON corrupto al cliente antes de `[DONE]`; backoff fijo de `1s` sincroniza tormentas `429`. | Falla bajo tráfico sostenido de **500 req/min** (viola **450,000 TPM** y rompe validación estricta en consumidores streaming). |
| **B (`stream=False` + `tier-frontier` + Guard)** | < 0.2% de fallos de esquema y cero fugas de JSON incompleto al cliente sin lógica SSE compleja. | TTFT sube a **~1,800 ms** (5.1x sobre SLA); **650,000 TPM**; costo **\$42,900/mes** (21.45x presupuesto). | Falla desde el minuto 1 en **TTFT (< 350 ms)**, **TPM (450k)** y **presupuesto (\$2,000/mes)**. |
| **C (Streaming + `json_schema strict` + Limiter dual + Parser incremental)** | Cumple **TTFT p95 ~265 ms**, **~429,250 TPM**, **~\$1,160/mes** y validación Pydantic estricta sin tormentas `429`. | Mayor complejidad (framing SSE + parser incremental + estimación local de TPM + contrato `delta`/`validated` hacia el frontend). | Falla si ráfagas sostenidas > 525 req/min o prompts > 700 tokens saturan la cola del *token bucket* (> 85 ms en cola rompe TTFT < 350 ms) sin *load shedding*. |

### Recomendación Cuantitativa
Adoptar el **Diseño C** (~**\$1,160/mes**, **~429,250 TPM**, **TTFT p95 ~265 ms**). Dado que el margen real hasta 450,000 TPM es de apenas **~4.6–5.5% (~20k–25k TPM)**, el gateway debe acoplar al *token bucket* dual: (1) **fail-fast / load shedding HTTP `429`** si la espera estimada en cola local supera **60 ms** (protegiendo el SLA de TTFT < 350 ms), y (2) **tope estricto de `max_tokens=300`** junto con compactación/caché de prompts repetitivos para ampliar el colchón de TPM.

### Rúbrica Estación 2 (10 pts)
| Criterio | Puntos |
| :--- | :---: |
| Cálculos exactos de TPM base (`425k`), margen (`~5.5%`), exceso en Diseño A (`~459k`) y Diseño B (`650k`) | 3 |
| Análisis de costo mensual (`~$1,160` en C vs `$42,900` en B frente a `$2,000/mes`) | 2 |
| Evaluación correcta de TTFT p95 (`< 350 ms`), fuga de streaming inválido en A y bloqueo `stream=False` en B | 2.5 |
| Diagnóstico del valor de `json_schema strict`, `Retry-After` + *Full Jitter* y salvaguarda para picos en Diseño C | 2.5 |

---

## Estación 3 — Nota de Verificación (`station_3_code_surgery/`)

El código defectuoso en [`starter.py`](./station_3_code_surgery/starter.py) falla en 7 de los 10 tests deterministas de [`test_surgery.py`](./station_3_code_surgery/test_surgery.py) (aprobando únicamente los 3 *smoke tests* ASCII de 1 evento por chunk):
- No usa `codecs.getincrementaldecoder("utf-8")("strict")` ni buffer persistente por `\n\n` (con normalización `\r\n` $\rightarrow$ `\n` tras concatenar).
- Descarta eventos `data:` sin espacio tras `:`, bloques con múltiples líneas `data:` y comentarios `:`.
- Lanza `IndexError` en `event["choices"][0]` cuando llega el chunk final de `usage` con `"choices": []`.
- Suma `fn["name"]` en lugar de fijar el primer valor no vacío y no ordena `tool_calls` por `index`.
- Su `break` solo sale del bucle de líneas interno y sigue consumiendo chunks posteriores a `data: [DONE]`.

La solución de referencia en [`solution.py`](./station_3_code_surgery/solution.py) resuelve todos estos casos pasando **10/10** pruebas offline.
