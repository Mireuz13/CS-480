# `py0_07` — Listas (`py0_07_lists`)

- **Semana:** `week_00_python_from_zero` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `intro`

## Objetivo (En 2 líneas)
Guardar muchos valores en una sola variable con `list`, recorrerlos, filtrarlos, ordenarlos y transformarlos.
Y entender la trampa más común: dos variables pueden apuntar a **la misma** lista.

## ¿Para qué te sirve?
Una conversación con un LLM es una lista de mensajes; los resultados de una búsqueda son una lista de documentos. En el primer ejercicio del Módulo 0A (`py_01`) construirás un contenedor que **copia** la lista para que nadie la modifique por accidente: esa idea empieza aquí.

```text
  numeros = [5, 2, 8]
  numeros.append(1)         ──▶ [5, 2, 8, 1]       (modifica la lista)
  sorted(numeros)           ──▶ [1, 2, 5, 8]       (lista NUEVA, la original queda igual)
  [n * n for n in numeros]  ──▶ [25, 4, 64, 1]     (comprensión de lista)

  ⚠ La trampa del alias:
  a = [1, 2]
  b = a              ──▶ a y b son LA MISMA caja      b.append(3) ──▶ a también es [1, 2, 3]
  c = list(a)        ──▶ c es una COPIA               c.append(4) ──▶ a no cambia
```

## Conceptos Nuevos
- **Crear:** `[]` (vacía), `[1, 2, 3]`. **Agregar:** `.append(x)`. **Largo:** `len(lista)`.
- **Índices y cortes** funcionan igual que en los textos: `lista[0]`, `lista[-1]`, `lista[:3]`.
- **Recorrer:** `for elemento in lista:`.
- **Ordenar:** `sorted(lista)` devuelve una lista nueva; `sorted(lista, reverse=True)` de mayor a menor.
- **Sumar todo:** `sum(lista)`.
- **Comprensión de lista (opcional pero útil):** `[x * 2 for x in lista if x > 0]`.
- **Copiar:** `list(lista)` o `lista.copy()`.

## Contrato de las Funciones (`starter.py`)

| Función | Devuelve | Ejemplo |
| :--- | :--- | :--- |
| `solo_pares(numeros)` | `list[int]` | `solo_pares([1, 2, 3, 4])` → `[2, 4]` |
| `cuadrados(numeros)` | `list[int]` | `cuadrados([1, -2, 3])` → `[1, 4, 9]` |
| `promedio(numeros)` | `float` | `promedio([4, 5, 6])` → `5.0`; lista vacía → `0.0` |
| `sin_duplicados(elementos)` | `list[str]` | `sin_duplicados(["a", "b", "a"])` → `["a", "b"]` (mantiene el orden) |
| `los_mas_grandes(numeros, n)` | `list[int]` | `los_mas_grandes([5, 1, 9, 3], 2)` → `[9, 5]` |
| `agregar_sin_modificar(lista, elemento)` | `list[str]` | devuelve una lista nueva con el elemento al final; la original queda intacta |

## Casos Borde que tu Código Debe Resistir
- Ninguna función debe modificar la lista que recibe (las pruebas lo revisan).
- `promedio([])` → `0.0` (no dividas por cero).
- `los_mas_grandes([2, 1], 5)` → `[2, 1]` (si pides más de los que hay, entrega todos).

## Cómo Probar tu Solución

```bash
uv run pytest week_00_python_from_zero/py0_07_lists/test_solution.py -v
```
