# `w00_11` — Tokenizers HuggingFace y Verificación Round-Trip (`w00_11_hf_tokenizer_roundtrip`)

- **Semana:** `week_00c_stack_warmup` · **Modo:** `implement` · **Stack:** `transformers` / `protocol` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Definir una interfaz unificada `TokenizerProtocol` compatible con `transformers.AutoTokenizer` y un tokenizer determinista local, implementar carga perezosa desde HuggingFace (`local_files_only=True`), conteo de tokens, recorte por presupuesto y verificación *round-trip* (`encode` → `decode`).

## ¿Qué se rompe en producción sin esto?
Si acoplas tu pipeline directamente a una librería pesada sin un `Protocol`, no puedes correr tests rápidos offline; si ignoras `add_special_tokens`, `encode -> decode` inyecta `<|begin_of_text|>` o `<s>` rompiendo comparaciones exactas; y si truncas texto por caracteres en vez de tokens, o cortas en mitad de un token UTF-8, corrompes el prompt enviado al LLM.

```text
  text: "¡Hola 🚀!"
         │
         ├──▶ ByteLevelLocalTokenizer.encode(text) ──▶ [194, 161, 72, ..., 128, 33]  (12 tokens)
         │         └──▶ truncate_to_token_budget(..., max_tokens=6)
         │
         └──▶ HFTokenizerAdapter(AutoTokenizer.from_pretrained(..., local_files_only=True))
                   └──▶ roundtrip_check(tok, text) ──▶ RoundtripResult(exact_match=True/False)
```

## Contrato de Clases y Funciones (`starter.py`)

1. `TokenizerProtocol` (`@runtime_checkable class TokenizerProtocol(Protocol)`):
   - `encode(self, text: str) -> list[int]`
   - `decode(self, ids: list[int]) -> str`

2. `RoundtripResult` (`dataclass(frozen=True, slots=True)`):
   - `original: str`, `token_ids: list[int]`, `decoded: str`, `token_count: int`, `exact_match: bool`

3. `ByteLevelLocalTokenizer`:
   - Tokenizer determinista 100% offline basado en bytes UTF-8 (`vocab_size = 256`).
   - `encode(text: str) -> list[int]`: convierte `text` a lista de enteros `0..255` (`TypeError` si `text` no es `str`).
   - `decode(ids: list[int]) -> str`: valida que cada ID sea `int` en `0..255` (`ValueError` si está fuera de rango o no forma UTF-8 válido) y decodifica el texto original.

4. `HFTokenizerAdapter` y `load_hf_tokenizer(...)`:
   - `HFTokenizerAdapter(hf_tokenizer, *, add_special_tokens=False, skip_special_tokens=True)` adapta un tokenizer de HuggingFace al contrato `TokenizerProtocol` llamando posicionalmente a `.encode(text, add_special_tokens=...)` y `.decode(list(ids), skip_special_tokens=...)`.
   - `load_hf_tokenizer(model_name_or_path, *, local_files_only=True, ...)` importa `transformers` de forma perezosa con `importlib.import_module("transformers")`, lanza `ImportError` claro si no está instalado, e invoca `AutoTokenizer.from_pretrained(...)`.

5. Utilidades sobre `TokenizerProtocol`:
   - `count_tokens(tokenizer, text) -> int`
   - `roundtrip_check(tokenizer, text) -> RoundtripResult` (`exact_match = decoded == text`)
   - `truncate_to_token_budget(tokenizer, text, max_tokens) -> str` (`ValueError` si `max_tokens < 0`, `""` si `max_tokens == 0`, decodifica los primeros `max_tokens` IDs).

## Casos Borde que tu Código Debe Resistir
- Texto vacío `""`, acentos españoles (`"¡Café con Ñandú!"`), código Python con indentación y emojis UTF-8 (`"🤖"`).
- IDs fuera de rango (`-1`, `256`) o secuencias UTF-8 truncadas en `ByteLevelLocalTokenizer.decode()` lanzando `ValueError`.
- Tokenizers con pérdida (*lossy*, ej. normalización/minúsculas o reemplazo `<unk>`) donde `roundtrip_check` reporta `exact_match=False`.
- Ausencia de `transformers` en el entorno lanzando `ImportError` descriptivo sin romper la importación del módulo.

## Cómo Probar tu Solución

```bash
uv run pytest week_00c_stack_warmup/w00_11_hf_tokenizer_roundtrip/test_solution.py -v
```
