# Paso 0: La Terminal, la Instalación y tu Primera Prueba

> Tiempo estimado: **30 minutos**, una sola vez. Si algo falla, copia el mensaje de error completo y pregúntale al Tutor Socrático (ver [`docs/STUDENT_GUIDE.md`](../docs/STUDENT_GUIDE.md)) o a tu profesor.

## 1. ¿Qué es programar?

Un programa es una **lista de instrucciones** que el computador sigue al pie de la letra, en orden. El computador no adivina: si escribes `pirnt` en vez de `print`, no entiende. Por eso programar es, sobre todo, escribir instrucciones **muy precisas** y revisar con calma cuando algo falla.

**Python** es el idioma en que escribiremos esas instrucciones. Es el lenguaje más usado para inteligencia artificial y uno de los más fáciles de leer.

```text
  tu archivo .py  ──▶  Python (el intérprete) lo lee línea por línea  ──▶  resultado
```

## 2. ¿Qué es la terminal?

La **terminal** (también "consola" o "línea de comandos") es una ventana donde le das órdenes al computador **escribiendo** en vez de hacer clic. Todo el curso se maneja con unos pocos comandos.

| Sistema | Cómo abrirla |
| :--- | :--- |
| **Windows** | Menú Inicio → escribe `PowerShell` → Enter |
| **macOS** | `Cmd + Espacio` → escribe `Terminal` → Enter |
| **Linux** | `Ctrl + Alt + T` (o busca "Terminal") |
| **VS Code** (cualquier sistema) | Menú `Terminal` → `New Terminal` |

### Los 4 comandos que necesitas

| Comando | Qué hace | Ejemplo |
| :--- | :--- | :--- |
| `pwd` | Muestra en qué carpeta estás | `pwd` |
| `ls` | Lista lo que hay en la carpeta actual (en Windows `dir` también sirve) | `ls` |
| `cd carpeta` | Entra a una carpeta | `cd Documentos` |
| `cd ..` | Sube a la carpeta anterior | `cd ..` |

**Truco:** escribe las primeras letras de una carpeta y presiona `Tab`: la terminal completa el nombre. Con la flecha `↑` repites el comando anterior.

## 3. Instalar `uv` (y Python con él)

[`uv`](https://docs.astral.sh/uv/) es la herramienta que usa el curso para instalar Python y todas las librerías en la versión correcta. **No necesitas instalar Python aparte**: `uv` lo hace por ti.

**macOS o Linux** (pega esto en la terminal y presiona Enter):
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**Windows** (en PowerShell):
```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

**Cierra la terminal y ábrela de nuevo**, y comprueba que quedó instalado:
```bash
uv --version
```
Si ves algo como `uv 0.x.y`, vas bien. Si dice "command not found" / "no se reconoce", cierra y abre la terminal otra vez (o reinicia el computador).

## 4. Descargar el curso y abrirlo en VS Code

1. Instala **[Visual Studio Code](https://code.visualstudio.com/)** (el editor donde escribirás tu código).
2. Descarga el repositorio del curso: botón verde **`Code` → `Download ZIP`** en GitHub y descomprímelo (o, si ya sabes usar git, `git clone`).
3. En VS Code: `File → Open Folder...` y elige la carpeta del curso.
4. Acepta instalar las **extensiones recomendadas** cuando VS Code te lo ofrezca (la más importante es *Python*).
5. Abre una terminal dentro de VS Code (`Terminal → New Terminal`). Ya estás parado en la carpeta del curso.

## 5. Preparar el entorno (una vez)

En la terminal de VS Code:
```bash
uv sync --extra dev
```
Esto descarga Python y las librerías del curso dentro de una carpeta `.venv`. La primera vez puede tardar unos minutos.

## 6. Tu primera prueba

```bash
uv run pytest week_00_python_from_zero/py0_01_first_program -v
```

Vas a ver muchas líneas en **rojo** que terminan en algo como `13 failed`. **Eso es lo esperado**: todavía no escribiste nada. Cada línea `FAILED` es una prueba esperando que completes una función.

```text
FAILED .../test_solution.py::test_hola_mundo_devuelve_el_texto_exacto - NotImplementedError: TODO: ...
                                     ▲                                          ▲
                        nombre de la prueba (qué se revisa)          por qué falló (aún no está hecho)
```

Ahora abre [`py0_01_first_program/README.md`](./py0_01_first_program/README.md) y sigue sus instrucciones. Cuando veas `13 passed` en verde, terminaste tu primer ejercicio. 🎉

## 7. Ejecutar un archivo de Python suelto

Además de las pruebas, puedes ejecutar cualquier archivo `.py`:
```bash
uv run python mi_archivo.py
```
Y para probar cosas rápidas, abre el modo interactivo con `uv run python` (escribe `exit()` para salir):
```text
>>> 2 + 3
5
>>> "hola".upper()
'HOLA'
```

## Problemas Frecuentes

| Síntoma | Solución |
| :--- | :--- |
| `uv: command not found` / "no se reconoce" | Cierra y abre la terminal. Si persiste, reinstala `uv` con el comando del paso 3. |
| `file or directory not found: week_00_...` | No estás en la carpeta del curso. Usa `pwd` y `cd` hasta llegar a ella (debe contener `pyproject.toml`). |
| En Windows, PowerShell no deja ejecutar scripts | Usa el comando del paso 3 tal cual: incluye `-ExecutionPolicy ByPass`. |
| VS Code subraya todo en rojo | Abajo a la derecha elige el intérprete `.venv` (o `Ctrl+Shift+P` → `Python: Select Interpreter`). |
| El programa no termina nunca | Un `while` que no se detiene: presiona `Ctrl + C` en la terminal. |
