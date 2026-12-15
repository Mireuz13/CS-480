# Lab 17.01 · GRPO with Verifiable Rewards (`lab_17_01_grpo_verifiable_rewards`)

> **Modalidad:** `implement` · **Stack:** `pytorch/post-training` (100% verificable offline en NumPy) · **Dificultad:** `medium`

## Objetivo
Implementa recompensas verificables anti-hacking (**RLVR**), ventajas relativas de grupo **GRPO**, el objetivo clipped con regularizador **KL K3** no negativo y registra la evolución conjunta de **recompensa vs longitud de respuesta**.

## Contrato Técnico (`starter.py`)
1. `score_agent_rollout(response_text, expected_tool, expected_args, *, target_max_tokens=60) -> RolloutEvaluation`:
   - Recompensa `+0.2` por JSON válido único + `+0.8` por coincidencia exacta de `tool` y `arguments`.
   - Aplica penalización progresiva cuando `token_count > target_max_tokens` o detecta repetición espúria de tool calls/palabras (*anti-length-hacking*).
2. `compute_group_advantages(rewards: np.ndarray, *, eps: float = 1e-8) -> np.ndarray`:
   Normaliza por grupo `(r - mean) / (std + eps)` devolviendo ceros exactos cuando la varianza del grupo es cero.
3. `grpo_surrogate_and_kl(new_logprobs, old_logprobs, ref_logprobs, advantages, *, clip_eps=0.2, kl_beta=0.04) -> GRPOLossStats`:
   Calcula objetivo clipped de política más penalización KL K3 no negativa (`ratio_ref - log_ratio_ref - 1`).
4. `train_grpo_policy_curve(...)` entrenando sobre un pool de rollouts para demostrar subida verificable de recompensa sin explosión de longitud.
