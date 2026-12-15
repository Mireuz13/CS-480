# Sesión 01 — Aritmética de Task Vectors y Fusión en Espacio de Pesos (TIES / DARE)

> **Duración:** 20 minutos · **Laboratorio conectado:** `lab_18_01_task_vectors_merge`

---

## Slide 1 (Min 0–2) · Qué explota en producción
Tienes dos adaptadores LoRA excelentes entrenados sobre la misma base `Llama-8B`:
- Adaptador A: experto en **Coding y Tool Calling** ($\Delta W_{\text{code}}$).
- Adaptador B: experto en **RAG con Citas Estrictas** ($\Delta W_{\text{rag}}$).

Haces un promedio lineal simple $W_{\text{base}} + 0.5\,\Delta W_{\text{code}} + 0.5\,\Delta W_{\text{rag}}$ y **ambas habilidades colapsan 20%**:
- El `80%` de cada task vector son desplazamientos microscópicos ruidosos alrededor de cero.
- En el `20%` restante donde ambos tocan el mismo parámetro con **signos opuestos (`+0.3` vs `-0.3`)**, el promedio los anula dejando cero adaptación (*sign interference*)!

---

## Slide 2 (Min 2–8) · Modelo mental visual: Task Vectors -> DARE & TIES-Merging

```mermaid
flowchart LR
    T["Task Vectors tau_k = W_k - W_base"] --> DARE["DARE (Drop & Rescale)\nDropea p ~ 70-90% de deltas random\ny reescala restantes por 1 / (1 - p)"]
    T --> TIES["TIES-Merging (3 Pasos)"]
    DARE & TIES --> S1["1. TRIM: conservar solo top-k% mayores |tau_k| (cero ruido pequeño)"]
    S1 --> S2["2. ELECT SIGN: votar signo dominante por suma de magnitudes sum(tau_k)"]
    S2 --> S3["3. DISJOINT MERGE: promediar SOLO los que coinciden con el signo elegido!"]
```

Fórmulas clave:
- **Task Vector (Ilharco et al.):** $\tau_k = \theta_k - \theta_{\text{base}}$ (o en LoRA: $\tau_k = \frac{\alpha}{r} B_k A_k$).
- **TIES (Yadav et al.):** evita cancelación destructiva promediando únicamente valores cuyo signo coincide con el signo total electo $\gamma_m = \text{sgn}(\sum_k \hat{\tau}_{k,m})$.
- **DARE (Yu et al.):** anula aleatoriamente fracción $p$ con máscara $m \sim \text{Bernoulli}(1-p)$ y reescala $\tilde{\tau} = \frac{m \odot \tau}{1 - p}$ preservando esperanza $\mathbb{E}[\tilde{\tau}] = \tau$ mientras reduce colisiones entre tareas!

---

## Slide 3 (Min 8–14) · Mecánica paso a paso + Intervención Escéptica
1. **Calcular Task Vectors homogéneos (`lab_18_01`):** asegurar idéntica forma `(d_out, d_in)` y reconstruir $\Delta W_k = \frac{\alpha_k}{r_k} B_k A_k$ antes de operar en espacio de pesos (no mezclar `A`s y `B`s separados sin alinear factores porque $B_1 A_1 + B_2 A_2 \neq (B_1+B_2)(A_1+A_2)$!).
2. **TIES Step 1 — Trim:** para cada adaptador, poner en `0.0` los pesos con magnitud por debajo del percentil `(1 - density)` (ej. conservar solo top `20%` o `30%`).
3. **TIES Step 2 — Elect Sign:** sumar los vectores podados elemento a elemento y quedarse con $+1$ o $-1$ según la masa neta.
4. **TIES Step 3 — Disjoint Mean:** para cada coordenada $j$, promediar exclusivamente entre los adaptadores $k$ cuyo signo no nulo coincida con el signo electo, escalando por $\lambda$ final.

> **Estudiante IA Escéptico:** *"Espera: si Adaptador 1 tiene `A1, B1` de rango `8` y Adaptador 2 tiene `A2, B2` de rango `8`, ¿por qué no simplemente hacer `0.5*A1 + 0.5*A2` y `0.5*B1 + 0.5*B2` en vez de reconstruir el producto `BA` completo?"*
> **Profesor Senior:** *"¡Trampa algebraica fatal! $(B_1 + B_2)(A_1 + A_2)$ introduce términos cruzados absurdos $B_1 A_2 + B_2 A_1$ entre subespacios aleatorios distintos! Dos adaptadores LoRA tienen libertad de rotación en $r$: solo tienen sentido geométrico aditivo en el espacio completo $\Delta W_k = \frac{\alpha_k}{r_k} B_k A_k$ (o tras aplicar SVD truncado sobre la suma reconstruida si quieres volver a formato compacto)."*

---

## Slide 4 (Min 14–18) · 3 Casos Borde Silenciosos en Producción

| Caso borde | Síntoma silencioso | Solución en ingeniería |
| :--- | :--- | :--- |
| **Promediar `A`s y `B`s de LoRA por separado** | Términos cruzados $B_1 A_2$ destruyen ambos skills generando basura inmediata | Reconstruir siempre $\Delta W_k = \frac{\alpha}{r} B_k A_k$ en el espacio común (y SVD si se desea LoRA resultante) |
| **Olvidar reescalar `1/(1-p)` en DARE** | Reducir `90%` de pesos sin dividir por `(1 - 0.9) = 0.1` encoge el adaptador $10\times$ volviéndolo casi inerte | Multiplicar los sobrevivientes por `1.0 / (1.0 - drop_rate)` |
| **Dividir entre 0 en TIES cuando ninguna tarea vota en una coordenada** | NaNs en pesos neutrales donde ambos task vectors fueron podados a `0` | Dejar incremento `0.0` allí donde el conteo de votos concordantes sea `0` |

---

## Slide 5 (Min 18–20) · Reto Relámpago hacia el Código
En una coordenada específica después de *Trim*, 3 adaptadores tienen valores `[+0.8, +0.4, -0.3]`.
1. Con promedio lineal simple: `(0.8 + 0.4 - 0.3) / 3 = +0.30` (lastrado por el conflicto).
2. Con **TIES**: signo electo $\text{sgn}(0.8 + 0.4 - 0.3) = +1$; promedio **disjunto** de los concordantes `[+0.8, +0.4]`: **`+0.60`**!
3. Abre `lab_18_01_task_vectors_merge/starter.py` para implementar TIES, DARE y aritmética LoRA verificable.
