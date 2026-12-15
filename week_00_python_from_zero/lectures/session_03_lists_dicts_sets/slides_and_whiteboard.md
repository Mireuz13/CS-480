# Cápsula OpenMAIC (20 min): Guardar Muchos Datos

- **Curso:** CS-480 · **Módulo 00 (`week_00_python_from_zero`) · Sesión 3 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Las listas guardan datos en orden, los diccionarios los encuentran por nombre y los conjuntos eliminan repetidos; y una variable no es una caja sino una etiqueta, por eso dos etiquetas pueden apuntar a la misma lista.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_00_python_from_zero/py0_07_lists/starter.py` .. `py0_08_dicts_and_sets/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Para qué sirve esto?

### Visual en Slide (Cero muros de texto)
```text
  Una conversación con un LLM, tal como la ve tu programa:

  mensajes = [                                              ◀── LISTA (en orden)
      {"rol": "sistema", "texto": "Eres amable"},           ◀── DICCIONARIOS (clave → valor)
      {"rol": "usuario", "texto": "¿Qué hora es?"},
  ]
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar una fila de casilleros numerados 0, 1, 2 (lista), una agenda con nombres y teléfonos (diccionario) y una bolsa de bolitas sin repetir (conjunto).

### Guion de Voz (Profesor IA)
> "Hasta ahora cada variable guardaba un solo dato. Pero una conversación tiene muchos mensajes, y cada mensaje tiene varias partes. Hoy aprendes las tres estructuras que vas a usar en todo el curso para guardar muchos datos a la vez."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Lista, Diccionario y Conjunto

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    A["list: [5, 2, 8]"] -->|"por posición"| A1["lista[0] → 5"]
    B["dict: {'Ana': 31}"] -->|"por clave"| B1["d['Ana'] → 31"]
    C["set: {'a', 'b'}"] -->|"¿está?"| C1["'a' in s → True"]
```

### Analogía Clave
- **Lista = fila de casilleros numerados:** el orden importa y se cuenta desde 0.
- **Diccionario = agenda de contactos:** buscas por **nombre** (clave), no por posición. Buscar un nombre que no está da `KeyError`; `.get(clave, defecto)` evita el error.
- **Conjunto = bolsa de bolitas únicas:** no guarda repetidos ni orden; sirve para preguntar "¿está?" y para comparar (`&` lo que está en ambos).

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: El Patrón "Contar Cosas" y la Trampa del Alias

### Visual Comparativo en Pizarra
```text
1) Contar palabras con un diccionario:
     conteo = {}
     for palabra in "el gato y el perro".split():
         conteo[palabra] = conteo.get(palabra, 0) + 1
     # {'el': 2, 'gato': 1, 'y': 1, 'perro': 1}

2) La trampa del alias:
     a = [1, 2]
     b = a            # b es OTRA ETIQUETA para la MISMA lista
     b.append(3)
     print(a)         # [1, 2, 3]  😱

     c = list(a)      # copia: lista NUEVA
     c.append(4)
     print(a)         # [1, 2, 3]  ✅ intacta
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Mateo) pregunta:** *"¿Por qué no uso siempre listas? Puedo guardar `["Ana", 31, "Luis", 25]` y buscar a Ana recorriendo la lista."*
- **Respuesta del Profesor IA en Pizarra:**
  1. Muestra que con la lista hay que recordar que la edad está "una posición después del nombre": un error de índice y mezclas datos de dos personas.
  2. Con un diccionario `edades["Ana"]` es directo, claro y, con millones de datos, muchísimo más rápido (lo medirás en el Módulo 0B).

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Modificar la lista que te prestaron** | `def ordenar(xs): xs.sort(); return xs` | Cambia la lista de quien llamó. Usa `sorted(xs)`, que devuelve una lista nueva. |
| **2. Promedio de una lista vacía** | `sum([]) / len([])` | `ZeroDivisionError`. Revisa primero si la lista está vacía. |
| **3. Clave que no existe** | `conteo[palabra] += 1` la primera vez | `KeyError`. Usa `conteo.get(palabra, 0) + 1`. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
```python
original = ["hola"]
copia = original
copia.append("chao")
conteo = {}
for x in original:
    conteo[x] = conteo.get(x, 0) + 1
print(len(original), conteo)
```

¿Qué se imprime?

- **A)** `1 {'hola': 1}`
- **B)** `2 {'hola': 1, 'chao': 1}`
- **C)** `2 {'hola': 2}`
- **D)** `KeyError`

*(Respuesta correcta: **B**. `copia = original` no copia: es la misma lista, así que `original` también recibió `"chao"`. Abre ahora `week_00_python_from_zero/py0_07_lists/starter.py` y continúa con `py0_08_dicts_and_sets/starter.py`).*
