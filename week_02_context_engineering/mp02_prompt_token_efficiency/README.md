# MP2 (Proyecto 04): Make the Prompt Earn Its Tokens (`mp02_prompt_token_efficiency`)

- **Semana:** `week_02_context_engineering` (Semana 2: Context Engineering y Prompt Caching)
- **Alcance:** 20 pasos · ~2h · Optimización conjunta de *accuracy*, presupuesto estricto de tokens, posicionamiento anti-*Lost in the Middle*, selección dinámica *few-shot*, compactación de historial y reutilización de KV/Prompt Cache.
- **Paper conectado:** [`01_Lost_in_the_Middle_LongContext_Agent.pdf`](../../readings/mandatory/01_Lost_in_the_Middle_LongContext_Agent.pdf) *(Liu et al., Stanford, 2023)*.

## Objetivo (En 2 líneas)
Construir `PromptOptimizer` (alias `PromptCompiler`), un compilador de prompts de producción que maximiza la exactitud bajo un presupuesto duro de tokens, coloca la evidencia crítica en los extremos de la ventana y mantiene un *prefix cache hit rate* `>= 85%` en sesiones multi-turno.

## ¿Qué se rompe en producción sin esto?
Un ensamblador ingenuo `prompt = f"{now}\n{system}\n{all_history}\n{all_20_docs}\n{query}"` colapsa en producción por cinco fallas silenciosas:
1. **Prefijo volátil rompe KV-Cache:** Poner `timestamp`, `user_id` o `tools` sin ordenar al inicio invalida el 100% de la caché de prefijos en cada turno (`0%` hit rate, máximo TTFT y costo).
2. **Corte ciego del historial (`messages[-N:]`):** Amputa el `system_prompt` o parte un par `assistant(tool_calls) -> tool(result)` dejando un `role="tool"` huérfano (`HTTP 400 Bad Request`).
3. **Presupuesto sin reserva ni overhead:** Ignorar `max_output_tokens` y el *framing* por mensaje dispara `context_length_exceeded`.
4. **Resúmenes *lossy* en prosa libre:** Compactar turnos antiguos sin estructura borra decisiones técnicas (`PostgreSQL 16`, región, tope `$200/mes`).
5. **Curva `U` de *Lost in the Middle* (Paper 01):** Colocar el documento más relevante en la mitad de una lista larga hace caer la exactitud (`53.8%` en `GPT-3.5-Turbo`) por debajo del escenario *closed-book* sin documentos (`56.1%`), incluso en ventanas `16K` / `100K`.

## Arquitectura de `PromptOptimizer` (`PromptCompiler`)

```text
  Inputs del Turno: (system_prompt, tools, few_shot_pool, history, documents, turn_metadata, query)
         │
         ├──► [Etapa 1] Token Estimator + PrefixCacheSimulator (KV-Cache por bloques desde token 0)
         │
         ├──► [Etapa 2] History Trimming & Compaction
         │       └─ System fijado + grupos [assistant(tool_calls) + tools] atómicos + CompactedMemory
         │
         ├──► [Etapa 3] Dynamic Few-Shot & Anti-Lost-in-the-Middle
         │       └─ Selección knapsack por similitud + Truncado top_k + Reordenamiento [1, 3, ..., 4, 2]
         │
         ▼
  [Etapa 4] PromptOptimizer.compile() ──► PromptBuildResult (total_input_tokens <= context - output)
         │
         ├── Prefijo Cacheable (Inmutable): [system_prompt + canonical_tools] -> [base_few_shot]
         ├── Sesión Append-Only:            [compacted_memory] -> [history reciente]
         └── Sufijo Dinámico por Turno:     [dynamic_few_shot] -> [docs extremos] -> [metadata] -> [query]
```

---

## Ruta Incremental por Etapas (20 Pasos · ~2h)

Todos los contratos de datos (`PromptSegment`, `DocumentChunk`, `PromptBuildResult`, `PromptCacheStats`, `ContextBudgetError`, etc.) ya están definidos en [`starter.py`](./starter.py). Implementa etapa por etapa en orden:

### Etapa 1 (Pasos 1–5 · ~25 min): Token Estimator & KV Prefix Cache Simulator
1. Implementa `estimate_tokens(text, chars_per_token=4.0)` considerando bytes UTF-8 (emojis/acentos multibyte) y conteo de palabras para no subestimar texto denso ni palabras cortas.
2. Implementa `estimate_message_tokens(message, ...)` y `estimate_messages_tokens(messages, ...)` sumando *overhead* de *framing* por mensaje, `tool_calls` y `reply_prime_tokens`.
3. Implementa `tokenize_for_cache(messages, ...)` generando una secuencia determinista de tokens cuya longitud iguale a `estimate_messages_tokens` y cuyo prefijo permanezca bit-a-bit estable mientras no cambie el inicio del prompt.
4. Implementa `PrefixCacheSimulator`: valida `min_cacheable_tokens`, `block_size_tokens` y `max_cached_prefixes`; calcula el mayor prefijo común contra entradas cacheadas cuantizado a `block_size_tokens` (si alcanza `min_cacheable_tokens`), con política de reemplazo LRU.
5. Implementa `evaluate_turn`, `evaluate_sequence`, `stats` y `reset` devolviendo `PromptCacheStats` exactos (`cached_prefix_tokens + uncached_input_tokens == total_input_tokens`).

### Etapa 2 (Pasos 6–10 · ~30 min): History Trimming & Compaction
6. Implementa `group_atomic_history(messages)` separando mensajes `system` iniciales fijados y agrupando cada `assistant(tool_calls)` junto con todas sus respuestas `role="tool"` consecutivas en una unidad indivisible (lanzando `ValueError` ante `tool` huérfanos o respuestas faltantes).
7. Implementa `trim_history_to_budget(messages, token_budget=...)` expulsando los grupos atómicos más antiguos desde el frente sin mutar la entrada ni romper bloques `tool`, y lanzando `ContextBudgetError` si el mínimo obligatorio supera `token_budget`.
8. Implementa `extract_structured_memory(messages, existing_memory=..., max_tokens=...)` extrayendo determinísticamente `decisions`, `constraints`, `facts` (incluyendo resúmenes compactos de salidas `tool`) y `open_tasks`, fusionando con `existing_memory` sin duplicar.
9. Implementa `compact_history(messages, token_budget=..., recent_groups_to_keep=...)` preservando `system` + cola reciente de grupos atómicos y compactando el pasado en un único bloque `CompactedMemory`.
10. Garantiza la cota estricta `estimate_messages_tokens(result.messages) <= token_budget`, podando primero `facts`/`open_tasks` no críticos y, si aún excede, reduciendo la cola reciente antes de lanzar `ContextBudgetError`.

### Etapa 3 (Pasos 11–15 · ~35 min): Dynamic Few-Shot & *Lost in the Middle*
11. Implementa `compute_text_similarity(query, text, tags=...)` mediante similitud coseno léxica determinista (incluyendo `tags` del candidato).
12. Implementa `select_dynamic_few_shot(query, candidates, token_budget=..., max_examples=..., min_similarity=..., query_embedding=...)` filtrando por `min_similarity`, deduplicando y saltando (`continue`, jamás `break`) candidatos sobredimensionados para aprovechar el presupuesto restante.
13. Implementa `position_chunks_lost_in_middle(chunks, top_k=..., token_budget=..., min_relevance=...)` aplicando truncado temprano (`§5` Paper 01) y reordenamiento hacia los extremos `[1, 3, 5, ..., 6, 4, 2]`: pares en orden ascendente a la izquierda e impares invertidos a la derecha.
14. Verifica que rank `#1` quede en índice `0` (*primacy*) y rank `#2` quede en índice `-1` (*recency*), sin mutar la secuencia original.
15. Implementa `estimate_u_curve_accuracy(ordered_chunks, gold_chunk_id=...)` calibrado con la curva empírica de Liu et al. (2023) (Tabla 1 & Fig. 5: `0.758` inicio, `0.538` medio < `0.561` *closed-book*, `0.632` final, `0.883` *oracle*).

### Etapa 4 (Pasos 16–20 · ~30 min): End-to-End `PromptOptimizer` (`PromptCompiler`)
16. Implementa `canonicalize_tools(tools)` ordenando herramientas por nombre y serializando esquemas con `sort_keys=True` para garantizar prefijos idénticos byte-a-byte.
17. Implementa `PromptOptimizer.compile(query, ...)` calculando el presupuesto neto `available_input_budget = max_context_tokens - max_output_tokens` y lanzando `ContextBudgetError` si los componentes obligatorios no caben.
18. Ensambla el layout óptimo: `[system + tools]` -> `[base_few_shot]` -> `[compacted_memory]` -> `[history]` -> `[dynamic_few_shot + edge_positioned_docs + turn_metadata + query]`, aislando siempre `TurnMetadata` en el sufijo.
19. Ejecuta un ajuste elástico final garantizando invariablemente `estimate_messages_tokens(res.messages) == res.total_input_tokens <= res.available_input_budget` y emitiendo la auditoría completa en `PromptSegment`.
20. Integra `cache_simulator` y `compile_session(...)` validando `>= 85%` de *prefix cache hit rate* en sesiones multi-turno realistas con compactación automática cuando el historial supera su presupuesto.

---

## Casos Borde Críticos que tu Código Debe Resistir
- `TurnMetadata` (`timestamp`, `user_id`, `request_id`) jamás debe aparecer en el `system_prompt` compilado (`messages[0]`).
- Un mensaje `role="tool"` sin su `assistant(tool_calls)` o un grupo `assistant(tc1, tc2)` partido a la mitad debe evitarse siempre.
- Un ejemplo *few-shot* `#2` demasiado grande no debe bloquear con `break` la selección del ejemplo `#3` que sí cabe en el presupuesto restante.
- Listas pequeñas/impares (`[]`, `[d1]`, `[d1, d2]`, `[d1, d2, d3]`) al reordenar extremos jamás deben duplicar ni perder documentos.
- Una ventana imposible (`max_output_tokens >= max_context_tokens` o `system + query > presupuesto`) debe fallar explícitamente con `ContextBudgetError`.

## Cómo Probar tu Solución

```bash
# Ejecutar la suite determinista offline de MP2 sobre tu starter.py:
.venv/bin/pytest week_02_context_engineering/mp02_prompt_token_efficiency -p no:cacheprovider -v -m "not live"
# o con uv:
uv run pytest week_02_context_engineering/mp02_prompt_token_efficiency -v -m "not live"

# Verificar solución de referencia (auditoría del curso):
CS480_TEST_SOLUTION=1 .venv/bin/pytest week_02_context_engineering/mp02_prompt_token_efficiency -p no:cacheprovider -v -m "not live"

# Auditar estilo y tipado estricto:
.venv/bin/ruff check --no-cache week_02_context_engineering/mp02_prompt_token_efficiency
.venv/bin/mypy week_02_context_engineering/mp02_prompt_token_efficiency/starter.py
```
