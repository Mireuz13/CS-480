# PS-032 · Fix the `word_count` Bug (`repair_word_count_bug`)

> **Modalidad:** `repair session` · **Categoría:** `stdlib` · **Dificultad:** `medium`

## Problema
`starter.py` ya compila y pasa comprobaciones básicas de texto en una sola línea, pero tiene un **bug silencioso en producción** al calcular estadísticas de documentos:
- `word_count(text)` usa `split(" ")`, por lo que palabras separadas por `\n`, `\t`, guiones largos o puntuación múltiple se fusionan o se cuentan mal (`"hello\nworld\nfoo"` cuenta como `1` palabra).
- `sentence_count(text)` parte por `"."` ingenuamente y sobre-cuenta abreviaturas (`"Dr. Smith"`, `"v1.2.3"`) o puntos suspensivos (`"..."`).

## Contrato Técnico
Repara `starter.py` para que:
1. `word_count(text: str) -> int`: cuente palabras reales alfanuméricas (permitiendo guiones internos/apóstrofos como `well-known` o `don't` como 1 palabra), ignorando saltos de línea, tabs y puntuación suelta.
2. `line_count(text: str) -> int`: cuente líneas reales del texto (`0` para string vacío `""`).
3. `sentence_count(text: str) -> int`: cuente oraciones reales separando por `.`, `!`, `?` terminales sin partir versiones numéricas (`1.2.3`), abreviaturas comunes (`Dr.`, `Mr.`, `Ms.`, `e.g.`, `i.e.`, `v1.`) ni elipsis repetidas.
4. `analyze_text(text: str) -> TextStats`: devuelva palabras, líneas no vacías/totales, oraciones y palabras únicas en minúsculas.
