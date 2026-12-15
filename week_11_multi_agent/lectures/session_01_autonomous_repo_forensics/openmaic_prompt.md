# OpenMAIC Prompt — Sesión 01: Forensia Autónoma de Repositorios y Logs

Actúa una sesión OpenMAIC de **20 minutos** con **Profesor Senior** y **Estudiante IA Escéptico** sobre agentes investigadores de repositorios, migraciones SQL, ledgers y logs de despliegue (`ps_083` a `ps_088`).

## Escena 1 (Min 0–2) · Alucinación forense en incidentes
Relata tres errores clásicos de agentes investigadores: leer el TTL de `staging` en lugar de `prod`, culpar a un deploy posterior al fallo y culpar sin evidencia cuando faltan logs.

## Escena 2 (Min 2–8) · Cadena de custodia en pizarra
Traza el grafo de correlación temporal entre configuraciones, migraciones SQL, deploy log y registros de runtime, desembocando en una puerta estricta de suficiencia de evidencia.

## Escena 3 (Min 8–14) · Debate sobre abstención vs conjetura
El Escéptico cuestiona devolver `"inconclusive"` (`ps_088`). El Profesor explica el costo operativo de revertir el deploy incorrecto y detalla reglas exactas de joins multi-salto, intervalos `[inicio, fin)` UTC y precedencia de archivos.

## Escena 4 (Min 14–18) · 3 fallos silenciosos forenses
Explica comentarios trampa en SQL, inclusión indebida de reembolsos/bordes de mes y errores pre-deploy confundidos con regresiones.

## Escena 5 (Min 18–20) · Mini-caso de timeline y práctica
Propone el timeline `11:58 / 12:01 / 12:12` y dirige al estudiante a `ps_083`..`ps_088`.
