# `py0_06` — Funciones a Fondo (`py0_06_functions`)

- **Semana:** `week_00_python_from_zero` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `intro`

## Objetivo (En 2 líneas)
Diseñar funciones más útiles: parámetros con valor por defecto, devolver dos valores a la vez y llamar funciones desde otras funciones.
Además verás que una función es un valor más: se puede pasar como parámetro a otra.

## ¿Para qué te sirve?
En la Semana 7 vas a describir funciones para que un LLM las use como **herramientas** (*tools*). Y en el Módulo 0A vas a escribir *decoradores*, que son funciones que reciben funciones. Ambas ideas nacen aquí.

```text
  def precio_final(precio, iva=0.19, descuento=0.0):     ◀── valores por defecto
      ...

  precio_final(1000)                   ──▶ usa iva=0.19, descuento=0.0
  precio_final(1000, descuento=0.1)    ──▶ cambia solo el descuento (argumento por nombre)

  def aplicar_dos_veces(funcion, valor):
      return funcion(funcion(valor))

  aplicar_dos_veces(doble, 3) ──▶ doble(doble(3)) ──▶ doble(6) ──▶ 12
```

## Conceptos Nuevos
- **Valores por defecto:** `def f(x, iva=0.19)`: si no entregas `iva`, vale `0.19`.
- **Argumentos por nombre:** `f(100, descuento=0.1)` deja claro qué valor es cuál.
- **Devolver dos cosas:** `return menor, mayor` devuelve una *tupla* `(menor, mayor)`. Quien llama puede escribir `a, b = minimo_y_maximo(...)`.
- **Reutilizar:** si ya escribiste `es_bisiesto`, úsala dentro de `dias_del_mes` en vez de repetir la lógica.
- **Funciones como valores:** `doble` (sin paréntesis) es la función; `doble(3)` es llamarla.

## Contrato de las Funciones (`starter.py`)

| Función | Devuelve | Ejemplo |
| :--- | :--- | :--- |
| `precio_final(precio, iva=0.19, descuento=0.0)` | `float` | `precio_final(1000)` → `1190.0` (primero descuento, luego IVA, redondea a 2 decimales) |
| `minimo_y_maximo(a, b, c)` | `tuple[int, int]` | `minimo_y_maximo(4, -1, 9)` → `(-1, 9)` |
| `es_bisiesto(anio)` | `bool` | divisible por 4, salvo los divisibles por 100 que no lo son por 400 |
| `dias_del_mes(mes, anio)` | `int` | `dias_del_mes(2, 2024)` → `29`; mes fuera de 1–12 → `0` |
| `aplicar_dos_veces(funcion, valor)` | `int` | `aplicar_dos_veces(doble, 3)` → `12` |

## Casos Borde que tu Código Debe Resistir
- `es_bisiesto(1900)` → `False`, `es_bisiesto(2000)` → `True`.
- `dias_del_mes(13, 2024)` y `dias_del_mes(0, 2024)` → `0`.
- `precio_final(1000, iva=0.0, descuento=0.5)` → `500.0`.

## Cómo Probar tu Solución

```bash
uv run pytest week_00_python_from_zero/py0_06_functions/test_solution.py -v
```
