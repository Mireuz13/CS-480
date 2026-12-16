# `py0_04` — Tomar Decisiones con `if` (`py0_04_conditionals`)

- **Semana:** `week_00_python_from_zero` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `intro`

## Objetivo (En 2 líneas)
Hacer que tu programa elija un camino u otro según los datos, con `if`, `elif` y `else`.
Aprendes a comparar (`==`, `<`, `>=`) y a combinar condiciones (`and`, `or`, `not`).

## ¿Para qué te sirve?
Un agente decide todo el tiempo: "¿la respuesta trae un error? → reintenta", "¿se acabó el presupuesto? → detente". Cada una de esas decisiones es un `if`.

```text
             nota = 5.3
                 │
      ¿nota < 1 o nota > 7? ──sí──▶ "nota inválida"
                 │ no
      ¿nota >= 6.0? ─────────sí──▶ "muy bueno"
                 │ no
      ¿nota >= 5.0? ─────────sí──▶ "bueno"        ◀── se detiene en el PRIMER "sí"
                 │ no
      ¿nota >= 4.0? ─────────sí──▶ "suficiente"
                 │ no
              "insuficiente"
```

## Conceptos Nuevos
- **Comparar:** `==` (igual), `!=` (distinto), `<`, `>`, `<=`, `>=`. ¡Ojo! `=` guarda, `==` compara.
- **Bloques con sangría:** lo que va dentro de un `if` se escribe 4 espacios más a la derecha. Python usa la sangría para saber qué está "adentro".
- **`if / elif / else`:** se revisan en orden y solo se ejecuta el **primer** bloque cuya condición sea verdadera.
- **Combinar:** `edad >= 18 and tiene_carnet`, `es_feriado or es_domingo`, `not lloviendo`.
- **Resto `%`:** `n % 2 == 0` es la forma clásica de saber si un número es par.

## Contrato de las Funciones (`starter.py`)

| Función | Devuelve | Ejemplo |
| :--- | :--- | :--- |
| `es_par(numero)` | `bool` | `es_par(4)` → `True` |
| `mayor_de_tres(a, b, c)` | `int` | `mayor_de_tres(3, 9, 2)` → `9` (**sin** usar `max`) |
| `clasificar_edad(edad)` | `str` | `"inválida"` (<0), `"infancia"` (0–12), `"adolescencia"` (13–17), `"adultez"` (18–64), `"persona mayor"` (65+) |
| `nota_a_concepto(nota)` | `str` | Escala chilena 1.0–7.0, ver diagrama de arriba |
| `precio_con_descuento(precio, es_estudiante, es_primera_compra)` | `float` | 10% por estudiante, 5% por primera compra, 15% si son ambas; redondea a 2 decimales con `round(x, 2)` |

## Casos Borde que tu Código Debe Resistir
- Los límites exactos: edad `12`, `13`, `17`, `18`, `64`, `65`; nota `4.0`, `5.0`, `6.0`, `7.0`.
- `nota_a_concepto(0.5)` y `nota_a_concepto(7.5)` → `"nota inválida"`.
- `mayor_de_tres` con números repetidos o negativos.

## Cómo Probar tu Solución

```bash
uv run pytest week_00_python_from_zero/py0_04_conditionals/test_solution.py -v
```
