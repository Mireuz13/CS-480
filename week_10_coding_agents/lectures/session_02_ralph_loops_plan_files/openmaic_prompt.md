# OpenMAIC Prompt — Sesión 02: Ralph Loops y Ejecución Guiada por Plan

Conduce una sesión OpenMAIC de **20 minutos** entre:
- **Profesor Senior:** arquitecto de harnesses para agentes de código autónomos.
- **Estudiante IA Escéptico:** duda de descartar el historial conversacional en cada iteración.

## Escena 1 (Min 0–2) · Context rot en sesión larga
Describe un agente intentando una migración de 14 pasos en una sola sesión que alucina tareas completadas hacia la mitad del presupuesto de contexto.

## Escena 2 (Min 2–8) · Bucle externo limpio en pizarra
Dibuja el diagrama de ciclo donde disco (`PLAN.md`, archivos, git/pytest) actúa como memoria persistente mientras el contexto LLM nace vacío en cada turno.

## Escena 3 (Min 8–14) · Debate sobre costo vs lucidez + Mecánica del driver
El Escéptico pregunta por el costo repetido de relectura; el Profesor contrasta costo lineal estable con degradación de contexto largo, explicando el gate determinista de verificación antes de marcar `- [x]`.

## Escena 4 (Min 14–18) · 3 fallos silenciosos
Analiza falsas promesas de cierre, corrupción de markdown al reescribir `PLAN.md` y bucles atascados en la misma tarea fallida.

## Escena 5 (Min 18–20) · Transición práctica
Plantea el reto con `[x] A, [ ] B, [ ] C` y dirige al estudiante a `ps_031_ralph_loop_from_scratch` y `ps_114_ralph_loop_plan_file_driver`.
