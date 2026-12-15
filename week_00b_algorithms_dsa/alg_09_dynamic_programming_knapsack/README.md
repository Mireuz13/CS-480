# `alg_09` — Context Packing con Knapsack 0/1 (`alg_09_dynamic_programming_knapsack`)

- **Semana:** `week_00b_algorithms_dsa` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Implementar `pack_context_knapsack` usando Programación Dinámica 0/1 para seleccionar el subconjunto de documentos con máxima relevancia acumulada sin exceder `token_budget`, devolviendo `(max_score, selected_docs)` en su orden original.

## ¿Qué se rompe en producción sin esto?
Empaquetar chunks de RAG ordenando de forma codiciosa (*greedy*) por relevancia bruta o por densidad (`score / tokens`) deja huecos muertos en la ventana de contexto y pierde combinaciones que aprovechan el presupuesto completo con mayor utilidad total.

```text
  token_budget = 10
  Docs:  A(6 tok, 60 pts, ratio=10) | B(5 tok, 45 pts, ratio=9) | C(5 tok, 45 pts, ratio=9)

  Greedy por ratio: toma A (6 tok, 60 pts), sobran 4 tok ──▶ Total = 60  ❌ subóptimo
  DP Mochila 0/1:   toma B + C (10 tok)                  ──▶ Total = 90  ✅ óptimo
```

## Contrato de Clases y Funciones (`starter.py`)

1. Dataclass auxiliar ya provista en `starter.py`:
   - `ContextDocument(doc_id: str, tokens: int, score: float, content: str = "")`

2. `pack_context_knapsack(documents: Sequence[ContextDocument], token_budget: int) -> tuple[float, list[ContextDocument]]`
   - Resuelve el problema de la mochila 0/1 exacto mediante Programación Dinámica (cada documento puede elegirse 0 o 1 vez).
   - Valida que `token_budget >= 0` (y no `bool`), y que cada documento tenga `tokens >= 0` (no `bool`) y `score >= 0` finito; de lo contrario lanza `ValueError`.
   - Retorna `(float(max_score), selected_docs)` donde `selected_docs` preserva el **orden relativo original** de `documents` y `sum(d.tokens for d in selected_docs) <= token_budget`.

## Casos Borde que tu Código Debe Resistir
- Casos trampa donde greedy por ratio (`score / tokens`) y greedy por `score` absoluto producen un resultado estrictamente inferior al óptimo de Programación Dinámica.
- Documentos con `tokens == 0` y `score > 0` (p. ej. metadatos compactos) que deben incluirse incluso con `token_budget == 0`.
- Documentos individuales con `tokens > token_budget` (deben ignorarse sin fallar).
- Lista vacía `[]` o `token_budget == 0` sin documentos de 0 tokens (`(0.0, [])`), y preservación estable del orden original.

## Cómo Probar tu Solución

```bash
uv run pytest week_00b_algorithms_dsa/alg_09_dynamic_programming_knapsack/test_solution.py -v
```
