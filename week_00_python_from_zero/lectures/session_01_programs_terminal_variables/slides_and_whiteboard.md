# Cápsula OpenMAIC (20 min): Un Programa es una Receta Exacta

- **Curso:** CS-480 · **Módulo 00 (`week_00_python_from_zero`) · Sesión 1 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Programar es escribir instrucciones exactas que el computador sigue en orden; en Python las empaquetamos en funciones que reciben datos y devuelven (`return`) un resultado que las pruebas pueden revisar.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_00_python_from_zero/py0_01_first_program/starter.py` .. `py0_03_strings/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Por qué empezar aquí?

### Visual en Slide (Cero muros de texto)
```text
  Tú le dices a una persona:  "Hazme un té"          ──▶  ✅ entiende
  Tú le dices a un computador: "Hazme un té"         ──▶  💥 ¿qué es "té"? ¿cuánta agua? ¿en qué orden?

  Programa = receta EXACTA:
    1. hervir 250 ml de agua
    2. poner la bolsa en la taza
    3. verter el agua
    4. esperar 3 minutos
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar una receta con 4 pasos numerados y una flecha que entra a una caja "Python" y sale "resultado".
- Escribir encima: **"El computador no adivina: sigue órdenes al pie de la letra"**.

### Guion de Voz (Profesor IA)
> "No necesitas saber nada de computación para esta clase. Si alguna vez seguiste una receta, ya entiendes la idea central: un programa es una lista de pasos que se siguen en orden. La diferencia es que el computador es el ayudante más literal del mundo: no adivina nada."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Terminal, Archivo y Prueba

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    A["starter.py (tu receta)"] -->|"uv run pytest"| B["test_solution.py (el profe automático)"]
    B -->|"falla"| C["ROJO ✗: lee el mensaje"]
    B -->|"pasa"| D["VERDE ✓: siguiente función"]
    C -->|"corriges"| A
```

### Analogía Clave
- **La terminal es un chat con tu computador:** en vez de hacer clic, le escribes órdenes (`cd`, `ls`, `uv run pytest`).
- **`pytest` es un profe que corrige al instante:** revisa tu función con ejemplos y te dice cuáles pasaron. El rojo no es un fracaso: es la lista de lo que falta.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Funciones, Variables y Tipos

### Visual Comparativo en Pizarra
```text
1) Una función es una máquina con nombre:
       def saludar(nombre: str) -> str:
           return f"¡Hola, {nombre}!"
   "Ana" ──▶ [ saludar ] ──▶ "¡Hola, Ana!"

2) Una variable es una etiqueta pegada a un valor:
       edad = 35        (int)       precio = 9.99   (float)
       nombre = "Ana"   (str)       activo = True   (bool)

3) El tipo importa:
       "2" + "3"  ──▶ "23"     (texto pegado)
        2  +  3   ──▶  5       (suma)
       int("2") + int("3") ──▶ 5
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Mateo) pregunta:** *"Profe, si `print` ya muestra el resultado en la pantalla, ¿para qué existe `return`? ¿No es lo mismo?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. Dibuja una máquina que **muestra** el jugo en una vitrina (`print`) y otra que te **entrega** el vaso (`return`). Con la vitrina no puedes llevarte el jugo a otra parte.
  2. Muestra que `doble(saludar(...))` o `sumar(doble(2), 1)` solo funcionan si las funciones **devuelven**. Las pruebas también leen lo que devuelves: con `print` la función devuelve `None` y la prueba falla.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Errores Típicos del Día 1

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. `print` en vez de `return`** | `def hola_mundo(): print("¡Hola, mundo!")` | La función devuelve `None` y la prueba dice `assert None == '¡Hola, mundo!'`. Cambia `print(...)` por `return ...`. |
| **2. Sumar texto con números** | `edad = "30"` y luego `edad + 1` | `TypeError`. Convierte primero: `int(edad) + 1`. |
| **3. Contar desde 1** | `"Python"[1]` esperando `"P"` | En Python las posiciones empiezan en **0**: `"Python"[0]` es `"P"` y `"Python"[-1]` es `"n"`. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
```python
def misterio(texto: str) -> str:
    texto.upper()
    return texto[0] + "!"

print(misterio("hola"))
```

¿Qué se imprime?

- **A)** `HOLA!`
- **B)** `H!`
- **C)** `h!`
- **D)** Error, porque `texto[0]` no existe

*(Respuesta correcta: **C**. `.upper()` devuelve un texto **nuevo** que nadie guardó; `texto` sigue en minúsculas. Abre ahora `week_00_python_from_zero/py0_01_first_program/starter.py` y continúa con `py0_02_variables_and_types/starter.py` y `py0_03_strings/starter.py`).*
