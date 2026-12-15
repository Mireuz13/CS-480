# OpenMAIC Prompt — Sesión 03: Fan-Out Paralelo, Presupuestos y Consenso Robusto

Conduce una cápsula OpenMAIC de **20 minutos** con **Profesor Senior** y **Estudiante IA Escéptico** cubriendo concurrencia acotada (`ps_050`), presupuestos globales (`ps_089`) y consenso resistente a subagentes defectuosos (`ps_091`).

## Escena 1 (Min 0–2) · Tormenta de workers sin control
Muestra qué pasa al lanzar 25 workers en paralelo sin presupuesto ni quorum: factura disparada, merges aleatorios y outliers destructivos.

## Escena 2 (Min 2–8) · Pipeline Fan-Out -> Budget -> Consenso en pizarra
Dibuja la compuerta de reserva de presupuesto, el semáforo de concurrencia y el agregador determinista resistente a fallos.

## Escena 3 (Min 8–14) · Carrera TOCTOU sobre presupuestos paralelos
El Escéptico pregunta cómo 3 workers no sobrepasan `$1.00` simultáneamente; el Profesor explica la reserva atómica previa bajo lock y reconciliación posterior al retorno.

## Escena 4 (Min 14–18) · 3 fallos silenciosos de escala
Cubre merges dependientes de latencia (`as_completed`), TOCTOU en budgets y outliers en medias aritméticas.

## Escena 5 (Min 18–20) · Cálculo rápido de cierre
Plantea las 4 tareas de 350 tokens bajo tope 1000 y los valores `[120, 125, 9500]`, guiando a `ps_050`, `ps_089` y `ps_091`.
