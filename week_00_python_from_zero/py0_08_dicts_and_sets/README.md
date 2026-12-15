# `py0_08` — Diccionarios y Conjuntos (`py0_08_dicts_and_sets`)

- **Semana:** `week_00_python_from_zero` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `intro`

## Objetivo (En 2 líneas)
Usar `dict` para guardar pares **clave → valor** (como un diccionario real: palabra → definición) y `set` para colecciones sin repetidos.
Aprendes el patrón "contar cosas", uno de los más usados en programación.

## ¿Para qué te sirve?
Los LLMs responden en **JSON**, que en Python se lee como diccionarios: `{"rol": "usuario", "texto": "Hola"}`. Y en el Módulo 0B usarás diccionarios para construir cachés e índices de búsqueda.

```text
  edades = {"Ana": 31, "Luis": 25}
               │       │
             clave    valor

  edades["Ana"]           ──▶ 31
  edades["Eva"] = 40      ──▶ agrega (o reemplaza) una clave
  edades.get("Pepe", 0)   ──▶ 0   (si no existe, usa el valor por defecto)
  for nombre, edad in edades.items(): ...

  set("banana")           ──▶ {"b", "a", "n"}     (sin repetidos, sin orden)
  {"a", "b"} & {"b", "c"} ──▶ {"b"}               (intersección: lo que está en ambos)
```

## Conceptos Nuevos
- **Crear:** `{}` (diccionario vacío), `{"clave": valor}`.
- **Leer / escribir:** `d[clave]`, `d[clave] = valor`. Leer una clave que no existe lanza `KeyError`; para evitarlo usa `d.get(clave, defecto)`.
- **¿Existe?:** `clave in d`.
- **Recorrer:** `for clave, valor in d.items():`.
- **Conjunto (`set`):** `set()` vacío, `.add(x)`, `a & b` (en ambos), `a | b` (en cualquiera).

## Contrato de las Funciones (`starter.py`)

| Función | Devuelve | Ejemplo |
| :--- | :--- | :--- |
| `contar_palabras(texto)` | `dict[str, int]` | `contar_palabras("el gato y el perro")` → `{"el": 2, "gato": 1, "y": 1, "perro": 1}` |
| `palabra_mas_comun(texto)` | `str` | `"el"`; en empate gana la que apareció primero; texto vacío → `""` |
| `invertir(diccionario)` | `dict[str, str]` | `invertir({"uno": "one"})` → `{"one": "uno"}` |
| `letras_en_comun(a, b)` | `set[str]` | `letras_en_comun("Hola", "sol")` → `{"o", "l"}` (ignora mayúsculas y espacios) |
| `agrupar_por_largo(palabras)` | `dict[int, list[str]]` | `agrupar_por_largo(["sol", "mar", "luna"])` → `{3: ["sol", "mar"], 4: ["luna"]}` |

## Casos Borde que tu Código Debe Resistir
- `contar_palabras` pasa todo a minúsculas: `"Hola hola"` → `{"hola": 2}`.
- `contar_palabras("")` → `{}`.
- `letras_en_comun` no debe incluir el espacio `" "`.

## Cómo Probar tu Solución

```bash
uv run pytest week_00_python_from_zero/py0_08_dicts_and_sets/test_solution.py -v
```
