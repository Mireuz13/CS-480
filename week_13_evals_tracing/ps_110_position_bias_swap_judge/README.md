# PS-110 · Swap the Answers Before You Trust the Judge (`position_bias_swap_judge`)

> **Modalidad:** `implement` · **Categoría:** `stdlib` · **Dificultad:** `medium` · **Paper:** *Judging LLM-as-a-Judge* (Zheng et al., NeurIPS 2023 — Section 3.4 & Table 2)

## Problema
En MT-Bench (Table 2), GPT-3.5 y GPT-4 muestran consistencia limitada (`46.2%` y `65.0%`) al invertir el orden `(A, B)` a `(B, A)`: muchos jueces prefieren simplemente la respuesta que aparece primero (*position bias*).

## Contrato Técnico
Implementa el protocolo conservador de **Zheng et al. (§3.4)** en `starter.py`:
1. `judge_with_position_swap(question, answer_a, answer_b, judge) -> DebiasedJudgment`:
   - Ejecuta **dos pasadas**: `(first=answer_a, second=answer_b)` y `(first=answer_b, second=answer_a)`.
   - Traduce la preferencia posicional (`"first"`, `"second"`, `"tie"`) de cada pasada a la identidad real (`"A"`, `"B"`, `"tie"`).
   - Solo declara `"A"` o `"B"` como `winner` cuando **ambas pasadas** apuntan al mismo candidato; si divergen (por ejemplo ambas dicen `"first"`), declara `winner="tie"` y `consistent=False`.
2. `audit_judge_position_bias(comparisons) -> BiasTelemetry`:
   Mide sobre un lote `consistency_rate`, `first_position_bias_rate` (proporción de discrepancias donde el juez eligió `"first"` en ambos órdenes) y wins finales sin sesgo (`wins_a`, `wins_b`, `ties`).
