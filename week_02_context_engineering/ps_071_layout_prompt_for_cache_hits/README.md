# `#71` — Lay Out the Prompt So the Cache Hits (`ps_071_layout_prompt_for_cache_hits`)

- **Semana:** `week_02_context_engineering` · **Modo:** `optimize` · **Stack:** `stdlib` · **Dificultad:** `medium`

## Objetivo (En 2 líneas)
Reestructurar el ensamblador de prompts y la serialización de herramientas (`tools`) para colocar todo el contenido inmutable al inicio desde el token `0` y mover los campos volátiles al final, maximizando el **KV-cache prefix hit rate** (`>= 85%` global y `>= 90%` en peticiones calientes).

## ¿Qué se rompe en producción sin esto?
Los sistemas de *Prompt Caching* (OpenAI, Anthropic, vLLM Automatic Prefix Caching) indexan bloques de tensores Key-Value **exactamente desde el token 0**. Colocar `timestamp`, `request_id` o `user_name` en la línea 1 —o serializar `tools` y diccionarios sin orden determinista— produce **0% cache hit rate**, multiplicando el costo de prefill y el *Time To First Token (TTFT)* en cada turno.

```text
Layout roto (starter.py -> 0% cache hit):
  [timestamp + request_id + user_name] -> [system] -> [tools desordenadas] -> [query]
   ▲ cambia en cada llamada -> invalida 100% del prefijo siguiente!

Layout optimizado (solution.py -> >=90% warm cache hit):
  [system] -> [tools ordenadas canónicamente] -> [ejemplos base] -> [historial append-only] -> [metadata dinámica + query]
   └────────────────── prefijo compartido idéntico byte a byte ─────────────────┘
```

## Contrato de Tipos y Funciones (`starter.py`)

1. **Simulador y Estructuras (no modificar contrato):**
   - `PromptExample`, `PromptRequest`, `CacheLookupStats`, `CacheSimulationReport`.
   - `tokenize_for_cache(text: str) -> list[str]`
   - `PrefixKVCacheSimulator(block_size=16, min_cache_tokens=64)`: simula bloques de prefijo exactos en caché.
   - `simulate_cache_workload(requests, *, simulator=None, builder=None, cached_token_weight=0.1) -> CacheSimulationReport`.

2. **Funciones a Optimizar en `starter.py`:**
   - `canonicalize_tools(tools) -> list[dict[str, Any]]`: ordena herramientas determinísticamente por `name` (desempate por JSON canónico) y normaliza recursivamente las claves de todos los diccionarios anidados sin mutar la entrada.
   - `extract_static_prefix(request) -> str`: genera el prefijo 100% estático (`[SYSTEM INSTRUCTIONS]`, `[TOOLS]`, `[BASE EXAMPLES]`) independiente de `timestamp`, `request_id`, `user_name` y `user_query`.
   - `build_cached_prompt(request) -> str`: ensambla el prompt completo comenzando exactamente por `extract_static_prefix(request)`, seguido de `[CONVERSATION HISTORY]` (*append-only*) y finalmente `[DYNAMIC REQUEST CONTEXT]` + `[USER QUERY]`.

## Cotas Cuantitativas Exigidas (`@pytest.mark.optimize`)
- Con metadatos dinámicos cambiantes (`timestamp`, `request_id`, `user_name`, `dynamic_context`): `overall_hit_rate >= 0.85` y `warm_hit_rate >= 0.90`.
- Ante permutaciones de la lista `tools` y del orden de claves en esquemas JSON: prefijo idéntico y `warm_hit_rate >= 0.90`.
- Conversación multi-turno *append-only*: los `cached_tokens` crecen monotónicamente entre turnos.
- Reducción de costo efectivo de entrada (`cached_token_weight=0.1`): `effective_cost_ratio <= 0.25`.

## Cómo Probar tu Solución

```bash
# En starter.py fallan los tests @pytest.mark.optimize con 0% hit rate; en solution.py pasan al 100%:
uv run pytest week_02_context_engineering/ps_071_layout_prompt_for_cache_hits/test_solution.py -v
```
