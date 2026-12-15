# Sesión 02 — Ralph Loops y Ejecución Guiada por Plan en Disco

> **Duración:** 20 minutos · **Ejercicios asociados:** `ps_031_ralph_loop_from_scratch`, `ps_114_ralph_loop_plan_file_driver`

---

## Slide 1 (Min 0–2) · Qué explota en producción
Un agente autónomo intenta completar 14 subtareas de migración dentro de **una sola conversación gigantesca**. Para la tarea 8, el contexto supera 80k tokens con logs fallidos, patches viejos y contradicciones (*context rot*):
- El agente olvida qué archivos ya migró.
- Marca tareas como terminadas sin haber corrido `pytest`.
- Reintroduce código roto en iteraciones anteriores porque la ventana perdió las restricciones originales.

**Principio Ralph Loop:** *No confíes en la memoria del chat; reinicia cada iteración con contexto fresco y guarda el estado de verdad en disco (`PLAN.md` + `git`/`pytest`).*

---

## Slide 2 (Min 2–8) · Modelo mental visual: Contexto efímero, estado durable

```mermaid
flowchart TD
    DISK["Disco: PLAN.md (- [ ] / - [x]) + Repo + Logs"] --> BUILD["Construir prompt fresco (1 sola tarea abierta)"]
    BUILD --> AGENT["Ejecución aislada de Agente (iteración i)"]
    AGENT --> CHECK{"Gate determinista: pytest / lint"}
    CHECK -- "PASS" --> MARK["Actualizar PLAN.md: - [ ] -> - [x]"]
    CHECK -- "FAIL" --> ERR["Registrar error + incrementar intentos"]
    MARK --> DONE{"¿Todas [x] o promise detectada?"}
    ERR --> LIMIT{"¿Max iters o bloqueos alcanzado?"}
    DONE -- "No" --> DISK
    LIMIT -- "No" --> DISK
    DONE -- "Sí" --> EXIT["Éxito verificado"]
    LIMIT -- "Sí" --> HALT["Abort seguro con diagnóstico"]
```

La clave arquitectónica: **la conversación muere al final de cada iteración**, pero `PLAN.md` y el sistema de archivos sobreviven. El agente siempre arranca en el punto óptimo de atención (cero historial contaminado).

---

## Slide 3 (Min 8–14) · Mecánica paso a paso + Intervención Escéptica
1. **Parsear el plan (`ps_114`):** leer `PLAN.md` línea a línea preservando títulos/comentarios e identificar ítems `- [ ] <tarea>`.
2. **Seleccionar exactamente 1 objetivo:** tomar el primer checkbox abierto respetando dependencias o orden declarado.
3. **Invocar iteración fresca (`ps_031`):** pasar al modelo únicamente: contrato base + tarea actual + fragmento relevante del repo / último error.
4. **Gate de verificación antes de mutar el plan:** nunca permitir que el LLM marque `- [x]` de palabra; sólo el **harness** cambia `[ ] -> [x]` tras comprobar el comando de verificación o tests.
5. **Corte por promesa o tope:** detener si todos los ítems quedan `[x]` (o aparece la *completion promise* verificada) o si se agotan `max_iterations` / reintentos por tarea.

> **Estudiante IA Escéptico:** *"Si tiro el historial en cada paso, ¿no obligo al agente a releer los mismos archivos una y otra vez pagando más tokens de entrada?"*
> **Profesor Senior:** *"Pagas un pequeño costo fijo de lectura inicial a cambio de evitar el colapso exponencial de calidad por 'Lost in the Middle' y bucles degenerados. Además, con prompt caching del prefijo de repo + un `progress.txt` breve, la iteración 20 cuesta igual de barata y es tan lúcida como la iteración 1."*

---

## Slide 4 (Min 14–18) · 3 Casos Borde Silenciosos en Producción

| Caso borde | Síntoma silencioso | Solución en ingeniería |
| :--- | :--- | :--- |
| **El modelo promete `<DONE>` sin tests verdes** | El agente escribe texto de cierre y el loop termina con bugs en disco | Gate obligatorio: la promesa solo cierra el ciclo si el verificador (`pytest`) retorna `exit_code == 0` |
| **Corrupción de formato en `PLAN.md`** | Sobrescribir todo el markdown destruye notas humanas, indentación o secciones adicionales | Edición localizada línea a línea sobre `- [ ]` verificando coincidencia exacta de la tarea |
| **Bucle infinito en una tarea imposible** | `iter 1..50` falla exactamente el mismo error gastando presupuesto | Contador por tarea (`max_attempts_per_task`) + salida con estado `blocked` explícito |

---

## Slide 5 (Min 18–20) · Reto Relámpago hacia el Código
Imagina un `PLAN.md` con 4 checkboxes: `[x] A`, `[ ] B`, `[ ] C`, `[ ] D`. En la iteración 3, el modelo implementa `B`, modifica `C` por accidente y dice `"DONE"`.
1. ¿Qué debe marcar el driver? Solo tras correr tests de `B`; nunca confiar ciegamente en `"DONE"`.
2. Si `B` falla 3 veces seguidas por falta de permisos en disco, ¿qué evita que el loop queme `max_iterations = 20`? El límite por subtarea.
3. Abre `ps_031_ralph_loop_from_scratch/starter.py` y `ps_114_ralph_loop_plan_file_driver/starter.py` para implementarlos.
