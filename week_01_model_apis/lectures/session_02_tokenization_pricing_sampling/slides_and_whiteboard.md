# Cápsula OpenMAIC (20 min): Tokenización, Chat Templates, Muestreo y Costo Real por Llamada

- **Curso:** CS-480 · **Semana 1 (`week_01_model_apis`) · Sesión 2 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Un LLM no lee strings ni cobra por palabras: convierte mensajes mediante Chat Templates Jinja2 en IDs de sub-palabras BPE, muestrea logits con estabilidad numérica (`log-sum-exp`) y factura según 4 tarifas diferenciadas (`uncached input`, `cached input`, `output` y `reasoning`).*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_01_model_apis/ps_064_price_a_call/starter.py`, `ps_012_tokenizer_roundtrip/starter.py`, `ps_014_format_chat_template/starter.py` y `ps_066_sample_next_token/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En el prototipo de tu laptop:
  costo ≈ palabras * $0.001   |   prompt = f"User: {q}\nAssistant:"   |   exp(logits) ✅

En producción a escala (1M turnos/día):
  1) Factura 12x mayor          ──► 💥 Olvidaste reasoning tokens, escala /1M y doble cobro de caché
  2) decode(encode(x)) != x     ──► 💥 Tokens especiales / merges BPE rompen validación de citas
  3) Sin add_generation_prompt  ──► 💥 El modelo completa la pregunta del usuario en vez de responder
  4) math.exp(850.0) en sampler ──► 💥 OverflowError / NaN tumba el endpoint de generación
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar **4 cajas en cadena**: `Mensajes -> Plantilla Jinja2 -> Tokenizador BPE -> Sampler Logits -> Factura (4 contadores)`.
- Tachar `exp(z) / sum(exp(z))` y `len(texto.split())`, y escribir encima: **"Plantilla Exacta · Sub-palabras Reversibles · Log-Sum-Exp · 4 Tarifas"**.

### Guion de Voz (Profesor IA)
> "Muchos bugs caros de ingeniería agéntica ocurren antes y después de recibir texto. Si calculas costos con `palabras` o cobras dos veces los tokens cacheados, tu presupuesto explota. Si armas el chat con f-strings olvidando `add_generation_prompt`, el modelo alucina hablando como el usuario. Y si conviertes logits crudos a probabilidades sin el truco `log-sum-exp`, un logit alto produce `NaN` en vivo. Hoy dominamos esa tubería completa."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: El Viaje del Turno y la Caja Registradora

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    A["Mensajes (system/user/assistant/tool)"] --> B["Chat Template Jinja2 (+generation_prompt)"]
    B --> C["Tokenizador BPE (IDs enteros)"]
    C --> D["Logits + Log-Sum-Exp (T, top_k, top_p)"]
    D --> E["Token Muestreado"]
    E --> F["Factura: Uncached + Cached + Output + Reasoning"]
```

### Analogía Clave
- **Imprenta internacional con taxímetro de 4 contadores:**
  1. **Chat Template Jinja2 (`ps_014`):** El formato oficial de sobres (`system`, `user`, `assistant`, `tool`). `add_generation_prompt=True` pega al final la etiqueta de inicio del asistente (ej. `<|im_start|>assistant\n`) para cederle el turno al modelo.
  2. **Tokenizador BPE (`ps_012`):** Taquigrafía por sub-palabras frecuentes; los bordes entre piezas cambian según el contexto y los tokens especiales (`<s>`, `<|eot_id|>`) alteran el viaje de ida y vuelta `decode(encode(x))`.
  3. **Muestreo estable (`ps_066`):** `temperature`, `top_k` y `top_p` (*nucleus sampling*) podan y recalibran los logits después de restar `max(logits)` (*log-sum-exp*) para evitar `OverflowError`.
  4. **Taxímetro de 4 tarifas (`ps_064`):** Los precios se cotizan por **1,000,000 de tokens**: `input` normal, `cached_input` (con descuento, sin doble cobro), `output` (más caro) y `reasoning` (tokens de pensamiento ocultos facturados aunque no aparezcan en el texto final).

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Mecánica Paso a Paso y Debate

### Visual Comparativo en Pizarra
```text
1) Estabilidad numérica Log-Sum-Exp + top_p (logits = [1000.0, 999.0, 990.0], T=1.0):
   Ingenuo:  exp(1000.0)                        ──► 💥 OverflowError / inf / NaN
   Seguro:   m = max(logits) = 1000.0
             shifted = [0.0, -1.0, -10.0]       ──► exp = [1.0, 0.3679, 0.000045] ✅
             probs   = [0.731, 0.269, ~0.0]     ──► top_p=0.5 conserva al menos el #1 -> [1.0, 0, 0]

2) Cálculo de costo por 1M tokens (uso: 10_000 prompt, 8_000 cached, 400 out, 1_600 reasoning):
   uncached_in = 10_000 - 8_000 = 2_000         (¡jamás cobrar los 8_000 dos veces!)
   costo = (2_000*P_in + 8_000*P_cache + 400*P_out + 1_600*P_reason) / 1_000_000
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Sofía) pregunta:** *"Profe, ¿para qué restar `max(logits)` si Python usa `float64` gigante? Y en `ps_012`, si llamo `decode(encode(x), skip_special_tokens=True)`, ¿no vuelve siempre exactamente el string `x` original?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué `float64` explota igual:** En `float64`, `math.exp(710)` ya lanza `OverflowError` (`> 1.79e308`), y si todos los logits son muy negativos (ej. `-1000`), `exp(-1000) == 0.0` provoca `0.0 / 0.0 -> ZeroDivisionError` o `NaN`. Al restar `m = max(logits)`, el mayor término siempre es `exp(0) = 1.0`: **imposible desbordar e imposible dividir entre cero**.
  2. **Por qué `decode(encode(x))` puede diferir del original:**
     - Con `skip_special_tokens=False`, se inyectan marcas como `<s>` o `<|begin_of_text|>`.
     - Con `skip_special_tokens=True`, si `x` contenía literalmente un token especial (o inyección `<|im_end|>`), ¡el decodificador lo **borra**! Además, BPE/SentencePiece aplican normalización Unicode (NFKC) o cambian espacios iniciales, y `encode(a) + encode(b) != encode(a + b)` porque cambian las fusiones BPE en la frontera.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Doble cobro de `cached_tokens`, escala `/1K` y `reasoning` oculto** | `prompt_tokens=10_000` (incluye `cached_tokens=8_000`), `output=200`, `reasoning=3_000` | Restar `uncached = max(0, prompt - cached)` antes de multiplicar por `P_in` (si la API reporta `prompt_tokens` total), dividir por `1_000_000` (no `1_000`) y sumar `reasoning_tokens` aunque no haya texto visible. |
| **2. `add_generation_prompt=False` o pérdida de rol `tool` en Jinja2** | `messages=[{"role": "user", "content": "Resume esto"}]` sin `add_generation_prompt=True` (o combinándolo con `continue_final_message=True`) | Sin `add_generation_prompt=True`, falta `<\|im_start\|>assistant\n` y el modelo continúa el mensaje del usuario. Además, los mensajes `role="tool"` deben pasar por la plantilla con `tools=` y `tool_call_id` intactos. |
| **3. `temperature=0.0` o `top_p` menor que el token más probable** | `logits=[10.0, 2.0, 1.0]`, `temperature=0.0` o `top_p=0.5` (`p_0 = 0.999 > 0.5`) | `temperature=0.0` **no** debe dividir `logits / 0.0`: debe retornar directo `argmax(logits)`. Y en `top_p`, si el primer token ya supera `top_p`, siempre se conserva **al menos 1 token** (nunca un conjunto vacío). |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Auditas estas 3 piezas de tu cliente LLM en producción:
1. **Tarifas por 1M tokens:** `input=$2.00`, `cached=$0.50`, `output=$10.00`, `reasoning=$10.00`. Uso reportado: `prompt_tokens=500_000` (de los cuales `400_000` son `cached`), `output_tokens=10_000`, `reasoning_tokens=40_000`.
2. **Sampler:** `logits=[900.0, 899.0, 850.0]`, `temperature=1.0`, `top_p=0.5`.
3. **Chat Template:** Último mensaje con `role="user"`.

¿Cuál es el costo exacto, qué ocurre en el sampler y qué flag necesita el template?

- **A)** Costo `$1.70`; el sampler lanza `OverflowError` en `exp(900)`; `add_generation_prompt=False`
- **B)** Costo `$0.90`; con `log-sum-exp`, `top_p=0.5` conserva **al menos el token 0** (`p≈0.731 > 0.5`); `add_generation_prompt=True`
- **C)** Costo `$1.20` (cobrando `500K` completos + `400K` cacheados); `top_p=0.5` devuelve lista vacía; `add_generation_prompt=True`
- **D)** Costo `$0.50` (ignorando `reasoning_tokens`); `decode(encode(x))` siempre iguala a `x` sin excepciones

*(Respuesta correcta: **B**: `(100K*$2 + 400K*$0.5 + 10K*$10 + 40K*$10) / 1M = $0.20 + $0.20 + $0.10 + $0.40 = $0.90`. Abre ahora `week_01_model_apis/ps_064_price_a_call/starter.py` y continúa con `ps_012_tokenizer_roundtrip/starter.py`, `ps_014_format_chat_template/starter.py` y `ps_066_sample_next_token/starter.py`).*
