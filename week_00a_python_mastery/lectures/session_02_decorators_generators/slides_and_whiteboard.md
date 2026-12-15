# Cápsula OpenMAIC (20 min): Decoradores con Estado y Pipelines en Streaming O(1)

- **Curso:** CS-480 · **Módulo 0A (`week_00a_python_mastery`) · Sesión 2 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Los decoradores parametrizados con `@wraps` encapsulan políticas transversales (caché TTL, rate limit) sin borrar la firma de la función, los generadores (`yield`, `yield from`, `islice`, `batched`) procesan streams infinitos con memoria O(1), y `partial` + `inspect.signature` exponen Tool Specs limpios al LLM.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_00a_python_mastery/py_05_decorators_with_state/starter.py` .. `py_07_closures_and_partials/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En tu máquina (archivo de 5 MB, 1 tool sin decorar):
  chunks = [parse(line) for line in open("corpus.jsonl")]  ──► OK (40 MB RAM)
  inspect.signature(search_tool)                          ──► (query: str) ✅

En producción (corpus de 50 GB + tool con @rate_limit casero):
  chunks = [parse(line) for line in open("corpus.jsonl")]  ──► 💥 OOM Kill (Exit 137)
  @rate_limit(10) sin @functools.wraps(fn):
    inspect.signature(search_tool)                        ──► (*args, **kwargs) 💥
    LLM no sabe qué parámetros pasar y alucina argumentos!
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar un tanque de RAM desbordándose con una lista `[...]` gigante vs. una **tubería delgada de 1 item a la vez** (`yield`).
- Dibujar un paquete opaco llamado `wrapper(*args, **kwargs)` tapando la etiqueta real de `search_tool(query: str)`, y pegarle una ventana transparente encima llamada **`@functools.wraps`**.

### Guion de Voz (Profesor IA)
> "En sistemas agénticos manejas tres piezas todo el tiempo: políticas alrededor de tus llamadas (caché con TTL, rate limits), pipelines que ingieren gigabytes de documentos o tokens SSE en vivo, y generación automática de esquemas de herramientas para que el modelo sepa qué argumentos invocar. Si materializas listas en RAM o escribes decoradores que destruyen `inspect.signature`, tu servidor muere por memoria o el LLM recibe herramientas ciegas."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Cinta Transportadora y Etiqueta Transparente

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    A["Stream 50 GB"] -->|"yield / yield from"| B["Filtro Lazy"]
    B -->|"islice / batched(16)"| C["Lote en RAM O(1)"]
    D["Tool(db, query)"] -->|"functools.partial(db=...)"| E["Tool(query)"]
    E -->|"@wraps + ttl_cache"| F["inspect.signature -> JSON Schema"]
```

### Analogía Clave
- **Cinta transportadora bajo demanda (*pull*) + Ficha técnica visible:**
  1. **Generadores (`yield`, `yield from`, `islice`, `batched`):** La cinta solo avanza un paso cuando el empaquetador pide el siguiente lote de 16 piezas. Si cortas con `islice(..., 100)`, los 49.99 GB restantes ni siquiera se leen del disco.
  2. **Decoradores con estado (`OrderedDict` + `time.monotonic()` + `@wraps`):** Un peaje inteligente frente a la función que guarda respuestas recientes con expiración TTL y tope LRU, mientras `@wraps(fn)` preserva `__name__`, `__doc__` y el enlace `__wrapped__`.
  3. **`functools.partial` + closures + `inspect.signature`:** Pre-inyectas credenciales internas (`api_key`, `db`) con `partial` para que la ficha técnica que inspecciona el framework agéntico solo muestre `query: str`.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Mecánica Paso a Paso y Debate

### Visual Comparativo en Pizarra
```text
1) Anatomía de decorador parametrizado (3 niveles):
   def ttl_cache(maxsize: int, ttl_s: float):     # 1. Recibe config
       def decorator(fn):                         # 2. Recibe la función
           cache = OrderedDict()                  #    Estado aislado por función!
           @functools.wraps(fn)                   #    Copia metadata + __wrapped__
           def wrapper(*args, **kwargs):          # 3. Ejecuta en cada llamada
               now = time.monotonic()             #    Reloj monotónico!
               ...
           return wrapper
       return decorator

2) Pipeline O(1):
   def read_docs(paths):
       for p in paths:
           yield from stream_lines(p)             # Delegación sin copiar en lista
   top_batches = batched(islice(read_docs(files), 100), 16)
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Sofía) pregunta:** *"Profe, ¿para qué anidar 3 funciones y usar `time.monotonic()`? Yo usaría `time.time()` y listo. ¡Y si necesito crear 5 herramientas en un `for`, pongo `[lambda q: run(name, q) for name in names]` que es más corto que `functools.partial`!"*
- **Respuesta del Profesor IA en Pizarra:**
  1. Dibuja el reloj del sistema saltando hacia atrás 2 segundos por sincronización NTP: con `time.time()`, `now - saved_at` se vuelve negativo y tu entrada de caché nunca expira. `time.monotonic()` garantiza avance estricto para medir duraciones/TTL.
  2. Traza en pizarra la trampa de **late binding** del bucle `for`: todas las `lambda` comparten la misma celda de variable `name`, así que las 5 herramientas acaban llamando al **último** nombre del bucle. `functools.partial(run, name)` captura el valor concreto en ese instante y además mantiene una firma limpia para `inspect.signature`.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Olvidar `@functools.wraps(fn)` en una Tool** | `@rate_limit(5)` sin `@wraps` sobre `def fetch_user(user_id: int)` | `inspect.signature(fetch_user)` devuelve `(*args, **kwargs)` y `__name__ == "wrapper"`. Debe usarse `@wraps(fn)` para que `follow_wrapped=True` reconstruya el *Tool Spec* real. |
| **2. Re-iterar un generador ya agotado** | `gen = chunk_stream(f); count = sum(1 for _ in gen); send(list(gen))` | Un generador es un iterador de **un solo uso**: la segunda lectura produce `[]` silenciosamente. Nunca cachear un generador crudo ni inspeccionar su largo consumiéndolo antes de procesar. |
| **3. Clave de caché con argumentos posicionales vs keyword** | `fn(1, b=2)` vs `fn(1, 2)` en un decorador LRU casero usando `(args, tuple(kwargs.items()))` | Si no normalizas argumentos (ej. con `inspect.signature(fn).bind(*args, **kwargs)`), ambas llamadas crean claves distintas y pierdes *cache hits*, o si hay `dict`/`list` en args lanza `TypeError: unhashable type`. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Observa este código en producción:

```python
def counter():
    for i in range(10_000_000):
        yield i

stream = counter()
a = list(islice(stream, 3))
b = list(islice(stream, 2))
```

¿Qué contienen `a` y `b`, y cuántos números generó `counter()` en total?

- **A)** `a = [0, 1, 2]`, `b = [0, 1]`; generó 10 millones en memoria primero
- **B)** `a = [0, 1, 2]`, `b = [3, 4]`; generó exactamente **5 elementos** en memoria $O(1)$
- **C)** `b` queda vacío `[]` porque `islice` agota todo el generador `stream` en el primer llamado
- **D)** Lanza `StopIteration` al llamar a `islice` por segunda vez

*(Respuesta correcta: **B**. Abre ahora `week_00a_python_mastery/py_05_decorators_with_state/starter.py`, y continúa con `py_06_generators_and_pipelines/starter.py` y `py_07_closures_and_partials/starter.py`).*
