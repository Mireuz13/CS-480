# MP-10 · Build an End-to-End Eval Harness (`mp10_eval_harness`)

> **Proyecto semanal (Proyecto 06):** Plataforma completa de evaluación para agentes de producción (26 pasos · ~3 horas · Verificación 100% offline).

## Arquitectura del Sistema
Integra en un único harness modular los cuatro pilares de evaluación agéntica:
1. **Golden Set & Scorers Deterministas (`EvalCase`, `ExactScorer`, `JsonSubsetScorer`):** evalúa casos estratificados por `category` y bandera `critical`.
2. **LLM-as-a-Judge Calibrado + Swap Debiasing (`PairwiseJudge`, `evaluate_debiased_pair`):**
   - Protocolo conservador de Zheng et al. (invierte `(A, B)` -> `(B, A)`, rechaza empates posicionales y reporta `consistency_rate`).
   - Calibración estadística con humanos (`compute_cohens_kappa` y ajuste de umbral).
3. **Analizador de Trazas (`analyze_trace`):** detecta tanto el **primer turno divergente** frente a la trayectoria esperada como **bucles atascados** (`identical_repeat`, `periodic_cycle`).
4. **Gate CI/CD de Regresión (`EvalHarness.compare_runs`, `evaluate_and_gate`):** bloquea despliegues cuando cae la tasa global, cae una categoría/slice crítico, hay un `PASS -> FAIL` en un caso crítico o aparecen regresiones en trazas; exporta informe legible en JSON.
