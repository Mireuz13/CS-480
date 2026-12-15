# PS-027 · Score a Model Against a Golden Set (`score_against_golden_set`)

> **Modalidad:** `implement` · **Categoría:** `live` (verificable 100% offline con modelo mock) · **Dificultad:** `medium`

## Problema
Evaluar un agente modificando prompts "a ojo" con 3 ejemplos es receta para regresiones en producción. Construye un corredor determinista sobre un **Golden Set estratificado** con métricas por categoría, casos críticos obligatorios y modos de comparación exacto / substring / subconjunto JSON.

## Contrato Técnico
Implementa en `starter.py`:
1. `score_case_output(case: GoldenCase, output: str) -> CaseEvaluation`:
   - `"exact"`: compara ignorando espacios laterales y diferencias triviales si `case_sensitive=False`.
   - `"contains"`: exige presencia de la subcadena esperada.
   - `"json_subset"`: parsea JSON de `output` (incluso envuelto en bloque Markdown ```` ```json ````) y verifica que toda clave/valor esperado en `case.expected_json` coincida exactamente.
2. `evaluate_golden_set(cases: Sequence[GoldenCase], model: GoldenModelClient) -> GoldenSetReport`:
   Ejecuta cada caso registrando métricas globales (`overall_pass_rate`), desglose por categoría (`category_pass_rates`) y fallos en casos críticos (`critical_failures`).
