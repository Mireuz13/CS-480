# Lab 16.03 · QLoRA (NF4 + Double Quant) & MP10 Evaluation Gate (`lab_16_03_qlora_training`)

> **Modalidad:** `implement` · **Stack:** `pytorch/post-training` (100% verificable offline en NumPy) · **Dificultad:** `medium`

## Objetivo
Implementa las piezas esenciales de un pipeline **QLoRA reproducible** + compuerta de evaluación estilo `MP10`:
1. **Cuantización Block-wise NormalFloat-4 (`NF4`):** mapea pesos gaussianos divididos en bloques `block_size` hacia los 16 cuantiles exactos de Dettmers et al., empaquetando 2 valores de 4 bits por `uint8` (+ soporte de *Double Quantization* de escalas).
2. **Capa `QLoRALinear`:** mantiene base congelada en NF4 comprimida, des-cuantiza temporalmente en `forward`, entrena adaptadores `(A, B)` en precisión `float64`/`bf16`.
3. **Evaluación estilo `MP10` (`evaluate_qlora_pipeline`):** entrena el adaptador sobre dataset de calibración/entrenamiento y compara contra el modelo base sobre casos normales + críticos bloqueando cualquier regresión.
