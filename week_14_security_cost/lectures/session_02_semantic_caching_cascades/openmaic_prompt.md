# OpenMAIC Prompt — Sesión 02: Caché Semántico y Cascadas FrugalGPT

Conduce una cápsula OpenMAIC de **20 minutos** con **Profesor Senior** y **Estudiante IA Escéptico** sobre *FrugalGPT* (Chen, Zaharia & Zou, 2023) conectado a `ps_023_semantic_response_cache` y `ps_052_frugal_model_cascade`.

## Escena 1 (Min 0–2) · Quemando dinero en queries repetidas o triviales
Compara tarifas de API reales (`$0.2` vs `$30` por 10M tokens) y muestra la pérdida diaria por enviar consultas fáciles o repetidas al modelo más caro.

## Escena 2 (Min 2–8) · Pipeline Cache-First -> Cascade en pizarra
Dibuja la arquitectura combinando caché semántico con namespace por tenant + cascada de modelos con scorer calibrado ($\tau$), citando los hallazgos de FrugalGPT (hasta 98% ahorro o +4% exactitud a igual costo).

## Escena 3 (Min 8–14) · ¿Se paga doble cuando escala el modelo caro?
El Escéptico cuestiona sumar la latencia y costo del modelo pequeño cuando igualmente hay que escalar; el Profesor demuestra el valor esperado ponderado de ahorrar en el 80% de tráfico fácil.

## Escena 4 (Min 14–18) · 3 errores silenciosos en caché y cascadas
Analiza colisiones cross-tenant, falsos positivos entre entidades/antónimos (`enable` vs `disable`) y thresholds mal calibrados.

## Escena 5 (Min 18–20) · Cálculo rápido de costo combinado y salto al código
Resuelve la cuenta sobre 100 consultas (`$20` vs `$5`) y dirige a `ps_023` y `ps_052`.
