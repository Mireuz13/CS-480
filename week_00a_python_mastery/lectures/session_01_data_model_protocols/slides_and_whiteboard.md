# Cápsula OpenMAIC (20 min): Modelo de Datos de Python, Dunders y Protocolos Estructurales

- **Curso:** CS-480 · **Módulo 0A (`week_00a_python_mastery`) · Sesión 1 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Un runtime agéntico robusto aprovecha el Modelo de Datos de Python: contenedores nativos con dunders, desacoplamiento por estructura (`Protocol` + `Generic[T]`), claves inmutables compactas (`@dataclass(frozen=True, slots=True)`) y cierre determinista de presupuestos con context managers.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_00a_python_mastery/py_01_data_model_dunders/starter.py` .. `py_04_context_managers/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En tu prototipo (1 petición):
  TokenBuffer([...]) -> buffer.tokens[0] -> OpenAIClient() -> try: ...

En producción (100k chunks + cambio de proveedor + fallo de red):
  1) window = buffer[10:20]        ──► 💥 TypeError: no es subscriptable (o devuelve list sin métodos)
  2) isinstance(mock, OpenAIClient)──► 💥 Acoplamiento rígido rompe tests y multi-modelo
  3) ChunkKey sin frozen/slots     ──► 💥 +400 MB en __dict__ y TypeError: unhashable type
  4) LLM falla a mitad sin with    ──► 💥 Presupuesto de tokens filtrado sin liberar
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar **4 enchufes estándar de Python** (`[] / len`, `Protocol`, `slots + frozen`, `with / async with`) conectados a un núcleo agéntico.
- Tachar un bloque de código lleno de `if isinstance(x, ConcreteClass)` y `try/finally` duplicados; escribir encima: **"Contratos del Lenguaje, no Pegamento Manual"**.

### Guion de Voz (Profesor IA)
> "Cuando pasas de un script de juguete a un orquestador agéntico, el lenguaje te cobra cada atajo. Si tu `TokenBuffer` no habla el protocolo de secuencias de Python, si exiges herencia rígida para cambiar de LLM, si guardas miles de claves de caché con `__dict__` mutable o si manejas presupuestos sin context managers, tu sistema fuga memoria, acopla proveedores y pierde trazabilidad ante la primera excepción."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: El Modelo Mental de los 4 Contratos

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    A["1. Dunders TokenBuffer"] -->|"len, iter, slice, +"| E["Runtime Agéntico"]
    B["2. Protocol + Generic[T]"] -->|"Repository[T], ModelClient"| E
    C["3. dataclass frozen+slots"] -->|"Hash O(1), cero __dict__"| E
    D["4. Context Managers"] -->|"with / async with seguro"| E
```

### Analogía Clave
- **Chasis USB-C de un dron modular:**
  1. **Dunders (`__len__`, `__iter__`, `__getitem__`, `__repr__`, `__add__`):** Pines estandarizados para que `len(buf)`, `for t in buf`, `buf[1:3]` y `buf1 + buf2` funcionen como ciudadanos de primera clase.
  2. **`typing.Protocol` + `Generic[T]`:** Estándar físico del puerto USB-C (*duck typing* estático). Cualquier cliente con `.complete(...)` o repositorio tipado `Repository[T]` encaja sin heredar de una clase base rígida.
  3. **`@dataclass(frozen=True, slots=True)`:** Chip sellado en resina. Sin carcasa hueca (`__dict__` eliminado = mucho menos RAM) y sin pines reescribibles (`frozen=True` = seguro como clave en `dict`/`set`).
  4. **Context Managers (`__enter__`/`__exit__`, `__aenter__`/`__aexit__`):** Válvula de hombre muerto: aunque estalle una excepción en la llamada al LLM, el bloque mide la latencia y cierra el presupuesto garantizado.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Mecánica Paso a Paso y Debate

### Visual Comparativo en Pizarra
```text
1) __getitem__(self, idx) en TokenBuffer:
   idx = 2     ──► devuelve elemento único (str/int)
   idx = 1:4   ──► isinstance(idx, slice) ──► ¡devuelve NUEVO TokenBuffer, no list!
   buf1 + buf2 ──► devuelve NUEVO TokenBuffer; si tipo ajeno ──► return NotImplemented

2) Protocol vs Herencia Nominal:
   class ModelClient(Protocol):
       def generate(self, prompt: str) -> str: ...
   # FakeClient NO hereda de ModelClient, pero mypy/pyright lo acepta ✅

3) async with BudgetGuard(limit=1000) as guard:
   Entra  ──► __aenter__() guarda t0 = monotonic()
   Falla  ──► __aexit__(exc_type, exc, tb) registra latencia y libera reserva
              y retorna False/None para NO tragar la excepción 💥
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Mateo) pregunta:** *"Profe, ¿para qué usar `typing.Protocol` si ya existe `ABC` con `@abstractmethod`? ¡Y por qué no usar una clase normal mutable como clave de caché si solo sobreescribo `__hash__`?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. Dibuja dos cajas: con `ABC`, un mock o cliente de terceros que no herede explícitamente de `BaseModelClient` falla en el tipado aunque tenga exactamente los mismos métodos. `Protocol` habilita **subtipado estructural** sin acoplar paquetes.
  2. Dibuja una tabla hash (`dict`). Si una clase es mutable y cambias un campo después de insertarla en el `dict`, su `hash()` cambia de cubeta: la clave queda atrapada en memoria y nunca más la encuentras (`KeyError` fantasma). `@dataclass(frozen=True, slots=True)` garantiza inmutabilidad, `__hash__` consistente y ahorro de memoria al eliminar `__dict__`.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Slicing y suma heterogénea en `TokenBuffer`** | `buf[1:3]` devuelve `list`, o `buf + "texto"` lanza `TypeError` dentro de `__add__` | `buf[1:3]` debe devolver una nueva instancia `TokenBuffer` sin mutar el original; si `other` no es `TokenBuffer`, `__add__` debe devolver `NotImplemented` (no lanzar `TypeError`). |
| **2. `@dataclass(frozen=True, slots=True)` con atributo mutable** | `@dataclass(frozen=True, slots=True)` con campo `tags: list[str]` usado como clave de caché | `frozen=True` impide reasignar `obj.tags = ...`, pero `list` sigue siendo unhashable (`TypeError: unhashable type: 'list'`). Usa `tuple[str, ...]` para claves hashables. |
| **3. `__exit__` / `__aexit__` retornando `True` accidentalmente** | `async def __aexit__(self, *args): await self.release(); return True` | Cualquier valor *truthy* retornado por `__exit__` o `__aexit__` **silencia la excepción** lanzada dentro del bloque `with`. Debe retornar `False` (o `None`) tras medir latencia y limpiar recursos. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Analiza este fragmento antes de abrir el IDE:

```python
@dataclass(frozen=True, slots=True)
class CacheKey:
    model: str
    tags: tuple[str, ...]

class Guard:
    def __enter__(self): return self
    def __exit__(self, exc_type, exc, tb):
        self.closed = True
        return True

with Guard() as g:
    raise RuntimeError("Fallo de cuota")
```

¿Qué ocurre tras ejecutar el bloque `with` y al inspeccionar `CacheKey("gpt", ("rag",))`?

- **A)** Se propaga `RuntimeError` y `CacheKey` tiene atributo `__dict__`
- **B)** `RuntimeError` queda **silenciada** por `return True` en `__exit__`; `CacheKey` es hashable y **no** tiene `__dict__`
- **C)** `CacheKey` lanza `TypeError` al hacer `hash()` aunque use `tuple`
- **D)** `g.closed` nunca se ejecuta porque hubo una excepción

*(Respuesta correcta: **B**. Abre ahora `week_00a_python_mastery/py_01_data_model_dunders/starter.py`, y continúa secuencialmente con `py_02_protocols_and_generics/starter.py`, `py_03_dataclasses_and_slots/starter.py` y `py_04_context_managers/starter.py`).*
