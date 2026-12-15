# #104 — Return an Error the Model Can Fix *(Modo Debug)*

- **Semana:** `week_07_tool_specs` (Semana 7: Tool Specs, Validación y Routing)
- **Modo:** `debug` | **Stack:** `live` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_04_self_healing_tool_errors`](../lectures/session_04_self_healing_tool_errors/slides_and_whiteboard.md)

## Diagnóstico del Bug Silencioso
En [`starter.py`](./starter.py), `format_actionable_tool_error` compila y devuelve strings de error sin excepciones, pero comete **4 bugs graves de producción**:
1. **Fuga de secretos y rutas del servidor:** Deja pasar cadenas `postgresql://...`, tokens `Bearer ...` / `sk-...` y rutas `/srv/app/...` directo al contexto del modelo.
2. **`retryable=True` en errores irrecuperables:** Marca fallos `permission_denied` / `PermissionError` como reintentables (`retryable=True`), provocando reintentos infinitos.
3. **Mensajes opacos sin `field` ni formato:** Oculta qué parámetro falló y qué valores/formato eran válidos, impidiendo que el LLM se auto-corrija en el siguiente turno.
4. **Volcado masivo sin límite en `suggestions` / `allowed_values`:** Si hay `500` IDs posibles, los concatena todos desbordando la ventana del prompt.

## Ejecución de pruebas
```bash
uv run pytest week_07_tool_specs/ps_104_actionable_tool_error_messages/test_solution.py -v -m "not live"
```
