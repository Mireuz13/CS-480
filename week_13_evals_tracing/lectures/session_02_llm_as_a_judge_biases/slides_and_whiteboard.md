# Sesión 02 — LLM-as-a-Judge y Mitigación de Sesgos (Paper 06: MT-Bench)

> **Duración:** 20 minutos · **Ejercicios asociados:** `ps_016_llm_as_a_judge_scorer`, `ps_110_position_bias_swap_judge`  
> **Paper base:** *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena* (Zheng et al., NeurIPS 2023)

---

## Slide 1 (Min 0–2) · Qué explota en producción
Evaluar asistentes abiertos o reportes largos no cabe en un `==` de string. Contratas a un modelo juez (GPT-4 / LLM) para comparar `Assistant A` vs `Assistant B`:
- Al invertir el orden en pantalla (`[A, B]` -> `[B, A]`), **el mismo juez cambia de opinión**.
- Un modelo débil rellena la respuesta con una lista repetitiva de 10 puntos y **vence a la respuesta precisa de 3 líneas**.
- El juez califica incorrectamente matemática elemental (`70%` tasa de fallo en prompt default en MT-Bench) porque se deja engañar por respuestas plausibles.

---

## Slide 2 (Min 2–8) · Modelo mental visual: Sesgos Empíricos y Swap Protocol (Zheng et al.)

```mermaid
flowchart LR
    PAIR["Par candidato (A, B)"] --> O1["Pasada 1: Juez(A como 1ro, B como 2do) -> Voto 1"]
    PAIR --> O2["Pasada 2: Juez(B como 1ro, A como 2do) -> Voto 2"]
    O1 & O2 --> GATE{"¿Ganador consistente en AMBAS pasadas?"}
    GATE -- "Sí (ej. Voto1=First, Voto2=Second -> A)" --> WIN["Ganador Debiased (A o B)"]
    GATE -- "Contradicción (ej. ambos dicen 'First wins!')" --> TIE["Declarar TIE / Inconsistente\n(Mitigación conservadora §3.4)"]
```

**Cifras reales de Zheng et al. (NeurIPS 2023):**
- **Position bias (Table 2):** consistencia al invertir orden en MT-Bench es apenas `46.2%` en GPT-3.5 y `65.0%` en GPT-4 (`28.7%`..`50.0%` sesgado hacia posición 1).
- **Verbosity bias (Table 3, *repetitive list attack*):** GPT-3.5 y Claude-v1 caen **`91.3%`** de las veces; GPT-4 cae `8.7%`.
- **Self-enhancement bias:** GPT-4 favorece su propio estilo `+10%`; Claude-v1 `+25%`.
- **Math/Reasoning (Table 4):** fallo de GPT-4 cae de **`14/20 (70%)`** (default) -> **`6/20 (30%)`** (CoT) -> **`3/20 (15%)`** (*Reference-guided judge*).

---

## Slide 3 (Min 8–14) · Mecánica paso a paso + Intervención Escéptica
1. **Rúbrica estructurada en `LLM-as-a-Judge` (`ps_016`):** pedir escala discreta/acotada + justificación **antes** del veredicto (*CoT / Rubric-first*), y usar respuesta de referencia cuando haya lógica/cálculo determinista (*Reference-guided*, reduciendo error de 70% -> 15%).
2. **Protocolo Conservador de Swap (`ps_110`):**
   - Evaluar `(prompt, cand_A, cand_B)` -> `vote_ab`.
   - Evaluar `(prompt, cand_B, cand_A)` -> `vote_ba` (traduciendo posición de vuelta a identidad real `A`/`B`/`tie`).
   - Solo declarar ganador si `mapped_ab == mapped_ba`; si divergen, devolver `"tie"` y registrar `position_consistent=False` para medir sesgo del juez!

> **Estudiante IA Escéptico:** *"Duplicar cada juicio con el orden invertido cuesta 2x tokens y latencia. En producción masiva de 50k evals, ¿no podemos simplemente barajar el orden A/B al azar en una sola llamada?"*
> **Profesor Senior:** *"Zheng et al. (§3.4) distinguen exactamente esas dos tácticas: **random assignment** funciona a gran escala en promedio poblacional para ranking global, pero es ruidoso por ítem individual; **conservative pairwise swapping** es obligatorio en evals acotadas o regression gates por muestra para certificar que cada victoria individual sea real y no un sesgo posicional."*

---

## Slide 4 (Min 14–18) · 3 Casos Borde Silenciosos en Producción

| Caso borde | Síntoma silencioso | Solución en ingeniería |
| :--- | :--- | :--- |
| **Sesgo por nombre del candidato (`Claude-v1`)** | Usar `"Assistant A"` vs `"Assistant B"` sesga incluso al permutar contenido | Etiquetar posiciones por rol fijo o usar placeholders neutros e invertir texto contenido |
| **Falsa victoria por verbosidad (*repetitive list*)** | Modelo v2 repite 3 ideas con 400 palabras y sube puntaje artificiosamente | Rúbrica explícita que penaliza redundancia + chequeo auxiliar de *verbosity bias* |
| **Juez contaminado por una mala respuesta en matemáticas** | Al ver dos derivaciones erradas pero fluidas, el juez se confunde (70% error) | Generar solución de referencia independiente primero (*Reference-guided judge*, 15% error) |

---

## Slide 5 (Min 18–20) · Reto Relámpago hacia el Código
Corres un juez sobre un par `(A, B)`:
- Pasada `(A, B)`: gana la posición 1 (`A`).
- Pasada `(B, A)`: gana nuevamente la posición 1 (`B`).

1. ¿Qué debe devolver el agregador conservador de `ps_110`? **`tie`** con `consistent=False` (sesgo de posición puro).
2. Implementa primero el evaluador por rúbrica en `ps_016_llm_as_a_judge_scorer/starter.py` y luego blinda el protocolo pairwise en `ps_110_position_bias_swap_judge/starter.py`.
