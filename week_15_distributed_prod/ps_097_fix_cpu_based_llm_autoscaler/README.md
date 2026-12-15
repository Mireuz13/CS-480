# PS-097 · Fix the Autoscaler That Watches CPU (`fix_cpu_based_llm_autoscaler`)

> **Modalidad:** `debug` · **Categoría:** `stdlib` · **Dificultad:** `medium`

## Problema
Un servicio de agentes LLM es **I/O-bound**: pasa 95% del tiempo esperando `await client.post(...)`, con uso de CPU de apenas `6%`. El autoscaler en `starter.py` decide basándose en `%CPU` y termina **reduciendo réplicas en plena avalancha de cola**!

## Contrato Técnico
Repara `recommend_replica_count` en `starter.py`:
1. Nunca escales hacia abajo ni bloquees el escalado hacia arriba por baja utilización de CPU (`cpu_percent < 30%`) cuando hay presión real de cola/concurrencia (`queue_depth + in_flight`).
2. Calcula las réplicas requeridas por carga de trabajo: `ceil((queue_depth + in_flight) / target_concurrency_per_replica)`.
3. Combina también saturación opcional de slots/GPU si se provee, acotando a `[min_replicas, max_replicas]`.
4. Respeta una ventana de enfriamiento (`scale_down_cooldown_seconds`) al reducir réplicas para evitar *flapping*, mientras permite *scale-up* inmediato ante picos de cola!
