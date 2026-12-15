# Lab 16.02 · Agent Trace SFT Dataset with Loss Masking (`lab_16_02_trace_sft_dataset`)

> **Modalidad:** `implement` · **Stack:** `pytorch/post-training` (100% offline determinista) · **Dificultad:** `medium`

## Objetivo
Transforma trazas multi-turno de agentes (`system -> user -> assistant -> tool -> assistant`) en ejemplos SFT con **loss masking (`-100`)** exacto:
- Solo los tokens generados por el `assistant` (contenido + fin de turno `<|im_end|>`) conservan su `token_id` en `labels`.
- Todo token perteneciente a `system`, `user`, `tool` o cabecera de rol va enmascarado con `IGNORE_INDEX = -100`.
- Filtra trazas fallidas (`verified=False` o `loop_detected=True`) y ejemplos cuyo truncamiento a `max_seq_len` dejaría cero tokens supervisados (evitando `NaN` en Cross-Entropy).
