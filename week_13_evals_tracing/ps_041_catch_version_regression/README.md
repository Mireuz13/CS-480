# PS-041 · Catch the Regression Between Two Versions (`catch_version_regression`)

> **Modalidad:** `implement` · **Categoría:** `stdlib` · **Dificultad:** `medium`

## Problema
Un nuevo modelo `v2` empata o incluso sube ligeramente el puntaje promedio respecto a `v1`, pero **rompe casos que `v1` resolvía bien (`PASS -> FAIL`)** o degrada severamente un segmento crítico como `security` o `billing`.

## Contrato Técnico
Implementa en `starter.py`:
- `compare_eval_versions(baseline, candidate, *, max_overall_drop=0.02, max_slice_drop=0.05, block_critical_regressions=True, block_any_flip_regression=False) -> RegressionReport`:
  1. Empareja resultados por `case_id` (exigiendo el mismo conjunto de IDs).
  2. Identifica `regressed_ids` (`baseline.passed == True` y `candidate.passed == False`) e `improved_ids` (`False -> True`).
  3. Calcula deltas por categoría/slice (`slice_deltas`).
  4. Marca `gate_passed = False` si cae la tasa global más allá de `max_overall_drop`, si cualquier categoría cae más de `max_slice_drop`, si hay `regressed_ids` marcados `critical=True` (cuando `block_critical_regressions=True`), o si hay cualquier flip `PASS -> FAIL` (cuando `block_any_flip_regression=True`).
