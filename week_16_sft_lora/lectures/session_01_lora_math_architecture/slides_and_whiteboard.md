# Sesión 01 — Matemática de Bajo Rango: LoRA $W' = W + \frac{\alpha}{r}BA$ (`session_01_lora_math_architecture`)

> **Duración:** 20 minutos · **Laboratorio conectado:** `lab_16_01_lora_from_scratch`

---

## Slide 1 (Min 0–2) · Qué explota en producción
Intentas ajustar un modelo de 8B parámetros en una sola GPU con `full fine-tuning`:
- `8B` pesos en `fp16` (`16 GB`) + gradientes (`16 GB`) + momentos AdamW `m, v` en `fp32` (`64 GB`) + activaciones = **`> 110 GB` VRAM -> `CUDA OutOfMemoryError` instantáneo**.
- Y aun si lograra entrenar, cada cliente/tarea te obligaría a almacenar una copia completa de **16 GB en disco** por adaptador en vez de **30 MB** compartiendo una sola base congelada!

---

## Slide 2 (Min 2–8) · Modelo mental visual: Descomposición de Bajo Rango e Inicialización Cero

```mermaid
flowchart LR
    X["Entrada x (B, d_in)"] --> W["Peso Base W (d_out x d_in)\nCONGELADO (grad = None!)"]
    X --> A["Proyección Down A (r x d_in)\nInit: Gaussiana / Kaiming, grad ON"]
    A -->|"r << min(d_in, d_out)"| B["Proyección Up B (d_out x r)\nInit: CEROS, grad ON"]
    B -->|"Escala alpha / r"| ADD(("+"))
    W --> ADD
    ADD --> Y["Salida y = Wx + (alpha/r) B(Ax)"]
```

Invariantes críticos de **Hu et al. (LoRA)**:
1. **Inicialización identidad en $t = 0$:** $B = 0, A \sim \mathcal{N}(0, \sigma^2)$ implica $\Delta W_0 = BA = 0$: al empezar el entrenamiento, el modelo produce **exactamente** la misma salida que el modelo base! Si inicializas $B \neq 0$, corrompes los logits del modelo preentrenado en el paso 0.
2. **Factor de escala $\frac{\alpha}{r}$:** normaliza la magnitud de $\Delta W$ cuando varías el rango $r$ sin tener que recalibrar tanto la tasa de aprendizaje (*learning rate*).
3. **Zero latency overhead en producción:** una vez entrenado, puedes fusionar (*merge*) pesos antes de servir: $W_{\text{merged}} = W + \frac{\alpha}{r} B A$.

---

## Slide 3 (Min 8–14) · Mecánica paso a paso + Intervención Escéptica
1. **Forward pass (`lab_16_01`):**
   - Calcular rama base congelada `y_base = x @ W.T`.
   - Calcular rama adaptadora `y_lora = ((x @ A.T) @ B.T) * (alpha / rank)` (aplicando dropout opcional sobre `x` antes de `A`).
   - Sumar `y = y_base + y_lora`.
2. **Backward pass y congelamiento real:**
   - Calcular $\frac{\partial L}{\partial B}$ y $\frac{\partial L}{\partial A}$ aplicando regla de la cadena desde $\frac{\partial L}{\partial y}$.
   - **Garantizar** que $W$ queda inmutable (`requires_grad=False` / $\nabla W$ no actualizado jamás por el optimizador).
3. **Fusión y des-fusión reversibles (`merge_weights` / `unmerge_weights`):** poder cambiar entre adaptadores en vivo sobre una misma matriz base sin duplicar memoria ni acumular doble suma!

> **Estudiante IA Escéptico:** *"Si $B$ arranca todo en ceros, ¿no queda $\frac{\partial L}{\partial A} = B^T \dots = 0$ estancado para siempre sin moverse en el paso 1?"*
> **Profesor Senior:** *"¡Excelente intuición para chequear en pizarra! Mira la derivada de $y = \frac{\alpha}{r} B A x$: en el **paso 1**, $\frac{\partial L}{\partial A}$ usa $B^T$ (cierto, da `0` solo en el step 1), PERO $\frac{\partial L}{\partial B} \propto (\frac{\partial L}{\partial y}) (Ax)^T$ usa **`Ax`**, que NO es cero porque $A$ se inicializó aleatorio! Así que $B$ se mueve en el paso 1, y a partir del paso 2 ya $B \neq 0$ permite fluir gradiente hacia $A$!"* (Si pusieras AMBOS `A=0` y `B=0`, entonces sí moriría todo gradiente para siempre!).

---

## Slide 4 (Min 14–18) · 3 Casos Borde Silenciosos en Producción

| Caso borde | Síntoma silencioso | Solución en ingeniería |
| :--- | :--- | :--- |
| **Inicializar ambos `A = 0` y `B = 0`** | Symmetrical zero trap: `dL/dA == 0` y `dL/dB == 0` por toda la eternidad; LoRA no aprende nada | Solo `B = 0` y `A` aleatorio (Kaiming/Normal) -> en step 0 $\Delta W = 0$, en step 1 $\nabla B \neq 0$ |
| **Aplicar `merge()` dos veces sin trackear bandera `merged`** | Sumas $\frac{\alpha}{r}BA$ dos veces a $W$ duplicando la ganancia de salida | Bandera de estado `merged: bool`; ignorar merge repetido y restar limpiamente en `unmerge()` |
| **Olvidar congelar `W` en el optimizador** | Se actualizan pesos gigantes `W` disparando memoria VRAM y destruyendo multi-tenant serving | `W.requires_grad = False` y filtrar parámetros entrenables exclusivamente en `(A, B)` |

---

## Slide 5 (Min 18–20) · Reto Relámpago hacia el Código
Una capa lineal tiene $d_{\text{in}} = 4096$, $d_{\text{out}} = 4096$ y LoRA rango $r = 16$, $\alpha = 32$.
1. ¿Cuántos parámetros entrenables tiene $(A, B)$ frente a $W$? $(16\times 4096) + (4096\times 16) = 131{,}072$ vs $16{,}777{,}216$ (**¡`< 0.8%` de los parámetros!**).
2. ¿Qué factor multiplica a $BA$? $\alpha / r = 32 / 16 = 2.0$.
3. Abre `lab_16_01_lora_from_scratch/starter.py` para implementar `LoRALinear`, sus gradientes exactos y `merge`/`unmerge`.
