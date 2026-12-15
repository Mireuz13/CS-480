# OpenMAIC Prompt — Sesión 02: LLM-as-a-Judge y Mitigación de Sesgos

Conduce una cápsula OpenMAIC de **20 minutos** con **Profesor Senior** y **Estudiante IA Escéptico** sobre el paper *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena* (Zheng et al., NeurIPS 2023) conectado a `ps_016` y `ps_110`.

## Escena 1 (Min 0–2) · Por qué el juez LLM se contradice al invertir respuestas
Presenta los sesgos reales en producción: orden de presentación, listas infladas y fallos en matemáticas.

## Escena 2 (Min 2–8) · Protocolo Swap + Evidencia Empírica en pizarra
Dibuja la doble pasada `(A, B)` y `(B, A)` con resolución conservadora (`tie` en desacuerdo) y cita las cifras exactas de Zheng et al. (Table 2: consistencia `46.2%` GPT-3.5 / `65.0%` GPT-4; Table 3: `91.3%` verbosity attack; Table 4: fallo en math de `14/20` a `3/20` con *Reference-guided judge*).

## Escena 3 (Min 8–14) · Swap Conservador ($2\times$) vs Aleatorización ($1\times$)
El Escéptico objeta duplicar las llamadas al juez; el Profesor distingue ranking poblacional (Chatbot Arena) de CI/evals deterministas por caso (`ps_110`).

## Escena 4 (Min 14–18) · 3 fallos silenciosos de jueces LLM
Analiza sesgo de nombre (*rename*), ataque por verbosidad y contaminación matemática sin referencia.

## Escena 5 (Min 18–20) · Caso práctico de swap y paso al código
Evalúa el ejemplo donde gana siempre "Posición 1" y dirige a `ps_016` y `ps_110`.
