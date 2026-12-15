# #49 — Stop the Loop Inside a Dollar Budget

- **Semana:** `week_09_agent_loop` (Semana 9: El Bucle Agéntico, Control y Frameworks)
- **Modo:** `implement` | **Stack:** `live` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_02_budgets_human_in_the_loop`](../lectures/session_02_budgets_human_in_the_loop/slides_and_whiteboard.md)

## Objetivo
Implementar un **controlador financiero estricto para bucles agénticos**:
1. Calcular el costo real diferenciando **tokens de entrada no cacheados**, **tokens cacheados** y **tokens de salida** más costo por llamada a herramientas.
2. Verificar el presupuesto **pre-vuelo** antes de emitir la siguiente inferencia: si `total_spent_usd + estimated_next_call_usd > max_budget_usd`, detener el bucle de inmediato con el invariante duro **`total_spent_usd <= max_budget_usd`**.
3. Validar anomalías (`cached_tokens > input_tokens`, valores negativos o `NaN`).

## Ejecución de pruebas
```bash
uv run pytest week_09_agent_loop/ps_049_dollar_budget_loop_guard/test_solution.py -v -m "not live"
```
