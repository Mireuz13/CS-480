# `py0_02` — Variables y Tipos de Datos (`py0_02_variables_and_types`)

- **Semana:** `week_00_python_from_zero` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `intro`

## Objetivo (En 2 líneas)
Guardar valores en variables, hacer cálculos y convertir entre tipos (`int`, `float`, `str`, `bool`).
Al terminar sabrás por qué `"2" + "3"` da `"23"` y `2 + 3` da `5`.

## ¿Para qué te sirve?
Un modelo de lenguaje (LLM) siempre te responde **texto**. Si te dice `"42"` y tú necesitas sumarle 1, primero tienes que convertirlo a número. Confundir tipos es el error número uno de quien empieza.

```text
  variable = una etiqueta pegada a un valor

  precio = 1990          edad = "35"           activo = True
    │                      │                     │
    ▼                      ▼                     ▼
  int (entero)          str (texto!)          bool (verdadero/falso)

  int("35")   ──▶ 35        float("2.5") ──▶ 2.5       str(10) ──▶ "10"
  type(35).__name__ ──▶ "int"
```

## Conceptos Nuevos
- **Variable:** `base = 3` guarda el `3` con el nombre `base`. El `=` significa "guarda", no "es igual".
- **Tipos básicos:** `int` (enteros: `7`), `float` (con decimales: `7.5`), `str` (texto: `"7"`), `bool` (`True`/`False`).
- **Operadores:** `+ - * /` (la `/` siempre da `float`), `//` (división entera), `%` (resto), `**` (potencia).
- **Convertir:** `int("12")`, `float("3.5")`, `str(12)`.
- **Preguntar el tipo:** `type(valor).__name__` devuelve el nombre del tipo como texto.

## Contrato de las Funciones (`starter.py`)

| Función | Devuelve | Ejemplo |
| :--- | :--- | :--- |
| `area_rectangulo(base, altura)` | `float` | `area_rectangulo(3, 4.5)` → `13.5` |
| `celsius_a_fahrenheit(celsius)` | `float` | `celsius_a_fahrenheit(100)` → `212.0` (fórmula: `c * 9 / 5 + 32`) |
| `promedio_de_tres(a, b, c)` | `float` | `promedio_de_tres(4, 5, 6)` → `5.0` |
| `texto_a_entero(texto)` | `int` | `texto_a_entero("42")` → `42` |
| `nombre_del_tipo(valor)` | `str` | `nombre_del_tipo(3.0)` → `"float"` |

## Casos Borde que tu Código Debe Resistir
- `texto_a_entero(" 7 ")` (con espacios) debe dar `7`: `int()` ya ignora espacios a los lados.
- `nombre_del_tipo(True)` debe dar `"bool"` y `nombre_del_tipo("5")` debe dar `"str"`.
- `celsius_a_fahrenheit(-40)` da `-40.0` (¡el único punto donde ambas escalas coinciden!).

## Cómo Probar tu Solución

```bash
uv run pytest week_00_python_from_zero/py0_02_variables_and_types/test_solution.py -v
```
