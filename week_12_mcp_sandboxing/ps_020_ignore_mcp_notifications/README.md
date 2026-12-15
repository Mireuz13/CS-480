# PS-020 · Never Reply to an MCP Notification (`ignore_mcp_notifications`)

> **Modalidad:** `debug` · **Categoría:** `stdlib` · **Dificultad:** `medium`

## Problema
`starter.py` atiende solicitudes `initialize`, `ping` y `tools/list` normalmente, pero rompe clientes MCP estrictos en producción: **emite un frame JSON-RPC de respuesta con `"id": null`** cuando recibe notificaciones sin `"id"` (`notifications/initialized`, `notifications/progress`, `notifications/cancelled`), además de no registrar las cancelaciones ni las inicializaciones sin emitir output.

## Contrato Técnico
Repara `MCPNotificationBuggyRouter` en `starter.py` para que:
1. Toda notificación JSON-RPC (`"id" not in payload`) procese su efecto lateral (`notifications/initialized` marca `initialized=True`; `notifications/cancelled` registra el `requestId` cancelado; `notifications/progress` guarda el avance) y retorne **`None`**, sin emitir línea alguna a `stdout`.
2. Todo request válido con `"id"` (incluido `"id": 0`) devuelva exactamente 1 respuesta JSON-RPC con el mismo `"id"`.
