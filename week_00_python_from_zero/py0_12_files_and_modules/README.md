# `py0_12` — Archivos e `import` (`py0_12_files_and_modules`)

- **Semana:** `week_00_python_from_zero` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `intro`

## Objetivo (En 2 líneas)
Guardar y leer texto en archivos con `with open(...)`, y usar código que ya viene con Python mediante `import` (`math`, `datetime`, `pathlib`).
Con esto conoces todas las piezas que el Módulo 0A da por sabidas.

## ¿Para qué te sirve?
Los agentes guardan notas, historiales y resultados en disco, y nadie programa desde cero lo que ya existe: la "biblioteca estándar" de Python trae cientos de módulos listos para importar.

```text
  from pathlib import Path
  ruta = Path("notas.txt")

  with open(ruta, "w", encoding="utf-8") as archivo:   ◀── "w" = escribir (borra lo anterior)
      archivo.write("primera línea\n")
                                                         ◀── al salir del with, el archivo se cierra solo
  with open(ruta, "a", encoding="utf-8") as archivo:   ◀── "a" = agregar al final
      archivo.write("otra línea\n")

  with open(ruta, encoding="utf-8") as archivo:        ◀── por defecto = leer
      contenido = archivo.read()   ──▶ "primera línea\notra línea\n"

  import math            ──▶ math.sqrt(16)      ──▶ 4.0
  from datetime import date ──▶ date(2025, 3, 9).isoformat() ──▶ "2025-03-09"
```

## Conceptos Nuevos
- **`import modulo`** o **`from modulo import algo`**: traes código ya escrito. Los `import` van al inicio del archivo.
- **`Path`** (de `pathlib`): representa la ruta a un archivo.
- **`with open(ruta, modo, encoding="utf-8") as f:`**: abre el archivo y lo cierra solo al terminar, aunque ocurra un error. Siempre usa `encoding="utf-8"` para que las tildes y la ñ funcionen en cualquier computador.
- **Modos:** `"r"` leer (por defecto), `"w"` escribir desde cero, `"a"` agregar al final.
- **`"\n"`**: el carácter de salto de línea.

## Contrato de las Funciones (`starter.py`)

| Función | Devuelve | Ejemplo |
| :--- | :--- | :--- |
| `guardar_lineas(ruta, lineas)` | `None` | escribe cada línea terminada en `"\n"` (reemplaza el contenido anterior) |
| `agregar_linea(ruta, linea)` | `None` | agrega `linea + "\n"` al final (crea el archivo si no existe) |
| `leer_lineas(ruta)` | `list[str]` | líneas sin el `"\n"` y sin las líneas vacías; si el archivo no existe → `[]` |
| `raiz_redondeada(numero)` | `float` | `raiz_redondeada(2)` → `1.41` (usa `math.sqrt` y `round(x, 2)`) |
| `fecha_iso(anio, mes, dia)` | `str` | `fecha_iso(2025, 3, 9)` → `"2025-03-09"` (usa `datetime.date`) |

## Casos Borde que tu Código Debe Resistir
- Texto con tildes y ñ (`"Año nuevo, señal"`) debe guardarse y leerse igual.
- `guardar_lineas` dos veces seguidas deja solo lo de la segunda vez.
- `leer_lineas` de un archivo que no existe devuelve `[]` (pista: `ruta.exists()`).

## Cómo Probar tu Solución

```bash
uv run pytest week_00_python_from_zero/py0_12_files_and_modules/test_solution.py -v
```

Las pruebas usan `tmp_path`, una carpeta temporal que `pytest` crea y borra sola: no ensucian tu computador.
