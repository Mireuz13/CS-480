# `py0_01` — Tu Primer Programa (`py0_01_first_program`)

- **Semana:** `week_00_python_from_zero` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `intro`

## Objetivo (En 2 líneas)
Escribir tus primeras 4 funciones en Python y ver cómo las pruebas pasan de **rojo** (fallan) a **verde** (pasan).
Aprendes qué es una función, qué hace `return` y en qué se diferencia de `print`.

## ¿Para qué te sirve?
Todo el curso funciona igual que este ejercicio: abres `starter.py`, completas funciones y corres `pytest`.
Si dominas este ciclo hoy, el resto del curso es "solo" aprender qué escribir dentro de cada función.

```text
  starter.py (tu código)          test_solution.py (el profe automático)
  ┌───────────────────────┐       ┌───────────────────────────────────┐
  │ def saludar(nombre):  │ ◀──── │ assert saludar("Ana") == "¡Hola, Ana!" │
  │     return ...        │       └───────────────────────────────────┘
  └───────────────────────┘              │
                                         ▼
                                rojo ✗  ──(arreglas)──▶  verde ✓
```

## Conceptos Nuevos (lee esto primero)

1. **Función:** una "máquina" con nombre. Le entregas datos (*parámetros*) y te devuelve un resultado.
   ```python
   def doble(numero: int) -> int:   # "numero: int" = esperamos un número entero
       return numero * 2            # return = "esto es lo que devuelvo"
   ```
2. **`return` vs `print`:** `print(...)` solo muestra texto en la pantalla. `return` entrega el valor a quien llamó la función. Las pruebas revisan lo que **devuelves**, no lo que imprimes.
3. **Texto (`str`):** va entre comillas: `"Hola"`. Para meter una variable dentro de un texto usa un *f-string*: `f"Hola, {nombre}"`.
4. **La línea `raise NotImplementedError(...)`** significa "todavía no está hecho". **Bórrala** y escribe tu código en su lugar.
5. **La línea `from __future__ import annotations`** al inicio del archivo: déjala tal cual, no la toques.

## Contrato de las Funciones (`starter.py`)

| Función | Recibe | Devuelve | Ejemplo |
| :--- | :--- | :--- | :--- |
| `hola_mundo()` | nada | `str` | `"¡Hola, mundo!"` |
| `saludar(nombre)` | un `str` | `str` | `saludar("Ana")` → `"¡Hola, Ana!"` |
| `sumar(a, b)` | dos `int` | `int` | `sumar(2, 3)` → `5` |
| `doble(numero)` | un `int` | `int` | `doble(-4)` → `-8` |

## Casos Borde que tu Código Debe Resistir
- `saludar("")` debe devolver `"¡Hola, !"` (no te preocupes por nombres vacíos todavía).
- `sumar` y `doble` con números negativos y con `0`.
- Los signos `¡` y `!` cuentan: el texto debe ser **exactamente** igual.

## Cómo Probar tu Solución

```bash
uv run pytest week_00_python_from_zero/py0_01_first_program/test_solution.py -v
```

Lee la salida así: cada línea con `PASSED` es una prueba en verde; cada `FAILED` te dice qué esperaba (`assert ... == ...`) y qué recibió.
