# `alg_01` — LRU Cache $O(1)$ desde Cero (`alg_01_hashmaps_and_lru_cache`)

- **Semana:** `week_00b_algorithms_dsa` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Implementar la clase genérica `LRUCache[K, V]` con operaciones `get`, `put`, `__len__` y `__contains__` en tiempo estricto $O(1)$, combinando un diccionario (`dict`) con una lista doblemente enlazada con nodos centinela `head` y `tail`.

## ¿Qué se rompe en producción sin esto?
Un caché de respuestas LLM o embeddings sin política de evicción acotada crece sin límite hasta matar el proceso por *Out Of Memory* (OOM). Y si implementas LRU reordenando una lista de Python (`list.remove` / `list.pop(0)`), cada *cache hit* cuesta $O(C)$ y degrada la latencia bajo alta concurrencia.

```text
  dict[K -> Node]                    Lista Doblemente Enlazada (MRU ──▶ LRU)
  ┌──────────────┐
  │ "p1" ───────┼──▶ ┌──────┐     ┌───────┐     ┌──────┐     ┌──────┐     ┌───────┐
  │ "p2" ───┐    │   │ head │ ◀─▶ │ "p1"  │ ◀─▶ │ "p2" │ ◀─▶ │ "p3" │ ◀─▶ │ tail  │
  └─────────┼────┘   └──────┘     └───────┘     └──────┘     └──────┘     └───────┘
            └───────────────────────▲             (MRU)                      (LRU)
                                                  put("p4") con cap=3 ──▶ evicta "p3"
```

## Contrato de la Clase (`starter.py`)

1. `LRUCache(capacity: int)` (genérica en `[K, V]`, con `K` `Hashable`):
   - Valida que `capacity >= 1` (y no sea `bool`); de lo contrario lanza `ValueError`.
   - Expone la propiedad `capacity -> int`.
   - **Restricción estricta:** está prohibido usar `collections.OrderedDict` o `functools.lru_cache`.

2. Operaciones $O(1)$:
   - `get(key: K) -> V | None`: retorna el valor asociado si existe (y promueve el nodo al frente MRU), o `None` si no existe.
   - `put(key: K, value: V) -> None`:
     - Si `key` ya existe, actualiza su valor y lo promueve al frente MRU sin cambiar el tamaño.
     - Si `key` es nueva y el caché está lleno (`len == capacity`), expulsa primero el elemento LRU (`tail.prev`) tanto de la lista enlazada como del diccionario antes de insertar el nuevo nodo al frente MRU.
   - `__len__() -> int`: cantidad actual de entradas almacenadas.
   - `__contains__(key: object) -> bool`: verifica pertenencia en $O(1)$ **sin alterar** el orden de recencia.

## Casos Borde que tu Código Debe Resistir
- `capacity <= 0` (`0`, `-3`) o booleano (`True`/`False`) debe lanzar `ValueError`.
- `capacity == 1`: inserciones consecutivas reemplazan siempre al único elemento.
- Actualizar una clave existente con `put(k, new_val)` debe refrescar su recencia (evitando que sea expulsada en la siguiente inserción).
- Guardar valores falsy o `None` (`0`, `""`, `False`, `None`) sin romper `__contains__` ni `__len__`.
- Verificar pertenencia con `key in cache` sin promover `key` a MRU.

## Cómo Probar tu Solución

```bash
uv run pytest week_00b_algorithms_dsa/alg_01_hashmaps_and_lru_cache/test_solution.py -v
```
