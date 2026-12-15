# PS-084 · Find the First Timeout After the Latest Deploy (`agent_first_post_deploy_timeout`)

> **Modalidad:** `your agent` · **Categoría:** `stdlib` · **Dificultad:** `medium`

## Problema
Tras un despliegue en producción, varios logs reportan timeouts. Otros timeouts ocurrieron **antes** del despliegue o pertenecen a otro microservicio o despliegue antiguo. Además, las páginas de logs no garantizan orden cronológico perfecto ni mismo huso horario.

## Contrato Técnico
Implementa en `starter.py`:
- `find_first_post_deploy_timeout(backend: LogToolBackend, service: str) -> TimeoutFinding | None`:
  1. Obtiene todos los deploys de `service` mediante `backend.list_deploys(service)` y selecciona el **último deploy** según timestamp UTC real (manejando offsets como `-03:00` o `Z`). Lanza `LookupError` si no hay deploys para `service`.
  2. Pagina todas las páginas de `backend.query_logs(service, page=...)`.
  3. Filtra eventos de `service` que representen un timeout (`event_type == "timeout"` o `status_code == 504`) ocurridos en o después del último deploy (`event_ts >= latest_deploy_ts`).
  4. Retorna el **primero cronológicamente** (`TimeoutFinding`) o `None` si no existe ninguno post-deploy.
