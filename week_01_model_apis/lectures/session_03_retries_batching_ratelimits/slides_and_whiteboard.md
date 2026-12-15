# Cápsula OpenMAIC (20 min): Resiliencia en Producción: Exponential Backoff y Rate-Limited Batching

- **Curso:** CS-480 · **Semana 1 (`week_01_model_apis`) · Sesión 3 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Reintentar a ciegas rompe el sistema: solo se reintentan fallos transitorios (`429/500/502/503/504/timeout`) usando Exponential Backoff con Full Jitter y respeto estricto a `Retry-After`, mientras el batching concurrente exige controlar **RPM y TPM simultáneamente**.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_01_model_apis/ps_003_retry_failed_model_call/starter.py` y `week_01_model_apis/ps_038_batch_calls_rate_limit/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En tu prueba unitaria (1 llamada, sin carga):
  for _ in range(3): try call() except: time.sleep(2 ** i)  ──► ✅

En producción bajo tráfico real (500 workers + prompts largos):
  1) HTTP 400 / 401 tratado como 503  ──► 💥 Reintentas 5 veces un schema roto o key revocada
  2) Backoff fijo sin Jitter (1s, 2s) ──► 💥 500 workers rebotan al mismo milisegundo (Thundering Herd)
  3) Ignorar header Retry-After: 8    ──► 💥 Disparas en t=0.5s -> nuevo 429 que alarga el castigo
  4) Batching solo con Semaphore(20)  ──► 💥 20 prompts de 10K tokens queman el TPM en 0.3s -> cascada 429
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar un **embudo con dos manómetros** (`RPM` y `TPM`) y un **distribuidor de ondas** que aplana una ola gigante de 500 reintentos sincronizados en gotas dispersas (*Full Jitter*).
- Tachar `except Exception: sleep(2**attempt)` y escribir encima: **"Clasifica -> Jitter + Retry-After -> Cuota Dual RPM + TPM"**.

### Guion de Voz (Profesor IA)
> "Cuando un proveedor LLM devuelve `429` o `503`, un `sleep(2**i)` ingenuo empeora el incendio: sincroniza a cientos de clientes para golpear juntos al servidor justo cuando intenta recuperarse. Peor aún, un error `400` o `401` nunca se arregla reintentando, y limitar solo las peticiones por minuto (RPM) en un batch ignora que un puñado de prompts largos agota los tokens por minuto (TPM) en menos de un segundo. Hoy construimos el blindaje completo."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Clasificador de Fallos y Doble Peaje RPM/TPM

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    A["Lote de Prompts"] --> B["Admisor Dual: RPM y TPM disponibles"]
    B --> C["Llamada al Modelo"]
    C -->|"200 OK"| D["Guardar resultado por índice original"]
    C -->|"400 / 401 / 403 / 404"| E["Error Fatal: Abortar sin reintento"]
    C -->|"429 / 500-504 / Timeout"| F["sleep = max(Retry-After, Uniform(0, cap))"]
    F -->|"attempt < max_retries"| C
```

### Analogía Clave
- **Autopista con doble peaje y semáforo aleatorio de reincorporación:**
  1. **Semáforo de errores (`ps_003`):**
     - **Fatales (`400`, `401`, `403`, `404`):** Tú trajiste el permiso equivocado o la carga mal empacada; esperar no cambia el resultado -> falla rápido.
     - **Reintentables (`429`, `500`, `502`, `503`, `504`, `timeout`):** La vía está congestionada o el puente parpadeó -> sí merece reintento acotado.
  2. **Backoff con Full Jitter + `Retry-After` (`ps_003`):** Calcula el techo `cap = min(max_delay, base * 2**attempt)` y sortea `uniform(0, cap)` para evitar *Thundering Herd*; si el servidor ordena `Retry-After`, ese valor es el **piso mínimo** obligatorio (`max(retry_after, jitter)`).
  3. **Doble peaje RPM + TPM (`ps_038`):** Un camión pequeño paga 1 ticket de peaje (**RPM**) y poco peso (**TPM**); un prompt de 30,000 tokens paga 1 ticket RPM pero consume casi todo el puente TPM. Hay que verificar **ambas cuotas** antes de despachar.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Mecánica Paso a Paso y Debate

### Visual Comparativo en Pizarra
```text
1) Sin Jitter vs Full Jitter (500 workers fallan en t=0.0s, base=1.0, max=16.0):
   Sin Jitter:   attempt=0 -> 500 hits en t=1.0s | attempt=1 -> 500 hits en t=3.0s  💥 Thundering Herd
   Full Jitter:  cap = min(max_delay, base * 2**attempt)
                 delay = rng.uniform(0.0, cap)
                 if retry_after is not None: delay = max(retry_after, delay)   ✅ Tráfico aplanado

2) Admisor concurrente RPM + TPM (ventana móvil de 60s, RPM=60, TPM=40_000):
   Req A: 25_000 tokens  ──► cabe (1/60 RPM, 25K/40K TPM) -> reserva y ejecuta a t=0s
   Req B: 25_000 tokens  ──► 25K + 25K = 50K > 40K TPM -> ESPERA a que expire Req A de la ventana ✅
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Mateo) pregunta:** *"Profe, si el servidor está ahogado, ¿por qué usar `random.uniform(0, cap)` que a veces espera apenas `0.05s` en vez de esperar siempre el `cap` completo (`1s, 2s, 4s`)? Y en `ps_038`, si pongo `asyncio.Semaphore(5)`, ¿no basta eso para no pasarme del límite de la API?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué esperar el `cap` determinista empeora la caída:** Dibuja 200 workers fallando en `t=0.00s`. Si todos esperan exactamente `2.00s`, los 200 golpean juntos en `t=2.00s` (una ola sincronizada de *Thundering Herd* que vuelve a tumbar el servicio). Con *Full Jitter*, unos reintentan en `0.2s`, otros en `0.9s`, otros en `1.8s`: la tasa de llegadas se dispersa suavemente y el lote completo termina en menos tiempo y con menos colisiones. Y cuando el servidor sabe exactamente cuánto falta (`Retry-After`), `max(retry_after, jitter)` evita golpear antes de tiempo.
  2. **Por qué `Semaphore(5)` NO controla RPM ni TPM:** Un `Semaphore` solo limita peticiones **simultáneas**, no la **frecuencia por minuto**. Si 5 llamadas responden en `0.15s`, hacen `5 * (60 / 0.15) = 2,000 RPM` (superando un límite de `60 RPM`), y 5 prompts de `12,000` tokens consumen `60,000` tokens en menos de un segundo (reventando un límite de `40,000 TPM`).

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. `Retry-After` mayor que el delay sorteado por Full Jitter** | `429` con `Retry-After: 5.0` cuando `rng.uniform(0, 2.0)` sorteó `0.35s` | Nunca dormir menos que `Retry-After`. Aplicar `max(retry_after, jitter_delay)` (o parsear tanto segundos numéricos como fechas HTTP RFC 7231 y descartar valores negativos). |
| **2. Reintentar errores fatales (`400/401/403/404`) o no relanzar al agotar intentos** | `401 Unauthorized` (API key inválida) o `400 Bad Request` (modelo inexistente / contexto excedido) | Abortar en el primer fallo sin dormir ni consumir `max_retries`. Solo si el error es `429`, `500`, `502`, `503`, `504` o `Timeout` se reintenta; al agotar el máximo, relanzar la última excepción. |
| **3. Ítem mayor que el presupuesto TPM o respuestas desordenadas** | Lote con un prompt de `50_000` tokens bajo `TPM=40_000`, o tarea #2 terminando antes que tarea #0 | Validar que `item_tokens <= max_tpm` antes de encolar (evita un *deadlock* infinito esperando cupo imposible) y devolver los resultados indexados en el **orden original del lote**, no por orden de llegada. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Tienes dos eventos en tu cliente de producción:
1. Un worker recibe `429` con `Retry-After: 4.0`, en su intento `attempt=1` con `base_delay=1.0`, `max_delay=10.0`, y `rng.uniform(0, 2.0)` devuelve `0.62`. Luego otra petición recibe `403 Forbidden`.
2. Un batcher con `RPM=60` y `TPM=30_000` recibe 2 requests simultáneos de `20_000` tokens estimados cada uno.

¿Qué ocurre en ambos escenarios?

- **A)** El worker duerme `0.62s` tras el `429`, reintenta el `403` 3 veces, y ambos requests del batch salen al mismo tiempo porque `2 < 60 RPM`
- **B)** El worker duerme **al menos `4.0s`** (`max(4.0, 0.62)`) tras el `429`, **aborta de inmediato** el `403` sin reintentos, y el batcher **serializa el 2.º request** hasta liberar cuota TPM (`20K + 20K > 30K`)
- **C)** El worker ignora `Retry-After` y usa `2^1 = 2.0s` fijos; el batcher lanza un `DeadlockError` porque `20_000 > 30_000 / 2`
- **D)** El `403` es transitorio y usa Full Jitter; los límites TPM solo cuentan tokens de salida, nunca los de entrada

*(Respuesta correcta: **B**. Abre ahora `week_01_model_apis/ps_003_retry_failed_model_call/starter.py` y continúa con `week_01_model_apis/ps_038_batch_calls_rate_limit/starter.py`).*
