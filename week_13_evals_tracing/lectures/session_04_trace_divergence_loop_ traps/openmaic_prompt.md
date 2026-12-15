# OpenMAIC Prompt — Sesión 04: Forense de Trazas y Detección de Loops

Conduce una cápsula OpenMAIC de **20 minutos** con **Profesor Senior** y **Estudiante IA Escéptico** sobre depuración de trayectorias de agentes (`ps_045`), detección en tiempo real de bucles sin progreso (`ps_046`) y el proyecto integrador `mp10_eval_harness`.

## Escena 1 (Min 0–2) · El fallo silencioso del turno 4 oculto en el turno 28
Expón por qué evaluar únicamente la respuesta final oculta el instante real donde el agente se desvió o quedó atrapado en un loop de 20 llamadas.

## Escena 2 (Min 2–8) · Trace Diff + Detector Multi-Patrón en pizarra
Dibuja la comparación turno a turno (`ps_045`) y los 3 detectores de bucle (`ps_046`): repetición idéntica, ciclo periódico $A \to B \to A \to B$ y racha de errores sin cambio de estado, convergiendo en `mp10_eval_harness`.

## Escena 3 (Min 8–14) · ¿Cómo evitar cortar agentes legítimos que leen varios archivos?
El Escéptico teme falsos positivos sobre llamadas sucesivas a `read_file` o `search`; el Profesor explica la firma canónica `(tool, canonical_args)` más detección de delta en observación.

## Escena 4 (Min 14–18) · 3 fallos silenciosos al analizar trazas
Cubre conteo ingenuo sin argumentos, ceguera a ciclos de periodo 2–3 y trazas truncadas respecto a una referencia más larga.

## Escena 5 (Min 18–20) · Diagnóstico relámpago e inicio de MP10
Resuelve la traza `read -> edit -> test -> read -> test -> ...` y envía al estudiante a `ps_045`, `ps_046` y `mp10_eval_harness`.
