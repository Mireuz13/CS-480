# OpenMAIC Prompt — Sesión 03: Leases de Líder y Circuit Breakers

Conduce una cápsula OpenMAIC de **20 minutos** con **Profesor Senior** y **Estudiante IA Escéptico** sobre elección de líder con *fencing tokens* (`ps_099`), *exponential backoff + circuit breaker* (`ps_100`) y la integración completa de producción en `minilab_15_resilient_worker_service`.

## Escena 1 (Min 0–2) · Split-brain y tormenta de reintentos
Relata los dos fallos distribuidos: un líder zombie despertando tras una pausa GC para duplicar acciones y una tormenta sincronizada de retries sobre un upstream caído.

## Escena 2 (Min 2–8) · Máquina de Circuit Breaker + Fencing Tokens en pizarra
Dibuja `Closed -> Open -> HalfOpen` junto al protocolo de lease (`acquire/renew/release`) protegido por `fencing_token` estrictamente creciente.

## Escena 3 (Min 8–14) · ¿Por qué verificar el reloj del cliente no evita split-brain?
El Escéptico propone chequear `time.monotonic() < expires_at` antes de escribir; el Profesor explica la ventana de carrera GC/red después del `if` y por qué la validación del lado receptor con `fencing_token` es irremplazable.

## Escena 4 (Min 14–18) · 3 fallos silenciosos distribuidos
Cubre líderes zombies sin token monotónico, reintentos sobre errores `400/401` o sin jitter, y estampidas al entrar a `HALF_OPEN`.

## Escena 5 (Min 18–20) · Caso `token=7 vs 8` y paso a Mini-Lab 15
Resuelve el rechazo de token obsoleto `7 < 8` y guía al estudiante hacia `ps_099`, `ps_100` y `minilab_15_resilient_worker_service`.
