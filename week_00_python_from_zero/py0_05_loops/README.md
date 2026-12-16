# `py0_05` — Repetir con Bucles (`py0_05_loops`)

- **Semana:** `week_00_python_from_zero` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `intro`

## Objetivo (En 2 líneas)
Repetir instrucciones sin copiar y pegar, usando `for` (recorrer algo) y `while` (repetir mientras se cumpla una condición).
Aprendes el patrón del **acumulador**: una variable que va juntando el resultado vuelta a vuelta.

## ¿Para qué te sirve?
El corazón de un agente es un bucle: "pide al modelo → ejecuta herramienta → revisa → repite hasta terminar". En la Semana 9 vas a escribir ese bucle; hoy aprendes la base.

```text
  total = 0                         ◀── 1) acumulador parte en "vacío"
  for numero in range(1, 4):        ◀── 2) numero toma 1, luego 2, luego 3
      total = total + numero        ◀── 3) se actualiza en cada vuelta

  vuelta 1: numero=1  total=0+1=1
  vuelta 2: numero=2  total=1+2=3
  vuelta 3: numero=3  total=3+3=6   ──▶ resultado: 6
```

## Conceptos Nuevos
- **`for x in algo:`** recorre cada elemento (cada letra de un texto, cada número de un `range`).
- **`range(inicio, fin)`** genera números desde `inicio` hasta `fin - 1`. `range(1, 4)` → 1, 2, 3.
- **`while condición:`** repite mientras la condición sea verdadera. ¡Asegúrate de que alguna vez sea falsa o el programa nunca termina! (si pasa, detenlo con `Ctrl + C`).
- **Acumulador:** `total = 0` (para sumar), `producto = 1` (para multiplicar), `texto = ""` (para juntar texto).
- **`in`** para preguntar si algo está dentro de otro: `"a" in "aeiou"` → `True`.

## Contrato de las Funciones (`starter.py`)

| Función | Devuelve | Ejemplo |
| :--- | :--- | :--- |
| `sumar_hasta(n)` | `int` | `sumar_hasta(4)` → `10` (1+2+3+4); si `n <= 0` → `0` |
| `factorial(n)` | `int` | `factorial(5)` → `120`; `factorial(0)` → `1` |
| `contar_vocales(texto)` | `int` | `contar_vocales("Murciélago")` → `5` (cuenta mayúsculas y tildes) |
| `cuenta_regresiva(n)` | `str` | `cuenta_regresiva(3)` → `"3, 2, 1, ¡despegue!"` (usa `while`) |

## Casos Borde que tu Código Debe Resistir
- `sumar_hasta(0)` y `sumar_hasta(-5)` → `0`.
- `contar_vocales("")` → `0`; las vocales con tilde (`á é í ó ú`) y la `ü` también cuentan.
- `cuenta_regresiva(0)` → `"¡despegue!"` (sin comas ni números).

## Cómo Probar tu Solución

```bash
uv run pytest week_00_python_from_zero/py0_05_loops/test_solution.py -v
```
