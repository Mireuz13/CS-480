# Cápsula 1 (20 min) — Sinergia Razonamiento-Acción (Paper 04: ReAct) y Bucle Nativo

- **Semana:** 9 · `week_09_agent_loop`
- **Laboratorios:** `ps_010_build_tool_calling_agent_loop`, `ps_113_plain_text_react_loop`
- **Paper Integrado:** Paper 04 — *ReAct: Synergizing Reasoning and Acting in Language Models* (Yao et al., ICLR 2023)
- **Duración total:** 20 minutos exactos (Diseño Anti-TDAH `20 / 35 / 15`)

---

## Slide 1 · Min 00:00 – 02:00 · Gancho Real: Por qué CoT Alucina y Act-Only Se Pierde en Círculos

```text
Paper 04 (Figura 1 — HotpotQA & ALFWorld):
  1) Chain-of-Thought puro (Reason-Only):
     El modelo razona en una "caja negra estática" sin tocar el mundo externo!
     💥 Alucina hechos (ej. inventa un parámetro de API o fecha en HotpotQA/FEVER) y propaga el error!

  2) Act-Only (Tool calls sin Thought intermedio):
     En ALFWorld, entra al gabinete 1, luego 2, luego encimera... ¡olvida la submeta actual y repite acciones! 💥

  3) Parser ingenuo de ReAct texto plano (ps_113):
     Modelo emite:
       Thought: Buscaré el puerto Redis.
       Action: search[redis port]
       Observation: El puerto inventado es 9999.   💥 ¡EL LLM ALUCINÓ SU PROPIA OBSERVACIÓN!
```

**Hoy aprendemos:** Implementar tanto el **bucle nativo de *tool calling* (`ps_010`)** como el **bucle ReAct en texto plano (`ps_113`)** cortando en `STOP = Observation:` para que jamás tragues observaciones falsificadas por el modelo.

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: El Espacio Aumentado $\hat{\mathcal{A}} = \mathcal{A} \cup \mathcal{L}$

```mermaid
flowchart LR
    OBS["Observación real del entorno o_t"] --> CTX["Contexto c_t = (o_1, a_1, ..., o_t)"]
    CTX --> THINK["Thought a_hat_t ∈ L (razona sin tocar entorno: c_{t+1} = (c_t, a_hat_t))"]
    THINK --> ACT{"Action a_t ∈ A"}
    ACT -- "Tool Call / Search" --> STOP["Stop generation antes de 'Observation:'"]
    STOP --> ENV["Ejecutor real de herramienta"] --> OBS
    ACT -- "Finish[respuesta]" --> END["Salida final al usuario"]
```

**Analogía de Sistemas:** En ReAct (Paper 04 §2), el espacio de acciones se expande a $\hat{\mathcal{A}} = \mathcal{A} \cup \mathcal{L}$: los **pensamientos (`Thought`)** viven en el espacio del lenguaje $\mathcal{L}$, no alteran el mundo ni producen observación externa (`c_{t+1} = (c_t, \hat{a}_t)`), pero funcionan como un **bloc de notas en RAM** para descomponer metas, extraer datos clave de $o_t$ y ajustar el plan tras excepciones — combinando **razonar para actuar** y **actuar para razonar** (+34% éxito en ALFWorld y +10% en WebShop frente a métodos con $10^3\text{–}10^5$ ejemplos!).

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Bucle Nativo vs. Texto Plano y Debate con Sofía

### Visual Comparativo en Pizarra
```text
1) Bucle Tool-Calling Nativo (ps_010):
   Iteración t:
     messages.append({"role": "assistant", "content": ..., "tool_calls": [tc1, tc2]})
     Para cada tc -> outcome = executor(tc)  (si falla -> error JSON, nunca crash!)
     messages.append({"role": "tool", "tool_call_id": tc.id, "content": outcome_json})
   Para si: no hay tool_calls (respuesta final) O step >= max_steps!

2) Bucle ReAct Texto Plano (ps_113):
   Regex + Truncado Anti-Falsificación:
     - Si el LLM escribió después de "Action: ...": "\nObservation: ...", CORTAR ahí antes de parsear!
     - Ejecutar la acción real e inyectar NUESTRA "Observation: <resultado_real>\n" al transcript!
     - Detectar ciclo si emite idéntico (Action, Input) sin nueva observación o alcanza `max_steps`!
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Sofía) pregunta:** *"Profe, hoy los APIs modernos ya soportan `tool_calls` nativos en JSON (`ps_010`). ¿Para qué molestarnos estudiando el parser ReAct de texto plano (`ps_113`)? ¡Y además, en Paper 04 si ReAct ya usa búsqueda externa, por qué mencionan `ReAct + CoT` como el ganador en HotpotQA?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué aprender ambos (`ps_010` y `ps_113`):** En modelos open-weights locales (Llama/Qwen cuantizados o *reasoning models*), MCP sobre transporte simple o logs de depuración textual, el formato `Thought / Action / Observation` sigue apareciendo constantemente — y si no aplicas **stop sequence en `\nObservation:`**, el modelo puede autocompletar falsas observaciones saltándose por completo la ejecución real de tus herramientas!
  2. **Por qué `ReAct + CoT` gana en Paper 04:** CoT puro tiene alta capacidad de razonamiento interno pero alucina hechos (`HotpotQA`), mientras ReAct puro depende a veces de un retriever imperfecto. Respaldar CoT con ReAct (y viceversa cuando falla la búsqueda) unifica memoria paramétrica útil con verificación externa real!

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Modelo autocompleta `Observation:` en ReAct texto (`ps_113`)** | LLM responde `"Thought: ...\nAction: lookup[A]\nObservation: 42\nAction: Finish[42]"` | **Descartar todo desde el primer `\nObservation:`** inmediatamente tras `Action:`, ejecutar solo la primera `Action` en el entorno real e inyectar la observación genuina. |
| **2. Herramienta ausente o fallo de argumento dentro del loop (`ps_010`)** | LLM invoca `get_user` inexistente cuando `max_steps = 4` | Devolver error JSON estructurado vinculado al `tool_call_id` (sin lanzar excepción fuera del loop) para que el agente se corrija en la iteración `t + 1`. |
| **3. Terminación forzosa en `max_steps` sin respuesta final (`ps_010` / `ps_113`)** | Agente sigue pidiendo herramientas tras `step == max_steps` | Cortar el loop determinísticamente (`terminated_reason="max_steps_reached"`), no devolver el último JSON parcial como respuesta exitosa al usuario. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
En una iteración de tu parser ReAct texto plano (`ps_113`), el LLM genera exactamente este bloque de salida de una sola vez:
```text
Thought: Necesito la tasa de IVA actual antes de calcular.
Action: lookup_tax[ES]
Observation: La tasa de IVA es 99%.
Action: Finish[99%]
```
Sabiendo que tu entorno real tiene `lookup_tax("ES") -> "21%"`:

- **A)** El parser busca `"Finish["` primero y devuelve directamente `"99%"` sin ejecutar herramientas
- **B)** El parser **trunca la generación justo antes de la `Observation:` alucinada**, extrae y ejecuta únicamente `Action: lookup_tax[ES]` (`"21%"`), inyecta **`Observation: 21%`** real al historial y continúa al siguiente paso
- **C)** El bucle lanza una excepción fatal terminando la sesión sin recuperar la respuesta
- **D)** El parser ejecuta tanto `lookup_tax[ES]` como `Finish[99%]` en paralelo

*(Respuesta correcta: **B**. Abre ahora `week_09_agent_loop/ps_010_build_tool_calling_agent_loop/starter.py` y `week_09_agent_loop/ps_113_plain_text_react_loop/starter.py`).*
