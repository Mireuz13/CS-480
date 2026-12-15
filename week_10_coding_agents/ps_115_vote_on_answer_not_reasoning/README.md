# PS-115 · Vote on the Answer, Not the Reasoning (`vote_on_answer_not_reasoning`)

> **Modalidad:** `implement` · **Categoría:** `stdlib` · **Dificultad:** `medium` · **Paper:** *Self-Consistency* (Wang et al., ICLR 2023 — Ecuación 1 & Table 1)

## Problema
Si votas sobre trazas completas de Chain-of-Thought o sobre formatos crudos (`"$1,250.00"` vs `"1250"` vs `"#### 1250.0"`), el voto correcto se fragmenta. Además, si sumas probabilidades sin normalizar por longitud ($\prod P(t_k)$), una alucinación corta gana sobre una deducción larga y correcta.

## Contrato Técnico
Implementa en `starter.py`:
1. `canonicalize_answer(raw_answer: str) -> str`:
   - Extrae el núcleo final tras marcadores (`####`, `Final Answer:`, `Answer:`, `\boxed{...}`).
   - Elimina signos `$` / `USD` y comas de miles válidas (`$1,250.00` -> `1250`).
   - Normaliza decimales equivalentes (`1250.0`, `1250.00` -> `1250`; `12.50` -> `12.5`; `-0.0` -> `0`).
   - Preserva porcentajes explícitos normalizando su parte numérica (`12.50%` -> `12.5%`).
   - Para respuestas textuales, colapsa espacios, retira puntuación final y convierte a minúsculas (`"  Yes. "` -> `"yes"`).
2. `aggregate_reasoning_paths(samples, mode="majority") -> AggregatedAnswer`:
   - Soporta tres modos de Table 1 de Wang et al.:
     - `"majority"`: voto mayoritario sin pesos sobre la respuesta canónica.
     - `"length_normalized_sum"`: suma de $\exp(\text{logprob\_sum} / \text{token\_count})$ por respuesta canónica.
     - `"unnormalized_sum"`: suma de $\exp(\text{logprob\_sum})$ por respuesta canónica (útil para demostrar el fallo de sesgo de longitud).
3. `compare_voting_strategies(samples) -> dict[str, str]`:
   Retorna el ganador de `raw_majority`, `majority`, `length_normalized_sum` y `unnormalized_sum`.
