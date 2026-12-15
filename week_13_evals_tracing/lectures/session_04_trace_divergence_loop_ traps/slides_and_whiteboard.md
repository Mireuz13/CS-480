# Sesión 04 — Forense de Trazas: Primer Turno Divergente y Detección de Loops

> **Duración:** 20 minutos · **Ejercicios asociados:** `ps_045_first_divergent_trace_turn`, `ps_046_detect_stuck_agent_loop`, `mp10_eval_harness`

---

## Slide 1 (Min 0–2) · Qué explota en producción
Una corrida de tu agente tarda 28 turnos, quema `$1.40` y al final falla con un reporte incorrecto:
1. Los logs globales solo registran `status="FAILED"` en el turno 28, ocultando que el verdadero descarrilamiento ocurrió en el **turno 4** cuando eligió la herramienta equivocada o leyó un argumento errado (`ps_045`).
2. O peor: entre el turno 6 y el 28 el agente quedó girando en círculos llamando `search("login error")` -> error -> `search("login error")` 22 veces seguidas (*agent spin loop*, `ps_046`) hasta agotar `max_tokens`.

---

## Slide 2 (Min 2–8) · Modelo mental visual: Anatomía de Trazas y Guardrails

```mermaid
flowchart LR
    TRACE["Traza Turno 1..N (tool, args, outcome)"] --> DIFF["1. Trace Diff vs Esperado (ps_045)\n¿Primer turno donde diverge acción/tool/estado?"]
    TRACE --> LOOP["2. Loop Detector en Vivo (ps_046)\n- Exact cycle: misma (tool, canon_args)\n- Repeated-failure streak: mismo error >= K\n- No-progress oscillations: A -> B -> A -> B"]
    DIFF & LOOP --> HARNESS["MP10 Eval Harness\n(Golden Set + Determinista + Judge + Trace Audit -> CI Gate)"]
```

Arreglar un agente comparando solo la **respuesta final** es como depurar compiladores mirando únicamente el código de salida del proceso. Necesitas diagnosticar **exactamente en qué turno se bifurcó el plan**.

---

## Slide 3 (Min 8–14) · Mecánica paso a paso + Intervención Escéptica
1. **Encontrar la primera divergencia (`ps_045`):** alinear turno a turno la traza observada contra una traza de referencia (o precondiciones esperadas):
   - Ignorar diferencias cosméticas (timestamps, orden irrelevante de claves en `dict`, espacios).
   - Señalar el **primer índice de turno** donde difiere `action`/`tool_name`, faltan/sobran pasos por truncamiento temprano, o difieren los argumentos estructurados clave.
2. **Detectar bucles atascados (`ps_046`):**
   - **Repetición exacta consecutiva:** misma huella `(tool, canonical_args)` repetida $\ge W$ veces seguidas.
   - **Ciclo periódico alternado ($k$-cycle):** patrón `A -> B -> A -> B` repetido en ventana deslizante (*ping-pong*).
   - **Racha sin progreso (*error spin*):** la herramienta falla repetidamente con el mismo tipo de error sin cambiar el estado de la observación (*observation delta == 0*).
3. **Integración completa (`mp10_eval_harness`):** unir Golden Set (`ps_027`) + regresión (`ps_041`) + juez swap/calibrado (`ps_016/110/111`) + detección de loops/divergencia (`ps_045/046`) en un **CI Eval Gate reproducible**.

> **Estudiante IA Escéptico:** *"Si un agente de investigación llama `search` 3 veces seguidas cambiando solo la query (`'jwt bug'`, `'jwt kid mismatch'`, `'oauth key error'`), ¿un detector de loops no lo cortaría por falso positivo?"*
> **Profesor Senior:** *"Exacto — ¡por eso **NUNCA** cuentas solo el nombre de la herramienta `search`! La huella canónica debe incluir `(tool_name, canonical_args)` **y** detectar si la observación/estado avanzó o repitió error idéntico. Cambiar argumentos progresando hacia el diagnóstico NO es un loop; repetir la misma firma `(tool, args)` o alternar `A <-> B` sin progreso nuevo sí lo es."*

---

## Slide 4 (Min 14–18) · 3 Casos Borde Silenciosos en Producción

| Caso borde | Síntoma silencioso | Solución en ingeniería |
| :--- | :--- | :--- |
| **Falso positivo al contar solo `tool_name`** | Corta legítimos agentes multi-lectura que hacen 5 `read_file(...)` sobre 5 archivos distintos | Hacer fingerprint de `(tool_name, sorted_canonical_args)` + verificar cambio en observaciones |
| **Ciclo de periodo 2 (`A -> B -> A -> B`)** | Detector naive de "repetición inmediata `prev == curr`" nunca detecta oscilaciones de 2 o 3 pasos | Buscar sub-ciclos de longitud `p` en la cola reciente de turnos (`tail[-2*p:]` repetido) |
| **Truncamiento de traza sin divergencia previa** | Turnos `1..4` coinciden idénticos, luego el agente termina en turno 4 aunque faltaban turnos `5..6` | Detectar divergencia por **longitud desigual** exactamente en `min(len(exp), len(obs))` (`missing_trailing_turn`) |

---

## Slide 5 (Min 18–20) · Reto Relámpago hacia el Código
Una traza esperada tiene `[read(a.py), edit(a.py), test(a.py)]`. El candidato ejecuta:
`[read(a.py), edit(a.py), test(a.py), read(a.py), test(a.py), read(a.py), test(a.py)]`.
1. ¿En qué índice diverge respecto a la referencia? Índice `3` (`extra_step`).
2. ¿Qué patrón exhibe la cola desde el índice 3? Oscilación de periodo `2` (`read(a.py) <-> test(a.py)`).
3. Abre `ps_045_first_divergent_trace_turn`, `ps_046_detect_stuck_agent_loop` y construye la plataforma completa en `mp10_eval_harness`.
