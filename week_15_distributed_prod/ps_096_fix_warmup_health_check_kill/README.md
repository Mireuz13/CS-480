# PS-096 · Fix the Health Check That Kills Workers While They Warm Up (`fix_warmup_health_check_kill`)

> **Modalidad:** `debug` · **Categoría:** `stdlib` · **Dificultad:** `medium`

## Problema
`starter.py` funciona correctamente para workers ya inicializados (`phase == "ready"`). Sin embargo, en producción provoca **CrashLoopBackOff**:
1. Cuando un worker está en `"starting"` cargando modelos/índices dentro de su período de gracia (`startup_grace_seconds`), `liveness` retorna `False` si `model_loaded` aún es `False` o si hay breves pausas de arranque, **matando pods sanos en warm-up**!
2. Tampoco separa **Readiness** (`False` durante warm-up o draining para no enviar tráfico) de **Liveness** (`True` durante warm-up válido).

## Contrato Técnico
Repara `evaluate_health_probes` en `starter.py`:
- Mientras `phase == "starting"`:
  - Si `now - started_at <= policy.startup_grace_seconds`: `alive=True`, `ready=False`, `action="wait_warmup"`.
  - Si excede `startup_grace_seconds` sin marcar listo: `alive=False`, `ready=False`, `action="restart"`.
- Cuando `phase == "ready"`:
  - `ready=True` si no está draining (`not state.draining`) y `consecutive_failures == 0`.
  - `alive=True` salvo que `consecutive_failures >= policy.failure_threshold` o `now - state.last_heartbeat_at > policy.heartbeat_timeout_seconds` -> `action="restart"`.
- Si `phase == "draining"`: `alive=True`, `ready=False`, `action="drain"`.
