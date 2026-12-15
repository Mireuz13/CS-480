# Cápsula OpenMAIC (20 min): Context Packing (Knapsack 0/1), Fuzzy Diff (LCS) y Bandits/MCTS

- **Curso:** CS-480 · **Módulo 0B (`week_00b_algorithms_dsa`) · Sesión 4 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Bajo presupuesto y ruido real, un agente en producción empaqueta su contexto óptimo con DP Knapsack 0/1 (donde greedy falla), aplica parches tolerantes a drift con LCS/Levenshtein, protege APIs con Token Bucket (`lazy refill`) y Sliding Window Log, y equilibra exploración vs explotación con UCB1 y MCTS.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_00b_algorithms_dsa/alg_09_dynamic_programming_knapsack/starter.py` .. `alg_12_mcts_bandits_basics/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En tu demo (5 docs pequeños, código sin cambios, 1 req/min, 1 solo LLM):
  ordenar por ratio + str.replace() + ventana reloj fija  ──► todo OK ✅

En producción (presupuesto de tokens + equipo editando + picos + multi-modelo):
  1) Context Packing greedy (score/tokens) ──► 💥 Desperdicia tokens clave (60 pts vs 90 pts)
  2) str.replace() estricto en coding agent──► 💥 Falla o parchea mal ante 1 espacio de drift
  3) Ventana fija de minuto (10:00..10:01) ──► 💥 100 reqs a :59 + 100 a :01 = 200 en 2 s (HTTP 429)
  4) Router 100% greedy sin UCB1/MCTS    ──► 💥 Descarta un modelo sano tras 1 timeout inicial
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar **4 cuadrantes de supervivencia en producción**:
  1. `Context Packing` (**DP 0/1** vs hueco del greedy)
  2. `Fuzzy Diff` (**LCS / Levenshtein** vs `str.replace`)
  3. `Rate Limiter` (**Token Bucket + Sliding Log** vs pico de frontera)
  4. `Decisión bajo Incertidumbre` (**UCB1 / MCTS** vs puro greedy)

### Guion de Voz (Profesor IA)
> "En la frontera real de un agente, todo compite por recursos finitos: tu ventana de contexto cuesta dinero y no admite medios documentos; el código que el agente edita cambia mientras razona; los proveedores LLM te bloquean por ráfagas en fronteras de minuto; y elegir entre modelos o acciones requiere explorar opciones nuevas sin quemar presupuesto en las malas. Hoy conectamos cuatro algoritmos clásicos con esos cuatro problemas diarios."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Cuatro Motores de Decisión bajo Restricciones

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    C["Docs + Budget B"] -->|"DP Mochila 0/1"| P["Subconjunto Máxima Relevancia"]
    F["Archivo + Patch con Drift"] -->|"LCS / Levenshtein"| D["Match Único Seguro"]
    R["Tráfico RPM / TPM"] -->|"Token Bucket / Sliding Log"| A["Allow o Retry-After"]
    M["Acciones / Modelos"] -->|"UCB1 + MCTS 4 Fases"| B["Balance Explore / Exploit"]
```

### Analogía Clave
- **Maleta indivisible + Escáner de ADN + Tinaco vs Libro de visitas + Catador curioso:**
  1. **Mochila 0/1 con Programación Dinámica (*Context Packing*):** Un chunk es indivisible (no metes 0.4 de un párrafo). La tabla DP guarda el valor máximo para cada presupuesto entero `0..B` combinando subproblemas sin dejar huecos desperdiciados.
  2. **LCS y Distancia de Levenshtein (*Fuzzy Diff*):** Como alinear dos cadenas de ADN con mutaciones menores: LCS halla las líneas intactas en orden y Levenshtein cuenta inserciones, borrados y sustituciones para ubicar el bloque correcto aunque haya *drift* de espacios o comentarios.
  3. **Token Bucket vs Sliding Window Log (*Rate Limiting*):** El *Token Bucket* es un tinaco con tope `capacity` que gotea a tasa `refill_rate` (permite ráfagas controladas sin hilos extra gracias a la recarga perezosa). El *Sliding Window Log* anota cada timestamp y purga `ts <= now - window` (exactitud estricta sin doble ráfaga en cambio de minuto).
  4. **Multi-Armed Bandits (UCB1) y MCTS:** UCB1 suma `media_recompensa + c * sqrt(ln(N) / n_i)`: explota lo bueno y da un bono optimista a lo poco probado. MCTS escala esa idea a decisiones secuenciales en 4 fases: *Selection (UCB1) -> Expansion -> Simulation -> Backpropagation*.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Mecánica Paso a Paso y Debate

### Visual Comparativo en Pizarra
```text
1) Por qué Greedy (ratio valor/tokens) falla en Budget = 10:
   A(tok=6, val=60 -> ratio=10.0) | B(tok=5, val=45 -> 9.0) | C(tok=5, val=45 -> 9.0)
   Greedy toma A (sobran 4 tok -> nada cabe) = 60 pts ❌
   DP 0/1 (bucle w en REVERSA: B..cost): dp[w] = max(dp[w], dp[w-tok] + val) -> B+C = 90 pts ✅

2) Token Bucket Lazy Refill (cero threads, reloj time.monotonic()):
   tokens = min(cap, tokens + (now - last_ts) * rate)
   if tokens >= cost: tokens -= cost; allow = True
   else: retry_after = (cost - tokens) / rate

3) UCB1 (N jugadas totales, brazo i jugado n_i veces):
   si n_i == 0: prioridad infinita (probar primero!)   |   si n_i > 0: x_bar_i + c * sqrt(ln(N)/n_i)
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Mateo) pregunta:** *"Profe, ¿para qué programar DP en Knapsack 0/1 si ordenar los chunks por `score / tokens` es más rápido y casi siempre acierta? ¡Y para el Token Bucket, no tengo que correr un hilo en background que agregue tokens cada segundo?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Contraejemplo del Greedy:** Señala en pizarra `A(6,60), B(5,45), C(5,45)` con `Budget=10`: greedy pierde el **33% del valor** por un hueco de 4 tokens. El algoritmo greedy solo es óptimo en mochila *fraccionaria* (si pudieras partir chunks); en *Context Packing* discreto de RAG necesitas DP 0/1 (y reconstruir qué IDs entraron).
  2. **Refutación al hilo en background:** Si tienes 50,000 usuarios, 50,000 timers/threads paralelos matarían el servidor por contención de locks. Con **recarga perezosa (*lazy refill*)**, multiplicas `(now - last_ts) * refill_rate` justo cuando llega una petición usando `time.monotonic()`: cuesta `O(1)` de CPU y cero hilos.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Bucle creciente en DP 1D (Knapsack 0/1)** | `for w in range(cost, B + 1): dp[w] = max(...)` | Recorrer `w` de izquierda a derecha permite tomar el **mismo chunk varias veces** (Mochila Ilimitada), duplicando documentos en el prompt. En DP 1D para 0/1 debes iterar **en reversa** `range(B, cost - 1, -1)` (o usar matriz 2D para reconstruir la selección). |
| **2. Ambigüedad en Fuzzy Diff + Reloj no monotónico** | Bloque corto `return None` repetido 3 veces con *drift*, o `time.time()` retrocediendo por NTP en el Rate Limiter | En *Fuzzy Diff*, aplicar un parche si hay empates de mejor similitud o score por debajo del umbral corrompe otra función en silencio: exige **ganador único** sobre el umbral o lanza error de parche ambiguo. En Rate Limiting usa `time.monotonic()` para evitar `(now - last_ts) < 0`. |
| **3. `n_i == 0` en UCB1 y signo en Backpropagation de MCTS** | Calcular `sqrt(log(N) / n_i)` con brazo nunca probado (`n_i = 0`), o no actualizar `visits` en ancestros | Dividir entre `n_i = 0` lanza `ZeroDivisionError` (y `log(0)` falla). Todo brazo/nodo con `visits == 0` debe recibir prioridad infinita (`+inf`) antes de UCB1; y en MCTS debes propagar `visits += 1` y `value += reward` desde la hoja hasta la raíz (alternando signo en juegos de 2 jugadores). |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Evalúas dos componentes justo antes de abrir el IDE:

```python
# 1) Context Packing con Budget = 8 tokens:
#    D1: (tokens=5, val=50) | D2: (tokens=4, val=36) | D3: (tokens=4, val=36)

# 2) TokenBucket(capacity=10, refill_rate=2.0 tok/s), lleno en t=0.0:
#    t=0.0 -> consume(cost=8)   # ✅ pasan 8, quedan 2.0
#    t=1.0 -> consume(cost=5)   # ¿pasa o rebota? ¿cuál es retry_after?
```

¿Qué valor logra **DP Knapsack 0/1** vs Greedy, y qué devuelve `consume(cost=5)` en `t=1.0`?

- **A)** DP logra `50` igual que Greedy; `consume(5)` pasa porque se recargaron `10` tokens
- **B)** DP logra **`72`** (`D2 + D3`) frente a `50` del Greedy; `consume(5)` **rebota** (solo hay `4.0` tokens) con `retry_after = 0.5 s`
- **C)** DP logra `86` (`D1 + D2`); `consume(5)` rebota con `retry_after = 2.5 s`
- **D)** DP logra `72`; `consume(5)` pasa dejando deuda negativa de `-1.0` tokens

*(Respuesta correcta: **B**. Abre ahora `week_00b_algorithms_dsa/alg_09_dynamic_programming_knapsack/starter.py`, y continúa con `alg_10_lcs_and_fuzzy_diff/starter.py`, `alg_11_token_bucket_rate_limiter/starter.py` y `alg_12_mcts_bandits_basics/starter.py`).*
