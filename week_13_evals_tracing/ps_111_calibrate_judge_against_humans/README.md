# PS-111 · Measure the Judge Against People (`calibrate_judge_against_humans`)

> **Modalidad:** `implement` · **Categoría:** `stdlib` · **Dificultad:** `medium`

## Problema
Un acuerdo bruto del 90% puede significar un juez inútil ($\kappa = 0$) si el conjunto está desbalanceado, o un juez con sesgo aditivo (+0.8 puntos) que necesita recalibración de umbral antes de entrar en producción.

## Contrato Técnico
Implementa en `starter.py`:
1. `cohens_kappa(human_labels, judge_labels) -> float`:
   Calcula $\kappa = \frac{P_o - P_e}{1 - P_e}$ sobre etiquetas discretas manejando limpiamente el caso degenerado $1 - P_e == 0$.
2. `calibrate_binary_judge(human_pass, judge_scores, *, threshold=4.0) -> BinaryCalibrationMetrics`:
   Reporta `raw_agreement`, `kappa`, `fail_precision`, `fail_recall` (detección de `False`) y `bias_rate`.
3. `find_optimal_threshold(human_pass, judge_scores, *, candidates=None) -> tuple[float, float]`:
   Encuentra el umbral candidato que **maximiza Cohen's Kappa** frente a humanos (desempate por `raw_agreement` y menor diferencia respecto a escala media).
4. `compute_scale_calibration(human_scores, judge_scores) -> ScaleCalibrationMetrics`:
   Calcula `mean_bias` ($\text{mean}(\text{judge} - \text{human})$), `mae` y correlación de Pearson `pearson_r`.
