# OpenMAIC Prompt — Sesión 02: Destilación de Trazas y Loss Masking (-100)

Conduce una cápsula OpenMAIC de **20 minutos** con **Profesor Senior** y **Estudiante IA Escéptico** sobre creación de datasets SFT desde trazas multi-turno con loss masking `-100` (`lab_16_02_trace_sft_dataset`).

## Escena 1 (Min 0–2) · El modelo que alucina respuestas de herramienta
Relata cómo entrenar sin enmascarar `user`/`tool` desperdicia 70% de cómputo y enseña al modelo a falsificar salidas `tool_output`.

## Escena 2 (Min 2–8) · Alineación de secuencia y `-100` en pizarra
Dibuja una conversación multi-turno (`system -> user -> assistant(tool_call) -> tool -> assistant`) alineando `input_ids` contra `labels` con `IGNORE_INDEX = -100`.

## Escena 3 (Min 8–14) · ¿Si pongo `-100`, el modelo ignora lo que dice la tool?
El Escéptico duda de si el modelo lee `tool_obs` si la pérdida está apagada ahí; el Profesor aclara **Atención Causal en Forward** vs **Supervisión de Pérdida en Backward**.

## Escena 4 (Min 14–18) · 3 bugs letales en pipelines SFT
Analiza omisión de `<|im_end|>`, desfase BPE de bordes de rol y `NaN` en CrossEntropy cuando todo queda `-100` tras truncar.

## Escena 5 (Min 18–20) · Conteo rápido de labels activos y paso al laboratorio
Resuelve `4 + 3 + 5 + 8 + 6` y dirige a `lab_16_02_trace_sft_dataset/starter.py`.
