# `py_03` — Inmutabilidad, Hashing y Memoria con `@dataclass(frozen=True, slots=True)` (`py_03_dataclasses_and_slots`)

- **Semana:** `week_00a_python_mastery` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Diseñar claves y registros de caché de prompts (`CacheKey`, `PromptRecord`) usando `@dataclass(frozen=True, slots=True)` para garantizar inmutabilidad, *hashing* determinista en diccionarios/conjuntos, ordenamiento y un footprint de memoria drásticamente menor que una clase estándar con `__dict__`.

## ¿Qué se rompe en producción sin esto?
Cachear miles de respuestas de LLM usando clases mutables normales falla por tres frentes: (1) cualquier mutación accidental corrompe la clave del `dict`, (2) cada instancia reserva un `__dict__` completo multiplicando el consumo de RAM por ~5x, y (3) un campo `list[str]` dentro de la clave rompe `hash(key)` con `TypeError: unhashable type: 'list'`.

```text
  UnoptimizedPromptRecord (clase normal)      CacheKey (@dataclass(frozen=True, slots=True, order=True))
  ├─ __dict__ dinámico (~296 bytes extra)     ├─ Sin __dict__ (slots fijos, ~64 bytes totales)
  ├─ Mutable (propenso a bugs silenciosos)    ├─ Inmutable (FrozenInstanceError al modificar)
  └─ Hash por identidad (no deduplica)        └─ Hash por valor + tuplas inmutables (apto para dict/set)
```

## Contrato de Clases y Funciones (`starter.py`)

1. `UnoptimizedPromptRecord` *(ya provista como línea base mutable con `__dict__`)*:
   - Atributos: `model`, `system_prompt`, `messages`, `temperature`.

2. `CacheKey`: `@dataclass(frozen=True, slots=True, order=True)`
   - Campos: `model: str`, `system_prompt: str`, `messages: tuple[str, ...]`, `temperature: float = 0.0`.
   - En `__post_init__`:
     - Valida que `model` no esté vacío (`ValueError`) y `temperature >= 0.0` (`ValueError`).
     - Si `messages` es un `str`/`bytes` o contiene elementos no `str`, lanza `TypeError`.
     - Convierte cualquier iterable válido en `tuple[str, ...]` mediante `object.__setattr__` para asegurar inmutabilidad y *hashing*.

3. `PromptRecord`: `@dataclass(frozen=True, slots=True, order=True)`
   - Campos: `key: CacheKey`, `response: str`, `tokens_used: int`, `tags: tuple[str, ...] = ()`.
   - En `__post_init__`: valida `tokens_used >= 0` (`ValueError`) y normaliza `tags` a `tuple[str, ...]` (rechazando `str`/`bytes` sueltos o ítems no `str` con `TypeError`).

4. `make_cache_key(model: str, system_prompt: str, messages: Iterable[str], temperature: float = 0.0) -> CacheKey`
   - Factory tipada que acepta listas/generadores de strings y construye un `CacheKey` normalizado.

5. `measure_footprint_bytes(obj: object) -> int`
   - Retorna `sys.getsizeof(obj)` más `sys.getsizeof(obj.__dict__)` si la instancia posee `__dict__`.

6. `PromptCache`:
   - Caché indexada por `CacheKey` con `put(record: PromptRecord)`, `get(key: CacheKey) -> PromptRecord | None`, `__len__()` y `__contains__()`.

## Casos Borde que tu Código Debe Resistir
- Intentar reasignar atributos en `CacheKey` o `PromptRecord` debe lanzar `dataclasses.FrozenInstanceError`.
- `not hasattr(key, "__dict__")` y `hasattr(CacheKey, "__slots__")`, frente a `hasattr(unoptimized, "__dict__")`.
- `measure_footprint_bytes(key) < measure_footprint_bytes(unoptimized)`.
- Uso de `CacheKey` con listas convertidas a tuplas dentro de `dict`, `set` y `sorted([...])`.

## Cómo Probar tu Solución

```bash
uv run pytest week_00a_python_mastery/py_03_dataclasses_and_slots/test_solution.py -v
```
