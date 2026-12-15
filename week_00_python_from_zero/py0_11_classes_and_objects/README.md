# `py0_11` — Clases y Objetos (`py0_11_classes_and_objects`)

- **Semana:** `week_00_python_from_zero` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `intro`

## Objetivo (En 2 líneas)
Crear tus propios tipos de datos con `class`: un `Mensaje` y una `Conversacion` que guarda mensajes, igual que el historial de un chat con un LLM.
Es el puente directo a `py_01_data_model_dunders`, el primer ejercicio del Módulo 0A.

## ¿Para qué te sirve?
Casi todo el código del curso está organizado en clases: clientes de modelos, historiales, herramientas, agentes. Una clase junta **datos** (atributos) y **acciones** (métodos) que van juntos.

```text
  class Mensaje:                         ◀── el "molde"
      def __init__(self, rol, texto):    ◀── se ejecuta al crear cada objeto
          self.rol = rol                 ◀── atributos: datos guardados en el objeto
          self.texto = texto

  m = Mensaje("usuario", "Hola")         ◀── un "objeto" hecho con el molde
  m.rol  ──▶ "usuario"
  m.describir() ──▶ "[usuario] Hola"     ◀── método: una función que vive en el objeto

  Conversacion
  ┌─────────────────────────────────────────────┐
  │ self.mensajes = [ Mensaje, Mensaje, ... ]   │
  │ agregar(rol, texto) · cantidad() · ultimo() │
  └─────────────────────────────────────────────┘
```

## Conceptos Nuevos
- **`class Nombre:`** define un tipo nuevo. Por convención el nombre va en `MayusculaInicial`.
- **`__init__(self, ...)`**: el constructor. `self` es "este objeto en particular".
- **Atributos:** `self.algo = valor` dentro de los métodos.
- **Métodos:** funciones definidas dentro de la clase; siempre reciben `self` primero.
- **Cada objeto tiene sus propios datos:** dos conversaciones distintas no deben compartir mensajes. Por eso la lista se crea **dentro** de `__init__`.

## Contrato de las Clases (`starter.py`)

1. `Mensaje(rol: str, texto: str)`
   - Roles válidos: `"usuario"`, `"asistente"`, `"sistema"`. Cualquier otro → `ValueError("Rol inválido: <rol>")`.
   - Guarda `rol` y `texto` como atributos.
   - `describir() -> str`: devuelve `"[rol] texto"`.
2. `Conversacion()`
   - Atributo `mensajes: list[Mensaje]`, vacío al crear.
   - `agregar(rol, texto) -> Mensaje`: crea el `Mensaje`, lo guarda al final y lo devuelve.
   - `cantidad() -> int`: número de mensajes.
   - `ultimo() -> Mensaje | None`: el último mensaje, o `None` si no hay.
   - `de_rol(rol) -> list[Mensaje]`: los mensajes de ese rol, en orden.
   - `transcripcion() -> str`: todas las descripciones unidas con saltos de línea (`"\n"`).

## Casos Borde que tu Código Debe Resistir
- Dos `Conversacion()` creadas por separado no comparten mensajes.
- `agregar` con un rol inválido lanza `ValueError` y **no** agrega nada.
- `transcripcion()` de una conversación vacía → `""`.

En el Módulo 0A aprenderás a hacer que `len(conversacion)` y `for m in conversacion` funcionen directamente, con métodos especiales como `__len__` y `__iter__`.

## Cómo Probar tu Solución

```bash
uv run pytest week_00_python_from_zero/py0_11_classes_and_objects/test_solution.py -v
```
