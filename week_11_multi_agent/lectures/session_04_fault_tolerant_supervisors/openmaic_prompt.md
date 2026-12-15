# OpenMAIC Prompt — Sesión 04: Supervisores Tolerantes a Fallos y Scratchpad

Conduce una sesión OpenMAIC de **20 minutos** con **Profesor Senior** y **Estudiante IA Escéptico** sobre aislamiento de fallos en supervisores (`ps_092`), concurrencia segura en memoria compartida (`ps_093`) y el proyecto `mp08_cited_research_agent`.

## Escena 1 (Min 0–2) · Cascada de fallos y escrituras perdidas
Relata cómo `gather` sin manejo de errores tira trabajo válido, cómo dos escrituras simultáneas pierden hallazgos y cómo nacen las citas inventadas.

## Escena 2 (Min 2–8) · Aislamiento + CAS + Gate de Citas en pizarra
Dibuja la arquitectura completa de `mp08`: supervisor que aísla excepciones, scratchpad versionado con CAS y validador de citas contra fuentes registradas.

## Escena 3 (Min 8–14) · Mito del GIL en concurrencia agéntica
El Escéptico cree que el GIL de Python evita carreras en `dict`; el Profesor desmonta el mito mostrando por qué `read -> modify -> write` sufre *lost update* entre hilos o corrutinas.

## Escena 4 (Min 14–18) · 3 fallos silenciosos
Revisa explosión de `gather`, *lost updates* silenciosos y citas cruzadas erróneamente.

## Escena 5 (Min 18–20) · Protocolo CAS y hoja de ruta
Resuelve el mini-caso con `expected_version=4 -> 5` y envía al estudiante a `ps_092`, `ps_093` y `mp08_cited_research_agent`.
