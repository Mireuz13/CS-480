# Sesión 01 — Self-Consistency, Normalización y Batching de Votos

> **Duración:** 20 minutos · **Ejercicios asociados:** `ps_015_self_consistency_majority_vote`, `ps_115_vote_on_answer_not_reasoning`, `ps_094_batch_into_single_model_call`  
> **Paper base:** *Self-Consistency Improves Chain of Thought Reasoning in Language Models* (Wang et al., ICLR 2023)

---

## Slide 1 (Min 0–2) · Qué explota en producción
Un agente financiero genera 5 trazas de Chain-of-Thought (*greedy* vs *sampled*) para calcular una penalidad contractual. El pipeline elige la traza de **mayor probabilidad conjunta** (*argmax logprob*) o vota sobre strings crudos sin normalizar.

- **Síntoma:** Un razonamiento corto y con cálculo aritmético errado gana por tener menos tokens (penalización multiplicativa de longitud en $\prod P$), o `"$1,250.00"` y `"1250"` se cuentan como votos distintos y pierde la respuesta correcta `2` a `1` frente a un distractor `"1300"` repetido 2 veces.
- **Impacto real en Wang et al. (Table 1, GSM8K):**
  - *Greedy decode:* `56.5%`
  - *Unweighted sum (probabilidad sin normalizar):* cae a `59.9%` / *weighted avg:* `56.3%`
  - *Majority vote (sin pesos) tras marginar razonamientos:* **`74.4%`** (`+17.9%` sobre greedy; SVAMP `+11.0%`, AQuA `+12.2%`, StrategyQA `+6.4%`, ARC-c `+3.9%`).

---

## Slide 2 (Min 2–8) · Modelo mental visual: Marginar el razonamiento

```mermaid
flowchart LR
    Q["Prompt x + CoT"] --> R1["Ruta CoT r1 -> a = '1,250.00'"]
    Q --> R2["Ruta CoT r2 -> a = '$1250'"]
    Q --> R3["Ruta CoT r3 -> a = '1300'"]
    Q --> R4["Ruta CoT r4 -> a = '1250.0'"]
    Q --> R5["Ruta CoT r5 -> a = '1300'"]
    R1 & R2 & R4 --> N1["Normalizador canonico: '1250' (3 votos)"]
    R3 & R5 --> N2["Normalizador canonico: '1300' (2 votos)"]
    N1 --> WIN["Mayoría: 1250"]
```

No buscamos *un* camino de razonamiento perfecto; tratamos los caminos $(r_i)$ como **variables latentes que se marginan** sumando sobre la respuesta final canónica $a_i$:
$$
\hat{a} = \arg\max_{a} \sum_{i=1}^{m} \mathbf{1}(\text{canon}(a_i) = a)
$$
Cuando ponderamos por probabilidad, la **Ecuación 1** del paper exige normalizar por la longitud $K_i$ de tokens:
$$
P_{\text{norm}}(r_i, a_i \mid x) = \exp\!\left(\frac{1}{K_i}\sum_{k=1}^{K_i}\log P(t_{i,k} \mid x, t_{i,<k})\right)
$$

---

## Slide 3 (Min 8–14) · Mecánica paso a paso + Intervención Escéptica
1. **Generar $m$ candidatos diversos:** muestrear con temperatura ($T \in [0.5, 0.7]$) para explorar rutas distintas.
2. **Extraer + Canonicalizar (`ps_115`):** separar `reasoning` de `final_answer`, limpiar unidades, comas de miles, signos `$` y `.00` redundantes, devolviendo un string o entero canónico.
3. **Votar sobre la respuesta canónica (`ps_015`):** contar frecuencia (o suma normalizada por longitud según Ec. 1), con desempate determinista (e.g. primer observado o mayor score normalizado).
4. **Comprimir en 1 sola llamada cuando el costo importa (`ps_094`):** en tareas cortas o estructuradas, pedir $k$ candidatos independientes o lote de clasificaciones en un único payload JSON reduce latencia y overhead de prefijo compartido ($1\times$ llamada en vez de $k\times$).

> **Estudiante IA Escéptico:** *"¿No es un desperdicio pagar 5x tokens cuando el modelo ya sabe la respuesta a la primera? Además, si el modelo comete el mismo sesgo sistemático, ¿votar no amplifica el error?"*
> **Profesor Senior:** *"Excelente punto: en `ARC-c` la ganancia es moderada (`+3.9%`) porque los hechos estáticos no admiten múltiples caminos válidos. Self-Consistency brilla cuando hay múltiples rutas de verificación (código, aritmética, lógica). Y para el costo: en `ps_094` ves exactamente cómo pasar de 5 llamadas secuenciales a 1 llamada batched sin perder estructura."*

---

## Slide 4 (Min 14–18) · 3 Casos Borde Silenciosos en Producción

| Caso borde | Síntoma silencioso | Solución en ingeniería |
| :--- | :--- | :--- |
| **Votar por texto completo sin canonicalizar** | `"$1,200"`, `"1200.0"` y `"1200 USD"` fragmentan 3 votos a favor de un error `"900"` repetido 2 veces | Canonicalización determinista antes de contar (`Decimal`, whitespace, casing, unidades) |
| **Empates sin política determinista** | `Counter.most_common()` depende del orden de inserción aleatorio en concurrencia | Desempate explícito: orden alfabético, menor longitud o mayor $\exp(\frac{1}{K}\sum \log P)$ |
| **Probabilidad conjunta sin normalizar longitud** | Una respuesta errónea de 5 tokens vence a una deducción correcta de 80 tokens (GSM8K cae de `74.1%` a `59.9%`) | Voto por mayoría simple o normalizado por $1/K_i$ (Ec. 1 de Wang et al.) |

---

## Slide 5 (Min 18–20) · Reto Relámpago hacia el Código
Tienes tres salidas del agente de facturación:
- Ruta A (22 tokens, logprob total `-11.0`): `"Total: $1,250.00"`
- Ruta B (40 tokens, logprob total `-20.0`): `"Total: 1250"`
- Ruta C (6 tokens, logprob total `-4.8`): `"Total: 1100"`

1. ¿Cuál gana con **probabilidad sin normalizar**? (Ruta C, `-4.8` > `-11.0`).
2. ¿Cuál gana con **voto mayoritario tras normalización canónica**? (`"1250"`, 2 votos vs 1).
3. Abre `ps_015_self_consistency_majority_vote/starter.py`, `ps_115_vote_on_answer_not_reasoning/starter.py` y `ps_094_batch_into_single_model_call/starter.py` para implementar estas tres piezas.
