# PS-013 · Batch Generation Without Corrupting the Output (`fix_batched_generation_padding`)

> **Modalidad:** `debug` · **Categoría:** `transformers` (100% verificable offline con decoder causal en NumPy) · **Dificultad:** `hard`

## Problema
En modelos autorregresivos (*decoder-only*), `starter.py` funciona correctamente cuando procesa **una sola secuencia** (`batch=1`), pero produce continuaciones corruptas cuando agrupa múltiples secuencias de distinta longitud en un lote:
1. Usa **`padding_side = "right"`**, insertando tokens `<PAD>` *entre* el final del prompt corto y el primer token generado.
2. Usa `position_ids` secuenciales `[0..seq_len-1]` sin ajustar por los `<PAD>`, desplazando los embeddings posicionales en el prompt corto.

## Contrato Técnico
Repara `batched_greedy_generate` en `starter.py` para usar **left-padding causal seguro**:
1. Alinea a la **derecha** del tensor `[B, L]` (*left-padding* con `pad_id`), construyendo `attention_mask` (`1` real, `0` pad) y `position_ids` basados en `cumsum(attention_mask) - 1`.
2. Lee siempre el siguiente token desde la última columna `L - 1` en cada paso autorregresivo incrementando `attention_mask` y `position_ids` con el siguiente índice real (`prompt_len`, `prompt_len + 1`, ...).
3. El resultado en lote para cada prompt **DEBE ser bit-a-bit idéntico** (`tokens` y `logits` en la última columna dentro de `1e-5`) a ejecutar cada prompt individualmente (`batch=1`).
