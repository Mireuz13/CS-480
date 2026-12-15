# Mini-Lab 12 · Servidor y Cliente MCP Local sobre Stdio con Shell Sandboxed

> **Proyecto semanal:** Servidor y Cliente MCP completo sobre transporte `stdio` (in-memory stream **y** proceso real via pipes OS) exponiendo herramientas confinadas con lista blanca y auditoría previa.

## Arquitectura del Sistema
1. **Confinamiento y Ejecución Segura (`WorkspaceSandboxRunner`):** lista blanca explícita de comandos (`ls`, `cat`, `head`, `tail`, `wc`, `pwd`), `shell=False`, bloqueo de metacaracteres shell (`;`, `&&`, `|`, `$(...)`), validación `Path.resolve().is_relative_to(workspace_root)` anti-symlink, entorno sin secretos heredados, timeout y truncamiento de salida.
2. **Servidor MCP Stdio (`SandboxedMCPServer`):**
   - Maneja `initialize`, ignora silenciosamente `notifications/initialized` (sin frame de respuesta!), sirve `tools/list` (`sandbox_shell`, `read_workspace_file`) y `tools/call`.
   - Mantiene `stdout` 100% limpio para líneas NDJSON JSON-RPC 2.0 (logs opcionales solo a `stderr`).
   - Reporta fallos de sandbox / argumentos como `isError: True` con diagnóstico legible para que el agente cliente entienda el rechazo sin tumbar el proceso servidor.
3. **Auditoría + Cliente MCP Stdio (`LocalStdioMCPClient`):**
   - Conecta contra streams o un proceso real (`subprocess.Popen` con `stdin=PIPE, stdout=PIPE`), realiza handshake `initialize` + `notifications/initialized`, corre el verificador de herramientas antes de habilitar el catálogo e invoca herramientas limpiamente.
