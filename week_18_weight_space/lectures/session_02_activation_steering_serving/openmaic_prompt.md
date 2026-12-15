# OpenMAIC Prompt — Sesión 02: Activation Steering y Multi-LoRA vs Merging

Conduce una cápsula OpenMAIC de **20 minutos** con **Profesor Senior** y **Estudiante IA Escéptico** sobre *Activation Steering* (`lab_18_02`) y el *Honors Capstone* comparando fusión TIES vs enrutamiento Multi-LoRA (`capstone_honors_weight_space`).

## Escena 1 (Min 0–2) · Ajuste de comportamiento en vivo sin reentrenar
Presenta el caso donde necesitas modular abstención o estilo en tiempo de ejecución y decidir cómo servir dos skills especializados (`coding` + `RAG`) en producción.

## Escena 2 (Min 2–8) · Difference-in-Means + Arquitectura Capstone en pizarra
Dibuja la extracción del vector contrastivo $v_l = \text{norm}(\mu^+ - \mu^-)$, la inyección mediante hook `h' = h + alpha * v` y la matriz de trade-offs Router Multi-LoRA vs TIES Merged.

## Escena 3 (Min 8–14) · ¿Por qué un $\alpha$ enorme rompe el modelo?
El Escéptico sugiere fijar $\alpha = +5.0$ para abstención total; el Profesor explica la salida de variedad (*off-manifold perturbation*) y el riesgo de *over-refusal* medido con Golden Sets.

## Escena 4 (Min 14–18) · 3 fallos silenciosos en hooks y serving
Analiza fugas de hooks (*hook accumulation*), falta de normalización L2 y elección incorrecta entre merging y routing.

## Escena 5 (Min 18–20) · Cálculo `[3, 4]` y cierre Capstone + Exam 09
Verifica `[0.6, 0.8]` con $\alpha=2.0$ y envía al estudiante a `lab_18_02`, `capstone_honors_weight_space` y `exams/exam_09_prod_posttraining`.
