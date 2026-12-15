# `#68` — Pick the Examples That Fit the Question (`ps_068_select_dynamic_few_shot`)

- **Semana:** `week_02_context_engineering` · **Modo:** `implement` · **Stack:** `live` (`httpx` + `MockTransport`) · **Dificultad:** `medium`

## Objetivo (En 2 líneas)
Seleccionar dinámicamente los ejemplos *few-shot* más relevantes para una consulta mediante similitud léxica o embeddings inyectables (`EmbeddingProvider`, con soporte opcional de diversidad **MMR**), respetando el presupuesto máximo de tokens (`token_budget`), el umbral `min_score` y sin duplicados.

## ¿Qué se rompe en producción sin esto?
Inyectar 20 ejemplos *few-shot* estáticos en cada llamada infla el costo, empuja evidencia clave hacia el valle *Lost in the Middle* (Paper 01) y diluye el foco del modelo con ejemplos irrelevantes. Además, si un packer ingenuo hace `break` al encontrar un ejemplo grande que no cabe en el presupuesto restante o no deduplica variantes repetidas, desperdicia tokens útiles y degrada la calidad.

```text
Banco Few-Shot (E1..En) + query
   │
   ├─► 1. Deduplicar (example_id e input/output normalizados)
   ├─► 2. Puntuar (similitud léxica TF-coseno o EmbeddingProvider)
   ├─► 3. Filtrar score >= min_score
   └─► 4. Empacar con `continue` <= token_budget (y MMR si diversity_lambda != None)
           ▼
   SelectionResult(selected, total_tokens, skipped_over_budget, skipped_duplicates, skipped_low_score)
```

## Contrato de Tipos y Funciones (`starter.py`)

1. **Estructuras y Protocolo (ya definidos en `starter.py`):**
   - `FewShotExample`: `example_id`, `input_text`, `output_text`, `tags`, `.render()`.
   - `ScoredExample`: `example`, `score`, `tokens`.
   - `SelectionResult`: `selected`, `total_tokens`, `skipped_over_budget`, `skipped_duplicates`, `skipped_low_score`.
   - `EmbeddingProvider` (`Protocol`): `.embed(texts: Sequence[str]) -> list[list[float]]`.

2. **Funciones y Cliente a Implementar:**
   - `tokenize_lexical(text: str) -> list[str]` y `cosine_similarity(vec_a, vec_b) -> float`.
   - `lexical_similarity(query: str, candidate: str) -> float`: similitud coseno sobre frecuencias de términos en `[0.0, 1.0]`.
   - `estimate_example_tokens(example: FewShotExample) -> int`: `4 + ceil(len(example.render()) / 4)`.
   - `OpenAIEmbeddingProvider.embed(texts)`: llama `POST /embeddings` vía `httpx.Client(transport=...)` y devuelve vectores ordenados por `index`.
   - `select_dynamic_few_shot(...) -> SelectionResult`: deduplica, puntúa, filtra por `min_score`, aplica MMR opcional y empaca dentro de `token_budget` usando `continue` cuando un candidato excede el presupuesto restante.
   - `format_few_shot_messages(query, selected, *, system_instruction=...) -> list[dict[str, str]]`.

## Casos Borde que tu Código Debe Resistir
- Ejemplo #2 demasiado grande que supera el presupuesto restante: saltarlo con `continue` para que el ejemplo #3 más pequeño sí entre.
- Ejemplos duplicados con distinto `example_id` pero idéntico `(input_text, output_text)` normalizado: mantener solo uno y contabilizar `skipped_duplicates`.
- Candidatos redundantes casi idénticos: cuando `diversity_lambda` está activo (`0.0 <= diversity_lambda <= 1.0`), MMR prioriza diversidad sin sacrificar relevancia.
- Embeddings inyectados con cero solapamiento léxico frente a la consulta: seleccionar correctamente por similitud coseno vectorial.

## Cómo Probar tu Solución

```bash
# Pruebas deterministas offline (mock léxico/embeddings + httpx.MockTransport):
uv run pytest week_02_context_engineering/ps_068_select_dynamic_few_shot/test_solution.py -v -m "not live"

# Prueba real opcional (requiere OPENAI_API_KEY en el entorno):
OPENAI_API_KEY=sk-... uv run pytest week_02_context_engineering/ps_068_select_dynamic_few_shot/test_solution.py -v -m "live"
```
