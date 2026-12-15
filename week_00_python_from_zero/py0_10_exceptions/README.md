# `py0_10` — Manejar Errores con `try` / `except` (`py0_10_exceptions`)

- **Semana:** `week_00_python_from_zero` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `intro`

## Objetivo (En 2 líneas)
Atrapar errores esperables (`try` / `except`) para que tu programa no se caiga, y lanzar tus propios errores (`raise`) con un mensaje claro.
Es el paso previo directo a `py_10_exception_hierarchy` del Módulo 0A.

## ¿Para qué te sirve?
Las APIs de modelos fallan: se corta internet, el modelo responde con texto mal formado, se acaba la cuota. Un agente robusto **espera** esos errores y decide qué hacer en vez de explotar.

```text
  try:
      edad = int(texto)          ◀── intento algo que PUEDE fallar
  except ValueError:
      edad = 0                   ◀── plan B si falló con ValueError
                                     (si no falló, este bloque se salta)

  raise ValueError("La edad no puede ser negativa")   ◀── yo aviso que algo está mal
```

## Conceptos Nuevos
- **`try` / `except TipoDeError:`**: si el bloque `try` lanza ese tipo de error, se ejecuta el bloque `except`.
- **Atrapa solo lo que esperas:** `except ValueError:` es mejor que `except:` a secas (que esconde bugs reales).
- **`raise ValueError("mensaje")`**: lanza un error a propósito. Quien llama a tu función se entera de qué salió mal.
- **`raise ... from error`**: lanza un error nuevo y conserva el original como causa (lo verás a fondo en 0A).
- **`None`**: el valor "nada". Útil para decir "no hay resultado".

## Contrato de las Funciones (`starter.py`)

| Función | Devuelve / Lanza | Ejemplo |
| :--- | :--- | :--- |
| `dividir_seguro(a, b)` | `float \| None` | `dividir_seguro(10, 4)` → `2.5`; `dividir_seguro(1, 0)` → `None` (usa `try/except ZeroDivisionError`) |
| `leer_edad(texto)` | `int` o lanza `ValueError` | `leer_edad("30")` → `30`; `"treinta"` → `ValueError("La edad debe ser un número entero")`; fuera de 0–150 → `ValueError("La edad debe estar entre 0 y 150")` |
| `obtener_precio(catalogo, producto)` | `float` o lanza `KeyError` | si no existe: `KeyError("Producto no encontrado: <producto>")` |
| `convertir_todos(textos)` | `tuple[list[int], list[str]]` | `convertir_todos(["1", "x", "3"])` → `([1, 3], ["x"])` |

## Casos Borde que tu Código Debe Resistir
- `leer_edad(" 42 ")` → `42` (espacios a los lados son aceptables).
- `leer_edad("-1")` y `leer_edad("151")` lanzan el error de rango; `"0"` y `"150"` son válidos.
- `convertir_todos([])` → `([], [])`.

## Cómo Probar tu Solución

```bash
uv run pytest week_00_python_from_zero/py0_10_exceptions/test_solution.py -v
```
