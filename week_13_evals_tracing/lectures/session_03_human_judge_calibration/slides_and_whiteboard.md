# Sesión 03 — Calibración del Juez LLM frente a Anotadores Humanos

> **Duración:** 20 minutos · **Ejercicio asociado:** `ps_111_calibrate_judge_against_humans`

---

## Slide 1 (Min 0–2) · Qué explota en producción
Tu juez automático aprueba el **95%** de los tickets en un conjunto desbalanceado donde 95% de las respuestas reales eran malas o buenas:
- Reportas *"95% de exactitud"* y despliegas el juez a CI/CD.
- En producción, el juez da siempre `PASS` casi por defecto (*majority-class bias*): el **acuerdo bruto** (*raw agreement*) parece alto aunque su capacidad real de discernir calidad mejor vs peor sea casi nula ($\kappa \approx 0$).
- Por el otro extremo, en escalas continuas `1–10`, el juez califica sistemáticamente `1.5` puntos más alto o comprimido que tus revisores humanos.

---

## Slide 2 (Min 2–8) · Modelo mental visual: Calibración, Cohen's Kappa y Sesgo Sistemático

```mermaid
flowchart LR
    SET["Conjunto Calibración Humana (N muestras)\n(Golden ratings humanos)"] --> JUDGE["Predicciones del Juez LLM"]
    SET & JUDGE --> MET["Métricas de Concordancia"]
    MET --> P1["Raw Agreement (P_o) — ¡insuficiente solo!"]
    MET --> P2["Cohen's Kappa (κ): acuerdo descontando azar\n(P_o - P_e) / (1 - P_e)"]
    MET --> P3["Precision / Recall / FPR de clase crítica (Fail)"]
    MET --> P4["Correlación Spearman/Pearson + Bias medio (mean diff)\ny Umbral óptimo ajustado"]
```

**Referencia real (Zheng et al., §4.2 MT-Bench):**
Humano-Humano obtiene ~`81%` de concordancia experta en MT-Bench (sin empates). Un juez bien calibrado alcanza **>80%** — pero **después** de medir concordancia ajustada por azar ($\kappa$ / correlación) y calibrar su punto de corte (*threshold tuning*).

---

## Slide 3 (Min 8–14) · Mecánica paso a paso + Intervención Escéptica
1. **Con etiquetas binarias / categóricas (`PASS`/`FAIL` o `A/B/tie`):**
   - Construir matriz de confusión humana vs juez.
   - Calcular *Raw Agreement* ($P_o$), acuerdo esperado al azar ($P_e = \sum p_{i,\text{human}} \cdot p_{i,\text{judge}}$) y **Cohen's Kappa**: $\kappa = \frac{P_o - P_e}{1 - P_e}$.
   - Calcular Precisión y Recall sobre la clase positiva/defectuosa (`FAIL` catch rate).
2. **Con puntuaciones continuas / escala Likert `1..5` (`ps_111`):**
   - Calcular sesgo medio (*systematic leniency/harshness bias* = $\text{mean}(\text{judge} - \text{human})$).
   - Calcular correlación de Pearson/Spearman contra las notas humanas.
   - Aprender transformación o umbral calibrado (p.ej. restar sesgo medio o barrer umbrales de decisión optimizando F1 / Kappa humano).

> **Estudiante IA Escéptico:** *"¿Cuándo debo confiar en Raw Agreement vs Cohen's Kappa? Si mi juez acierta 85 de 100 con humanos, ¿no es ya mejor que un humano promedio?"*
> **Profesor Senior:** *"Imagina un filtro de seguridad donde 90% de las muestras humanas son seguras (`PASS`) y 10% son inseguras (`FAIL`). Un juez tonto que dice `PASS` a TODO tiene **90% de raw agreement**, ¡pero **0% recall de fallos y $\kappa = 0.0$**! El Kappa de Cohen castiga inmediatamente ese truco y mide cuánta señal real aporta tu juez por encima de lanzar una moneda sesgada."*

---

## Slide 4 (Min 14–18) · 3 Casos Borde Silenciosos en Producción

| Caso borde | Síntoma silencioso | Solución en ingeniería |
| :--- | :--- | :--- |
| **Paradoja de prevalencia con accuracy alta** | Dataset `92%` positivos -> juez trivial obtiene `92%` agreement sin detectar regresiones | Reportar Cohen's $\kappa$, Macro-F1 y Recall de la clase minoritaria crítica |
| **Todos predicen una sola clase (`1 - P_e == 0`)** | División por cero en la fórmula de Kappa cuando el denominador es `0` | Manejar $P_e = 1.0$: retornar $\kappa = 1.0$ si $P_o = 1.0$ o `0.0` |
| **Escala del juez comprimida (`[3.5, 4.5]` en vez de `[1, 5]`)** | Umbral fijo `>= 4.0` reprueba respuestas buenas o aprueba todas tras cambio de modelo | Calibrar umbral / offset sobre conjunto de validación humano tras cada cambio de versión |

---

## Slide 5 (Min 18–20) · Reto Relámpago hacia el Código
Tienes 10 pares `(humano, juez)`: en 8 coinciden como `PASS`, en 2 el humano dijo `FAIL` y el juez dijo `PASS`.
1. ¿Cuál es el *raw agreement* $P_o$? `0.80` (`80%`).
2. ¿Cuál es $P_e$ y qué vale Cohen's $\kappa$? Dado que el juez predijo `PASS` el `100%`, $P_e = 0.8 \times 1.0 + 0.2 \times 0.0 = 0.80$, así que **$\kappa = (0.80 - 0.80) / (1 - 0.80) = 0.0$** — cero acuerdo real!
3. Implementa métricas de calibración completas, Kappa, sesgo y ajuste de umbral en `ps_111_calibrate_judge_against_humans/starter.py`.
