# `#76` — Filter by Metadata Before You Rank (`ps_076_metadata_pre_filtering`)

- **Semana:** `week_04_advanced_retrieval` · **Modo:** `implement` · **Stack:** `live` *(live+mock)* · **Dificultad:** `medium`

## Objetivo (En 2 líneas)
Implementar **pre-filtering** seguro por metadatos (multi-tenant, rango de fechas, etiquetas y nivel de acceso) antes del ranking vectorial para evitar tanto filtraciones de datos como resultados vacíos causados por *post-filtering*.

## ¿Qué se rompe en producción sin esto?
Con **post-filtering** (`top_k(query, k=3)` y luego filtrar `tenant == "acme"`), si los 3 documentos más cercanos pertenecen a otros clientes o años distintos, ¡devuelves `[]` aunque `"acme"` tenga 50 documentos relevantes en la base! Peor aún, desperdicias cómputo comparando vectores de otros tenants.

```text
  Post-filtering (ROTO):
    Score ALL 100 docs ─► Top-3 [tenant_B, tenant_B, tenant_C] ─► Filter(tenant_A) ─► [] 💥

  Pre-filtering (SEGURO):
    Filter(tenant_A, year>=2024) ─► 12 docs elegibles ─► Score & Top-3 ─► ✅ 3 hits válidos!
```

## Contrato de Funciones (`starter.py`)
- `MetadataRecord` (`dataclass`): `doc_id`, `tenant_id`, `year`, `tags`, `access_level`, `vector`, `text`.
- `MetadataFilter` (`dataclass`): `tenant_id`, `min_year`, `max_year`, `required_tags`, `allowed_access_levels`.
- `matches_filter(record, flt) -> bool`
- `prefilter_and_rank(query_vec, records, flt, *, top_k=5) -> list[tuple[str, float]]`
- `naive_postfilter_and_rank(query_vec, records, flt, *, top_k=5) -> list[tuple[str, float]]` (para comparar y demostrar la falla).

## Casos Borde que tu Código Debe Resistir
- `tenant_id` obligatorio cuando se especifica aislamiento multi-tenant (cero fugas entre tenants).
- `required_tags` exige subconjunto completo (`issubset`), insensible o limpio.
- `min_year > max_year` -> lanza `ValueError`.
- Ningún registro pasa el filtro -> retorna `[]` sin lanzar error.

## Cómo Probar tu Solución

```bash
uv run pytest week_04_advanced_retrieval/ps_076_metadata_pre_filtering/test_solution.py -v -m "not live"
CS480_TEST_SOLUTION=1 uv run pytest week_04_advanced_retrieval/ps_076_metadata_pre_filtering/test_solution.py -v -m "not live"
```
