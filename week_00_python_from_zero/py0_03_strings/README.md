# `py0_03` — Trabajar con Texto (`py0_03_strings`)

- **Semana:** `week_00_python_from_zero` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `intro`

## Objetivo (En 2 líneas)
Manipular texto (`str`): mayúsculas, quitar espacios, tomar letras sueltas, cortar trozos y dividir en palabras.
Es la habilidad que más vas a usar con LLMs, porque todo lo que entra y sale de un modelo es texto.

## ¿Para qué te sirve?
Antes de mandarle un mensaje a un modelo hay que limpiarlo; cuando responde, hay que cortar y revisar su respuesta. Todo eso es trabajo con `str`.

```text
  texto = "Python"
  índice:   0   1   2   3   4   5
            P   y   t   h   o   n
  negativo:-6  -5  -4  -3  -2  -1

  texto[0]   ──▶ "P"        texto[-1]  ──▶ "n"
  texto[0:2] ──▶ "Py"       texto[::-1]──▶ "nohtyP"   (al revés)
  "  Hola ".strip() ──▶ "Hola"      "a b  c".split() ──▶ ["a", "b", "c"]
```

## Conceptos Nuevos
- **Métodos de texto:** `.upper()`, `.lower()`, `.strip()`, `.replace("a", "b")`, `.split()`.
- **Índices:** `texto[0]` es la primera letra; `texto[-1]` la última. ¡Se cuenta desde 0!
- **Cortes (*slices*):** `texto[inicio:fin]` (el `fin` no se incluye). `texto[::-1]` lo invierte.
- **Largo:** `len(texto)`.
- **Inmutable:** los métodos **no cambian** el texto original, devuelven uno nuevo. Hay que guardarlo: `limpio = sucio.strip()`.

## Contrato de las Funciones (`starter.py`)

| Función | Devuelve | Ejemplo |
| :--- | :--- | :--- |
| `gritar(texto)` | `str` | `gritar("hola")` → `"HOLA!"` |
| `iniciales(nombre, apellido)` | `str` | `iniciales("ada", "lovelace")` → `"A.L."` |
| `limpiar(texto)` | `str` | `limpiar("  HoLa Mundo  ")` → `"hola mundo"` |
| `contar_palabras(texto)` | `int` | `contar_palabras("uno  dos tres")` → `3` |
| `es_palindromo(texto)` | `bool` | `es_palindromo("Anita lava la tina")` → `True` |

## Casos Borde que tu Código Debe Resistir
- `contar_palabras("")` y `contar_palabras("   ")` deben dar `0` (pista: `.split()` sin argumentos ya lo maneja).
- `es_palindromo` ignora mayúsculas y espacios: `"Ana"` y `"Anita lava la tina"` son palíndromos.
- `iniciales` siempre devuelve mayúsculas, aunque el nombre venga en minúsculas.

## Cómo Probar tu Solución

```bash
uv run pytest week_00_python_from_zero/py0_03_strings/test_solution.py -v
```
