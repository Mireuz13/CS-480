# PS-043 · Write the Tests That Catch the Bug (`write_bug_catching_eval_tests`)

> **Modalidad:** `write tests` · **Categoría:** `stdlib` · **Dificultad:** `medium`

## Problema
Un benchmark lleno de aserciones triviales (`assert scorer(...) in {True, False}`) da una falsa sensación de seguridad y deja vivir bugs sutiles en producción. En este ejercicio de **`write tests`**, `starter.py` ya provee:
- La función correcta de referencia `score_invoice_extraction(raw_output, expected_total, expected_currency) -> bool`.
- Un diccionario `BUGGY_MUTANTS` con 5 implementaciones mutadas que introducen bugs reales silenciosos (`ignores_currency`, `swallows_invalid_json`, `loose_rounding_tolerance`, `crashes_on_markdown_fence`, `rejects_valid_case_insensitive_currency`).

Tu tarea es diseñar casos de evaluación en `build_eval_test_cases()` que:
1. Pasen **100%** sobre la implementación sana (`0` falsos positivos).
2. Maten **todos** los mutantes en `BUGGY_MUTANTS` (`killed == all mutants`, `survived == []`).
