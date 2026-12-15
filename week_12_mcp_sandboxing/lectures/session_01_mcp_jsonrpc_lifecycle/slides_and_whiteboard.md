# Sesión 01 — Protocolo MCP por Dentro: Handshake, Tools y Notificaciones JSON-RPC

> **Duración:** 20 minutos · **Ejercicios asociados:** `ps_018_answer_mcp_handshake`, `ps_019_serve_mcp_tool_call`, `ps_020_ignore_mcp_notifications`

---

## Slide 1 (Min 0–2) · Qué explota en producción
Conectas tu primer servidor MCP sobre `stdio` (`stdin`/`stdout`) y el cliente LLM se cuelga o falla al instante con `JSONDecodeError`:
1. Alguien dejó un `print("Server started!")` que escribió a **`stdout`**, contaminando el stream JSON-RPC (¡MCP stdio exige JSON puro línea a línea en `stdout`; logs van a `stderr`!).
2. El servidor responde `{ "id": null, ... }` a una **notificación** como `notifications/initialized` (que NO tiene campo `"id"`). Según JSON-RPC 2.0 y MCP spec, responder a una notificación **viola el protocolo** y desincroniza la cola del cliente (`ps_020`).

---

## Slide 2 (Min 2–8) · Modelo mental visual: Ciclo de Vida MCP sobre JSON-RPC 2.0

```mermaid
sequenceDiagram
    participant C as MCP Client (Host)
    participant S as MCP Server (stdio)
    C->>S: {"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26",...}}
    S-->>C: {"jsonrpc":"2.0","id":1,"result":{"protocolVersion":...,"capabilities":{"tools":{}},"serverInfo":...}}
    C->>S: {"jsonrpc":"2.0","method":"notifications/initialized"}  %% SIN campo id!
    Note right of S: Notification -> NO responder (return None)
    C->>S: {"jsonrpc":"2.0","id":2,"method":"tools/list"}
    S-->>C: {"jsonrpc":"2.0","id":2,"result":{"tools":[...]}}
    C->>S: {"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"read_doc","arguments":{...}}}
    S-->>C: {"jsonrpc":"2.0","id":3,"result":{"content":[{"type":"text","text":"..."}],"isError":false}}
```

Regla de oro JSON-RPC 2.0:
- Tiene `"id"` -> es un **Request** -> DEBE devolver exactamente 1 `Response` con el mismo `"id"` (`result` o `error`).
- NO tiene `"id"` (`"id" not in msg`) -> es una **Notification** -> el servidor actualiza estado interno y **NUNCA escribe respuesta**.

---

## Slide 3 (Min 8–14) · Mecánica paso a paso + Intervención Escéptica
1. **Handshake (`ps_018`):** validar `jsonrpc == "2.0"`, responder a `"initialize"` devolviendo `protocolVersion`, `capabilities` y `serverInfo` (con el mismo `id`). Si falta `"method"` o `"jsonrpc" != "2.0"`, retornar error estándar `-32600` (*Invalid Request*).
2. **Enrutado de Tools (`ps_019`):**
   - `tools/list`: devuelve lista de descriptores con `name`, `description`, `inputSchema`.
   - `tools/call`: valida que la herramienta exista (`-32601` / error desconocido), ejecuta el handler; si el handler falla en tiempo de ejecución de negocio, MCP prefiere devolver `result: {"content": [...], "isError": true}` para que el agente LLM vea el mensaje de error y corrija sus argumentos en el siguiente turno.
3. **Notificaciones silenciosas (`ps_020`):** distinguir `id is None` vs `"id" not in payload`! En JSON-RPC 2.0, un mensaje sin clave `"id"` es notificación y `handle_message(...)` DEBE retornar `None` (no escribir nada al transport).

> **Estudiante IA Escéptico:** *"¿Qué diferencia real hay entre retornar un error JSON-RPC (`-32602`) vs devolver `result.isError = true` cuando falla una herramienta en `tools/call`?"*
> **Profesor Senior:** *"Error JSON-RPC (`error`) indica fallo de protocolo (método inexistente, JSON malformado, tool desconocida) que suele atrapar el cliente host como excepción de transporte. En cambio `isError: true` dentro de `result` le entrega el texto del fallo de negocio (ej. `'Archivo no encontrado'`) directo al modelo en la siguiente observación para que se autocorrija sin abortar la sesión."*

---

## Slide 4 (Min 14–18) · 3 Casos Borde Silenciosos en Producción

| Caso borde | Síntoma silencioso | Solución en ingeniería |
| :--- | :--- | :--- |
| **`print()` accidental a `stdout` en servidor stdio** | El cliente MCP muere intentando hacer `json.loads("Booting server...")` | Enviar logs exclusivamente a `sys.stderr`; reservar `sys.stdout` solo para mensajes JSON-RPC por línea |
| **Responder a `notifications/initialized` o `notifications/cancelled`** | El cliente interpreta un frame con `"id": null` como mensaje huérfano y cierra la sesión | Verificar `"id" not in msg` (no solo `msg.get("id") is None` si quieres ser estricto) y retornar `None` |
| **Olvidar `isError: true` vs levantar excepción cruda en handler** | Una excepción no capturada cierra el proceso del servidor o crashea todo el loop del agente | Capturar fallos esperados de herramienta devolviendo `{"content": [{"type": "text", "text": str(e)}], "isError": True}` |

---

## Slide 5 (Min 18–20) · Reto Relámpago hacia el Código
Tu servidor MCP recibe en este orden:
1. `{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {...}}`
2. `{"jsonrpc": "2.0", "method": "notifications/initialized"}`
3. `{"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "calc", "arguments": {"expr": "2+2"}}}`

¿Cuántos frames JSON debe escribir tu servidor en `stdout`? **Exactamente 2** (`id=1` e `id=2`; cero para la notificación). Empieza ahora en `ps_018`, `ps_019` y depura el bug silencioso de `ps_020`.
