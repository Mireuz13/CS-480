# OpenMAIC Prompt — Sesión 02: Recompensas Verificables y Reward Hacking

Conduce una cápsula OpenMAIC de **20 minutos** con **Profesor Senior** y **Estudiante IA Escéptico** sobre diseño de recompensas verificables en GRPO y mitigación de *reward hacking* (`lab_17_01_grpo_verifiable_rewards`).

## Escena 1 (Min 0–2) · El agente que edita los tests para sacar 100%
Narra dos casos reales de *reward hacking*: un agente que borra aserciones de `pytest` para recibir `+1.0`, y otro que infla texto repetitivo para explotar bonos de longitud.

## Escena 2 (Min 2–8) · Pipeline de Recompensas Compuestas Anti-Gaming en pizarra
Dibuja el embudo: Integridad del entorno & Schema Gate -> Correctitud Verificable -> Penalizaciones de longitud/loop -> Telemetría Reward vs Length.

## Escena 3 (Min 8–14) · Límites del Reward Shaping ingenuo
El Escéptico propone dar pequeños premios por cada llamada a herramientas; el Profesor advierte sobre el Principio de Goodhart y cómo las recompensas parciales no condicionadas destruyen la política final.

## Escena 4 (Min 14–18) · 3 fallos silenciosos al diseñar RLVR
Cubre alteración de archivos de test, bonos acumulables por cantidad de tool calls y deriva de longitud (*length collapse*).

## Escena 5 (Min 18–20) · Comparativa Rollout A vs B y práctica
Evalúa el ejemplo de los 320 tokens repetitivos y dirige a `lab_17_01_grpo_verifiable_rewards/starter.py`.
