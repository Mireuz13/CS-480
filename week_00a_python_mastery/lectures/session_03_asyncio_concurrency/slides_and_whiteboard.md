# Cápsula OpenMAIC (20 min): Concurrencia con Asyncio, TaskGroups y el Impacto del GIL

- **Curso:** CS-480 · **Módulo 0A (`week_00a_python_mastery`) · Sesión 3 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *`asyncio.TaskGroup`, `Semaphore` y `Queue` coordinan miles de llamadas LLM concurrentes con cancelación estructurada en un solo hilo; cuando aparece trabajo CPU-bound puro en Python, el GIL bloquea el Event Loop y debes delegarlo a `ProcessPoolExecutor` (reservando `ThreadPoolExecutor` / `to_thread` para I/O síncrono).*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_00a_python_mastery/py_08_asyncio_primitives/starter.py` y `py_09_threads_vs_processes/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
Orquestador agéntico lanzando 500 sub-tareas LLM con asyncio.gather():
  1) Sin Semaphore(max=10)       ──► 💥 500 sockets a la vez -> HTTP 429 en cascada
  2) Tareas huérfanas + timeout  ──► 💥 Tarea 2 falla, Tarea 1 sigue quemando tokens (zombie)
  3) Tokenizer pesado en async   ──► 💥 El GIL congela el Event Loop 4s -> WebSockets caen
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar un **Event Loop de 1 solo carril**: un bloque síncrono `CPU-bound` (o `time.sleep`) lo tapa por completo como un camión atravesado.
- Dibujar al lado un **carril fluido con 3 compuertas**: `Queue (backpressure)` -> `Semaphore (límite de concurrencia)` -> `TaskGroup (cancelación en grupo)`, y un **carril separado** llamado `ProcessPoolExecutor` para cálculo CPU.

### Guion de Voz (Profesor IA)
> "Muchos creen que poner `async def` convierte a Python en mágicamente paralelo. En realidad, `asyncio` corre en un único hilo: si lanzas 500 peticiones sin `Semaphore`, tumbas el API con errores 429; si usas `gather` sin cancelación estructurada, dejas tareas zombies gastando dólares; y si metes cálculo pesado de Python dentro del Event Loop, el GIL congela a todos tus usuarios al mismo tiempo."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: El Modelo Mental de Decisión (Async vs Threads vs Processes)

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart TD
    T["Nueva Tarea en Agente"] --> Q{"¿Qué espera la tarea?"}
    Q -->|"Red / LLM async nativo"| A["Event Loop: TaskGroup + Semaphore + Queue"]
    Q -->|"Red / Disco con SDK síncrono"| B["ThreadPoolExecutor o asyncio.to_thread"]
    Q -->|"CPU Python puro (hash, parse, sim)"| C["ProcessPoolExecutor (salta el GIL)"]
```

### Analogía Clave
- **Un chef estrella vs. múltiples cocinas:**
  1. **`asyncio` (Event Loop, 1 hilo):** Un chef coordinando 50 hornos (`await`). Mientras los LLM responden por red, el chef cambia de hornilla en microsegundos.
  2. **`asyncio.Semaphore(k)`:** Torniquete de cocina: aunque haya 500 pedidos en la mesa, solo `k` chefs/peticiones entran al proveedor LLM simultáneamente.
  3. **`asyncio.Queue(maxsize=m)`:** Barra de pases con cupo finito (*backpressure*): si los workers van lento, el productor frena en `await queue.put(...)` en vez de agotar la RAM.
  4. **`asyncio.TaskGroup`:** Pacto de escuadrón (Python 3.11+): si una tarea falla, el grupo **cancela automáticamente** a las demás y espera su limpieza antes de salir.
  5. **GIL (*Global Interpreter Lock*):** Un único micrófono compartido entre hilos Python. Para **I/O síncrono** el hilo suelta el micrófono mientras espera al sistema operativo (`ThreadPoolExecutor`); para **CPU Python puro**, necesitas salas separadas con su propio micrófono (`ProcessPoolExecutor`).

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Mecánica Paso a Paso y Debate

### Visual Comparativo en Pizarra
```text
Flujo en TaskGroup cuando Tarea 2 lanza ValueError:
  async with asyncio.TaskGroup() as tg:
      t1 = tg.create_task(call_llm(1))   # Recibe CancelledError automático!
      t2 = tg.create_task(fail_fast())   # Lanza ValueError 💥
      t3 = tg.create_task(call_llm(3))   # Recibe CancelledError automático!
  ──► Limpia t1 y t3, agrupa errores en ExceptionGroup ──► cero tareas zombie ✅

Regla de oro dentro de corrutinas cancelables:
  try:
      await stream_tokens()
  except asyncio.CancelledError:
      await close_stream_cleanly()
      raise                              # ¡OBLIGATORIO re-lanzar!
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Mateo) pregunta:** *"Profe, ¿por qué complicarme con `ProcessPoolExecutor`? Si uso `ThreadPoolExecutor(max_workers=16)` para tokenizar y calcular similitudes en Python puro, tengo 16 hilos en 16 núcleos de CPU, ¿no debería ir 16 veces más rápido?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. Dibuja 16 hilos peleando por **1 solo candado (GIL)** para ejecutar bytecode de Python. En un instante dado, **solo 1 hilo** ejecuta instrucciones Python; los otros 15 duermen esperando el candado y pierden tiempo cambiando de contexto.
  2. Resultado real en pizarra: en tareas CPU-bound de Python puro, `ThreadPoolExecutor` suele tardar **lo mismo o más** que 1 solo hilo. Solo `ProcessPoolExecutor` crea procesos independientes de Python (cada uno con su propio GIL) para paralelizar CPU real en múltiples núcleos.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Tragar `asyncio.CancelledError`** | `except BaseException:` o `except asyncio.CancelledError: return None` sin `raise` | En Python 3.8+, `CancelledError` hereda de `BaseException`. Si la suprimes sin relanzarla tras limpiar recursos, `asyncio.timeout()` y `TaskGroup` quedan colgados esperando una tarea inmortal. |
| **2. `asyncio.Queue` sin `maxsize` ni `task_done()`** | `q = asyncio.Queue()` con productor veloz, o consumidor que olvida `q.task_done()` | Sin `maxsize`, la cola crece sin contrapresión hasta OOM; olvidar `task_done()` provoca un deadlock infinito en `await q.join()`. |
| **3. Lambdas o micro-tareas en `ProcessPoolExecutor`** | `pool.map(lambda x: x + 1, items)` o envío de tareas de 0.05 ms | Las `lambda` y closures locales fallan con `PicklingError` al enviarse entre procesos; además, el costo de serializar (*pickling* + IPC) supera el beneficio si la unidad de trabajo es diminuta. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Tu agente ejecuta:
1. **500 llamadas HTTP asíncronas** a un endpoint LLM con límite de **8 conexiones simultáneas**.
2. **Validación criptográfica/compresión CPU-bound en Python puro** por cada respuesta recibida.

¿Qué arquitectura evita errores 429, tareas zombies y bloqueo del Event Loop?

- **A)** Lanzar las 500 con `asyncio.gather()` y correr el cálculo CPU dentro de `ThreadPoolExecutor(16)`
- **B)** Coordinar las 500 con `asyncio.TaskGroup` + `asyncio.Semaphore(8)` y despachar el trabajo CPU pesado a `loop.run_in_executor(process_pool, fn, data)`
- **C)** Usar `ProcessPoolExecutor(500)` para las llamadas HTTP y `asyncio.sleep(0)` dentro del cálculo CPU
- **D)** Capturar `CancelledError` y retornar `"fallback"` sin hacer `raise` para que el `TaskGroup` no falle

*(Respuesta correcta: **B**. Abre ahora `week_00a_python_mastery/py_08_asyncio_primitives/starter.py` y continúa con `py_09_threads_vs_processes/starter.py`).*
