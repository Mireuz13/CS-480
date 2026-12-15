# Cápsula OpenMAIC (20 min): Clientes Asíncronos HTTPX, Códigos 429/5xx y Streams SSE

- **Curso:** CS-480 · **Módulo 0C (`week_00c_stack_warmup`) · Sesión 2 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Un runtime agéntico habla HTTP directamente sin depender de magia opaca de SDKs: usa `httpx.AsyncClient` con `Authorization: Bearer`, separa fallos definitivos (`400`) de transitorios (`429`/`500`), reconstruye líneas SSE fragmentadas con un buffer incremental y audita `content`, `stop_reason` y `usage` del JSON crudo.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_00c_stack_warmup/w00_07_httpx_async_client/starter.py` .. `w00_09_raw_llm_http_call/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En tu prueba local (1 prompt corto, SDK por defecto):
  requests.post(url, json=body)                     ──► 200 OK ✅

En producción bajo tráfico agéntico real:
  1) requests dentro de async def                   ──► 💥 Event Loop congelado para todos
  2) HTTP 400 tratado igual que HTTP 429/500        ──► 💥 Reintentas un JSON inválido o ignoras Retry-After
  3) json.loads(chunk) directo sobre stream SSE     ──► 💥 Paquete TCP corta a mitad de "data: {\"te" -> Crash
  4) Asumir 200 OK = respuesta completa             ──► 💥 stop_reason="max_tokens" trunca JSON sin avisar
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar **un cable HTTP crudo** entrando a un semáforo de 4 luces (`200`, `400`, `429`, `500`) y conectando a una cinta de teletipo con tijeras (fragmentación TCP).
- Tachar `response.raise_for_status()` a ciegas y escribir encima: **"Clasifica antes de reintentar · Bufferiza antes de parsear"**.

### Guion de Voz (Profesor IA)
> "Todo SDK de IA por debajo es un cliente HTTP enviando un `POST` JSON y leyendo respuestas completas o streams SSE. Cuando algo falla en producción —un `429` sin respetar `Retry-After`, un `400` que tu agente reintenta inútilmente, o un chunk TCP que corta una línea `data: {...}` por la mitad—, si no entiendes el transporte HTTPX y el payload crudo (`usage`, `stop_reason`, `content`), estás depurando a ciegas."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Semáforo HTTPX y Cinta de Teletipo SSE

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    A["POST + Bearer Token"] --> B{"Status Code"}
    B -->|"200 OK"| C["Stream SSE o JSON Crudo"]
    B -->|"400 Bad Request"| D["Fallo Permanente: NO reintentar"]
    B -->|"429 Rate Limit"| E["Leer Retry-After + Backoff"]
    B -->|"500 Server Error"| F["Fallo Transitorio: Reintentar"]
    C --> G["Buffer hasta \\n -> parsear 'data: {...}' -> auditar usage/stop_reason"]
```

### Analogía Clave
- **Torre de control ferroviaria + teletipo de papel continuo:**
  1. **`httpx.AsyncClient` con `Authorization: Bearer` (`w00_07`):** Reutiliza el pool de conexiones TCP/TLS dentro de `async with` sin bloquear el Event Loop, enviando la credencial en el header estándar y un timeout explícito (no el default corto de `5s`).
  2. **Semáforo de códigos HTTP (`200 / 400 / 429 / 500`):** `400` significa que *tú* enviaste algo mal (reintentar no lo arregla); `429` ordena frenar respetando `Retry-After`; `500` indica caída temporal del servidor y sí merece backoff.
  3. **Buffer incremental SSE (`w00_08`):** La red entrega tiras de papel rasgadas por tamaño de paquete TCP, no eventos completos. Acumulas en un `buffer` hasta encontrar `\n`, procesas cada línea `data: ...` y detienes al ver `[DONE]`.
  4. **Autopsia del `POST` crudo (`w00_09`):** Leer el JSON directo del endpoint te revela `content` (el texto o tool call), `stop_reason` (¿terminó normal o por límite de tokens?) y `usage` (tokens consumidos reales).

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Mecánica Paso a Paso y Debate

### Visual Comparativo en Pizarra
```text
1) Reconstrucción SSE con buffer parcial de líneas:
   chunk_1 = 'data: {"delta": "Ho'       ──► buffer = 'data: {"delta": "Ho'  (sin \n, ¡NO parsear!)
   chunk_2 = 'la"}\n\ndata: [DONE]\n\n'  ──► buffer completo -> split("\n")
     línea 1: 'data: {"delta": "Hola"}'  ──► quita 'data: ', json.loads -> "Hola" ✅
     línea 2: ''                         ──► ignora línea vacía / comentarios ':'
     línea 3: 'data: [DONE]'             ──► break (fin de stream)

2) Inspección del POST crudo (sin SDK):
   resp = httpx.post(url, headers={"Authorization": f"Bearer {key}"}, json=payload)
   body = resp.json()
   ──► body["content"], body["stop_reason"], body["usage"]
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Mateo) pregunta:** *"Profe, ¿para qué mantener un `buffer` manual buscando `\n` en streams SSE? Yo pensé que cada iteración de `response.iter_text()` o `aiter_bytes()` del servidor traía exactamente un evento JSON completo. Y otra cosa: ¿por qué hacer un `POST` crudo en `w00_09` si en proyectos reales todos usan el SDK oficial?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué la red rompe tus chunks SSE:** Dibuja un servidor enviando `data: {"delta": "Hola"}\n\n` atravesando un proxy TLS y el socket del sistema operativo. TCP entrega un **flujo de bytes**, jamás límites de mensajes JSON: bajo congestión, `chunk_1` puede llegar cortado justo en `'data: {"del'` y `chunk_2` traer `'ta": "Hola"}\n\n'`. Si haces `json.loads()` por chunk en lugar de acumular hasta `\n` (o usar un lector orientado a líneas), tu stream revienta aleatoriamente en producción.
  2. **Por qué dominar el `POST` crudo:** Los SDKs envuelven exactamente ese `POST` JSON. Cuando un gateway corporativo devuelve un `429` con headers propios, o el modelo se detiene con `stop_reason: "max_tokens"` sin lanzar excepción, o quieres auditar `usage` exacto por llamada, inspeccionar el cable HTTP puro te da visibilidad total.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. `data: [DONE]`, líneas vacías y comentarios `: keep-alive`** | `": ping\n\ndata: {\"text\":\"ok\"}\n\ndata: [DONE]\n\n"` | Los comentarios SSE que empiezan por `:` y las líneas en blanco son parte del protocolo; `[DONE]` no es JSON válido. Deben filtrarse antes de `json.loads()` o lanzarán `JSONDecodeError`. |
| **2. Timeout default de `httpx` (`5.0s`) y creación de cliente por llamada** | `async with httpx.AsyncClient() as c:` dentro de un bucle de 200 llamadas sin `timeout=` | El timeout por defecto de `httpx` es solo `5.0s` (insuficiente para prompts largos o razonadores), y recrear `AsyncClient()` en cada llamada desperdicia el *connection pool* TLS y agota descriptores. |
| **3. `200 OK` con `stop_reason` de truncamiento o `400` reintentado** | Respuesta `200` con `stop_reason="max_tokens"` (o `"length"`), o `400 Bad Request` en el reintento | Un `200` con `stop_reason="max_tokens"` indica respuesta **incompleta** aunque el HTTP haya sido exitoso. Un `400` debe abortar de inmediato sin consumir reintentos, a diferencia de `429` (esperar `Retry-After`) y `500`. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Tu lector SSE recibe exactamente estos **dos fragmentos TCP consecutivos** desde `httpx.stream()`, seguidos de una respuesta JSON final en otro endpoint:

```text
Chunk 1: 'data: {"delta": "Ag'
Chunk 2: 'ente"}\n: keepalive\n\ndata: [DONE]\n\n'
```

Si acumulas en un buffer de líneas antes de parsear, ¿qué ocurre al procesar ambos fragmentos y qué campo de un `POST` crudo te avisa que la generación se cortó por límite de longitud?

- **A)** `Chunk 1` lanza `JSONDecodeError` inevitablemente; `usage` indica el truncamiento
- **B)** Se reconstruye `"Agente"`, se ignoran `: keepalive` y la línea vacía, se detiene limpiamente en `[DONE]`, y `stop_reason` (ej. `"max_tokens"`) revela el truncamiento
- **C)** `[DONE]` debe parsearse con `json.loads("[DONE]")` para cerrar la conexión
- **D)** El código HTTP cambia automáticamente de `200` a `429` cuando se alcanza `max_tokens`

*(Respuesta correcta: **B**. Abre ahora `week_00c_stack_warmup/w00_07_httpx_async_client/starter.py` y continúa con `w00_08_sse_stream_reader/starter.py` y `w00_09_raw_llm_http_call/starter.py`).*
