# `w00_02` — Streaming Perezoso de Tokens con Generadores (`w00_02_token_generator`)

- **Semana:** `week_00c_stack_warmup` · **Modo:** `implement` · **Stack:** `stack` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Implementar generadores perezosos con `yield` (`stream_tokens` y `stream_chunks`) que simulen *streaming* de tokens y fragmentos en memoria constante $O(1)$, sin materializar listas completas por adelantado.

## ¿Qué se rompe en producción sin esto?
Llamar `text.split()` o construir una lista de todos los fragmentos antes de empezar a transmitir dispara el consumo de RAM en respuestas largas, bloquea el *Time To First Token* (TTFT) del usuario y destruye la ventaja del *streaming*. Con generadores `yield` e iteración perezosa (`re.finditer`), cada token se produce bajo demanda y se libera de inmediato.

```text
  Texto completo: "Hola   agente\nIA"
        │
        ├─▶ stream_tokens(text, include_whitespace=False) ──▶ "Hola" ─▶ "agente" ─▶ "IA"
        │
        ├─▶ stream_tokens(text, include_whitespace=True)  ──▶ "Hola" ─▶ "   " ─▶ "agente" ─▶ "\n" ─▶ "IA"
        │
        └─▶ stream_chunks(text, chunk_size=6)
              ──▶ TokenChunk(0, "Hola  ", False) ─▶ TokenChunk(1, " agent", False) ─▶ TokenChunk(2, "e\nIA", True)
```

## Contrato de Clases y Funciones (`starter.py`)

1. `TokenChunk` (`@dataclass(frozen=True, slots=True)`):
   - Campos: `index: int`, `text: str`, `is_final: bool`.

2. `stream_tokens(text: str, include_whitespace: bool = False) -> Iterator[str]`:
   - Valida de forma anticipada (*eager*) que `text` sea `str` (si no, lanza `TypeError`).
   - Retorna un generador perezoso (usando `yield` sin materializar listas con `.split()` ni `re.findall()`).
   - Si `include_whitespace=False`, emite cada token no vacío separado por espacios (`\S+`).
   - Si `include_whitespace=True`, emite de forma alternada tokens y bloques de espacios (`\S+|\s+`) de manera que `"".join(...) == text`.

3. `stream_chunks(text: str, chunk_size: int = 4) -> Iterator[TokenChunk]`:
   - Valida de forma anticipada que `text` sea `str` (`TypeError`) y que `chunk_size` sea un entero positivo `> 0` rechazando booleanos (`ValueError`).
   - Emite de forma perezosa objetos `TokenChunk` de longitud máxima `chunk_size`, con `index` secuencial desde `0` e `is_final=True` únicamente en el último fragmento.

## Casos Borde que tu Código Debe Resistir
- Cadena vacía `""`: ambos generadores deben terminar inmediatamente sin emitir elementos.
- Solo espacios `"   \n\t "`: `include_whitespace=False` no emite nada; `include_whitespace=True` emite `["   \n\t "]`.
- Validación inmediata antes de iterar: `stream_tokens(123)` o `stream_chunks("abc", 0)` deben fallar al llamarse, no recién en el primer `next()`.
- Memoria $O(1)$ verificada con `tracemalloc` sobre cientos de miles de caracteres.

## Cómo Probar tu Solución

```bash
uv run pytest week_00c_stack_warmup/w00_02_token_generator/test_solution.py -v
```
