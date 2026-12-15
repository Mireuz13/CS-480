# PS-023 · Stop Paying for the Same Answer Twice (`semantic_response_cache`)

> **Modalidad:** `implement` · **Categoría:** `live` (verificable 100% offline con embedder/LLM mock) · **Dificultad:** `medium`

## Problema
Responder consultas equivalentes (`"How do I reset my password?"` vs `"Steps for password reset"`) golpeando el LLM cada vez desperdicia presupuesto y añade latencia. Pero un caché semántico descuidado filtra respuestas entre *tenants* o entrega respuestas obsoletas tras expirar su TTL.

## Contrato Técnico
Implementa `SemanticResponseCache` en `starter.py`:
1. `lookup_or_generate(query: str, namespace: str, model_fn: Callable[[str], str], *, now: float) -> CacheLookupResult`:
   - Filtra estrictamente por `namespace` (aislamiento cross-tenant) y entradas cuyo TTL (`now - created_at <= ttl_seconds`) no haya expirado.
   - Evicta entradas expiradas y respeta `max_entries` por política LRU al insertar nuevas entradas.
   - Calcula similitud coseno en NumPy contra el embedding L2-normalizado de la query; si `best_sim >= similarity_threshold`, retorna hit sin invocar `model_fn`.
   - En miss, llama `model_fn(query)`, almacena la nueva entrada y actualiza métricas `hits`, `misses`, `calls_saved`.
