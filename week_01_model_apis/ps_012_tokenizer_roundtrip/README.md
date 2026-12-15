# `#12` — Round-Trip Text Through a Tokenizer (`ps_012_tokenizer_roundtrip`)

- **Semana:** `week_01_model_apis` · **Modo:** `implement` · **Stack:** `transformers` (`Protocol` + Byte-BPE offline) · **Dificultad:** `easy`

## Objetivo (En 2 líneas)
Definir el protocolo `TokenizerLike` compatible con `transformers.AutoTokenizer`, implementar un tokenizador BPE a nivel de bytes (`ByteBPETokenizer`) 100% determinista offline y auditar pérdidas de información en `decode(encode(text))` mediante `check_roundtrip` y `count_tokens_by_role`.

## ¿Qué se rompe en producción sin esto?
Asumir que `decode(encode(text)) == text` siempre se cumple rompe validadores de citas, offsets de código y detección de *prompt injection*: algunos tokenizadores aplican normalización Unicode **NFC/NFKC** (`"ﬁ"` → `"fi"`, `"e\u0301"` → `"é"`), alteran espacios iniciales (estilo SentencePiece), reemplazan caracteres raros por `<unk>`, eliminan caracteres de control (`\u200b`, `\x00`) o inyectan/borran tokens especiales (`<|bos|>`, `<|eos|>`).

```text
  text ──► tokenizer.encode(text, add_special_tokens=...) ──► token_ids
                                                                  │
  RoundtripReport(exact_match, issues) ◄── comparar ◄── decode(token_ids, skip_special_tokens=...)
     └─ issues posibles: "unicode_normalization", "leading_trailing_whitespace",
                         "unknown_token", "control_characters", "special_token_artifact",
                         "content_mismatch"
```

## Contrato de Clases y Funciones (`starter.py`)

1. **`TokenizerLike` (`@runtime_checkable class TokenizerLike(Protocol)`):**
   - `encode(self, text: str, add_special_tokens: bool = True) -> list[int]`
   - `decode(self, ids: list[int], skip_special_tokens: bool = True) -> str`

2. **`RoundtripReport` (`@dataclass(frozen=True, slots=True)`):**
   - Campos: `original: str`, `decoded: str`, `token_ids: list[int]`, `token_count: int`, `exact_match: bool`, `issues: tuple[str, ...]`.

3. **`ByteBPETokenizer`:**
   - Vocabulario determinista offline: bytes UTF-8 base (`0..255`), fusiones BPE ordenadas (`DEFAULT_BPE_MERGES`, IDs `256..`) y tokens especiales (`<|bos|>`, `<|eos|>`, `<|unk|>`, `<|pad|>`).
   - `encode(text, add_special_tokens=True)`: divide tokens especiales literales presentes en `text`, codifica cada tramo UTF-8 aplicando las fusiones BPE en orden de rango y envuelve con `<|bos|>` / `<|eos|>` solo si `add_special_tokens=True`.
   - `decode(ids, skip_special_tokens=True)`: valida que cada ID sea entero válido del vocabulario (`ValueError` si no), decodifica bytes UTF-8 (`errors="replace"`) e incluye u omite tokens especiales según `skip_special_tokens`.

4. **Utilidades y carga opcional de HuggingFace:**
   - `load_offline_hf_tokenizer(model_name_or_path) -> TokenizerLike`: importa `transformers` de forma perezosa dentro de la función (`importlib.import_module("transformers")`) y llama `AutoTokenizer.from_pretrained(..., local_files_only=True)` sin acceder a internet (lanza `ImportError` claro si `transformers` no está instalado).
   - `check_roundtrip(tokenizer, text, *, add_special_tokens=False, skip_special_tokens=True) -> RoundtripReport`: ejecuta `encode` + `decode` y diagnostica las causas de discrepancia en `issues`.
   - `count_tokens_by_role(tokenizer, messages, *, add_special_tokens=False) -> dict[str, int]`: suma la cantidad de tokens por cada `"role"` de la conversación.

## Casos Borde que tu Código Debe Resistir
- Fusión BPE en fronteras: `encode("the", add_special_tokens=False)` produce menos tokens que `encode("th", False) + encode("e", False)`.
- Texto multilingüe, acentos y emojis (`"¡Café Ñandú 🚀!"`) sobreviviendo sin pérdida con `add_special_tokens=False`.
- Detección precisa de `"unicode_normalization"` (NFD vs NFC y ligaduras NFKC), `"leading_trailing_whitespace"`, `"unknown_token"` (`<unk>`, `[UNK]`, `\ufffd`), `"control_characters"` (`\x00`, `\u200b`) y `"special_token_artifact"`.
- Inyección literal de `<|eos|>` dentro del texto del usuario siendo borrada cuando `skip_special_tokens=True`.
- Ausencia de `transformers` en el entorno sin romper la importación del módulo.

## Cómo Probar tu Solución

```bash
uv run pytest week_01_model_apis/ps_012_tokenizer_roundtrip/test_solution.py -v
```
