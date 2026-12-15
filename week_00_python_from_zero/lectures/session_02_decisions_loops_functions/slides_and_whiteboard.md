# Cápsula OpenMAIC (20 min): Decidir, Repetir y Empaquetar

- **Curso:** CS-480 · **Módulo 00 (`week_00_python_from_zero`) · Sesión 2 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Todo programa se arma con tres piezas: decidir (`if / elif / else`), repetir (`for` / `while` con un acumulador) y empaquetar en funciones reutilizables; un agente de IA es exactamente un bucle que decide en cada vuelta.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_00_python_from_zero/py0_04_conditionals/starter.py` .. `py0_06_functions/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Para qué sirve esto?

### Visual en Slide (Cero muros de texto)
```text
  Un agente de IA, por dentro (Semana 9):

     ┌──────────────── repetir ────────────────┐
     │  1. pregunta al modelo                   │
     │  2. ¿pidió una herramienta?  ── if ──▶ ejecutarla
     │  3. ¿ya terminó?             ── if ──▶ salir del bucle
     └──────────────────────────────────────────┘

  Hoy aprendes las 3 piezas: if · bucles · funciones
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar un semáforo (decisión), una rueda girando (repetición) y una caja con etiqueta (función).

### Guion de Voz (Profesor IA)
> "Con lo de la clase pasada tu programa hace siempre lo mismo. Hoy le damos tres poderes: elegir un camino, repetir sin copiar y pegar, y guardar recetas con nombre para usarlas cuando quieras. Con esas tres piezas, literalmente, se construye un agente."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Decidir con `if`

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart TD
    A["nota = 5.3"] --> B{"¿nota >= 6.0?"}
    B -->|"sí"| C["muy bueno"]
    B -->|"no"| D{"¿nota >= 5.0?"}
    D -->|"sí"| E["bueno ✅ (se detiene aquí)"]
    D -->|"no"| F{"¿nota >= 4.0?"}
    F -->|"sí"| G["suficiente"]
    F -->|"no"| H["insuficiente"]
```

### Analogía Clave
- **Un `if / elif / else` es un portero con una lista:** revisa las condiciones **en orden** y deja pasar por la **primera** puerta que corresponda; las demás ni las mira.
- **La sangría (4 espacios) es la "cerca" del bloque:** lo que está más a la derecha pertenece al `if` de arriba.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Repetir y Empaquetar

### Visual Comparativo en Pizarra
```text
1) for + acumulador:
     total = 0
     for numero in range(1, 4):     # 1, 2, 3   (el 4 NO entra)
         total = total + numero
     # vueltas: 0→1→3→6

2) while: repite MIENTRAS la condición sea verdadera
     n = 3
     while n > 0:
         n = n - 1                  # ¡sin esta línea, nunca termina! (Ctrl + C)

3) función con valores por defecto:
     def precio_final(precio, iva=0.19, descuento=0.0): ...
     precio_final(1000)                 ──▶ 1190.0
     precio_final(1000, descuento=0.1)  ──▶ 1071.0
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Mateo) pregunta:** *"¿Para qué hago un `for` si puedo escribir `1 + 2 + 3 + 4` a mano? ¿Y para qué una función si puedo copiar el código donde lo necesite?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. Cambia el problema a "suma del 1 al 1.000.000": a mano es imposible; con `for` es la misma línea.
  2. Copia una fórmula con un error en 5 lugares y luego hay que corregirla en los 5. Con una función se corrige en un solo lugar.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Orden de los `elif`** | Revisar `nota >= 4.0` antes que `nota >= 6.0` | Un 6.5 cae en "suficiente" porque gana la **primera** condición verdadera. Ordena de la más exigente a la menos exigente. |
| **2. `range` no incluye el final** | `range(1, n)` para sumar del 1 al `n` | Falta el `n`. Usa `range(1, n + 1)`. |
| **3. `=` vs `==`** | `if nota = 7:` | `SyntaxError`. `=` guarda un valor; `==` compara. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
```python
total = 0
for i in range(1, 5):
    if i % 2 == 0:
        total = total + i
print(total)
```

¿Qué se imprime?

- **A)** `4`
- **B)** `6`
- **C)** `10`
- **D)** `2`

*(Respuesta correcta: **B**. `range(1, 5)` da 1, 2, 3, 4; solo 2 y 4 son pares, y 2 + 4 = 6. Abre ahora `week_00_python_from_zero/py0_04_conditionals/starter.py` y continúa con `py0_05_loops/starter.py` y `py0_06_functions/starter.py`).*
