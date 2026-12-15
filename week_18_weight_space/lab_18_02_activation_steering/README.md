# Lab 18.02 · Activation Steering with Inference Hooks (`lab_18_02_activation_steering`)

> **Modalidad:** `implement` · **Stack:** `pytorch/post-training` (100% verificable offline con hooks en NumPy) · **Dificultad:** `medium`

## Objetivo
Extrae vectores de dirección de concepto (*Difference-in-Means*) a partir de activaciones contrastivas e inyéctalos de forma temporal mediante un **Context Manager de Hooks** durante la inferencia, garantizando cero fugas de hooks (*hook leaks*) entre pasadas.

## Contrato Técnico (`starter.py`)
1. `extract_steering_vector(positive_activations, negative_activations, *, normalize=True) -> np.ndarray`:
   Calcula $\mu^+ - \mu^-$ normalizado a norma L2 unitaria si `normalize=True`.
2. `SteerableModel.steering_hook(layer_index, direction, *, alpha)`:
   - Context manager (`with model.steering_hook(...):`) que registra un hook `h_out = h + alpha * direction` sobre la capa seleccionada y **garantiza su limpieza incluso si ocurre una excepción dentro del bloque**.
   - Al salir del bloque `with`, las predicciones deben regresar **bit a bit** al baseline original (cero acumulación de hooks!).
3. `evaluate_alpha_sweep(...)` midiendo variación de probabilidad de abstención/concisión vs desviación KL respecto al modelo base para elegir $\alpha$ óptimo calibrado.
