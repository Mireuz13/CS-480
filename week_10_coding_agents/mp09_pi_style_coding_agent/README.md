# MP-09 · Pi-Style Coding Agent (`mp09_pi_style_coding_agent`)

> **Proyecto semanal:** Agente de programación minimalista estilo Pi (23 pasos · ~3 horas · Verificación 100% offline).

## Arquitectura del Sistema
Implementa un agente minimalista enfocado en alta confiabilidad y bajo ruido de contexto:
1. **Confinamiento al Workspace (`resolve_workspace_path`):** previene escape con `../` o rutas absolutas externas (`WorkspaceSecurityError`).
2. **Herramientas Mínimas Precisas (`CodingToolchain`):**
   - `read_file(rel_path, start_line=1, end_line=None)` con numeración clara de líneas.
   - `write_file(rel_path, content)` para archivos nuevos/completos.
   - `edit_file(rel_path, old_text, new_text, replace_all=False)` con anclaje único, normalización segura de espacios finales y preservación de EOL (`\r\n` vs `\n`).
   - `run_command(cmd_runner, command)` que delega al runner determinista/subprocess.
3. **Compactación de Salidas de Terminal (`compact_tool_output`):** recorta logs largos preservando cabecera (primeras líneas), cola con líneas de `AssertionError`/`FAILED`/tracebacks relevantes y marca de líneas omitidas.
4. **Compactación y Persistencia de Sesión (`compact_conversation_history`, `SessionStore`):** guarda/recarga historial y métricas en JSON y compacta turnos antiguos cuando excede `max_messages` conservando el último diagnóstico de tests.
5. **Loop Agéntico Orientado a Verificación (`PiCodingAgent.run_task`):** ejecuta acciones del modelo sobre la toolchain, corre el verificador objetivo (tests) antes de aceptar cierre, reintenta enviando feedback compactado del error y evita ediciones fuera del repo o cierres falsos.
