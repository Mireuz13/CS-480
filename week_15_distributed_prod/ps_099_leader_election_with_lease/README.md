# PS-099 · Elect One Leader With a Lease (`leader_election_with_lease`)

> **Modalidad:** `implement` · **Categoría:** `stdlib` · **Dificultad:** `hard`

## Problema
Un lock sin TTL queda retenido para siempre si el líder crashea; un lock con TTL sin **fencing tokens monotónicos** sufre *split-brain* cuando el líder antiguo sufre una pausa GC, expira su lease y escribe más tarde sobre el estado de su sucesor.

## Contrato Técnico
Implementa en `starter.py`:
1. `LeaderLeaseStore`:
   - `try_acquire(candidate_id, *, now, ttl_seconds) -> LeaseRecord | None`:
     Concede el liderazgo incrementando estrictamente `fencing_token += 1` si no existe lease activo (`expires_at <= now`) o si el mismo `candidate_id` ya posee el lease vigente.
   - `renew(candidate_id, fencing_token, *, now, ttl_seconds) -> LeaseRecord`:
     Renueva el deadline **únicamente** si `holder_id == candidate_id`, `token == current_token` y `now < expires_at`; lanza `LeaseLostError` si otro candidato tomó el relevo o expiró el TTL.
   - `release(candidate_id, fencing_token) -> bool`: libera el lease antes del TTL manteniendo `highest_token` para el próximo líder.
2. `FencedStateStore`:
   - `write(fencing_token, key, value)`: actualiza el registro aceptando únicamente `fencing_token >= max_accepted_token`, actualizando `max_accepted_token` y lanzando `StaleFencingTokenError` si un líder zombie intenta escribir con token antiguo (`token < max_accepted_token`).
