# Sesión 04 — Supervisores Tolerantes a Fallos y Scratchpad Compartido

> **Duración:** 20 minutos · **Ejercicios asociados:** `ps_092_fix_brittle_supervisor_crash`, `ps_093_concurrent_shared_scratchpad`, `mp08_cited_research_agent`

---

## Slide 1 (Min 0–2) · Qué explota en producción
Un supervisor lanza 6 subagentes investigadores que escriben hallazgos en un *scratchpad* compartido y ensamblan un reporte con citas (`mp08`):
1. El worker #4 lanza un `TimeoutError` -> `asyncio.gather(...)` sin aislar excepciones **derriba toda la corrida y tira a la basura el trabajo válido de los otros 5 workers** (`ps_092`).
2. Worker A y Worker B leen `version=3`, cada uno agrega su sección y escribe -> **Worker B sobrescribe y borra el trabajo de Worker A (*lost update*, `ps_093`)**.
3. El reporte final inventa URLs o cita `[doc_9]` para respaldar una cifra que nunca apareció en `doc_9` (`mp08`).

---

## Slide 2 (Min 2–8) · Modelo mental visual: Aislamiento + CAS + Citas Verificadas

```mermaid
flowchart TD
    SUP["Supervisor Resiliente (ps_092)"] -->|"return_exceptions / catch por worker"| W1["Worker 1 OK"] & W2["Worker 2 FAIL (aislado)"] & W3["Worker 3 OK"]
    W1 & W3 -->|"CAS(expected_version) / Lock (ps_093)"| PAD[("Shared Scratchpad\nv1 -> v2 -> v3")]
    W2 -->|"Retry / Degradación controlada"| ERR["Log parcial de cobertura"]
    PAD --> SYN["Synthesizer (MP08)"]
    SYN --> VER{"Citation Gate: ¿every claim grounded in retrieved source?"}
    VER -- "Sí" --> DONE["Reporte citado verificado"]
```

Tres invariantes de producción:
- **Blast radius = 1 worker** (`ps_092`).
- **Linearizabilidad de estado compartido** vía `Lock` o *Optimistic Concurrency Control* (CAS por `version`, `ps_093`).
- **Trazabilidad estricta de citas (`mp08`)** contra fuentes realmente recuperadas en el scratchpad.

---

## Slide 3 (Min 8–14) · Mecánica paso a paso + Intervención Escéptica
1. **Supervisor tolerante a fallos (`ps_092`):** envolver cada ejecución de worker con captura de excepción + timeout individual, clasificando `succeeded` vs `failed` (error aislado), aplicando retry opcional o fallback sin abortar el lote global salvo política estricta `fail_fast=True`.
2. **Scratchpad seguro bajo concurrencia (`ps_093`):**
   - Cada clave o documento guarda `(value, version)`.
   - `compare_and_set(key, expected_version, new_value)` falla con `VersionConflictError` si otro agente avanzó la versión en medio, o serializa mutaciones bajo `threading.RLock` / `asyncio.Lock`.
3. **Agente de Investigación con Citas (`mp08`):** combinar descomposición en subpreguntas -> fan-out con presupuesto (`ps_089`) -> scratchpad concurrente (`ps_093`) -> síntesis que verifica que toda cita `[doc_id]` existe en las evidencias recolectadas y no contradice el consenso.

> **Estudiante IA Escéptico:** *"En Python `threading`, si uso un `dict` normal, ¿no nos protege el GIL de que se corrompa el scratchpad?"*
> **Profesor Senior:** *"El GIL solo protege cada bytecode individual contra corrupción de memoria C, **no** protege una secuencia lógica `read -> compute -> write`. Entre la lectura de `notes = pad.get('k')` y `pad.set('k', notes + [x])`, otro hilo o `await` intercala su escritura y pierdes datos silenciosamente. Necesitas locks o CAS por versión explícitos."*

---

## Slide 4 (Min 14–18) · 3 Casos Borde Silenciosos en Producción

| Caso borde | Síntoma silencioso | Solución en ingeniería |
| :--- | :--- | :--- |
| **`asyncio.gather` sin `return_exceptions=True`** | 1 worker fallido cancela y descarta 7 workers exitosos que ya costaron dinero | Recoger éxitos y fallos por separado; reportar resultados parciales + errores aislados |
| **Lost Update entre lectura y escritura** | Dos subagentes incrementan o concatenan una lista y uno borra al otro sin lanzar excepción | Lock alrededor de *update* o protocolo CAS (`expected_version`) con reintento |
| **Citas fantasma o desalineadas en `mp08`** | El sintetizador atribuye la conclusión del Worker A al ID de documento del Worker B | Validación automática post-síntesis contra el registro inmutable de fuentes en el scratchpad |

---

## Slide 5 (Min 18–20) · Reto Relámpago hacia el Código
Dos workers leen `scratchpad["findings"]` con `version = 4`. Worker 1 escribe primero (`version -> 5`). Luego Worker 2 intenta `compare_and_set("findings", expected_version=4, ...)`.
1. ¿Qué debe ocurrir con Worker 2? Recibe rechazo por conflicto de versión (`VersionConflict` / retorna `False`), relee la versión `5`, fusiona su hallazgo y reintenta con `expected_version=5`.
2. Abre `ps_092_fix_brittle_supervisor_crash/starter.py` para diagnosticar el crash en cascada, pasa a `ps_093_concurrent_shared_scratchpad` y construye todo el sistema integrado en `mp08_cited_research_agent`.
