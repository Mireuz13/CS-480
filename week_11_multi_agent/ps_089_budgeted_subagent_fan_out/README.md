# PS-089 · Budgeted Subagent Fan-Out Without Overrunning Limits (`budgeted_subagent_fan_out`)

> **Modalidad:** `implement` · **Categoría:** `stdlib` · **Dificultad:** `medium`

## Problema
Si 5 corrutinas revisan `if spent < budget:` simultáneamente sin reserva anticipada, todas arrancan y superan el presupuesto de tokens/USD (*race condition* TOCTOU).

## Contrato Técnico
Implementa en `starter.py`:
- `async def run_budgeted_fanout(tasks, runner, *, total_budget, max_concurrency=3) -> BudgetOutcome`:
  1. Ordena las subtareas por **mayor `priority`** descendente (desempate por orden original de entrada).
  2. Usa un lock (`asyncio.Lock`) para reservar `task.estimated_tokens` **antes** de lanzar el worker: si `spent + reserved + task.estimated_tokens > total_budget`, omite la subtarea (`skipped_ids`) en vez de exceder el tope.
  3. Al finalizar el worker con `(output, actual_tokens)` (donde `actual_tokens <= task.estimated_tokens` en condiciones normales, o con reconciliación segura), libera la reserva y suma `actual_tokens` a `total_tokens_spent`.
  4. Garantiza en todo momento que nunca se lance un worker cuya reserva desborde `total_budget`.
