# `#70` — Put the Answer Where the Model Will Read It (`ps_070_position_context_lost_in_middle`)

- **Semana:** `week_02_context_engineering` · **Modo:** `implement` · **Stack:** `live` (`httpx` + `MockTransport`) · **Dificultad:** `medium`

## Objetivo (En 2 líneas)
Mitigar el efecto **Lost in the Middle** (*Paper 01 · Liu et al., 2023*) implementando truncamiento `top_k`, reordenamiento hacia los extremos `[d0, d2, d4, ..., d3, d1]`, formateo *query-aware* y un evaluador de curva posicional en `U` sobre un lector mock que reproduce los porcentajes empíricos (`75.8% -> 53.8% -> 63.2%`).

## ¿Qué se rompe en producción sin esto?
Como demuestra el **Paper 01** (Figura 1 y §2.3), los LLMs exhiben *primacy bias* (inicio) y *recency bias* (final), pero sufren una caída drástica en el centro: con 20 documentos (~4K tokens), `GPT-3.5-Turbo` pasa de **75.8%** en la posición 1ª a **53.8%** en la 10ª (¡peor que **56.1% closed-book** sin documentos!), recuperándose a **63.2%** en la 20ª. Además, ampliar de 20 a 50 documentos apenas mejora ~1–1.5% (§5, saturación temprana) mientras dispara costo y latencia.

```text
Ranking original (descendente por relevancia):
  [d0 (#1), d1 (#2), d2 (#3), d3 (#4), d4 (#5), d5 (#6)]

Reordenamiento Anti-"Lost in the Middle" (reorder_lost_in_middle):
  Pares (0, 2, 4) al inicio -> [d0, d2, d4]
  Impares (1, 3, 5) invertidos al final -> [d5, d3, d1]
  Resultado: [d0, d2, d4, d5, d3, d1]
              ▲           ▲       ▲
           Primacy     Centro   Recency
           (75.8%)    (53.8%)   (63.2%)
```

## Contrato de Tipos y Funciones (`starter.py`)

1. **Estructuras y Protocolo (ya definidos en `starter.py`):**
   - `RankedDocument`: `doc_id`, `title`, `text`, `relevance_score`.
   - `PositionEvalItem`: `question`, `answer`, `gold_doc`, `distractors`.
   - `PositionSweepReport`: `total_docs`, `accuracies_by_position`, `primacy_accuracy`, `middle_accuracy`, `recency_accuracy`, `closed_book_accuracy`, `is_u_shaped`.
   - `LayoutComparison`: `naive_middle_accuracy`, `reordered_edges_accuracy`, `accuracy_gain`.
   - `QAReaderModel` (`Protocol`) y `UShapedPositionMockReader` (simulador determinista Paper 01).

2. **Funciones y Cliente a Implementar:**
   - `truncate_top_k(documents, *, top_k=None) -> list[RankedDocument]`: ordena descendente por `relevance_score` (estable) sin mutar y recorta a `top_k`.
   - `reorder_lost_in_middle(documents, *, top_k=None) -> list[RankedDocument]`: ordena/trunca y coloca índices pares al frente en orden ascendente y los impares al final en orden inverso (`[d0, d2, ..., d3, d1]`).
   - `format_context_prompt(question, documents, *, query_aware=False) -> str`: formatea documentos según Figura 2 del Paper 01 (`Document [i](Title: ...) ...`); si `query_aware=True` (§4.2), incluye la pregunta tanto antes como después de los documentos.
   - `paper01_u_curve_accuracy(position, total_docs, *, primacy_acc=0.758, middle_acc=0.538, recency_acc=0.632) -> float`: curva cuadrática por tramos centrada en `mid_idx = (total_docs - 1) // 2`.
   - `evaluate_position_curve(items, reader, *, positions=None) -> PositionSweepReport`: barre la posición del documento dorado y valida el perfil en `U`.
   - `compare_naive_vs_edges_layout(items, reader, *, middle_position=None, top_k=None) -> LayoutComparison`: compara la exactitud cuando el documento relevante cae en el medio frente al contexto reordenado por `reorder_lost_in_middle`.
   - `OpenAIQAReader.answer(question, documents) -> str`: cliente HTTP `/chat/completions` sobre `httpx.Client(transport=...)`.

## Casos Borde que tu Código Debe Resistir
- Listas de `0`, `1`, `2`, `3`, `5` y `6` documentos sin duplicar ítems ni mutar la secuencia original.
- Documentos de entrada desordenados con empates de `relevance_score` (desempate estable por orden original).
- `top_k <= 0` o `positions` fuera de rango lanzando `ValueError`.
- Comparación cuantitativa reproduciendo el valle central debajo de `closed_book_accuracy` (`0.561`) y la recuperación al mover evidencia a los extremos.

## Cómo Probar tu Solución

```bash
# Pruebas deterministas offline (U-curve mock + httpx.MockTransport):
uv run pytest week_02_context_engineering/ps_070_position_context_lost_in_middle/test_solution.py -v -m "not live"

# Prueba real opcional (requiere OPENAI_API_KEY en el entorno):
OPENAI_API_KEY=sk-... uv run pytest week_02_context_engineering/ps_070_position_context_lost_in_middle/test_solution.py -v -m "live"
```
