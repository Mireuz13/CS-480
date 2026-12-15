# MP-11 · Multi-Harness RL (`mp11_multi_harness_rl`)

> **Proyecto semanal (Proyecto 09):** 28 pasos · ~4 horas · Proxy de captura de rollouts, grafo DAG de trayectorias, recompensas verificables anti-hacking y batches GRPO con *dynamic filtering* (100% offline determinista).

## Arquitectura del Sistema
1. **Proxy de Captura (`RolloutCaptureProxy`):** intercepta pasos de agentes multi-harness registrando nodo padre, herramienta, observación, logprobs actual/referencia y longitud en tokens.
2. **Grafo de Trayectorias (`TrajectoryGraph`):** ensambla nodos padre $\to$ hijo en árboles/DAGs, valida ausencia de ciclos y extrae trayectorias completas root-to-leaf preservando `harness_type`.
3. **Oráculos Verificables Componibles (`VerifiableRewardOracle`):** evalúa trayectorias finales por tipo de harness (`coding`, `json_api`, `cited_rag`), aplicando puerta de integridad anti-reward-hacking y penalización por exceso de longitud.
4. **GRPO Batch Builder con Dynamic Filtering (`build_grpo_batch`, `grpo_loss_step`):** agrupa por `prompt_id`, descarta grupos degenerados de varianza cero ($\sigma_G \approx 0$), normaliza ventajas intragrupo y calcula pérdida GRPO clipped + KL K3 no negativa.
