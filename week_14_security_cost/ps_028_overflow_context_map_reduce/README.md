# PS-028 · Answer Over a Context That Does Not Fit (`overflow_context_map_reduce`)

> **Modalidad:** `implement` · **Categoría:** `live` (verificable 100% offline con modelo acotado estricto) · **Dificultad:** `hard`

## Problema
Truncar un documento largo a `max_context_tokens` descarta silenciosamente evidencia crítica al final. Lanzar un mapa de resúmenes y luego concatenarlos de golpe en un solo Reduce **también explota** si la suma de resúmenes supera el presupuesto del modelo.

## Contrato Técnico
Implementa en `starter.py`:
- `chunk_with_token_budget(text, max_chunk_tokens, *, overlap_tokens=8) -> list[str]`:
  Divide preservando tokens acotados (`len(chunk.split()) <= max_chunk_tokens`) con solapamiento configurable.
- `map_reduce_long_context(document, question, client, *, max_context_tokens=64, prompt_overhead_tokens=16) -> MapReduceOutcome`:
  1. Garantiza que **TODAS** las llamadas a `client.complete(...)` (tanto Map como Reduce) cumplan `len(prompt.split()) <= max_context_tokens`.
  2. Fase **Map**: ejecuta cada chunk, descarta salidas `"NO_FINDINGS"`.
  3. Fase **Reduce jerárquico en árbol**: agrupa hallazgos en lotes que quepan en `max_context_tokens - prompt_overhead_tokens` iterativamente por niveles (`reduce_levels`) hasta producir una sola respuesta final consolidada.
