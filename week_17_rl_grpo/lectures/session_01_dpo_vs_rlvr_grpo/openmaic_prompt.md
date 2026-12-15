# OpenMAIC Prompt — Sesión 01: De DPO a RLVR y GRPO

Conduce una cápsula OpenMAIC de **20 minutos** con **Profesor Senior** y **Estudiante IA Escéptico** sobre GRPO, RL con recompensas verificables (RLVR) y la arquitectura de `mp11_multi_harness_rl`.

## Escena 1 (Min 0–2) · Por qué PPO con 4 modelos y DPO offline limitan a los agentes
Compara la huella VRAM de PPO (Actor + Critic + Reward + Ref) y el drift *off-policy* de DPO frente al entrenamiento *on-policy* agéntico.

## Escena 2 (Min 2–8) · Ciclo GRPO sin Crítico en pizarra
Dibuja muestreo en grupo $o_1..o_G$, evaluación determinista mediante harnesses verificables (`pytest`, JSON schemas), ventajas relativas al grupo y objetivo clipped + KL.

## Escena 3 (Min 8–14) · ¿Qué pasa cuando un grupo tiene varianza cero?
El Escéptico nota que cuando todos pasan o todos fallan ($\sigma_G = 0$), las ventajas se anulan; el Profesor explica el rol del *dynamic filtering* / *curriculum band* (20–80% pass rate) y los estimadores KL no negativos.

## Escena 4 (Min 14–18) · 3 bugs silenciosos en GRPO
Revisa explosión numérica por división entre `std ~ 0`, estimadores KL mal definidos y pérdida de estructura de trazas sin grafo de rollouts.

## Escena 5 (Min 18–20) · Cálculo relámpago `[0.0, 1.0, 0.5, 0.5]` y salto a MP11
Verifica signos de ventajas y dirige al estudiante a `mp11_multi_harness_rl/starter.py`.
