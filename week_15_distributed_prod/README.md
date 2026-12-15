# Semana 15: Infraestructura Distribuida de Producción (`week_15_distributed_prod`)

> **Formato de estudio (20 / 35 / 15):** 20 min cápsula conceptual · 35 min live coding sobre `starter.py` · 15 min práctica inmediata con `pytest`.


## Cápsulas Teóricas OpenMAIC (20 min)

- Ver las **3 sesiones de 20 minutos** (slides, pizarra, prompt multi-agente y pregunta relámpago) en **[`lectures/`](./lectures/README.md)**.

## Ejercicios de la Semana

| Carpeta | ID | Tipo / Modo | Stack | Dificultad | Descripción |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [`ps_095_agent_work_queue_workers`](./ps_095_agent_work_queue_workers/) | `#95` | `implement` | `stdlib` | `medium` | Run Agent Workers Off a Work Queue (implement | stdlib | medium) |
| [`ps_096_fix_warmup_health_check_kill`](./ps_096_fix_warmup_health_check_kill/) | `#96` | `debug` | `stdlib` | `medium` | Fix the Health Check That Kills Workers While They Warm Up (debug | stdlib | medium) |
| [`ps_097_fix_cpu_based_llm_autoscaler`](./ps_097_fix_cpu_based_llm_autoscaler/) | `#97` | `debug` | `stdlib` | `medium` | Fix the Autoscaler That Watches CPU (debug | stdlib | medium) |
| [`ps_098_fix_graceful_shutdown_task_drop`](./ps_098_fix_graceful_shutdown_task_drop/) | `#98` | `debug` | `stdlib` | `medium` | Fix the Worker That Drops Its Task on Shutdown (debug | stdlib | medium) |
| [`ps_099_leader_election_with_lease`](./ps_099_leader_election_with_lease/) | `#99` | `implement` | `stdlib` | `hard` | Elect One Leader With a Lease (implement | stdlib | hard) |
| [`ps_100_retry_backoff_circuit_breaker`](./ps_100_retry_backoff_circuit_breaker/) | `#100` | `implement` | `stdlib` | `hard` | Retry With Backoff Behind a Circuit Breaker (implement | stdlib | hard) |

## Machine Problems / Laboratorios Integradores

| Carpeta | Proyecto | Alcance |
| :--- | :--- | :--- |
| [`minilab_15_resilient_worker_service`](./minilab_15_resilient_worker_service/) | **Mini-Lab 15: Servicio Distribuido de Workers Resiliente** | Cola de trabajo asíncrona, health checks con warm-up, graceful shutdown, leases y circuit breaker. |

## Comandos Rápidos
```bash
# Correr todos los tests offline de esta semana
uv run pytest week_15_distributed_prod -m 'not live'
```
