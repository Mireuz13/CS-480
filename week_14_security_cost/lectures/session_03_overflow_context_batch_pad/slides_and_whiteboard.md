# Sesión 03 — Contextos Gigantes Map-Reduce y Padding Seguro en Batches

> **Duración:** 20 minutos · **Ejercicios asociados:** `ps_028_overflow_context_map_reduce`, `ps_013_fix_batched_generation_padding`, `minilab_14_security_cost_audit`

---

## Slide 1 (Min 0–2) · Qué explota en producción
Dos fallos clásicos de escala en inferencia:
1. Envías un log de 120k tokens a un modelo con ventana `8k` -> `ContextLengthExceededError` (o si truncas con `[:8000]`, tiras silenciosamente el 90% final de los incidentes, `ps_028`).
2. Sirves un modelo causal propio con `batch_size = 4` usando **`padding_side = "right"`**. Una secuencia de 3 tokens y otra de 12 tokens comparten lote -> ¡la secuencia corta genera tokens basura porque quedan tokens `<PAD>` atrapados entre su prompt y su primer token generado (`ps_013`)!

---

## Slide 2 (Min 2–8) · Modelo mental visual: Map-Reduce + Left-Padding Causal

```mermaid
flowchart TD
    BIG["Documento gigante L > max_ctx"] --> SPLIT["Chunking con overlap acotado (ps_028)"]
    SPLIT --> M1["MAP(chunk 1) -> hallazgos + citas locales"] & M2["MAP(chunk 2) -> hallazgos"] & MN["MAP(chunk N) -> hallazgos"]
    M1 & M2 & MN --> RED["REDUCE jerárquico (respeta max_ctx en cada nivel)\nFusiona y deduplica hechos hasta respuesta final"]
```

Y en generación causal por lotes (**Batching seguro**, `ps_013`):
```text
MAL (Right-padding en Causal LM):
  Seq 0 (corta): [Tok0, Tok1, <PAD>, <PAD>]  --> el siguiente token se predice DESPUÉS de <PAD>!
  Seq 1 (larga): [Tok0, Tok1, Tok2,  Tok3 ]

BIEN (Left-padding + Attention Mask + Position IDs ajustados):
  Seq 0 (corta): [<PAD>, <PAD>, Tok0, Tok1]  pos_ids: [0, 0, 0, 1], mask pad=0
  Seq 1 (larga): [Tok0,  Tok1,  Tok2, Tok3]  pos_ids: [0, 1, 2, 3], mask=1
  -> ¡Último hidden state en la última columna corresponde exactamente al último token real de cada fila!
```

---

## Slide 3 (Min 8–14) · Mecánica paso a paso + Intervención Escéptica
1. **Map-Reduce jerárquico cuando no cabe en contexto (`ps_028`):**
   - Dividir respetando fronteras limpias con presupuesto seguro de entrada por llamada (`max_chunk_tokens`), dejando holgura para instrucciones y salida.
   - Fase **Map**: extraer hechos parciales por chunk (descartando irrelevancias `"NO_FINDINGS"`).
   - Fase **Reduce recursivo**: si la suma de resúmenes parciales aún excede `max_context_tokens`, reducir por sub-lotes en árbol hasta caber en una única síntesis final.
2. **Corrección de generación Causal en Batch (`ps_013`):**
   - En modelos auto-regresivos (*decoder-only*), la generación continúa siempre desde la **última columna** de la matriz `[batch, seq_len]`.
   - Usar **`left padding`**, construir máscara causal combinada (`attn_mask` ignorando completamente `<PAD>`) y asignar `position_ids = cumsum(mask) - 1` (enmascarados a 0 en pads) para que RoPE / embeddings posicionales coincidan bit-a-bit con la corrida individual (`batch_size = 1`).
3. **Auditoría Unificada (`minilab_14`):** integrar seguridad (redacción previa, defensa IPI, gate de exfiltración) + caché semántico + cascada FrugalGPT.

> **Estudiante IA Escéptico:** *"En Map-Reduce, ¿no corro el riesgo de perder relaciones entre la página 10 y la página 90 si cada chunk se procesa aislado?"*
> **Profesor Senior:** *"Buen punto: el Map-Reduce puro funciona de maravilla para agregaciones, extracción distribuida y conteos independientes, mientras que el overlap entre chunks cubre cortes en bordes locales. Para comparar cosas lejanas (pág. 10 vs 90), el secreto está en hacer que la etapa **Map** emita datos estructurados ricos con identificadores y evidencia exacta, y la etapa **Reduce** los cruce todos juntos ya comprimidos."*

---

## Slide 4 (Min 14–18) · 3 Casos Borde Silenciosos en Producción

| Caso borde | Síntoma silencioso | Solución en ingeniería |
| :--- | :--- | :--- |
| **Stage Reduce también excede `max_ctx`** | Map produce 200 resúmenes cuya concatenación vuelve a desbordar el límite de contexto | Reduce jerárquico multi-nivel recursivo mientras `tokens(partials) > max_ctx` |
| **Olvidar ajustar `position_ids` al usar Left-Padding** | Left-padding alinea el final, pero los tokens reales de la fila corta empiezan en posición `40` en vez de `0`, degradando atención RoPE | Calcular `position_ids = clamp(cumsum(attention_mask) - 1, min=0)` por fila |
| **Secuencias con diferente padding dan distinto output batched vs single** | Bug oculto rompe tests de invariancia de batching (`batch == single`) | Verificar equivalencia numérica logits `batched[i] == unbatched[i]` para longitudes desiguales |

---

## Slide 5 (Min 18–20) · Reto Relámpago hacia el Código
Tienes dos prompts en un lote causal:
- Prompt A: `[101, 202]` (`len=2`)
- Prompt B: `[303, 404, 505, 606]` (`len=4`)
Con `pad_id = 0`:
1. ¿Cómo queda `input_ids[0]` y `position_ids[0]` con **left-padding** correcto? `input_ids[0] = [0, 0, 101, 202]`, `attention_mask[0] = [0, 0, 1, 1]`, `position_ids[0] = [0, 0, 0, 1]`.
2. Resuelve `ps_028_overflow_context_map_reduce`, depura el bug de padding en `ps_013_fix_batched_generation_padding`, e integra seguridad + eficiencia en `minilab_14_security_cost_audit`.
