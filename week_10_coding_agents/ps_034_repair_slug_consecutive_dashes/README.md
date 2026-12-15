# PS-034 · Fix Slug Generator Consecutive Dashes (`repair_slug_consecutive_dashes`)

> **Modalidad:** `repair session` · **Categoría:** `stdlib` · **Dificultad:** `medium`

## Problema
El generador de URLs `slugify` en `starter.py` reemplaza cada carácter especial individualmente por `-`, produciendo slugs feos y rotos como `"agent--loop---v2-"` con guiones consecutivos, guiones en los extremos y ruptura de acentos (`"café & thé"` -> `"caf--th-"`).

## Contrato Técnico
Repara `starter.py` para que:
1. `slugify(text: str, *, max_length: int | None = None) -> str`:
   - Convierta Unicode acentuado a ASCII (`NFKD`, p.ej. `"Café & Crêpes"` -> `"cafe-crepes"`).
   - Elimine apóstrofos dentro de contracciones (`"What's New"` -> `"whats-new"`).
   - Colapse cualquier secuencia de separadores no alfanuméricos a **un único `-`** sin guiones iniciales ni finales.
   - Si se provee `max_length`, trunque limpio sin dejar `"-"` colgando al final.
2. `unique_slug(title: str, existing_slugs: set[str]) -> str`:
   - Genere slug único agregando `-2`, `-3`, ... si ya existe en `existing_slugs`.
