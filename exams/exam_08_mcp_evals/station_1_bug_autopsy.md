# Estación 1 — Autopsia de Bugs Silenciosos (15 min)

Analiza este servidor MCP en `stdio` y su componente evaluador LLM-as-a-Judge. Ambos pasan las pruebas unitarias simples locales, pero rompen en producción:

```python
def serve_line(line: str, judge_fn) -> str | None:
    msg = json.loads(line)
    print(f"[DEBUG] Received method={msg.get('method')}")  # (A)

    if msg["method"] == "notifications/initialized":
        return json.dumps({"jsonrpc": "2.0", "id": msg.get("id"), "result": {}})  # (B)

    if msg["method"] == "tools/call":
        args = msg["params"]["arguments"]
        if args["tool_role"] == "judge_pair":
            # (C) Compara (A, B) en un solo orden sin swap
            winner = judge_fn(args["prompt"], args["answer_a"], args["answer_b"])
            return json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": {"winner": winner}})
```

## Preguntas de Diagnóstico
1. **Fallo `(A)` en transporte MCP `stdio`:** ¿Qué destruye exactamente esa línea `print(...)` cuando el cliente MCP abre este servidor como subproceso en `stdin`/`stdout`? ¿Hacia qué descriptor de archivo debe escribirse?
2. **Fallo `(B)` en JSON-RPC 2.0 / MCP:** ¿Por qué responder `{ "id": null, "result": {} }` a `notifications/initialized` viola la especificación MCP y qué debe retornar en cambio?
3. **Fallo `(C)` basado en Zheng et al. (MT-Bench):** Si `judge_fn` tiene consistencia de apenas `46.2%` (`GPT-3.5`) o `65.0%` (`GPT-4`) frente a swaps de posición, ¿qué protocolo conservador de 2 pasadas falta aquí y cómo debe resolver contradicciones?
