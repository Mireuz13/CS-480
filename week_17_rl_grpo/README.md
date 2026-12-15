# Semana 17: Reinforcement Learning para Agentes — DPO, GRPO y RLVR (`week_17_rl_grpo`)

> **Formato de estudio (20 / 35 / 15):** 20 min cápsula conceptual · 35 min live coding sobre `starter.py` · 15 min práctica inmediata con `pytest`.


## Cápsulas Teóricas OpenMAIC (20 min)

- Ver las **2 sesiones de 20 minutos** (slides, pizarra, prompt multi-agente y pregunta relámpago) en **[`lectures/`](./lectures/README.md)**.

## Ejercicios de la Semana

| Carpeta | ID | Tipo / Modo | Stack | Dificultad | Descripción |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [`lab_17_01_grpo_verifiable_rewards`](./lab_17_01_grpo_verifiable_rewards/) | `lab_17_01_grpo_verifiable_rewards` | `implement` | `pytorch/post-training` | `medium` | Entrenar un modelo pequeño con `TRL` (`GRPOTrainer`) usando recompensas verificables (JSON válido + llamada correcta a herramientas) y registrar la curva recompensa vs. longitud de respuesta. |

## Machine Problems / Laboratorios Integradores

| Carpeta | Proyecto | Alcance |
| :--- | :--- | :--- |
| [`mp11_multi_harness_rl`](./mp11_multi_harness_rl/) | **MP11 (Proyecto 09): Multi-Harness RL** | 28 pasos · ~4h · Proxy de captura de rollouts, grafo de trayectorias, recompensas verificables y batches GRPO. |

## Comandos Rápidos
```bash
# Correr todos los tests offline de esta semana
uv run pytest week_17_rl_grpo -m 'not live'
```
