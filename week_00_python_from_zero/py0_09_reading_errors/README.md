# `py0_09` — Leer Errores y Arreglar Bugs (`py0_09_reading_errors`)

- **Semana:** `week_00_python_from_zero` · **Modo:** `debug` · **Stack:** `stdlib` · **Dificultad:** `intro`

## Objetivo (En 2 líneas)
Esta vez `starter.py` **ya está escrito**, pero tiene 4 bugs (errores). Tu trabajo es leer lo que dicen las pruebas y el *traceback*, encontrar la línea culpable y corregirla.
Es tu primer ejercicio de modo `debug`, el mismo formato que verás en las Semanas 2, 5 y 10.

## ¿Para qué te sirve?
Programar es, en buena parte, leer errores con calma. Quien sabe leer un *traceback* arregla en 2 minutos lo que a otra persona le toma una tarde.

## Cómo Leer un *Traceback* (léelo de **abajo hacia arriba**)

```text
Traceback (most recent call last):
  File ".../starter.py", line 67, in ultimo_elemento      ◀── 2) DÓNDE: archivo y número de línea
    return lista[len(lista)]                               ◀── 3) la línea exacta que falló
IndexError: list index out of range                        ◀── 1) QUÉ pasó (empieza leyendo aquí)
```

## Cómo Leer una Prueba que Falla en `pytest`

```text
>       assert mod.contar_aprobados([4.0, 3.5, 6.1]) == 2
E       assert 1 == 2                   ◀── tu código devolvió 1, la prueba esperaba 2
E        +  where 1 = contar_aprobados([4.0, 3.5, 6.1])
```

## Errores Típicos que Conviene Reconocer

| Error | Qué significa casi siempre |
| :--- | :--- |
| `NameError: name 'x' is not defined` | Escribiste mal un nombre o usas una variable antes de crearla. |
| `TypeError: can only concatenate str (not "int") to str` | Mezclaste texto y número: usa `str(n)` o un f-string. |
| `IndexError: list index out of range` | Pediste una posición que no existe (recuerda: la última es `len - 1`). |
| `KeyError: 'clave'` | Esa clave no está en el diccionario. |
| `IndentationError` | La sangría (espacios a la izquierda) no cuadra. |
| `SyntaxError` | Falta un `:`, un paréntesis o unas comillas. |
| *Ningún error, pero el resultado está mal* | Bug **silencioso**: el más peligroso. Solo una prueba lo detecta. |

## Los 4 Bugs a Cazar (`starter.py`)

| Función | Qué debería hacer | Pista |
| :--- | :--- | :--- |
| `promedio_notas(notas)` | Promedio de todas las notas | Una nota se queda fuera de la suma. |
| `contar_aprobados(notas, minimo=4.0)` | Cuenta notas **mayores o iguales** al mínimo | Un 4.0 debería aprobar. |
| `buscar_posicion(lista, objetivo)` | Posición del objetivo o `-1` si no está | Mira la sangría del último `return`. |
| `ultimo_elemento(lista)` | Último elemento (o `""` si la lista está vacía) | Este sí lanza un error: lee el traceback. |

## Reglas del Modo `debug`
- Cambia lo **mínimo** necesario: casi siempre es una sola línea por bug.
- Antes de corregir, escribe en un comentario cuál era la causa (por ejemplo `# bug: el rango empezaba en 1`). Esa es la "autopsia" que pedimos en el curso.

## Cómo Probar tu Solución

```bash
uv run pytest week_00_python_from_zero/py0_09_reading_errors/test_solution.py -v
```
