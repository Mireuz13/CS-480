# Sesión 01 — De DPO a RLVR y GRPO: Optimización de Políticas sin Crítico

> **Duración:** 20 minutos · **Proyecto conectado:** `mp11_multi_harness_rl`

---

## Slide 1 (Min 0–2) · Qué explota en producción
Quieres entrenar con Reinforcement Learning un agente multi-paso que usa código, tests y herramientas reales:
- Con **PPO clásico**, necesitas cargar **4 modelos simultáneos** en GPU (*Actor + Reference + Reward + Critic*), duplicando o triplicando la VRAM necesaria solo para estimar baselines de valor por token.
- Con **DPO estático offline**, optimizas pares elegidos/rechazados pre-generados (*off-policy*), pero cuando el agente actúa en su propio entorno con errores nuevos de herramientas, se desvía de tu dataset estático (*distribution shift*).

---

## Slide 2 (Min 2–8) · Modelo mental visual: Group Relative Policy Optimization (GRPO)

```mermaid
flowchart LR
    Q["Prompt / Estado x"] --> G["Sample G rollouts on-policy: o1..oG ~ pi_old"]
    G --> ENV["Harnesses Verificables (pytest, JSON, tool schemas)"]
    ENV --> R["Recompensas r1..rG"]
    R --> ADV["Ventaja Relativa de Grupo (SIN modelo crítico!)\nA_i = (r_i - mean(r)) / (std(r) + eps)"]
    ADV --> LOSS["Objective GRPO Clipped + KL penalty vs pi_ref -> Update pi_theta"]
```

En **GRPO (DeepSeekMath / DeepSeek-R1 style)**:
1. **Adiós red crítica (Value Model):** el baseline estadístico de referencia nace del promedio y desviación estándar de las propias **$G$ trayectorias muestreadas para ese mismo prompt**!
2. **RLVR (RL with Verifiable Rewards):** las recompensas no provienen de un reward model opaco engañoso, sino de **verificadores deterministas en código** (compilación, tests `pytest`, schema JSON, citas verificadas).
3. **Multi-Harness RL (`mp11`):** capturar trazas reales a través de un proxy intermedio (*rollout recorder*), estructurarlas como DAG/grafo de trayectorias con ramificaciones de crédito, y construir batches GRPO limpios!

---

## Slide 3 (Min 8–14) · Mecánica paso a paso + Intervención Escéptica
1. **Muestrear grupo de $G$ respuestas ($G \ge 4$):** para cada prompt $x$, generar $o_1, \dots, o_G$ y capturar la traza exacta de herramientas.
2. **Evaluar con múltiples harnesses verificables:** combinar puntaje de esquema + compilación + tests pasando sin loops.
3. **Calcular Ventaja Relativa de Grupo (`compute_group_advantages`):**
   - $A_i = \frac{r_i - \mu_G}{\sigma_G + \epsilon}$ (¡cuidado con $\sigma_G = 0$ cuando todas las salidas sacan igual recompensa: entonces $A_i = 0$ para no amplificar ruido numérico!).
4. **Paso GRPO Clipped + Regularización KL:**
   - Calcular ratio $w_i = \exp(\log \pi_\theta(o_i|x) - \log \pi_{\text{old}}(o_i|x))$.
   - Tomar $\min(w_i A_i, \text{clip}(w_i, 1-\varepsilon, 1+\varepsilon) A_i)$ menos penalización KL no negativa $\beta D_{\text{KL}}(\pi_\theta \| \pi_{\text{ref}})$ (estimador Schulman K3: $e^{\Delta} - \Delta - 1 \ge 0$!).

> **Estudiante IA Escéptico:** *"Si para un prompt las 8 trayectorias del grupo aciertan (`todas r=1.0`) o todas fallan (`todas r=0.0`), ¿GRPO aporta gradiente cero en ese prompt?"*
> **Profesor Senior:** *"¡Exacto — diste con una propiedad clave de GRPO en producción! Cuando un grupo tiene varianza cero ($\sigma_G = 0$), todas las ventajas $A_i$ valen `0.0`: esos ejemplos no mueven los pesos y el cómputo de actualizar sobre ellos se desperdicia salvo por el término KL. Por eso los harnesses `mp11` filtran grupos degenerados y ajustan curriculum hacia la banda de dificultad donde el agente resuelve 20–80% de intentos."*

---

## Slide 4 (Min 14–18) · 3 Casos Borde Silenciosos en Producción

| Caso borde | Síntoma silencioso | Solución en ingeniería |
| :--- | :--- | :--- |
| **División por $\sigma_G \approx 0$ sin umbral/épsilon seguro** | Ruido de coma flotante `1e-9` dispara ventajas absurdas `+/- 1e6` explotando gradientes | Fijar ventajas a `0.0` explícitamente si `std < eps` o todas las recompensas son iguales |
| **Estimador KL negativo ingenuo `log(pi) - log(ref)`** | Estimador muestral no garantizado no-negativo desestabiliza entrenamiento | Usar aproximación Schulman K3 siempre $\ge 0$: `ratio_ref - log_ratio_ref - 1` |
| **Colapsar pasos de herramienta en texto plano** | Al asignar ventaja por igual aunque un turno de herramienta dio error, no distingues ramificaciones | Capturar grafo de trayectorias (`mp11`) preservando IDs de rollout, costos y verificaciones |

---

## Slide 5 (Min 18–20) · Reto Relámpago hacia el Código
Tienes un grupo $G = 4$ con recompensas verificables `[0.0, 1.0, 0.5, 0.5]`.
1. ¿Cuál es la media $\mu_G$? `0.50`.
2. ¿Qué signos tienen las ventajas relativas de `[0.0, 1.0, 0.5, 0.5]`? **Negativo (`<0`), Positivo (`>0`), Cero (`0`), Cero (`0`)**.
3. Abre `mp11_multi_harness_rl/starter.py` para construir el proxy de rollouts, grafo de trayectorias, recompensas verificables y constructor de batches GRPO.
