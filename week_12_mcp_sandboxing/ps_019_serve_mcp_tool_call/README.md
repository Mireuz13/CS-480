# PS-019 · Serve a Tool Call over MCP (`serve_mcp_tool_call`)

> **Modalidad:** `implement` · **Categoría:** `stdlib` · **Dificultad:** `medium`

## Problema
Un servidor MCP real debe anunciar herramientas vía `tools/list`, validar argumentos contra el `inputSchema` antes de ejecutarlas en `tools/call`, distinguir errores de protocolo (`-32601`, `-32602`) de fallos recuperables de negocio (`isError: true`), y operar sobre streams `stdin`/`stdout` sin contaminar `stdout`.

## Contrato Técnico
Implementa `MCPToolServer` en `starter.py`:
1. `register_tool(tool: ToolDefinition) -> None`
2. `handle_message(payload: dict[str, Any]) -> dict[str, Any] | None`:
   - Maneja `initialize`, `ping`, `tools/list`, `tools/call` y devuelve `None` si el mensaje no trae `"id"` (notificación).
   - En `tools/call`:
     - Si la herramienta no existe -> error JSON-RPC `-32601`.
     - Si faltan parámetros obligatorios declarados en `input_schema.get("required", [])` -> error JSON-RPC `-32602`.
     - Si el handler lanza excepción durante ejecución -> devuelve `{"content": [{"type": "text", "text": ...}], "isError": True}` en `result` (NO error de transporte!).
3. `serve_stdio(stdin: TextIO, stdout: TextIO) -> int`: procesa mensajes línea a línea devolviendo respuestas limpias por línea.
