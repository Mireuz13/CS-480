# Sesión 03 — QLoRA (NF4 + Double Quantization) y Evaluación con MP10

> **Duración:** 20 minutos · **Laboratorio conectado:** `lab_16_03_qlora_training`

---

## Slide 1 (Min 0–2) · Qué explota en producción
Lograste que LoRA entrara en VRAM congelando $W$, pero para un modelo **70B** o incluso un **8B** con batches largos en GPU de consumo (16–24 GB), solo almacenar los pesos base congelados en `bf16` consume **`16 GB`–`140 GB` antes de dar el primer paso**!
Y en el otro extremo: aplicas cuantización uniforme de 4 bits a ciegas -> **pierdes 12% de precisión en tool-calling** porque los pesos neuronales siguen una **distribución Normal**, NO uniforme!

---

## Slide 2 (Min 2–8) · Modelo mental visual: Tres Innovaciones de QLoRA (Dettmers et al.)

```mermaid
flowchart LR
    W["Pesos base FP16/BF16"] --> BLK["Dividir en bloques chicos (blocksize=64)\nGuardar escala absmax por bloque"]
    BLK --> NF4["1. Cuantización NF4 (4-bit NormalFloat)\nCuantiles óptimos de Gaussiana N(0, 1)"]
    BLK --> DQ["2. Double Quantization\nCuantizar también las escalas FP32 -> FP8 (~0.37 bits/param ahorrados)"]
    NF4 & DQ --> BWD["Forward/Backward: Dequantiza por capa al vuelo a BF16\n+ Gradientes solo en LoRA BF16 + 3. Paged Optimizers"]
```

La precisión se almacena en **4 bits (`NF4`)**, pero los cálculos matriciales de LoRA se ejecutan des-cuantizando temporalmente a **`bf16`/`fp32`**: así entrenas un modelo gigante cabiendo en $\sim 0.5\times$ bytes/parámetro casi sin pérdida frente a SFT 16-bit!

---

## Slide 3 (Min 8–14) · Mecánica paso a paso + Intervención Escéptica
1. **Cuantización por bloques con NormalFloat-4 (`lab_16_03`):**
   - Partir vector de pesos en bloques de $B$ elementos (ej. $B=64$), calcular escala `absmax = max(|block|)`.
   - Normalizar `block / absmax` en $[-1, 1]$ y asignar al nivel más cercano del **codebook de 16 cuantiles NF4** (denso cerca de 0 donde viven la mayoría de pesos gaussianos, no equiespaciado como INT4 uniforme!).
   - Opcional (*Double Quantization*): cuantizar también el arreglo de `absmax` por grupos para comprimir el overhead de metadatos.
2. **Entrenamiento sobre adaptador LoRA:** en cada paso, dequantizar $W_{\text{q}} \to \hat{W}$, computar salida con el adaptador $(A, B)$ entrenable y actualizar **únicamente** $(A, B)$.
3. **Gate Obligatorio de Evaluación (`MP10`):** comparar modelo base vs candidato QLoRA en Golden Set + verificación de tool calling + regressions críticas (**¡nunca asumir que bajar la loss de entrenamiento implica cero regresiones de seguridad o instrucciones!**).

> **Estudiante IA Escéptico:** *"Si cuantizo los pesos base a 4 bits y des-cuantizo al vuelo cada capa en cada paso forward y backward, ¿no vuelve eso el entrenamiento muchísimo más lento que LoRA normal en BF16?"*
> **Profesor Senior:** *"Correcto — pagas alrededor de un 20–35% extra de tiempo por paso por dequantizar en memoria (*memory-vs-compute tradeoff*), pero ganas lo decisivo: **poder entrenar un modelo 8B en una GPU gratuita/barata de 12–16 GB (o un 70B en 48 GB)** donde LoRA BF16 ni siquiera arrancaba por OOM. Y nunca subas a producción sin pasar la suite de regresión estilo `MP10` frente al modelo base!"*

---

## Slide 4 (Min 14–18) · 3 Casos Borde Silenciosos en Producción

| Caso borde | Síntoma silencioso | Solución en ingeniería |
| :--- | :--- | :--- |
| **Un outlier masivo en tensor entero sin blockwise** | Un solo valor `12.0` aplasta los otros `100,000` pesos `~0.01` al mismo bin `0` de INT4 | Cuantización **block-wise** (ej. tamaño de bloque 64) aislando outliers localmente |
| **Overfitting al formato perdiendo capacidades base** | Training loss baja a `0.1`, pero en el `MP10` eval el modelo olvida instrucciones generales o seguridad (*catastrophic forgetting*) | Evaluar siempre contra `Golden Set` multi-slice de `MP10` antes de promover pesos |
| **Hacer `merge()` directo dentro de pesos cuantizados NF4** | Error de cuantización acumulativo corrompe todo el adaptador si sumas `BA` y re-cuantizas a 4 bits | Desquantizar primero a `fp16`/`bf16` antes de fusionar, o servir adaptador separado sin re-cuantizar el delta |

---

## Slide 5 (Min 18–20) · Reto Relámpago hacia el Código
Tienes un bloque de pesos `[0.02, -0.05, 0.01, 4.0]`:
1. ¿Por qué cuantizar sin dividir en sub-bloques o con uniforme grueso destruye los tres primeros pesos? Porque `absmax = 4.0` normaliza `0.01 -> 0.0025`, colapsándolos al mismo punto cercano a `0`.
2. Abre `lab_16_03_qlora_training/starter.py` para construir cuantización blockwise NF4 + pipeline reproducible de entrenamiento QLoRA + compuerta de evaluación estilo `MP10`.
