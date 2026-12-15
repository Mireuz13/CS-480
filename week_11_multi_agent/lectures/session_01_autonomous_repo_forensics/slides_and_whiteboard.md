# Sesión 01 — Forensia Autónoma de Repositorios, Logs y Esquemas

> **Duración:** 20 minutos · **Ejercicios asociados:** `ps_083_search_prod_signin_ttl`, `ps_084_agent_first_post_deploy_timeout`, `ps_085_agent_customer_tickets_and_owners`, `ps_086_agent_customer_september_spend`, `ps_087_agent_find_column_migration`, `ps_088_agent_blame_broken_signin_deploy`

---

## Slide 1 (Min 0–2) · Qué explota en producción
Pides a un agente investigador que encuentre **qué deploy rompió el login en producción** o cuál es el `TTL` de sesión vigente. El agente:
- Lee `config/staging.yaml` pensando que es producción (`ps_083`).
- Culpa a un deploy de las `14:00` por un timeout ocurrido a las `13:55` (¡antes del deploy!, `ps_084`).
- Inventa un culpable con confianza del 100% cuando los logs están truncados o no muestran relación causal (`ps_088`).

**Principio forense:** *Correlacionar evidencia multi-fuente con timestamps monotónicos y saber responder `"inconclusive"` cuando la prueba causal no existe.*

---

## Slide 2 (Min 2–8) · Modelo mental visual: Cadena de Custodia Forense

```mermaid
flowchart LR
    Q["Pregunta forense: ¿qué rompió signin / qué TTL rige?"] --> F1["Fuente 1: Config / Migraciones SQL (orden temporal)"]
    Q --> F2["Fuente 2: Deploy log (SHA, UTC timestamp)"]
    Q --> F3["Fuente 3: Runtime logs / Ledger / Tickets"]
    F1 & F2 & F3 --> CORR["Correlación estricta: filtro por entorno + t_event >= t_deploy"]
    CORR --> EVID{"¿Evidencia suficiente y unívoca?"}
    EVID -- "Sí" --> OUT["Respuesta + cita exacta (archivo, ID, timestamp)"]
    EVID -- "No / Ambiguo" --> ABST["Retornar 'inconclusive' + brechas observadas"]
```

Ninguna afirmación entra al reporte final sin **anclaje temporal y de entorno**: `env == "prod"`, límites `[inicio_mes, fin_mes)` en UTC (`ps_086`), y orden estricto de migraciones (`ALTER TABLE ADD COLUMN` vs renombre o comentarios, `ps_087`).

---

## Slide 3 (Min 8–14) · Mecánica paso a paso + Intervención Escéptica
1. **Desambiguar entorno y alcance (`ps_083`):** inspeccionar jerarquía de precedencia (`.env.prod` / `prod.yaml` / override en código) descartando `dev`, `staging` y comentarios.
2. **Ordenar cronológicamente (`ps_084`, `ps_087`):** parsear timestamps ISO-8601 a UTC o versiones numéricas (`001_..`, `010_..`) — ojo con orden lexicográfico cuando faltan ceros a la izquierda (`2_` vs `10_`)!
3. **Cruzar joins en múltiples saltos (`ps_085`, `ps_086`):** calcular gasto neto = `SUM(charges) - SUM(refunds)` dentro de septiembre sin incluir `oct-01T00:00:00Z`, y resolver el *último dueño asignado* en reasignaciones de tickets.
4. **Regla de abstención (`ps_088`):** si el error ya ocurría igual antes del deploy candidato o faltan trazas en la ventana crítica, **no señalar culpable falso**.

> **Estudiante IA Escéptico:** *"Pero en evaluación de usuarios, si el agente dice 'no concluyente', ¿no parece inútil frente a uno que siempre da un SHA sospechoso?"*
> **Profesor Senior:** *"En respuesta a incidentes (SRE), culpar y revertir el deploy equivocado a las 3 AM tumba facturación y retrasa horas el fix real. Un agente con precisión calibrada que dice `inconclusive (error rates identical pre/post deploy_42; auth logs missing window 10:15-10:30Z)` ahorra un desastre."*

---

## Slide 4 (Min 14–18) · 3 Casos Borde Silenciosos en Producción

| Caso borde | Síntoma silencioso | Solución en ingeniería |
| :--- | :--- | :--- |
| **Falsas coincidencias en código/SQL** | Un comentario `-- legacy ADD COLUMN foo` o `staging.yml` engaña al `grep` del agente | Filtrar comentarios/entorno no productivo y parsear sentencias reales |
| **Reembolsos y cortes de fin de mes (`Sept`)** | Contar solo `charges` o incluir `2026-10-01T00:00:00Z` con `<=` infla el gasto neto | Intervalo semiabierto `[start, end)` en UTC + restar `refund` / `credit` |
| **Falsa causalidad (*post hoc* vs *pre hoc*)** | Reportar timeout a las `10:04` para deploy de `10:05`, o culpar deploy cuando falla otro servicio | Comparar estrictamente `event_ts >= deploy_ts` y validar tasa basal previa |

---

## Slide 5 (Min 18–20) · Reto Relámpago hacia el Código
Tienes un log donde `deploy_A` ocurre a `12:00:00Z`, `deploy_B` a `12:10:00Z` y aparecen errores HTTP 500 de `signin` a las `11:58:00Z`, `12:01:00Z` y `12:12:00Z`.
1. ¿Cuál fue el primer error *post-deploy* respecto a `deploy_B`? (`12:12:00Z`).
2. ¿Puedes culpar a `deploy_B` como causa raíz del problema? (**No — `"inconclusive"` / pre-existente**, porque ya fallaba desde las `11:58:00Z`).
3. Empieza con `ps_083_search_prod_signin_ttl` y avanza hasta `ps_088_agent_blame_broken_signin_deploy`.
