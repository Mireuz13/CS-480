# PS-015 · Ask Five Times, Keep the Majority (`self_consistency_majority_vote`)

> **Modalidad:** `implement` · **Categoría:** `live` (100% verificable offline con cliente mock determinista) · **Dificultad:** `medium`

## Problema
En problemas de razonamiento multi-paso (aritmética, lógica, depuración), el muestreo *greedy* (`T = 0`) comete errores puntuales irrecuperables. Con *Self-Consistency* (Wang et al., ICLR 2023), muestras varias rutas diversas con temperatura positiva y eliges la respuesta más frecuente.

## Contrato Técnico
Implementa en `starter.py`:
1. `compute_length_normalized_prob(sum_logprob: float, token_count: int) -> float`:
   Implementa la Ec. 1 de Wang et al. ($\exp(\frac{1}{K}\sum \log P)$).
2. `normalize_vote_key(answer: str) -> str`:
   Normaliza espacios, puntuación final trivial (`.`, `,`), comillas envolventes y mayúsculas/minúsculas para agrupar respuestas equivalentes sin fusionar valores distintos.
3. `self_consistency_vote(prompt, client, *, num_samples=5, temperature=0.7, early_stop_quorum=None) -> VoteResult`:
   - Llama hasta `num_samples` veces al `ConsistencyModel` pasando `seed_index=0..num_samples-1`.
   - Detiene temprano si se alcanza `early_stop_quorum`.
   - Elige la respuesta canónica ganadora por voto mayoritario. Ante empate de votos, desempata por mayor probabilidad media normalizada por longitud (si está disponible) y luego por primera aparición determinista.

## Verificación
```bash
uv run pytest week_10_coding_agents/ps_015_self_consistency_majority_vote -m "not live" -v
CS480_TEST_SOLUTION=1 uv run pytest week_10_coding_agents/ps_015_self_consistency_majority_vote -m "not live" -v
```
