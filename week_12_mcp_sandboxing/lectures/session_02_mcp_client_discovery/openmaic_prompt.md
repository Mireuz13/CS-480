# OpenMAIC Prompt — Sesión 02: Descubrimiento e Invocación desde MCP Client

Conduce una cápsula OpenMAIC de **20 minutos** con **Profesor Senior** y **Estudiante IA Escéptico** sobre clientes MCP dinámicos (`ps_051_mcp_client_discover_and_call`).

## Escena 1 (Min 0–2) · Fallos clásicos de clientes ingenuos
Describe llamadas antes del handshake, colisión de IDs repetidos y esquemas desactualizados.

## Escena 2 (Min 2–8) · State Machine del cliente MCP en pizarra
Dibuja `Disconnected -> Initializing -> Ready -> ToolsCached -> CallingTool` resaltando el envío obligatorio de `notifications/initialized` y IDs monotónicos.

## Escena 3 (Min 8–14) · ¿Por qué descubrir en runtime y no hardcodear?
El Escéptico cuestiona `tools/list`; el Profesor demuestra por qué servidores de terceros cambian capacidades, usan paginación con `nextCursor` y validan contra `inputSchema`.

## Escena 4 (Min 14–18) · 3 casos borde de clientes MCP
Explica notificaciones interleaved del servidor, olvido de `nextCursor` y llamadas previas a inicializar.

## Escena 5 (Min 18–20) · Caso práctico interleaved y paso al código
Resuelve la traza con `notifications/tools/list_changed` antes de `id=7` y dirige a `ps_051_mcp_client_discover_and_call/starter.py`.
