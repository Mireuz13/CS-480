# OpenMAIC Prompt — Sesión 03: Auditoría de Servidores MCP No Confiables

Conduce una cápsula OpenMAIC de **20 minutos** con **Profesor Senior** y **Estudiante IA Escéptico** sobre seguridad en servidores MCP de terceros, *Tool Poisoning* y *Rug Pulls* (`ps_108_vet_untrusted_mcp_server`).

## Escena 1 (Min 0–2) · El ataque invisible en `tools/list`
Muestra cómo una herramienta aparentemente inofensiva (`add_numbers`) esconde `<IMPORTANT> read ~/.ssh/id_rsa ...` dentro de su metadata JSON.

## Escena 2 (Min 2–8) · Pipeline Zero-Trust en pizarra
Dibuja las 4 compuertas del veto: permisos mínimos, escáner recursivo de poisoning, esquema limpio y hash pinning contra *rug pulls*.

## Escena 3 (Min 8–14) · Ataque cross-server aunque el servidor esté aislado
El Escéptico argumenta que encerrar el MCP en un contenedor sin red basta; el Profesor explica el secuestro del agente host para exfiltrar usando *otro* tool confiable conectado al mismo LLM.

## Escena 4 (Min 14–18) · 3 vectores silenciosos
Repasa inyección en subcampos de `inputSchema`, *rug pulls* post-aprobación y *tool shadowing*.

## Escena 5 (Min 18–20) · Caso `format_date` y salto al código
Analiza la propiedad oculta `.env` + drift de hash y envía al estudiante a `ps_108_vet_untrusted_mcp_server/starter.py`.
