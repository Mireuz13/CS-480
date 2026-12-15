# `#35` — Stay Under the Token Budget (`ps_035_stay_under_token_budget`)

- **Semana:** `week_02_context_engineering` · **Modo:** `optimize` · **Stack:** `agent` · **Dificultad:** `medium`

## Objetivo (En 2 líneas)
Optimizar el ensamblaje de prompts bajo un presupuesto neto de tokens (`max_context_tokens - reserve_output_tokens`) mediante deduplicación, compresión, selección por relevancia y ordenamiento anti-*Lost in the Middle*, manteniendo alta cobertura de evidencia sin desbordar el presupuesto.

## ¿Qué se rompe en producción sin esto? (Conexión con Paper 01: *Lost in the Middle*)
En *Lost in the Middle* (Liu et al., 2023), volcar todos los documentos y ejemplos disponibles al prompt **no mejora** la precisión del agente; por el contrario:
1. **Desperdicio de tokens y truncamiento:** Incluir duplicados, texto verboso y distractores excede `max_context_tokens - reserve_output_tokens`.
2. **Saturación temprana (§5):** Pasar de 20 a 50 documentos apenas mejora la lectura (`~1.5%` en GPT-3.5-Turbo y `~1%` en Claude-1.3) mientras multiplica costo y latencia.
3. **Curva en `U` (§2.3):** Cuando la evidencia queda enterrada en el **medio** de muchos documentos distractores, la precisión cae por debajo del rendimiento *closed-book* (`56.1%` en GPT-3.5-Turbo).

```text
starter.py (Ingenuo y costoso — pasa tests funcionales, falla @pytest.mark.optimize):
  [Sys verboso] + [Todos los ejemplos] + [20 Docs c/ duplicados + relleno + gold en medio]
  ──► 1,800+ tokens (EXCEDE budget!) 💥  |  Evidencia enterrada en el medio 💥

solution.py (Optimizado):
  1) Comprime relleno/espacios y elimina líneas repetidas
  2) Deduplica documentos y ejemplos near-duplicate
  3) Puntúa relevancia vs. `query` y empaqueta bajo `available_input_budget` (<= max_docs/max_examples)
  4) Reordena extremos [d1, d3, ..., d4, d2] (Primacy + Recency, Paper 01)
  ──► <= budget neto ✅  |  100% cobertura de evidencia clave en bordes ✅
```

## Contrato de Clases y Funciones (`starter.py`)

1. `ContextDocument(doc_id: str, title: str, content: str, retriever_score: float | None = None)`
2. `FewShotExample(example_id: str, input_text: str, output_text: str, category: str = "")`
3. `BudgetedPromptResult`: `messages`, `selected_doc_ids`, `selected_example_ids`, `estimated_input_tokens`, `available_input_budget`, `within_budget`, `dropped_duplicates`.
4. `estimate_tokens(text: str) -> int` y `estimate_messages_tokens(messages: Sequence[Mapping[str, str]]) -> int`: regla determinista compartida (`ceil(len/4)` + overhead por mensaje).
5. `build_budgeted_prompt(*, system_instruction, query, documents, examples=(), max_context_tokens=1024, reserve_output_tokens=256, max_docs=6, max_examples=2) -> BudgetedPromptResult`:
   - Debe preservar exactitud funcional (responder sobre `query`, conservar `system_instruction` y hechos clave) **y** cumplir todas las cotas de `@pytest.mark.optimize`.

## Casos Borde que tu Código Debe Resistir
- Documentos duplicados o con relleno de espacios/separadores (`---`, líneas repetidas) que inflan tokens artificialmente.
- Evidencia clave inicialmente enterrada en el índice medio (`index 8..10` de 18 documentos) entre distractores verbosos.
- Presupuesto estricto donde un documento candidato muy largo debe compactarse o saltarse para no expulsar evidencia más densa.
- `reserve_output_tokens >= max_context_tokens`, `query` vacío o presupuesto imposible para el prompt mínimo: lanzan `ValueError`.

## Cómo Probar tu Solución

```bash
# 1) Verifica qué cotas de optimización falla starter.py (y luego haz que todas pasen!):
.venv/bin/pytest week_02_context_engineering/ps_035_stay_under_token_budget -v -m "not live"

# 2) Correr solo la evaluación cuantitativa @pytest.mark.optimize:
.venv/bin/pytest week_02_context_engineering/ps_035_stay_under_token_budget -v -m optimize
```
