# Cápsula OpenMAIC (20 min): Lost in the Middle (Paper 01) y Selección Dinámica de Few-Shot

- **Curso:** CS-480 · **Semana 2 (`week_02_context_engineering`) · Sesión 3 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Ampliar la ventana a 16K o 100K tokens no elimina el sesgo posicional: Liu et al. (2023) demuestran una curva de exactitud en forma de `U` por primacy + recency bias (donde poner evidencia en el medio rinde peor que closed-book), por lo que debemos seleccionar dinámicamente ejemplos few-shot por similitud y presupuesto (`ps_068`), truncar `k` y reordenar los documentos hacia los extremos `[1, 3, ..., 4, 2]` (`ps_070`).*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_02_context_engineering/ps_068_select_dynamic_few_shot/starter.py` y `ps_070_position_context_lost_in_middle/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
Mito en producción ("Tengo ventana de 100K, mete todo"):
  Prompt = 25 ejemplos few-shot fijos + Top-30 docs RAG en orden [1, 2, ..., 30] + Query

Realidad empírica (Paper 01 · Liu et al., 2023 · 20 documentos ~4K tokens):
  Exactitud GPT-3.5-Turbo:
    Index  0 (inicio) : 75.8%  ✅  Primacy bias
    Index  9 (medio)  : 53.8%  💥  ¡PEOR que Closed-Book (56.1% sin ningún documento)!
    Index 19 (final)  : 63.2%  ✅  Recency bias
  Extended-context (16K / 100K):
    GPT-3.5-Turbo 16K : 75.7% -> 54.1% -> 63.1%  (¡idéntica caída!)
    Claude-1.3 100K   : 59.8% -> 57.0% -> 60.0%  (idéntica a 8K: 59.9% -> 56.8% -> 60.1%)
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar la **curva en `U`** (`75.8%` en Index 0 -> valle profundo en `53.8%` bajo la línea punteada `56.1% Closed-Book` -> `63.2%` en Index 19).
- Tachar `"Top-50 docs en orden descendente + todos los few-shot"` y escribir encima: **"Filtra Few-Shot por Similitud · Trunca `k` · Empuja Evidencia a los Extremos"**.

### Guion de Voz (Profesor IA)
> "Muchos equipos creen que si pagan un modelo de 16K o 100K tokens pueden volcar 30 documentos RAG y todos sus ejemplos few-shot sin preocuparse por el orden. El Paper 01 de Liu et al. (2023) probó lo contrario: con 20 documentos, `GPT-3.5-Turbo` cae de `75.8%` al inicio a `53.8%` en el medio, ¡rindiendo peor que responder sin documentos (`56.1%`)! Y los modelos `16K` y `100K` muestran exactamente la misma curva en `U`. Hoy aprendemos a seleccionar los ejemplos justos y colocar la evidencia donde el modelo realmente lee."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Primacy, Recency y Empaquetado Óptimo

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    A["Banco Few-Shot + Chunks RAG"] --> B["Selección Dinámica Similitud + Budget (ps_068)"]
    B --> C["Truncar Top-k (antes de saturar §5)"]
    C --> D["Reordenar Extremos: [1, 3, 5, ..., 4, 2] (ps_070)"]
    D --> E["Ventana: [Inicio Primacy] ... [Centro Ruido] ... [Final Recency + Query]"]
```

### Analogía Clave
- **Efecto de posición serial en psicología (Ebbinghaus / Murdock, §6.3 del Paper 01):**
  1. **Primacy + Recency Bias:** Igual que un humano recuerda los primeros y últimos ítems de una lista y olvida el centro, los LLMs grandes atienden con fuerza al **inicio** y al **final** del contexto y pierden precisión en el medio.
  2. **Saturación temprana (`§5`, Figura 11):** En *NaturalQuestions-Open*, pasar de `20` a `50` documentos solo mejora `~1.5%` en `GPT-3.5-Turbo` y `~1%` en `Claude-1.3`, mientras multiplica latencia y costo. **Truncar `k`** con buen ranking gana a la fuerza bruta.
  3. **Selección dinámica *few-shot* (`ps_068`):** En lugar de inyectar 20 ejemplos estáticos que inflan el centro, recuperas solo los `m` ejemplos más similares a la consulta actual dentro de un `token_budget` estricto.
  4. **Reordenamiento a extremos (`ps_070`):** Dado un ranking `[d1, d2, d3, d4, d5, d6]` ordenado por relevancia descendente, colocas los mejores en los bordes: `[d1, d3, d5, d6, d4, d2]`.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Mecánica Paso a Paso y Debate

### Visual Comparativo en Pizarra
```text
1) Selección Dinámica Few-Shot (ps_068, budget=240t, max_examples=3, min_sim=0.50):
   Query: "Convierte HTTP 429 en backoff exponencial"
   Candidatos: E1(sim=0.93, 110t) | E2(sim=0.89, 100t) | E3(sim=0.82, 220t) | E4(sim=0.35, 80t)
   Paso 1: Filtrar sim >= 0.50 (cae E4) y ordenar descendente -> [E1, E2, E3]
   Paso 2: Empacar con budget=240t -> toma E1 (110t), toma E2 (110+100=210t), salta E3 (210+220>240)
   Resultado: [E1, E2] (210t <= 240t) ✅  sin diluir el prompt con ruido!

2) Reordenamiento Anti-"Lost in the Middle" (ps_070):
   Input rankeado (mejor -> peor): [d1, d2, d3, d4, d5, d6]
   Pares   (idx 0, 2, 4) a izquierda en orden ascendente:  [d1, d3, d5]
   Impares (idx 1, 3, 5) a derecha en orden invertido:     [d6, d4, d2]
   Salida final: [d1, d3, d5, d6, d4, d2]
     └─ Posición 0 (Primacy): d1 (#1)  |  Centro: d5, d6 (peores)  |  Posición -1 (Recency): d2 (#2) ✅
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Sofía) pregunta:** *"Profe, ¿pero la autoatención de un Transformer no conecta cada token con todos los demás directamente? ¿Por qué existe una curva en `U` en `GPT-3.5-16K` y `Claude-1.3-100K`? Además, el Paper 01 habla de `query-aware contextualization`: ¿no basta poner la pregunta antes y después de los documentos sin reordenar nada?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué Self-Attention igual exhibe sesgo posicional (Paper 01 §4 y Apéndices D/E):** Aunque la matriz de atención alcance toda la ventana, la arquitectura **decoder-only** es causal (solo atiende hacia atrás), el fine-tuning instruccional refuerza el peso del inicio (*primacy*) y el modelado autoregresivo refuerza los tokens cercanos (*recency*). Incluso `GPT-4` muestra la curva en `U` (Figura 15), y en *Llama-2* (`Figura 16`) los modelos `7B` son puramente *recency-biased* mientras que a escala `13B` y `70B` emerge la curva en `U` completa.
  2. **Por qué `query-aware contextualization` sola no basta (§4.2, Figura 9):** Repetir la pregunta antes y después de los datos logra precisión casi perfecta en el test sintético de pares *key-value* (donde `GPT-3.5-Turbo 16K` con `300` pares KV saltaba de `45.6%` worst-case a `~100%`), pero en **Multi-Document QA real apenas altera la curva en `U`** (mejora levemente el Index 0 y empeora ligeramente otras posiciones). Para razonamiento complejo sigue siendo obligatorio **truncar `k`** y **colocar los documentos clave en los extremos**.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Listas pequeñas o impares al reordenar extremos (`ps_070`)** | `docs = []`, `docs = [d1]`, `docs = [d1, d2]`, o `docs = [d1, d2, d3]` | Con `0, 1 o 2` docs el orden `[d1, d2]` ya tiene el #1 al inicio y #2 al final sin duplicar elementos. Con `n=3` (`[d1, d2, d3]`), `d1` queda al inicio, `d3` en el medio y `d2` al final (`[d1, d3, d2]`). Jamás mutar la lista original ni perder ítems tras truncar a `top_k`. |
| **2. Ejemplo top-2 gigante que bloquea al #3 en few-shot (`ps_068`)** | `budget=200t`, `E1(0.95, 100t)`, `E2(0.91, 180t)`, `E3(0.85, 80t)` | Si te detienes con `break` al fallar `E2`, desperdicias `100` tokens útiles. Debes evaluar candidatos en orden de similitud saltando el que excede el remanente (`continue`) para incluir `E3` (`100 + 80 = 180t <= 200t`), deduplicando además ejemplos repetidos y filtrando bajo `min_score`. |
| **3. Poner el `top-1` de few-shot o RAG en el valle medio (`ps_068` / `ps_070`)** | 12 documentos RAG o 8 ejemplos few-shot donde la pieza decisiva queda en posición 5–7 mientras que los distractores copan los bordes | Garantizar que tras truncar ruido (`k` acotado), el `#1` y `#2` ocupen posiciones de máximo *primacy* o *recency* (`[1, 3, ..., 4, 2]`), y en few-shot el ejemplo más relevante quede cerca de la consulta final (*recency*) sin empujar la evidencia principal al centro muerto. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Tu pipeline RAG recupera `20` chunks (~4,000 tokens) para `GPT-3.5-Turbo`, y además tienes un banco de ejemplos few-shot con presupuesto `300` tokens.
1. El documento que contiene la respuesta exacta quedó en el puesto **#2** del retriever original, y tu prompt actual pasa `[d1, d2, ..., d20]` (o peor, un sistema dejó la respuesta en Index `9` de `20`).
2. Para `ps_070`, aplicas truncamiento `top_k=5` sobre `[d1, d2, d3, d4, d5]` y reordenamiento de extremos `[1, 3, ..., 4, 2]`.

Según el Paper 01 (Liu et al., 2023) y el algoritmo de extremos, ¿qué afirmación es correcta?

- **A)** En `GPT-3.5-Turbo` (20 docs), Index `9` rinde `53.8%` (peor que el `56.1%` *closed-book*), y `GPT-3.5-Turbo (16K)` evita por completo esa caída; el reordenamiento `top_k=5` da `[d5, d4, d3, d2, d1]`
- **B)** En `GPT-3.5-Turbo` (20 docs), Index `9` cae a `53.8%` (por debajo de `56.1%` *closed-book*) y el modelo `16K` sufre casi la misma caída (`54.1%`); tras truncar a `5` y reordenar extremos obtienes `[d1, d3, d5, d4, d2]` con `#1` al inicio y `#2` al final
- **C)** Repetir la pregunta antes y después de los 20 documentos elimina por completo la curva en `U` en Multi-Document QA
- **D)** Pasar `50` documentos en vez de `20` aumenta la exactitud del lector en más de `25%` gracias a la mayor cobertura del retriever

*(Respuesta correcta: **B**. Abre ahora `week_02_context_engineering/ps_068_select_dynamic_few_shot/starter.py` y luego `week_02_context_engineering/ps_070_position_context_lost_in_middle/starter.py` para implementar ambos en Python).*
