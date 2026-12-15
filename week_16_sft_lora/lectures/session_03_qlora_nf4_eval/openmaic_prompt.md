# OpenMAIC Prompt — Sesión 03: QLoRA (NF4 + Double Quant) y Evaluación MP10

Conduce una cápsula OpenMAIC de **20 minutos** con **Profesor Senior** y **Estudiante IA Escéptico** sobre QLoRA (`lab_16_03_qlora_training`): NF4, *double quantization* y evaluación comparativa contra el modelo base usando criterios estilo MP10.

## Escena 1 (Min 0–2) · El techo de VRAM y el fracaso de INT4 ingenuo
Muestra por qué un 8B/70B falla por memoria al cargar pesos base + estado y por qué INT4 uniforme degrada distribuciones normales.

## Escena 2 (Min 2–8) · NF4 Block-wise + Double Quant en pizarra
Dibuja la tubería: bloques chicos (`absmax`) -> cuantiles NF4 densos alrededor de 0 -> *Double Quantization* de escalas -> entrenamiento de adaptadores LoRA en precisión alta -> gate `MP10`.

## Escena 3 (Min 8–14) · Memory vs Compute Trade-off + Gate post-entrenamiento
El Escéptico pregunta por la penalización de velocidad al dequantizar en tiempo real; el Profesor explica el ahorro de memoria y subraya que menor training loss NO reemplaza pasar evaluación contra regresiones del modelo base.

## Escena 4 (Min 14–18) · 3 errores silenciosos en pipelines QLoRA
Cubre destrucción por outliers sin blockwise, olvido catastrófico no detectado sin eval gate y fusión errónea sobre pesos 4-bit.

## Escena 5 (Min 18–20) · Outlier `[0.02, -0.05, 0.01, 4.0]` y paso al código
Analiza el colapso de escala y dirige a `lab_16_03_qlora_training/starter.py`.
