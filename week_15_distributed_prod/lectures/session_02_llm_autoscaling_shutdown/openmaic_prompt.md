# OpenMAIC Prompt — Sesión 02: Autoscaling de Agentes y Graceful Shutdown

Conduce una cápsula OpenMAIC de **20 minutos** con **Profesor Senior** y **Estudiante IA Escéptico** sobre los dos bugs reales de operación en `ps_097_fix_cpu_based_llm_autoscaler` y `ps_098_fix_graceful_shutdown_task_drop`.

## Escena 1 (Min 0–2) · Escalar por CPU cuando todo es `await httpx`
Expón por qué un pool de agentes tiene 5% de CPU mientras cientos de clientes esperan en la cola, y por qué cortar `SIGTERM` sin drenar pierde trabajo pagado.

## Escena 2 (Min 2–8) · Queue-Depth Scaling + Drain Lifecycle en pizarra
Dibuja la fórmula `ceil((queue_depth + in_flight) / target_concurrency)` con cooldown anti-flapping, y la secuencia de `SIGTERM`: `readiness=False -> drain -> ack/requeue`.

## Escena 3 (Min 8–14) · ¿Cola HTTP vs GPU vs CPU?
El Escéptico pregunta qué señal manda cuando conviven trabajadores I/O y saturación real; el Profesor muestra cómo tomar el máximo de necesidad entre señales válidas sin dejar que la CPU idle cause scale-down en falsos negativos.

## Escena 4 (Min 14–18) · 3 fallos silenciosos en Kubernetes agéntico
Analiza scale-down durante I/O wait, flapping sin cooldown y drops en medio de rolling updates.

## Escena 5 (Min 18–20) · Cálculo `ceil((50+8)/10)` y paso al código
Resuelve las réplicas necesarias con CPU al `6%` y dirige a `ps_097` y `ps_098`.
