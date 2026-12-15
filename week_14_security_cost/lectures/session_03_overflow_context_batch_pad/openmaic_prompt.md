# OpenMAIC Prompt — Sesión 03: Map-Reduce de Contextos y Padding Causal

Conduce una cápsula OpenMAIC de **20 minutos** con **Profesor Senior** y **Estudiante IA Escéptico** sobre agregación *Map-Reduce* para contextos gigantes (`ps_028`), bugs de *right-padding* en inferencia causal (`ps_013`) y el proyecto integrador `minilab_14_security_cost_audit`.

## Escena 1 (Min 0–2) · Context overflow vs Batches corruptos
Presenta dos roturas reales de escala: truncar silenciosamente el 90% de un log gigante y corromper secuencias cortas al agruparlas en batches decoder-only.

## Escena 2 (Min 2–8) · Árbol Map-Reduce y Diagrama Left-Padding en pizarra
Dibuja la descomposición recursiva (`ps_028`) y compara matrices `right-pad` vs `left-pad` mostrando `input_ids`, `attention_mask` y `position_ids`.

## Escena 3 (Min 8–14) · Límites del Map aislado y matemática del `position_id`
El Escéptico pregunta cómo conservar comparaciones lejanas en Map-Reduce y por qué `left-padding` sin recalcular `position_ids` aún degrada embeddings posicionales/RoPE; el Profesor deriva `cumsum(mask) - 1`.

## Escena 4 (Min 14–18) · 3 fallos silenciosos al escalar contextos y batches
Repasa overflow dentro de Reduce, drift de `position_ids` y pruebas faltantes de invariancia `batched == unbatched`.

## Escena 5 (Min 18–20) · Ejercicio en pizarra (`[101, 202]`) y puente a Mini-Lab 14
Verifica la construcción de `[0, 0, 101, 202]` y envía al estudiante a `ps_028`, `ps_013` y `minilab_14`.
