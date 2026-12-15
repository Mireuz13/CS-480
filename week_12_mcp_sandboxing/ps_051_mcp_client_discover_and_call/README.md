# PS-051 · Discover and Call Tools as an MCP Client (`mcp_client_discover_and_call`)

> **Modalidad:** `implement` · **Categoría:** `live` (verificable 100% offline con transporte async mock) · **Dificultad:** `medium`

## Problema
Construye un cliente MCP capaz de ejecutar el handshake (`initialize` + `notifications/initialized`), descubrir todas las herramientas paginando `nextCursor`, absorber notificaciones del servidor intercaladas en el canal, validar parámetros requeridos contra el `inputSchema` descubierto e invocar `tools/call`.

## Contrato Técnico
Implementa `MCPClient` en `starter.py`:
1. `async connect() -> dict[str, Any]`: envía `initialize`, recibe resultado y envía la notificación `notifications/initialized` (sin `"id"`).
2. `async discover_tools() -> list[MCPToolSpec]`: exige `connected=True`, pagina `tools/list` con `cursor` mientras `nextCursor` no sea `None`, guarda catálogo interno y retorna lista ordenada por nombre.
3. `async call_tool(name: str, arguments: dict[str, Any]) -> ToolInvocationResult`:
   - Si falta un campo de `inputSchema["required"]`, lanza `ValueError` sin enviar el RPC.
   - Si llegan notificaciones del servidor (`"id" not in msg`) antes de la respuesta esperada, las acumula en `self.server_notifications` hasta leer el mensaje cuyo `"id"` coincide.
   - Lanza `MCPRemoteError` si el servidor devuelve campo `"error"`; retorna `ToolInvocationResult(text=..., is_error=...)` en llamadas normales o `isError=True`.
