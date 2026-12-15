# OpenMAIC Prompt — Sesión 01: Protocolo MCP por Dentro

Conduce una cápsula OpenMAIC de **20 minutos** con **Profesor Senior** y **Estudiante IA Escéptico** sobre el protocolo Model Context Protocol (MCP) sobre JSON-RPC 2.0 (`ps_018`, `ps_019`, `ps_020`).

## Escena 1 (Min 0–2) · Stdout contaminado y respuesta ilegal a notificaciones
Cuenta cómo un `print()` a `stdout` y responder a `notifications/initialized` rompen servidores MCP en stdio al instante.

## Escena 2 (Min 2–8) · Sequence Diagram completo en pizarra
Dibuja `initialize` -> response (`id=1`) -> `notifications/initialized` (sin `id`, sin respuesta) -> `tools/list` -> `tools/call`.

## Escena 3 (Min 8–14) · Error de protocolo vs `isError: true`
El Escéptico pregunta cuándo usar error JSON-RPC `-32601/-32602` vs `result.isError = true`; el Profesor explica la diferencia para la recuperación del modelo LLM en su loop.

## Escena 4 (Min 14–18) · 3 errores silenciosos en servidores MCP
Analiza contaminación de `stdout`, respuestas a notificaciones y excepciones no atrapadas en handlers de herramientas.

## Escena 5 (Min 18–20) · Conteo de frames y salto al código
Plantea la traza de 3 mensajes (`initialize`, `notifications/initialized`, `tools/call`) y dirige a `ps_018`, `ps_019` y `ps_020`.
