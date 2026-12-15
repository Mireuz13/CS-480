# `#75` — Rewrite the Query Before You Search (`ps_075_rewrite_query_before_search`)

- **Semana:** `week_04_advanced_retrieval` · **Modo:** `implement` · **Stack:** `live` *(live+mock)* · **Dificultad:** `medium`

## Objetivo (En 2 líneas)
Reescribir consultas conversacionales o llenas de jerga del usuario en múltiples consultas limpias y autocontenidas antes de consultar el buscador, preservando identificadores exactos (IDs, códigos de error, símbolos).

## ¿Qué se rompe en producción sin esto?
Un usuario en turno 3 pregunta *"¿y cuánto cuesta renovarlo?"*. Si buscas esa frase literal en el índice, el retriever no sabe qué es *"lo"* ni traduce el lenguaje coloquial a los términos técnicos del manual. Y si el LLM reescritor cambia `"ERR-4092"` por `"error de conexión"`, rompes la coincidencia exacta.

```text
  Historial: [("user", "Hablemos del plan Enterprise SLA")]
  Query cruda: "¿y su límite de ERR-4092?"
        │
        ▼  rewrite_query(query, history, rewriter)
  - Resuelve correferencia ("Enterprise SLA")
  - Preserva literal exacto ("ERR-4092")
  - Genera variantes limpias deduplicadas -> Search
```

## Contrato de Funciones (`starter.py`)
- `RewrittenQueryPlan` (`dataclass`): `original_query`, `standalone_query`, `variants: tuple[str, ...]`, `preserved_identifiers: tuple[str, ...]`.
- `QueryRewriterProtocol` (`Protocol`): `rewrite(query, history) -> Sequence[str]`.
- `extract_protected_identifiers(text: str) -> list[str]`
- `rewrite_query_plan(query, history, rewriter, *, max_variants=4) -> RewrittenQueryPlan`
- `search_with_rewrites(query, history, rewriter, search_fn, *, top_k=5, rrf_k=60) -> list[tuple[str, float]]`

## Casos Borde que tu Código Debe Resistir
- Si el rewriter LLM omite un identificador técnico de la query original (`ERR_4092`, `MP-04`, `v2.1.0`), reinyectarlo o conservar la query original como respaldo.
- Variantes repetidas o con diferencias solo de mayúsculas/espacios -> deduplicación preservando orden.
- Query vacía o solo espacios -> `ValueError`.

## Cómo Probar tu Solución

```bash
uv run pytest week_04_advanced_retrieval/ps_075_rewrite_query_before_search/test_solution.py -v -m "not live"
CS480_TEST_SOLUTION=1 uv run pytest week_04_advanced_retrieval/ps_075_rewrite_query_before_search/test_solution.py -v -m "not live"
```
