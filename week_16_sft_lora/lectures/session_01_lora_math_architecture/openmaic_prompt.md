# OpenMAIC Prompt — Sesión 01: Matemática de Bajo Rango LoRA

Conduce una cápsula OpenMAIC de **20 minutos** con **Profesor Senior** y **Estudiante IA Escéptico** sobre `LoRALinear` (`lab_16_01_lora_from_scratch`): $W' = W + \frac{\alpha}{r}BA$.

## Escena 1 (Min 0–2) · OOM de Full Fine-Tuning
Calcula la huella de VRAM de entrenar `W` en AdamW (`weights + grads + 2x fp32 states`) vs almacenar adaptadores LoRA de pocos MB.

## Escena 2 (Min 2–8) · Diagrama en pizarra de A, B y escala alpha/r
Dibuja la bifurcación congelada `Wx` + adaptador entrenable `(alpha/r) B(Ax)`, destacando el peso `B=0`, `A~N(0, sigma^2)` y la fusión a costo de latencia cero `merge`.

## Escena 3 (Min 8–14) · ¿Por qué poner `B=0` no congela los gradientes para siempre?
El Escéptico desafía la inicialización cero de `B` asumiendo que mata el backward; el Profesor deriva paso a paso $\nabla_B \propto g (Ax)^T \neq 0$ en step 1 vs trampa mortal de `A=0, B=0`.

## Escena 4 (Min 14–18) · 3 fallos silenciosos al implementar LoRA
Analiza doble inicialización cero, doble `merge()` sin bandera y olvido de congelar `W`.

## Escena 5 (Min 18–20) · Cálculo `4096x4096` (`r=16`) y práctica
Verifica el `<0.8%` de parámetros entrenables y dirige a `lab_16_01_lora_from_scratch/starter.py`.
