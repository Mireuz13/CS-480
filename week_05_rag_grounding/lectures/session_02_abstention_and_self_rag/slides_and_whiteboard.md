# Cápsula OpenMAIC (20 min): Abstención Calibrada y Gating Adaptativo (Paper 03: Self-RAG)

- **Curso:** CS-480 · **Semana 5 (`week_05_rag_grounding`) · Sesión 2 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Recuperar un Top-$K$ fijo en toda consulta daña la versatilidad del LLM e inyecta distractores; Self-RAG (Paper 03: Asai et al., 2023) introduce gating adaptativo con tokens de reflexión (`Retrieve`, `ISREL`, `ISSUP`, `ISUSE`) para buscar solo bajo demanda y activar abstención calibrada cuando la evidencia es irrelevante o insuficiente.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_05_rag_grounding/ps_080_adaptive_retrieval_gating/starter.py` y `ps_026_admit_unknown_abstention/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
RAG ingenuo ("Siempre recupera K=5 y siempre responde"):
  1) Query creativa: "Escribe un ensayo de tus mejores vacaciones"
     ──► Busca 5 chunks en Wikipedia sobre hoteles 💥 Destruye fluidez y quema latencia!
  2) Query con entidad vecina: "¿Edad mínima para Cámara de Representantes en EE.UU.?"
     ──► Retriever trae chunk sobre el Senado ("30 años") -> ISREL = irrelevant 💥 Responde "30"!
  3) Query sin cobertura en base privada: "¿Política de reembolso en criptomonedas?"
     ──► Chunks hablan de tarjeta de crédito -> ISSUP = no support 💥 Inventa "14 días" de pesos!
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Tachar `"Always Retrieve Top-K"` y dibujar dos aduanas en serie: **Puerta 1: `Retrieve {yes, no, continue}`** y **Puerta 2: `Crítica {ISREL, ISSUP, ISUSE} -> Abstención si no hay soporte`**.
- Anotar el hallazgo de **Paper 03 (Tabla 3a, PopQA 50k)**: forzar `Retrieve top 1` ciego desploma la exactitud de **`43.6%` a `24.7%`**.

### Guion de Voz (Profesor IA)
> "Muchos equipos creen que un sistema RAG debe disparar el retriever en absolutamente cada mensaje del usuario y obligar al modelo a contestar siempre. El Paper 03, Self-RAG de Asai et al. (2023), demostró por qué ese patrón rompe la versatilidad y la precisión: inyecta ruido en tareas creativas o de razonamiento puro, y cuando los pasajes recuperados son irrelevantes, un modelo sin autocrítica igual alucina con seguridad. Hoy traducimos los tokens de reflexión de Self-RAG en un gate adaptativo (`ps_080`) y una abstención calibrada (`ps_026`)."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Tokens de Reflexión y Tree-Decoding (Paper 03)

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart TD
    X["Prompt x + y_prev"] --> R{"Gate Retrieve: p(Yes)/(p(Yes)+p(No)) > delta?"}
    R -->|"no (creativo, math, chat)"| DIR["Generar segmento y_t directo + ISUSE"]
    R -->|"continue"| PREV["Seguir usando pasaje previo d"]
    R -->|"yes (necesita hechos)"| RET["Retriever R: Top-K pasajes d1..dk"]
    RET --> PAR["Evaluar en paralelo por cada pasaje d"]
    PAR --> REL{"ISREL: relevant vs irrelevant"}
    REL -->|"Todos irrelevant"| ABS["Abstencion Calibrada (ps_026)"]
    REL -->|"relevant"| GEN["Generar candidato y_t + ISSUP + ISUSE"]
    GEN --> DEC["Tree-Decoding / Hard Filter (f = p + sum w_G * s_G)"]
    DEC -->|"ISSUP == no support"| ABS
    DEC -->|"ISSUP supported"| EMIT["Emitir segmento verificado"]
```

### Analogía Clave y Mecánica Exacta de Paper 03 (Asai et al., 2023)
- **Médico con lista de chequeo quirúrgica vs. buscador compulsivo:**
  1. **Los 4 tokens de reflexión (Tabla 1 Paper 03):**
     - `Retrieve ∈ {yes, no, continue}`: decide si buscar evidencia nueva (`yes`), prescindir de búsqueda (`no`, ej. historia corta o área de círculo), o seguir extrayendo segmentos del pasaje ya abierto (`continue`, bio de Ronaldinho, Tabla 6).
     - `ISREL ∈ {relevant, irrelevant}`: juzga si el pasaje $d$ aporta información útil para $x$.
     - `ISSUP ∈ {fully supported, partially supported, no support}` (incluye contradicción): mide si la evidencia $d$ respalda todo reclamo verificable de $y_t$.
     - `ISUSE ∈ {5, 4, 3, 2, 1}`: evalúa la utilidad percibida global de la respuesta para $x$.
  2. **Thresholding adaptativo y Tree-Decoding (§3.3 y Apéndice A.3):** Se dispara recuperación si $\frac{p(\text{Retrieve}=\text{yes})}{p(\text{Retrieve}=\text{yes}) + p(\text{Retrieve}=\text{no})} > \delta$ (por defecto $\delta = 0.2$, o $\delta = 0$ cuando las citas son obligatorias como en ALCE). En inferencia, el *beam search* por segmento rankea candidatos con $f(y_t, d, \text{Critique}) = p(y_t \mid x, d, y_{<t}) + \sum_G w_G s_t^G$ (pesos por defecto `1.0, 1.0, 0.5`) o aplica **restricciones duras** filtrando `irrelevant` y `no support`.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Traza de Gating + Abstención y Debate

### Visual Comparativo en Pizarra
```text
Traza con delta = 0.20 (ps_080 + ps_026):
  1) x = "Calcula el área de un círculo de radio 4"
     p(Retrieve=yes)=0.04 <= 0.20 ──► Retrieve=no -> Responde directo "50.27" (0 llamadas DB) ✅

  2) x = "¿Cuándo salió la temporada 7 de The Walking Dead?"
     p(Retrieve=yes)=0.96 > 0.20  ──► Retrieve=yes -> d1 ("23 oct 2016")
     ISREL=relevant | ISSUP=fully supported | ISUSE=5 ──► Responde con cita ✅

  3) x = "Edad mínima para Cámara de Representantes en EE.UU." (Tabla 10 Paper 03)
     p(Retrieve=yes)=0.93 > 0.20  ──► Retrieve=yes -> d1 habla solo del Senado (30 años)
     ISREL=irrelevant | candidato sin soporte (ISSUP=no support) ──► ABSTENCIÓN CALIBRADA ✅
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Mateo) pregunta:** *"Profe, si `Retrieve=yes` trajo documentos irrelevantes, ¿por qué abstenerse si el LLM seguramente ya memorizó en preentrenamiento la respuesta correcta? ¡Y por qué no subir el umbral $\delta$ a `0.85` para casi nunca pagar consultas al índice vectorial?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué abstenerse ante `ISREL=irrelevant` o `ISSUP=no support` (`ps_026`):** Cuando el gate clasificó la consulta como dependiente de evidencia (`Retrieve=yes`), dejar que el modelo recurra a sus pesos paramétricos rompe toda garantía de grounding: en la Tabla C.1 del Paper 03, `Alpaca 30B` y `Llama2-chat 13B` sacaron `20%` y `18%` de respuestas fuera de los pasajes (vs. solo `2%` en Self-RAG), y en entornos corporativos privados esa memoria paramétrica produce alucinaciones indistinguibles. Si necesitabas evidencia y falló, **abstenerse es obligatorio**.
  2. **La trampa de subir $\delta$ demasiado (Figura 3c de Paper 03):** Al aumentar $\delta$ baja el costo de recuperación, pero en consultas de entidades raras (*PopQA*, menos de 100 vistas/mes en Wikipedia) la exactitud se desploma drásticamente; debes calibrar $\delta$ según el riesgo del dominio (bajo en soporte factual, $\delta = 0$ si citas son obligatorias).

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Confundir `Retrieve == no` con abstención (sobre-abstención)** | `"Traduce este texto ya pegado al inglés"` o `"Calcula 18 * 4"` | `Retrieve == no` significa *no hace falta buscar afuera*, **no** significa rechazar la tarea. El sistema responde directo usando el prompt/razonamiento; solo se abstiene si `Retrieve == yes` y la evidencia falla (`ps_026`). |
| **2. Entidad adyacente engañando a `ISREL` (Tabla 10 Paper 03)** | Query: `"Edad para House of Representatives"` · Pasaje: `"La Constitución exige 30 años para el U.S. Senate..."` | Alto traslape léxico (*U.S., age, Constitution*), pero responde sobre otra entidad. El filtro `ISREL` debe exigir coincidencia de la entidad/restricción consultada y marcar `irrelevant`, disparando abstención o re-búsqueda. |
| **3. Aceptar `partially supported` bajo filtro duro (Tabla 6 Paper 03)** | Pasaje dice `"Sergei Bodrov es director ruso"`; modelo genera `"es director ruso y nació en Moscú"` | La primera cláusula es cierta y la segunda es inventada (`partially supported` / `Contradictory` en Tabla 7). Sin umbral estricto que exija `fully supported` o pode cláusulas huérfanas, cuelas mentiras envueltas en medias verdades. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Configuras tu motor inspirado en Self-RAG con umbral $\delta = 0.25$ y restricción dura (`rechazar ISREL=irrelevant o ISSUP=no support`):
- **Consulta 1:** `"Escribe un haiku sobre la lluvia"` con $p(\text{Retrieve}=\text{yes})=0.05$, $p(\text{Retrieve}=\text{no})=0.95$.
- **Consulta 2:** `"¿Cuál es el límite de reintentos del servicio Billing?"` con $p(\text{Retrieve}=\text{yes})=0.90$, $p(\text{Retrieve}=\text{no})=0.10$, y los 3 pasajes recuperados tratan solo sobre el servicio `Auth` (`ISREL=irrelevant`).

¿Qué debe ocurrir exactamente en cada consulta?

- **A)** Consulta 1 recupera 5 documentos de poesía y Consulta 2 responde el límite promedio de servicios (`3`) usando pesos del LLM
- **B)** Consulta 1 se abstiene porque `p(yes) <= 0.25`, y Consulta 2 responde usando `Auth` como aproximación
- **C)** Consulta 1 activa `Retrieve=no` y genera el haiku directamente sin consultar el índice; Consulta 2 activa `Retrieve=yes` (`0.90 > 0.25`), detecta `ISREL=irrelevant` en todos los pasajes y ejecuta abstención calibrada
- **D)** Consulta 1 dispara `Retrieve=continue` y Consulta 2 sube $\delta$ automáticamente a `0.95` para evitar abstenerse

*(Respuesta correcta: **C**. Abre ahora `week_05_rag_grounding/ps_080_adaptive_retrieval_gating/starter.py` y `week_05_rag_grounding/ps_026_admit_unknown_abstention/starter.py` en Antigravity o VS Code).*
