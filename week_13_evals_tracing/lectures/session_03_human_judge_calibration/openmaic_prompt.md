# OpenMAIC Prompt — Sesión 03: Calibración del Juez LLM frente a Humanos

Conduce una cápsula OpenMAIC de **20 minutos** con **Profesor Senior** y **Estudiante IA Escéptico** sobre medición estadística y calibración de jueces LLM contra etiquetas humanas (`ps_111_calibrate_judge_against_humans`).

## Escena 1 (Min 0–2) · La trampa del 95% de acuerdo
Muestra cómo un juez que casi siempre dice `PASS` logra altísimo acuerdo bruto en sets desbalanceados mientras deja pasar todos los fallos reales.

## Escena 2 (Min 2–8) · Dashboard estadístico en pizarra
Dibuja la matriz de confusión humano vs juez, $P_o$, $P_e$, la fórmula de **Cohen's Kappa** ($\kappa$), sesgo medio en escalas Likert y calibración de umbral.

## Escena 3 (Min 8–14) · ¿Por qué Raw Agreement engaña?
El Escéptico defiende el 85–90% de acuerdo bruto; el Profesor demuestra el cálculo donde un juez constante tiene `90%` agreement pero `κ = 0.0`.

## Escena 4 (Min 14–18) · 3 trampas numéricas al calibrar jueces
Analiza desbalance de clases, caso degenerado `P_e == 1.0` y escalas comprimidas que invalidan umbrales fijos.

## Escena 5 (Min 18–20) · Cálculo relámpago de Kappa = 0 y paso al código
Resuelve las 10 muestras (`8 PASS/PASS`, `2 FAIL/PASS`) y dirige a `ps_111_calibrate_judge_against_humans/starter.py`.
