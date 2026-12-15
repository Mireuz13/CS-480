# Semana 12: MCP y Sandboxing de Herramientas (`week_12_mcp_sandboxing`)

> **Formato de estudio (20 / 35 / 15):** 20 min cápsula conceptual · 35 min live coding sobre `starter.py` · 15 min práctica inmediata con `pytest`.


## Cápsulas Teóricas OpenMAIC (20 min)

- Ver las **4 sesiones de 20 minutos** (slides, pizarra, prompt multi-agente y pregunta relámpago) en **[`lectures/`](./lectures/README.md)**.

## Ejercicios de la Semana

| Carpeta | ID | Tipo / Modo | Stack | Dificultad | Descripción |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [`ps_018_answer_mcp_handshake`](./ps_018_answer_mcp_handshake/) | `#18` | `implement` | `stdlib` | `easy` | Answer an MCP Handshake (implement | stdlib | easy) |
| [`ps_019_serve_mcp_tool_call`](./ps_019_serve_mcp_tool_call/) | `#19` | `implement` | `stdlib` | `medium` | Serve a Tool Call over MCP (implement | stdlib | medium) |
| [`ps_020_ignore_mcp_notifications`](./ps_020_ignore_mcp_notifications/) | `#20` | `debug` | `stdlib` | `medium` | Never Reply to an MCP Notification (debug | stdlib | medium) |
| [`ps_051_mcp_client_discover_and_call`](./ps_051_mcp_client_discover_and_call/) | `#51` | `implement` | `live` *(live+mock)* | `medium` | Discover and Call Tools as an MCP Client (implement | live | medium) |
| [`ps_108_vet_untrusted_mcp_server`](./ps_108_vet_untrusted_mcp_server/) | `#108` | `implement` | `stdlib` | `medium` | Vet the MCP Server Before You Trust Its Tools (implement | stdlib | medium) |
| [`ps_055_sandbox_shell_tool`](./ps_055_sandbox_shell_tool/) | `#55` | `implement` | `stdlib` | `medium` | Sandbox the Shell Tool (implement | stdlib | medium) |

## Machine Problems / Laboratorios Integradores

| Carpeta | Proyecto | Alcance |
| :--- | :--- | :--- |
| [`minilab_12_stdio_sandboxed_mcp`](./minilab_12_stdio_sandboxed_mcp/) | **Mini-Lab 12: Servidor y Cliente MCP Local con Shell Sandboxed** | Servidor y cliente MCP sobre stdio exponiendo una herramienta de shell confinada con lista blanca de comandos. |

## Comandos Rápidos
```bash
# Correr todos los tests offline de esta semana
uv run pytest week_12_mcp_sandboxing -m 'not live'
```
