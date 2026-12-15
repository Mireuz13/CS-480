# Lab 16.01 · LoRA From Scratch (`lab_16_01_lora_from_scratch`)

> **Modalidad:** `implement` · **Stack:** `pytorch/post-training` (100% verificable offline en NumPy con verificación exacta de gradientes) · **Dificultad:** `medium`

## Objetivo
Implementa desde cero una capa `LoRALinear` respetando las ecuaciones y garantías exactas de Hu et al.:
$$
y = xW^T + \frac{\alpha}{r}\, x A^T B^T \quad\text{con}\quad W\text{ congelado},\; B_0 = 0
$$

## Contrato Técnico (`starter.py`)
1. Inicializa `lora_a` aleatorio y `lora_b` en **ceros** para que $\Delta W_0 = 0$ en el paso 0 (salidas idénticas al modelo base antes del paso 1).
2. `forward(x)`: calcula la rama base + rama LoRA escalada por `alpha / rank` cuando no está fusionado, o directamente `x @ active_weight.T` si está fusionado.
3. `backward(x, grad_output) -> LoRAGradients`: calcula gradientes analíticos exactos respecto a `x`, `lora_a` y `lora_b`, manteniendo `base_weight` congelado (`base_weight` jamás cambia tras `step()`).
4. `merge_weights()` y `unmerge_weights()`: suman/restan $\frac{\alpha}{r} B A$ sobre `base_weight` con guardia idempotente `_merged` evitando doble fusión.
