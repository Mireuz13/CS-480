# Sesión 02 — Destilación de Trazas Agénticas y Loss Masking (`-100`)

> **Duración:** 20 minutos · **Laboratorio conectado:** `lab_16_02_trace_sft_dataset`

---

## Slide 1 (Min 0–2) · Qué explota en producción
Recolectas 5,000 trazas exitosas de tus agentes (`system -> user -> assistant(tool_call) -> tool_obs -> assistant(final)`) y entrenas SFT calculando cross-entropy sobre **toda la secuencia**:
- El modelo gasta el 70% de su gradiente memorizando preguntas de usuarios y payloads gigantes devoluciones de herramientas (`tool_obs`), en lugar de aprender **qué acción decidir**.
- Peor aún: ¡el modelo empieza a **alucinar respuestas del usuario o falsas salidas de herramientas** en tiempo de inferencia porque entrenaste gradientes sobre tokens con `role != "assistant"`!

---

## Slide 2 (Min 2–8) · Modelo mental visual: ChatML / Conversación y Máscara `-100`

```text
Secuencia concatenada de tokens (input_ids):
  [SYS] Eres agente... [USR] Busca doc [AST] call:search [END] [TOOL] Doc... [AST] Respuesta final [END]

Etiquetas de entrenamiento (labels con IGNORE_INDEX = -100):
  [-100, -100, ...,    -100, -100, ...,   t_call, ...,   t_end, -100, ...,   t_ans, ...,       t_end]
  |<--- system (NO grad) -->|<- user ->|<--- ASSISTANT (LOSS!) ->|<- tool ->|<--- ASSISTANT (LOSS!) --->|
```

```mermaid
flowchart LR
    RAW["Trazas Multi-Turno (system, user, assistant, tool)"] --> FILT["1. Filtrar trazas fallidas / loops (solo trayectorias verificadas!)"]
    FILT --> CHAT["2. Serializar a segmentos con offsets exactos por rol"]
    CHAT --> MASK["3. Fijar labels = -100 en tokens de system, user y tool"]
    MASK --> LOSS["4. Cross-Entropy SFT ignora -100 (solo aprende tokens del assistant + EOT)"]
```

---

## Slide 3 (Min 8–14) · Mecánica paso a paso + Intervención Escéptica
1. **Curación previa (`lab_16_02`):** nunca destiles trazas fallidas, abortadas o atrapadas en bucles (`loop_detected == True`); exige `verified == True` y longitud dentro de ventana (`max_seq_len`).
2. **Enmascaramiento exacto de roles:**
   - Para cada mensaje en orden: tokenizar encabezado de rol (`<|im_start|>assistant\n`), cuerpo y delimitador de fin de turno (`<|im_end|>`).
   - Regla crítica: **los tokens de `system`, `user` y `tool` llevan `label = -100`**, e incluso la cabecera de apertura del turno `assistant` lleva `-100` (solo el contenido de la respuesta del modelo + su token de parada `<|im_end|>` llevan su `token_id` real!).
3. **Shift autorregresivo `inputs[:-1]` vs `labels[1:]`:** recordar que PyTorch/HF desplaza logits internamente un paso (`logits[t]` predice `labels[t+1]`), preservando la alineación exacta.

> **Estudiante IA Escéptico:** *"Si no entreno al modelo para predecir los tokens del `tool` o del `user`, ¿cómo aprende el modelo a entender qué dice la salida de la herramienta cuando vuelve en el siguiente turno?"*
> **Profesor Senior:** *"Los tokens con `label = -100` **sí pasan por todo el forward pass y los bloques de self-attention**! Así el `assistant` atiende por completo al `system`, `user` y `tool_obs` al generar su siguiente token; lo único que hace `-100` es **anular la pérdida** sobre la generación de los turnos que controlan el usuario o el entorno externo."*

---

## Slide 4 (Min 14–18) · 3 Casos Borde Silenciosos en Producción

| Caso borde | Síntoma silencioso | Solución en ingeniería |
| :--- | :--- | :--- |
| **Olvidar el token `<|im_end|>` dentro de la máscara activa** | El modelo aprende a responder bien, pero nunca sabe dónde detenerse generando basura infinita hasta `max_tokens` | Dejar activo (no `-100`) el token final de parada de cada turno `assistant` |
| **BPE merge entre cabecera y respuesta** | Tokenizar por separado y concatenar rompe los bordes de subpalabras desplazando los índices de `-100` en ±1 token | Construir la máscara tokenizando segmento a segmento con tokens especiales explícitos o offsets verificados |
| **Secuencia entera truncada deja 100% de labels `-100`** | `CrossEntropyLoss(ignore_index=-100)` devuelve **`NaN`** en GPU al dividir `0 / 0`! | Validar que cada muestra retenga al menos 1 token supervisado (`any(l != -100)`) o descartar muestras truncadas sin turno assistant |

---

## Slide 5 (Min 18–20) · Reto Relámpago hacia el Código
Tienes un ejemplo con `system` (4 tokens), `user` (3 tokens), `assistant` (5 tokens incluyendo `<|eot|>`), `tool` (8 tokens), `assistant` (6 tokens incluyendo `<|eot|>`).
1. ¿Cuántos tokens totales hay? `26`. ¿Cuántos tienen `label != -100`? **`5 + 6 = 11` tokens** (solo los dos turnos `assistant` con sus `<|eot|>`!).
2. Abre `lab_16_02_trace_sft_dataset/starter.py` e implementa el conversor de trazas a dataset SFT con *loss masking* verificado.
