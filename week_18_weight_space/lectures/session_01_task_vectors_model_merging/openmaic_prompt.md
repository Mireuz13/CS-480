# OpenMAIC Prompt — Sesión 01: Task Vectors y Model Merging (TIES / DARE)

Conduce una cápsula OpenMAIC de **20 minutos** con **Profesor Senior** y **Estudiante IA Escéptico** sobre aritmética de *Task Vectors*, fusión TIES y DARE (`lab_18_01_task_vectors_merge`).

## Escena 1 (Min 0–2) · Por qué el promedio simple destruye dos LoRAs combinados
Explica los dos enemigos del merging ingenuo: interferencia de signos opuestos y acumulación de ruido disperso pequeño.

## Escena 2 (Min 2–8) · Pipeline DARE y TIES-Merging en pizarra
Dibuja `tau_k = W_k - W_base`, el drop+rescale `1/(1-p)` de DARE y las 3 etapas exactas de TIES (**Trim -> Elect Sign -> Disjoint Mean**).

## Escena 3 (Min 8–14) · ¿Se pueden promediar `A` y `B` de dos LoRAs sin multiplicar?
El Escéptico propone promediar `A1/A2` y `B1/B2` directo para ahorrar RAM; el Profesor demuestra la aparición de términos cruzados destructivos $B_1 A_2 + B_2 A_1$ y muestra cómo reconstruir $\Delta W_k = \frac{\alpha}{r} B_k A_k$.

## Escena 4 (Min 14–18) · 3 fallos silenciosos en fusión de pesos
Analiza errores de términos cruzados en LoRA, olvido del reescalado `1/(1-p)` en DARE y divisiones por cero en coordenadas sin consenso.

## Escena 5 (Min 18–20) · Cálculo `[+0.8, +0.4, -0.3]` y salto al laboratorio
Resuelve el promedio disjunto TIES (`+0.60`) y dirige a `lab_18_01_task_vectors_merge/starter.py`.
