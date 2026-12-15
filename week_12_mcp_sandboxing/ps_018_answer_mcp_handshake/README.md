# PS-018 · Answer an MCP Handshake (`answer_mcp_handshake`)

> **Modalidad:** `implement` · **Categoría:** `stdlib` · **Dificultad:** `easy`

## Problema
Todo servidor MCP sobre transporte `stdio` arranca respondiendo exactamente al request `initialize` con JSON-RPC 2.0 válido antes de cualquier listado o ejecución de herramientas.

## Contrato Técnico
Implementa en `starter.py`:
- `handle_handshake_line(raw_line: str, server_name: str, server_version: str, *, supported_versions=("2025-03-26", "2024-11-05")) -> str | None`:
  1. Parsea JSON: si está malformado devuelve error JSON-RPC `-32700` (*Parse error*) con `"id": None`.
  2. Valida `"jsonrpc": "2.0"` y `"method"` string no vacío (error `-32600` si falla).
  3. Si `"id"` no está en el payload y `method == "notifications/initialized"`, no responde nada (`return None`).
  4. Para `method == "initialize"`, negocia `protocolVersion` (si la solicitada por el cliente está soportada la ecoa; si no, selecciona la última versión soportada `supported_versions[0]`) y responde con `capabilities: {"tools": {"listChanged": False}}` y `serverInfo`.
  5. Para métodos desconocidos con `"id"`, responde `-32601` (*Method not found*).
