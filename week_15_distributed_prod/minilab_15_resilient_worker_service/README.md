# Mini-Lab 15 · Servicio Distribuido de Workers Resiliente (`minilab_15_resilient_worker_service`)

> **Proyecto semanal:** Servicio completo tolerante a fallos integrando Work Queue (lease + DLQ), Warm-Up Health Probes, Queue Autoscaler, Graceful Shutdown, Leader Leases con Fencing Tokens y Circuit Breaker con Jitter.

## Arquitectura Integrada
Implementa `ResilientAgentService` en `starter.py`:
1. **`DurableQueue`:** encola tareas con dedup por ID, `lease(now, visibility_timeout)`, `ack`, `nack -> retry / DLQ` y recuperación de leases vencidos.
2. **`HealthController`:** separa fase `starting` (respetando `startup_grace_seconds` antes de marcar dead), `ready` (verifica heartbeat + fallos consecutivos) y `draining` (corta readiness en shutdown sin matar proceso).
3. **`QueueAutoscaler`:** dimensiona réplicas según presión `(pending + in_flight) / target_concurrency`, sin recortar por CPU baja durante esperas I/O de APIs LLM y respetando cooldown en descensos.
4. **`LeaderFenceCoordinator`:** elección de líder con TTL y rechazo estricto de escrituras zombie con `fencing_token` obsoleto.
5. **`ResilientUpstreamCaller`:** llamadas a proveedor externo protegidas por Circuit Breaker 3 estados (`closed/open/half_open`) + exponential backoff selectivo (sin reintentar `4xx`).
6. **`drain_and_shutdown`:** ante señal de apagado drena in-flight hasta `drain_timeout` y reencola limpiamente lo restante (**cero pérdida silenciosa de tareas**).
