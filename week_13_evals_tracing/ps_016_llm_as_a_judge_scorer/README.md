# PS-016 · Score an Answer with an LLM Judge (`llm_as_a_judge_scorer`)

> **Modalidad:** `implement` · **Categoría:** `live` (verificable 100% offline con juez mock) · **Dificultad:** `medium` · **Paper:** *Judging LLM-as-a-Judge* (Zheng et al., NeurIPS 2023)

## Problema
Para salidas abiertas sin match exacto de strings, usamos un LLM como juez con rúbrica explícita. Según **Zheng et al. (§3.4 Table 4)**, incluir la respuesta de referencia cuando existe (*Reference-guided judge*) y pedir justificación previa (*Chain-of-Thought*) reduce la tasa de error del juez de `70%` a `15%`.

## Contrato Técnico
Implementa en `starter.py`:
1. `build_judge_prompt(question, candidate_answer, rubric, *, reference_answer=None) -> str`:
   Incluye rúbrica `1..5`, orden explícito de escribir `reasoning` antes de `score` y sección de referencia cuando se provea `reference_answer`.
2. `score_with_judge(question, candidate_answer, rubric, client, *, reference_answer=None, pass_threshold=4) -> JudgeVerdict`:
   - Invoca `client.judge(prompt)` y parsea JSON robusto (aceptando bloques markdown ```` ```json ````).
   - Valida `1 <= score <= 5`, calcula `normalized_score = (score - 1) / 4.0`, fija `passed = score >= pass_threshold` e indica `reference_guided = reference_answer is not None`.
