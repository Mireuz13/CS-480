# PS-093 · Write to a Shared Scratchpad Safely Under Concurrency (`concurrent_shared_scratchpad`)

> **Modalidad:** `implement` · **Categoría:** `stdlib` · **Dificultad:** `medium`

## Problema
Cuando dos corrutinas (o hilos) leen el mismo estado del *scratchpad* (`findings`), agregan su hallazgo y escriben de vuelta sin sincronización ni control de versiones, el segundo trabajador **sobrescribe silenciosamente** el aporte del primero (*lost update*).

## Contrato Técnico
Implementa `SharedScratchpad` en `starter.py`:
1. `read(key: str) -> ScratchpadEntry | None`:
   Devuelve una copia inmutable con `(key, value, version, updated_by)`.
2. `compare_and_set(key: str, expected_version: int, new_value: Any, *, writer_id: str) -> ScratchpadEntry`:
   - `expected_version=0` solo crea la clave si aún no existe; si ya existe lanza `VersionConflictError`.
   - Para `expected_version >= 1`, actualiza a `version + 1` **solo si** la versión actual coincide exactamente; si no, lanza `VersionConflictError`.
3. `async update_with_retry(key: str, transform_fn: Callable[[Any], Any], *, writer_id: str, max_retries: int = 8) -> ScratchpadEntry`:
   Lee versión actual -> aplica `transform_fn` -> intenta `compare_and_set` y reintenta automáticamente ante conflicto de versión, garantizando **cero lost updates** incluso con `await asyncio.sleep(...)` entre lecturas y escrituras concurrentes.
4. `append_list_item(key: str, item: Any, *, writer_id: str) -> ScratchpadEntry` protegido por lock para escrituras síncronas multihilo sin pérdidas.
