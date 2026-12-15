# Sesión 02 — Descubrimiento Dinámico e Invocación desde un Cliente MCP

> **Duración:** 20 minutos · **Ejercicio asociado:** `ps_051_mcp_client_discover_and_call`

---

## Slide 1 (Min 0–2) · Qué explota en producción
Un cliente MCP envía `tools/call` directamente nada más abrir la conexión con un servidor remoto, sin esperar handshake ni descubrir el catálogo ni propagar `id`s únicos:
- El servidor rechaza llamadas previas a `initialize` + `notifications/initialized`.
- El cliente asume esquemas viejos (*drift* de nombres o parámetros requeridos) que ya cambiaron en la última versión del servidor.
- Al lanzar llamadas concurrentes con `id=1` repetido, las respuestas se cruzan entre invocaciones distintas.

---

## Slide 2 (Min 2–8) · Modelo mental visual: Máquina de Estados del MCP Client

```mermaid
stateDiagram-v2
    [*] --> Disconnected
    Disconnected --> Initializing: "send initialize (id=1)"
    Initializing --> Ready: "recv InitializeResult + send notifications/initialized"
    Ready --> ToolsCached: "send tools/list (id=2) -> validar schema"
    ToolsCached --> CallingTool: "send tools/call (id=N monotónico)"
    CallingTool --> ToolsCached: "recv result / isError / JSON-RPC error"
```

Un cliente MCP robusto encapsula **4 responsabilidades**:
1. Ciclo de arranque estricto (`initialize` -> `notifications/initialized`).
2. Descubrimiento y caché/indexación por nombre (`tools/list` paginado con `nextCursor` si existe).
3. Asignación de IDs monotónicos únicos (`next_id += 1`) para correlacionar request/response.
4. Validación previa de argumentos frente al `inputSchema` antes de golpear el servidor y manejo limpio tanto de `error` JSON-RPC como de `result.isError`.

---

## Slide 3 (Min 8–14) · Mecánica paso a paso + Intervención Escéptica
1. **Conectar (`connect()`):** enviar `initialize` (`protocolVersion`, `clientInfo`), esperar `result` del mismo `id`, enviar notificación `notifications/initialized`. Solo entonces habilitar `list_tools` y `call_tool`.
2. **Descubrir (`discover_tools()`):** llamar `tools/list` iterando cursores (`cursor -> nextCursor`) hasta recopilar todo el catálogo y verificar `required` de cada `inputSchema`.
3. **Invocar (`call_tool(name, arguments)`):**
   - Comprobar que `name` fue descubierto y contiene campos obligatorios según `inputSchema["required"]`.
   - Enviar `tools/call` con nuevo `id` monotónico; verificar que la respuesta traiga ese exacto `id` (ignorar notificaciones intermedias que puedan llegar en el stream!).
   - Traducir `error` de protocolo a excepción clara (`MCPProtocolError`) y `result.isError == True` a resultado estructurado o `MCPToolExecutionError` según contrato.

> **Estudiante IA Escéptico:** *"¿Para qué llamar `tools/list` antes si yo ya escribí el servidor ayer y sé cómo se llaman mis tools?"*
> **Profesor Senior:** *"En MCP el host agéntico se conecta a decenas de servidores de terceros que actualizan herramientas y parámetros sin avisar. Descubrir dinámicamente convierte un acoplamiento rígido en un contrato introspectivo que el agente puede adaptar en tiempo de arranque."*

---

## Slide 4 (Min 14–18) · 3 Casos Borde Silenciosos en Producción

| Caso borde | Síntoma silencioso | Solución en ingeniería |
| :--- | :--- | :--- |
| **Notificación del servidor en medio de un request** | El cliente lee la primera línea tras enviar `id=5` y recibe `notifications/progress` sin `id` | Bucle lector que despacha notificaciones entrantes aparte hasta recibir `resp["id"] == request_id` |
| **Omitir `nextCursor` en `tools/list`** | Un servidor con 40 herramientas solo entrega las primeras 20 en página 1 | Loop `while cursor:` acumulador hasta `nextCursor is None` |
| **Llamar `tools/call` sin completar `initialized`** | Servidores estrictos rechazan o devuelven `-32002 Server not initialized` | Máquina de estados que dispara handshake automático o exige `connected == True` |

---

## Slide 5 (Min 18–20) · Reto Relámpago hacia el Código
Envías `tools/call` con `id=7` y antes de la respuesta el servidor emite `{"jsonrpc": "2.0", "method": "notifications/tools/list_changed"}` seguido de `{"jsonrpc": "2.0", "id": 7, "result": {"content": [{"type": "text", "text": "ok"}], "isError": false}}`.
1. ¿Qué debe hacer el cliente con el primer mensaje? Ignorar/manejar la notificación (e invalidar caché de tools) sin retornarla como resultado de `id=7`, y seguir leyendo hasta capturar `id == 7`.
2. Abre `ps_051_mcp_client_discover_and_call/starter.py` para construir el cliente MCP completo.
