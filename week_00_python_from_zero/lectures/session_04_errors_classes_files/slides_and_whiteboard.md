# Cápsula OpenMAIC (20 min): Errores, Clases y Archivos

- **Curso:** CS-480 · **Módulo 00 (`week_00_python_from_zero`) · Sesión 4 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Un programa confiable lee sus errores con calma (traceback de abajo hacia arriba), maneja los esperables con `try / except`, agrupa datos y acciones en clases, y guarda lo importante en archivos con `with open`; con esto estás listo para el Módulo 0A.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_00_python_from_zero/py0_09_reading_errors/starter.py` .. `py0_12_files_and_modules/starter.py` y `mp00_rule_based_chatbot/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Para qué sirve esto?

### Visual en Slide (Cero muros de texto)
```text
  En el mundo real, tu programa va a fallar:
    1) el usuario escribe "treinta" donde pedías un número   ──▶ 💥 ValueError
    2) un índice se sale de la lista                          ──▶ 💥 IndexError
    3) el programa se cierra y pierdes la conversación        ──▶ 💥 datos perdidos

  Hoy: leer el error · atraparlo · ordenar el código en clases · guardar en archivos
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar un *traceback* de 3 líneas con flechas numeradas de abajo hacia arriba: **1) QUÉ pasó, 2) DÓNDE, 3) qué línea**.

### Guion de Voz (Profesor IA)
> "Los errores no son un castigo: son el programa explicándote qué le pasó. Quien aprende a leerlos con calma avanza el doble de rápido. Y hoy, además, juntamos todo en tu primer mini-proyecto: un bot que conversa contigo."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Leer y Manejar Errores

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart TD
    A["try: edad = int(texto)"] -->|"funcionó"| B["sigue normal"]
    A -->|"ValueError"| C["except ValueError: plan B"]
    D["dato inválido detectado por ti"] --> E["raise ValueError('mensaje claro')"]
```

### Analogía Clave
- **Traceback = informe de un accidente:** la última línea dice **qué** pasó (`IndexError`), las de arriba dicen **dónde** (archivo y número de línea).
- **`try / except` = red de seguridad del trapecista:** solo atrapa la caída que esperabas (`except ValueError`), no todas; una red que atrapa todo (`except:` a secas) esconde bugs reales.
- **`raise` = levantar la mano:** tu función avisa "esto está mal" con un mensaje claro en vez de devolver basura.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Clases y Archivos

### Visual Comparativo en Pizarra
```text
1) Una clase es un molde; cada objeto tiene SUS propios datos:
     class Conversacion:
         def __init__(self):
             self.mensajes = []          # lista NUEVA para cada conversación
         def agregar(self, rol, texto):
             self.mensajes.append(Mensaje(rol, texto))

     a = Conversacion(); b = Conversacion()
     a.agregar("usuario", "hola")  ──▶ b sigue vacía ✅

2) Guardar y leer con with (se cierra solo, incluso si hay error):
     with open(ruta, "w", encoding="utf-8") as f:   # "w" escribe, "a" agrega, sin modo = leer
         f.write("usuario: hola\n")
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Mateo) pregunta:** *"¿Para qué una clase `Conversacion` si puedo tener una lista suelta `mensajes = []` y funciones sueltas?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. Dibuja tres conversaciones abiertas a la vez con listas sueltas `mensajes1`, `mensajes2`, `mensajes3`: cada función necesita recibir la lista correcta y es fácil mezclarlas.
  2. Con la clase, cada objeto lleva sus datos y sus acciones juntos (`chat.agregar(...)`), y puede validar (rol inválido → `ValueError`) en un solo lugar.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. `return` dentro del `for`** | `for x in lista: if x == obj: return i` seguido de `return -1` con la misma sangría del `if` | La búsqueda termina en la primera vuelta. El `return -1` va **fuera** del `for`. |
| **2. `except:` sin tipo** | `try: ... except: return 0` | Esconde cualquier bug (hasta un nombre mal escrito). Atrapa solo el error esperado: `except ValueError:`. |
| **3. Archivo sin `encoding`** | `open(ruta, "w")` con texto `"Año"` | En algunos computadores la `ñ` se corrompe. Usa siempre `encoding="utf-8"`. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
```python
def leer(texto: str) -> int:
    try:
        return int(texto)
    except ValueError:
        return -1

class Caja:
    def __init__(self):
        self.cosas = []

a, b = Caja(), Caja()
a.cosas.append(leer("7"))
a.cosas.append(leer("siete"))
print(a.cosas, b.cosas)
```

¿Qué se imprime?

- **A)** `[7, -1] [7, -1]`
- **B)** `[7, -1] []`
- **C)** `[7] []` y luego un `ValueError`
- **D)** `[7, 'siete'] []`

*(Respuesta correcta: **B**. `"siete"` lanza `ValueError`, que se atrapa y devuelve `-1`; y cada `Caja` crea su propia lista en `__init__`. Abre ahora `week_00_python_from_zero/py0_09_reading_errors/starter.py`, sigue hasta `py0_12_files_and_modules/starter.py` y cierra con `mp00_rule_based_chatbot/starter.py`).*
