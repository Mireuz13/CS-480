# PS-091 · Resolve Consensus When One Subagent Is Wrong (`consensus_with_faulty_subagent`)

> **Modalidad:** `implement` · **Categoría:** `stdlib` · **Dificultad:** `medium`

## Problema
Un comité de 5 subagentes investiga un incidente o estima una métrica, pero 1–2 subagentes están defectuosos, comprometidos o emiten valores extremos (*outliers* bizantinos). Un promedio ingenuo o voto sin quórum falla gravemente.

## Contrato Técnico
Implementa en `starter.py`:
1. `categorical_consensus(votes, reliability_weights=None, *, quorum_ratio=0.5) -> CategoricalConsensus`:
   - Ignora votos con `status != "ok"` o respuesta vacía/corrupta (`error_subagents`).
   - Pondera por `reliability_weights.get(agent_id, 1.0) * confidence`.
   - Determina `status="consensus"` si la fracción ganadora alcanza `>= quorum_ratio`; de lo contrario `status="split"` con desempate determinista.
2. `numeric_robust_consensus(observations, *, outlier_mad_threshold=3.5) -> NumericConsensus`:
   - Calcula la mediana robusta y desviación absoluta respecto a la mediana (MAD).
   - Marca como `rejected_outliers` a subagentes con valores anómalos extremos (y maneja también MAD=0 cuando mayoría es idéntica).
   - Devuelve la **mediana de las observaciones retenidas** (o media ponderada libre de outliers).
