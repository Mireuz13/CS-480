# #113 — Run a ReAct Loop on Plain Text *(Paper 04: ReAct)*

- **Semana:** `week_09_agent_loop` (Semana 9: El Bucle Agéntico, Control y Frameworks)
- **Modo:** `implement` | **Stack:** `stdlib` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_01_react_and_tool_loops`](../lectures/session_01_react_and_tool_loops/slides_and_whiteboard.md)

## Objetivo
Implementar en Python puro (`stdlib`) el clásico bucle **ReAct en texto plano** (*Thought / Action / Observation* del Paper 04, Yao et al., ICLR 2023):
1. **Corte Anti-Falsificación (`Observation:` truncation):** Si el modelo autocompleta una `Observation:` ficticia seguida de un `Finish[...]` inventado tras su primera `Action: tool[arg]`, `parse_react_step` debe **truncar antes de la `Observation:` alucinada** y devolver únicamente la primera acción genuina para ejecutarla en el entorno real.
2. Inyectar la observación real del entorno (`Observation: <output>`) dentro del contexto acumulativo `c_t` sin que el agente supere `max_steps`.
3. Responder con errores de formato accionables si el modelo emite texto sin `Action:` válida en vez de caer con excepción.

## Ejecución de pruebas
```bash
uv run pytest week_09_agent_loop/ps_113_plain_text_react_loop/test_solution.py -v
```
