# Sesión 03 — Fan-Out Paralelo, Presupuestos y Consenso Robusto

> **Duración:** 20 minutos · **Ejercicios asociados:** `ps_050_fan_out_workers_and_merge`, `ps_089_budgeted_subagent_fan_out`, `ps_091_consensus_with_faulty_subagent`

---

## Slide 1 (Min 0–2) · Qué explota en producción
Un orquestador recibe 25 URLs/subtemas para investigar en paralelo:
- Dispara 25 subagentes sin tope de concurrencia ni presupuesto -> **explosión de factura USD y *rate limit 429***.
- Fusiona resultados usando un `dict.update()` ingenuo en el orden en que responden los hilos -> **merge no determinista**.
- Uno de 5 subagentes alucina o devuelve un outlier enorme (`$999,999`) -> **un promedio simple destruye la respuesta correcta de los otros 4**.

**Tríada de escala Multi-Agente:** *Concurrencia acotada + Contabilidad de presupuesto global + Agregación tolerante a fallos bizantinos.*

---

## Slide 2 (Min 2–8) · Modelo mental visual: Embudo Fan-Out / Budget / Merge

```mermaid
flowchart TD
    IN["Plan: N subtareas prioritarias"] --> BUD{"¿Presupuesto restante >= costo estimado?"}
    BUD -- "No" --> STOP["Parada temprana: omitir cola restante y reportar cobertura parcial"]
    BUD -- "Sí" --> POOL["Semáforo concurrencia (max_concurrency) -> Workers"]
    POOL --> R1["Worker 1 (score: 0.9, ans: 42)"]
    POOL --> R2["Worker 2 (score: 0.85, ans: 42)"]
    POOL --> R3["Worker 3 FAULTY (ans: 9999)"]
    R1 & R2 & R3 --> CONS["Consenso / Merge determinista (mediana / quorum ponderado)"]
    CONS --> FINAL["Resultado estable + trazabilidad de presupuesto"]
```

Dos garantías esenciales:
1. **Merge independiente del timing de red (`ps_050`):** ordenar siempre por `task_index` / `task_id`, nunca por orden de finalización `as_completed`.
2. **Reserva atómica de presupuesto (`ps_089`):** reservar/debitar presupuesto **antes** de lanzar cada lote para no exceder `max_cost` / `max_tokens` al correr en paralelo.

---

## Slide 3 (Min 8–14) · Mecánica paso a paso + Intervención Escéptica
1. **Fan-Out controlado y Merge determinista (`ps_050`):** usar `asyncio.Semaphore` / thread pool acotado, capturar `(index, item)` y reconstruir resultados ordenados deduplicando por clave canónica y preservando el mejor o combinando listas sin duplicados.
2. **Ejecución con presupuesto (`ps_089`):** ordenar tareas por prioridad/valor esperado, estimar costo por worker, descontar `budget` antes de disparar y contabilizar el gasto real al completar (*ledger* sin carreras).
3. **Consenso resistente a subagentes fallidos (`ps_091`):**
   - Categórico/discreto: mayoría ponderada por confiabilidad histórica (*weights*) o quórum mínimo (`>= quorum`).
   - Numérico: **mediana** o *trimmed mean* para anular al subagente dañado que escupe valores extremos; si no hay consenso (`max_weight_share < threshold`), señalar conflicto en vez de elegir al azar.

> **Estudiante IA Escéptico:** *"Si 3 subagentes corren en paralelo contra el mismo presupuesto de `$1.00` y cada uno cuesta `$0.40`, ¿cómo evito gastar `$1.20` si los tres arrancan a la vez?"*
> **Profesor Senior:** *"Por eso se implementa **reserva anticipada (two-phase commit de presupuesto)** bajo lock antes del `await`: se reservan `$0.40` x 2 = `$0.80`, el tercero ve solo `$0.20` disponibles y se rechaza antes de abrir la conexión HTTP. Al terminar, si gastó `$0.31`, devuelves `$0.09` al pool."*

---

## Slide 4 (Min 14–18) · 3 Casos Borde Silenciosos en Producción

| Caso borde | Síntoma silencioso | Solución en ingeniería |
| :--- | :--- | :--- |
| **Orden de `as_completed` en el merge** | Un mismo input produce resúmenes distintos en cada corrida según latencia de red | Ordenar resultados finales por `task_id` o clave estable antes de fusionar |
| **Carrera TOCTOU al revisar presupuesto** | 5 corrutinas pasan `if spent < max_budget:` al mismo tiempo y gastan 5x más | Lock/semáforo con reserva previa de peor caso antes de lanzar cada worker |
| **Outlier bizantino en agregación numérica** | 4 agentes dicen `100`, 1 bugueado dice `100000` -> promedio `20080` | Usar mediana / detección IQR / peso por confianza verificada |

---

## Slide 5 (Min 18–20) · Reto Relámpago hacia el Código
Tienes presupuesto máximo de `1000` tokens y 4 tareas de costo estimado `350` tokens cada una (`T1..T4`). Luego 3 workers estiman un SLA en `[120ms, 125ms, 9500ms]`.
1. ¿Cuántas tareas puede autorizar como máximo la reserva previa de presupuesto? **2 tareas (`700 <= 1000`)**; la 3ra requeriría `1050` salvo que tras concluir `T1`/`T2` quede saldo real suficiente.
2. ¿Cuál es el consenso robusto de `[120, 125, 9500]`? **`125ms` (mediana)**, no `3248ms` (media).
3. Abre `ps_050_fan_out_workers_and_merge`, `ps_089_budgeted_subagent_fan_out` y `ps_091_consensus_with_faulty_subagent`.
