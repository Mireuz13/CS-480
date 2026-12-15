# Estación 1 — Autopsia de Bugs Silenciosos (15 min)

Analiza el siguiente fragmento perteneciente a un orquestador híbrido de **Coding + Multi-Agente** en producción. Compila sin errores, pero pierde datos y gasta presupuesto sin control:

```python
async def run_parallel_research(tasks: list[dict], ledger: dict, pad: dict) -> list[str]:
    results: list[str] = []

    async def worker(task: dict) -> None:
        # 1) Chequeo de presupuesto antes de correr
        if ledger["spent"] + task["cost"] > ledger["max_budget"]:
            return
        # Simula llamada async al subagente investigador
        finding = await call_subagent(task["prompt"])
        ledger["spent"] += task["cost"]

        # 2) Actualización del scratchpad compartido
        prev_notes = list(pad.get("notes", []))
        await normalize_with_llm(finding)  # otro await intermedio
        prev_notes.append(finding)
        pad["notes"] = prev_notes
        results.append(finding)

    # 3) Ejecución paralela
    await asyncio.gather(*(worker(t) for t in tasks))
    return results
```

## Preguntas de Diagnóstico (Responde con precisión)
1. **Bug de Presupuesto (TOCTOU):** Si `ledger["max_budget"] = 1000`, `ledger["spent"] = 700` y lanzas 4 tareas concurrentes de `cost = 300`, ¿cuántas tareas pasan el `if` al mismo tiempo y cuánto termina gastando realmente el sistema? ¿Cómo se arregla estructuralmente?
2. **Bug de Estado Compartido (*Lost Update*):** ¿Por qué `pad["notes"]` termina perdiendo hallazgos aunque `prev_notes` sea una lista copiada? ¿El GIL de Python evita este bug?
3. **Bug de Resiliencia y Determinismo:** Señala dos fallos adicionales en `asyncio.gather` y en la lista `results` cuando 1 de los 4 subagentes falla con `TimeoutError` o varía la latencia de red.
