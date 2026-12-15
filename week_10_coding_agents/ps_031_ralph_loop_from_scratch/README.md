# PS-031 · Write a Ralph Loop From Scratch (`ralph_loop_from_scratch`)

> **Modalidad:** `implement` · **Categoría:** `live` (verificable 100% offline con runner mock) · **Dificultad:** `medium`

## Problema
Acumular 30 turnos de debugging en un único historial degrada al agente de código (*context rot*). En un **Ralph Loop**, cada iteración inicia con una ventana de contexto **limpia desde cero**, alimentada únicamente por el objetivo y el estado actual persistido en disco (`progress.md` + último error del verificador), y solo termina cuando el gate de verificación objetivo pasa.

## Contrato Técnico
Implementa en `starter.py`:
1. `build_fresh_iteration_prompt(goal: str, progress_text: str, iteration: int, last_error: str | None) -> str`:
   Construye el prompt fresco sin arrastrar transcripciones de conversación previas.
2. `run_ralph_loop(workspace, goal, agent, verifier, *, max_iterations=6, completion_promise="<PROMISE_DONE>", context_file="progress.md", require_promise=True) -> LoopOutcome`:
   - En cada iteración lee `context_file` en disco (si existe), construye el prompt fresco y llama `agent.run_iteration(prompt, workspace, iteration)`.
   - Ejecuta `verifier(workspace)`.
   - **Nunca acepta una promesa de cierre falsa:** si el agente emite `completion_promise` pero `verifier` falla, registra el error en `context_file` y continúa en la siguiente iteración con contexto fresco.
   - Termina con `status="completed"` únicamente cuando `verification.passed` es `True` (y además `completion_promise` está presente si `require_promise=True`).
   - Si alcanza `max_iterations`, retorna `status="max_iterations"`.
