# `py_01` — Protocolo de Contenedores con `TokenBuffer` (`py_01_data_model_dunders`)

- **Semana:** `week_00a_python_mastery` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Implementar la clase inmutable tipo secuencia `TokenBuffer` usando los métodos especiales (*dunders*) de Python (`__len__`, `__iter__`, `__getitem__`, `__repr__`, `__eq__`, `__add__`) y la propiedad `total_chars`.

## ¿Qué se rompe en producción sin esto?
Cuando gestionas ventanas de contexto de un LLM como listas crudas de strings, cualquier función auxiliar puede mutar el historial compartiendo referencias (`tokens.append(...)`), los *slices* devuelven `list` perdiendo tus métodos de dominio (`total_chars`), y pasar por accidente un `str` suelto (`TokenBuffer("hola")`) fragmenta el texto en caracteres individuales (`['h', 'o', 'l', 'a']`).

```text
  a = TokenBuffer(["<sys>", "Hola"])
  b = TokenBuffer(["mundo", "!"])
  c = a + b               ──▶  TokenBuffer(['<sys>', 'Hola', 'mundo', '!'])  (a y b intactos)
  c[-2:]                  ──▶  TokenBuffer(['mundo', '!'])                   (slice devuelve TokenBuffer)
  c[0], len(c), c.total_chars  ──▶  ('<sys>', 4, 15)
```

## Contrato de la Clase (`starter.py`)

1. `TokenBuffer(tokens: Iterable[str] = ())`
   - Almacena una copia inmutable interna (`tuple[str, ...]`) para evitar mutaciones externas.
   - Si `tokens` es un `str` o `bytes` suelto, o si alguno de sus elementos no es `str`, lanza `TypeError`.

2. Protocolo de secuencia y utilidades:
   - `total_chars` (`@property -> int`): suma total de caracteres de todos los tokens.
   - `__len__() -> int`: cantidad de tokens en el buffer.
   - `__iter__() -> Iterator[str]`: iterador independiente sobre los tokens en orden.
   - `__getitem__(index: int | slice) -> str | TokenBuffer`:
     - Si `index` es `int` (positivo o negativo), retorna el `str` correspondiente (o lanza `IndexError`).
     - Si `index` es `slice`, retorna un **nuevo `TokenBuffer`** con los tokens seleccionados.
   - `__repr__() -> str`: formato exacto `TokenBuffer(['tok1', 'tok2'])` (`f"TokenBuffer({list(self._tokens)!r})"`).
   - `__eq__(other: object) -> bool`: compara contenido con otro `TokenBuffer`; retorna `NotImplemented` para otros tipos.
   - `__add__(other: object) -> TokenBuffer`: concatena dos `TokenBuffer` sin mutar ningún operando; retorna `NotImplemented` si `other` no es `TokenBuffer`.

## Casos Borde que tu Código Debe Resistir
- Pasar un generador consumible `(t for t in ["a", "b"])` o una lista que luego es mutada externamente.
- Iterar múltiples veces sobre el mismo `TokenBuffer` y comprobar pertenencia (`"a" in buf`) y verdad lógica (`bool(TokenBuffer()) is False`).
- Indexación negativa (`buf[-1]`), *slices* con paso negativo (`buf[::-1]`) y validación explícita de que `buf.__eq__(["a"])` retorna `NotImplemented`.
- Rechazar `TokenBuffer("abc")` (trampa clásica de `str` siendo `Iterable[str]`) y `TokenBuffer([1, 2])` con `TypeError`.

## Cómo Probar tu Solución

```bash
uv run pytest week_00a_python_mastery/py_01_data_model_dunders/test_solution.py -v
```
