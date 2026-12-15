# Estación 1 — Autopsia de un Bug Silencioso (15 min)

- **Prueba:** `exam_02_apis_streaming` (Módulo 0C + Semana 1)
- **Foco:** Framing de Server-Sent Events (SSE), decodificación UTF-8 en chunks TCP, estado mutable en reintentos y manejo diferenciado de códigos HTTP (`400`, `429`, `5xx`).

## Contexto de Producción

Un servicio de soporte automatizado consume un endpoint compatible con OpenAI en modo `stream=True` para recibir texto y llamadas a herramientas (`tool_calls`). El helper siguiente aprobó todos los tests unitarios locales (que mockean respuestas `200 OK` enviando exactamente **1 evento SSE ASCII completo por chunk**) y **corre en producción sin lanzar jamás una excepción**.

Sin embargo, las trazas de producción reportan tres anomalías recurrentes:
1. Acentos y emojis desaparecen en respuestas largas, y bloques completos de texto o argumentos JSON de herramientas simplemente se evaporan.
2. Tras micro-cortes de red que activan un reintento, los argumentos de `tool_calls` llegan con JSON duplicado e inválido (ej. `'{"city": "Mad{"city": "Madrid"}'`).
3. Cuando el proveedor devuelve `400 Bad Request` o agota los reintentos por `429`, el servicio responde `""` como si el modelo hubiera terminado normalmente.

```python
from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx


async def stream_completion_with_retry(
    client: httpx.AsyncClient,
    url: str,
    payload: dict[str, Any],
    max_attempts: int = 3,
) -> dict[str, Any]:
    text_parts: list[str] = []
    tool_calls: dict[int, dict[str, str]] = {}

    for attempt in range(max_attempts):
        try:
            async with client.stream("POST", url, json=payload) as resp:
                if resp.status_code in (429, 500, 502, 503):
                    await asyncio.sleep(0.5 * (2**attempt))
                    continue
                async for raw_chunk in resp.aiter_bytes():
                    for block in raw_chunk.decode("utf-8", errors="ignore").split("\n\n"):
                        line = block.strip()
                        if not line.startswith("data:") or line == "data: [DONE]":
                            continue
                        try:
                            event = json.loads(line[5:].strip())
                        except json.JSONDecodeError:
                            continue
                        delta = event["choices"][0]["delta"]
                        if content := delta.get("content"):
                            text_parts.append(content)
                        for tc in delta.get("tool_calls", []):
                            slot = tool_calls.setdefault(tc["index"], {"name": "", "args": ""})
                            slot["name"] += tc.get("function", {}).get("name", "")
                            slot["args"] += tc.get("function", {}).get("arguments", "")
            return {"text": "".join(text_parts), "tool_calls": tool_calls}
        except httpx.TransportError:
            await asyncio.sleep(0.5 * (2**attempt))

    return {"text": "".join(text_parts), "tool_calls": tool_calls}
```

## Preguntas de Diagnóstico (15 min)

1. **Causa raíz (Framing SSE + Silencio):** ¿Por qué este cliente pierde tokens, corrompe caracteres multi-byte UTF-8 (`"á"`, `"€"`, `"🚀"`) y descarta eventos precedidos por comentarios `: keepalive` o líneas `event:` **sin lanzar jamás** `JSONDecodeError` ni `UnicodeDecodeError`? Explica qué invariantes de TCP y del estándar SSE viola el bloque `aiter_bytes()` + `.split("\n\n")`.
2. **Traza de falla silenciosa (Estado en retries + HTTP `400`/`429`):**
   - **(a)** Traza paso a paso qué diccionario retorna la función si en `attempt=0` recibe `data: {"choices":[{"delta":{"content":"Hola ","tool_calls":[{"index":0,"function":{"name":"lookup","arguments":"{\"id\":"}}]}}]}\n\n`, acto seguido la conexión lanza `httpx.ReadError` (subclase de `httpx.TransportError`), y en `attempt=1` el servidor reenvía el stream completo desde el inicio (`"Hola mundo"`, `lookup`, `'{"id": 42}'`) seguido de `data: [DONE]\n\n`.
   - **(b)** ¿Qué devuelve la función (y cuánto duerme) si el servidor responde `400 Bad Request` con cuerpo `{"error": "invalid_model"}` o si responde tres veces seguidas `429 Too Many Requests` con header `Retry-After: 10`?
3. **Impacto del "hotfix" ingenuo:** Un compañero borra el `try / except json.JSONDecodeError: continue` para "dejar de esconder fallos" y añade `text_parts.clear()` al inicio del `except httpx.TransportError`. ¿Por qué el código **sigue roto** en producción? Señala al menos **3 fallos reales que permanecen** (incluyendo qué ocurre ante chunks TCP partidos legítimos, qué falla con `tool_calls` o cierres limpios sin `[DONE]`, y qué pasa bajo ráfagas `429`).
4. **Corrección estructural:** Especifica el diseño corregido y escribe el núcleo de la solución (~20–25 líneas clave) garantizando: (i) decodificación UTF-8 incremental + bufferización SSE persistente hasta línea vacía `\n\n` (o `\r\n\r\n`), (ii) aislamiento de estado por intento y verificación explícita de terminación (`[DONE]` / `finish_reason`), y (iii) manejo diferenciado de `400` (aborto inmediato), `429` (`Retry-After` + *full jitter*) y fallo explícito al agotar `max_attempts`.
