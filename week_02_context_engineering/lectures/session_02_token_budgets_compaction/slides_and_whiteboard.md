# Cápsula OpenMAIC (20 min): Presupuesto de Contexto, Trimming y Compactación con Memoria de Decisiones

- **Curso:** CS-480 · **Semana 2 (`week_02_context_engineering`) · Sesión 2 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Un agente de largo aliento trata la ventana de contexto como RAM limitada (MemGPT): recorta turnos antiguos manteniendo intactos el `system_prompt` y la atomicidad de los bloques `assistant(tool_calls) -> tool(result)` sin dejar resultados huérfanos, respeta el presupuesto neto descontando reserva de salida, y compacta el pasado en memoria estructurada de decisiones y hechos clave.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_02_context_engineering/ps_039_trim_conversation_keep_system/starter.py`, `ps_035_stay_under_token_budget/starter.py` y `ps_069_compact_long_conversation/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En tu demo de 4 turnos:
  messages[-10:]  ──►  Todo cabe en la ventana y no hay tool calls viejos ✅

En una sesión real de 40 turnos con herramientas:
  1) messages[-8:] sin anclar índice 0   ──► 💥 Amputas el system_prompt (olvida reglas/schema)
  2) Corte en medio de tool_calls        ──► 💥 Queda role="tool" huérfano -> HTTP 400 Bad Request
  3) Sin reserva de max_output_tokens    ──► 💥 Prompt llena el 100% -> context_length_exceeded
  4) Resumen genérico en prosa libre     ──► 💥 Olvida "PostgreSQL 16, máx $200/mes" y contradice todo
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar un **estante de RAM acotado** (ej. `4,096` tokens) con una **zona fija clavada** (`system_prompt`), una **zona de reserva** al fondo (`max_output_tokens`) y **cajas encadenadas con candado** para `[assistant(tool_calls) + tool_1 + tool_2]`.
- Tachar `messages[-N:]` y escribir encima: **"System Fijo · Grupos Tool Atómicos · Techo Neto · Memoria de Decisiones"**.

### Guion de Voz (Profesor IA)
> "En cuanto tu agente trabaja más de diez minutos, el historial supera la ventana de contexto o dispara tu presupuesto. Un `messages[-N:]` ingenuo es letal: arranca el `system_prompt` del principio o corta justo entre la llamada de una herramienta y su resultado, provocando un error HTTP `400` que ningún retry puede salvar. Peor aún: si resumes conversaciones largas en prosa vaga, el agente olvida las decisiones técnicas ya acordadas. Hoy diseñamos gestión de memoria estilo sistema operativo."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Jerarquía RAM/Disco (MemGPT) y Unidades Atómicas

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    A["Historial Completo (External Storage)"] --> B["Fijar System Prompt (RAM Kernel)"]
    B --> C["Agrupar Unidades Atómicas: [user] o [assistant(tc) + tools]"]
    C --> D{"Tokens + Reserva Salida <= Límite?"}
    D -->|"Sí"| E["Enviar Contexto Seguro al Modelo"]
    D -->|"No · Modo Trimming (ps_039/035)"| F["Expulsar bloque atómico más antiguo"]
    F --> D
    D -->|"No · Modo Compactación (ps_069)"| G["Extraer Memoria Estructurada + Cola Reciente"]
    G --> E
```

### Analogía Clave
- **Memoria virtual de Sistema Operativo (Paper 05 · *MemGPT*, Packer et al., 2023):**
  1. **Kernel clavado (`ps_039`):** El `system_prompt` vive fijado al inicio de la RAM (`Main Context`); jamás se expulsa al recortar historial.
  2. **Transacciones atómicas (`ps_039`):** Un mensaje `assistant` con `tool_calls=[id1, id2]` y todos sus mensajes `role="tool"` consecutivos forman **un único bloque indivisible**. O entran todos juntos, o salen todos juntos.
  3. **Presupuesto neto con reserva (`ps_035`):** Tu límite real de entrada no es `context_window`: es `max_input_tokens = context_window - max_output_tokens - overhead`. Contar solo texto de `content` subestima el consumo real por delimitadores de chat y definiciones de herramientas.
  4. **Compactación orientada a decisiones (`ps_069`):** Bajo *Memory Pressure*, los turnos viejos pasan a disco mediante una **memoria estructurada** que preserva explícitamente decisiones aprobadas, restricciones, entidades/IDs y tareas pendientes, conservando intacta la cola de turnos recientes.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Mecánica Paso a Paso y Debate

### Visual Comparativo en Pizarra
```text
1) Trimming atómico sin tool results huérfanos (ps_039):
   Historial: [0: sys] [1: u1] [2: a(tc1,tc2)] [3: tool(tc1)] [4: tool(tc2)] [5: a_final] [6: u2]
   Grupos:    SYS=[0]  | G1=[1] | G2=[2, 3, 4] | G3=[5] | G4=[6]
   Límite de 3 mensajes post-system:
     ❌ Corte ciego [-3:]  -> [sys, tool(tc2), a_final, u2]   💥 tool(tc2) huérfano (HTTP 400!)
     ✅ Corte por grupos   -> G2 no cabe entero -> expulsa G2 -> [sys, a_final, u2] ✅

2) Presupuesto estricto (ps_035) y Compactación con Decisiones (ps_069):
   Ventana=4096, Reserva salida=1024  ──► Presupuesto entrada <= 3072 tokens
   Compactación de [G1, G2] (2,400t) -> Bloque Memoria (180t):
     {"decisions": ["DB=Postgres 16"], "constraints": ["<= $200/mes"], "open_tasks": ["migrar índice"]}
   Resultado enviado: [sys] + [Memoria Estructurada] + [cola reciente G3, G4] ✅
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Mateo) pregunta:** *"Profe, si el resultado `tool(tc2)` del turno 4 trae un JSON clave que todavía sirve, ¿por qué no borro solo el mensaje `assistant(tc1, tc2)` para ahorrar tokens y dejo `[sys, tool(tc2), u2]`? Y en `ps_069`, ¿no es mejor resumir todo en un párrafo corto cada 5 turnos para comprimir al máximo?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué los `tool` huérfanos rompen el protocolo:** Las APIs de modelos validan una gramática estricta: cada mensaje `role="tool"` con `tool_call_id="tc2"` debe emparejarse con un `assistant` inmediatamente previo que declare ese mismo `id` en `tool_calls`. Si borras al `assistant` (o dejas un `tool_call_id` sin su respuesta `tool`), el servidor rechaza la llamada con `400 Bad Request` antes de generar un solo token.
  2. **Por qué el "resumen del resumen" en prosa destruye decisiones (`ps_069`):** La compresión libre iterativa es *lossy*: a la tercera ronda `"Descartamos MongoDB y fijamos Postgres 16 con presupuesto <= $200/mes"` se degrada a `"Se habló de bases de datos y costos"`. El agente pierde la restricción y vuelve a proponer MongoDB. Una memoria estructurada por campos explícitos (`decisions`, `facts`, `constraints`, `pending`) más la ventana reciente sin compactar evita esa pérdida silenciosa.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Múltiples `tool_calls` en un solo turno `assistant` (`ps_039`)** | `assistant` emite 3 `tool_calls`, seguidos de 3 mensajes `role="tool"`, y el presupuesto solo deja espacio para 2 de los 4 mensajes | Tratar `[assistant, tool_1, tool_2, tool_3]` como **una unidad atómica indivisible**: si no cabe completo junto al `system_prompt` y el último turno necesario, expulsar los 4 mensajes juntos (jamás dejar 1 ó 2 `tool` colgados). |
| **2. Conteo sin overhead o presupuesto imposible (`ps_035`)** | `context_limit=1000`, `max_output=300`, `system_prompt=500t`, `user_msg=350t` (total 850 > 700 disponibles) o contar solo `len(content)//4` | Calcular tokens incluyendo overhead de rol/framing y descontando `max_output_tokens`. Si ni siquiera `[system_prompt, last_user]` cabe, truncar controladamente el contenido permitido o lanzar error explícito de presupuesto insuficiente sin mutar la lista original. |
| **3. Compactación que borra turnos recientes o apila resúmenes duplicados (`ps_069`)** | Conversación ya compactada 2 veces; llega el turno 25 con un bloque previo de resumen al inicio y 2 turnos muy recientes | Preservar intactos el `system_prompt` y los últimos `k` turnos recientes (`tail`); fusionar el resumen previo con los nuevos turnos desalojados en un **único** registro de memoria estructurada (sin apilar resúmenes viejos ni resumir los turnos activos de la cola). |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Tienes un modelo con ventana `2,000` tokens y `max_output_tokens=500` (techo neto de entrada = `1,500` tokens). Tu historial es:
- `[0] system` (`200t`)
- `[1] user` (`150t`: `"Usaremos región eu-west-1 y tope $150/mes"`)
- `[2] assistant(tc1, tc2)` (`120t`) + `[3] tool(tc1)` (`450t`) + `[4] tool(tc2)` (`450t`)
- `[5] user` (`250t`: `"Confirma el plan final"`)
Total actual = `1,620` tokens (`> 1,500`).

¿Qué debe ocurrir al aplicar trimming estricto (`ps_039`/`ps_035`) y luego compactación (`ps_069`)?

- **A)** En trimming se elimina solo `[3] tool(tc1)` (`450t`) dejando `1,170t` con `[2] assistant(tc1, tc2)` y `[4] tool(tc2)`
- **B)** En trimming se elimina primero `[1] user` (`150t` -> queda `1,470t <= 1,500`), preservando `[0] system`, el grupo atómico `[2, 3, 4]` completo y `[5] user`; y si sigue creciendo, `ps_069` compacta los turnos expulsados conservando `"eu-west-1"` y `` `"$150/mes"` `` en la memoria estructurada de decisiones
- **C)** Se elimina `[0] system` (`200t`) porque fue el primer mensaje enviado y ocupa espacio valioso
- **D)** El límite neto de entrada sigue siendo `2,000` tokens porque `max_output_tokens` se factura aparte del contexto

*(Respuesta correcta: **B**. Abre ahora `week_02_context_engineering/ps_039_trim_conversation_keep_system/starter.py`, optimiza presupuesto en `ps_035_stay_under_token_budget/starter.py` y construye la memoria de decisiones en `ps_069_compact_long_conversation/starter.py`).*
