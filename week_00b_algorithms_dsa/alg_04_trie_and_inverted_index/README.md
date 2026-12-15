# `alg_04` — Trie de Prefijos e Índice Invertido (`alg_04_trie_and_inverted_index`)

- **Semana:** `week_00b_algorithms_dsa` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `warmup`

## Objetivo (En 2 líneas)
Implementar un **PrefixTrie** para autocompletado determinista en $O(|p| + \text{resultados})$ y un **InvertedIndex** que combina *posting lists* ordenadas mediante intersección/unión con **dos punteros** en tiempo lineal.

## ¿Qué se rompe en producción sin esto?
Un sistema RAG puramente vectorial falla en nombres propios, códigos de error (`ERR_429_RATE_LIMIT`) o comandos exactos de herramientas (*tool calling*). Sin un índice invertido eficiente (base de BM25) ni un Trie para sugerencia de prefijos, terminas escaneando todos los documentos en $O(N \cdot M)$ por cada consulta.

```text
  PrefixTrie:                          InvertedIndex (posting lists ordenadas):
  (root) ──▶ 'r' ──▶ 'a' ──▶ 'g'*       "agent" : ["d1", "d3", "d7", "d9"]
                      │                   "loop"  : ["d2", "d3", "d9"]
                      └──▶ 'n' ──▶ 'k'*               ▲           ▲   (dos punteros i, j)
  autocomplete("ra", limit=2) -> ["rag", "rank"]   search_and(["agent", "loop"]) -> ["d3", "d9"]
```

## Contrato de API (`starter.py`)

Se provee la función auxiliar `tokenize(text: str) -> list[str]` (`re.findall(r"[a-z0-9]+", text.lower())`) para que la tokenización sea 100% consistente.

1. `PrefixTrie`:
   - `insert(word: str) -> None`: inserta la palabra exacta en el Trie (lanza `ValueError` si `word` está vacío).
   - `search(word: str) -> bool`: retorna `True` solo si `word` completa fue insertada (no basta con ser prefijo).
   - `autocomplete(prefix: str, limit: int = 10) -> list[str]`: retorna hasta `limit` palabras insertadas que comiencen con `prefix` en **orden lexicográfico** (lanza `ValueError` si `limit < 0` o es booleano).

2. `InvertedIndex`:
   - `add_document(doc_id: str, text: str) -> None`: indexa los tokens únicos de `text` manteniendo cada *posting list* ordenada por `doc_id` ascendente y sin duplicados (si `doc_id` ya existía, reemplaza sus términos previos; lanza `ValueError` si `doc_id` está vacío).
   - `posting_list(term: str) -> list[str]`: retorna una copia de la *posting list* ordenada del término normalizado (o `[]` si no existe).
   - `search_and(terms: Sequence[str]) -> list[str]`: retorna los `doc_id` ordenados que contienen **todos** los términos usando intersección de dos punteros sobre *posting lists* ordenadas (empezando por la lista más corta). Si `terms` está vacío o algún término carece de tokens/resultados, retorna `[]`.
   - `search_or(terms: Sequence[str]) -> list[str]`: retorna los `doc_id` ordenados que contienen **al menos uno** de los términos usando unión ordenada de dos punteros.

## Casos Borde que tu Código Debe Resistir
- Distinguir prefijo de palabra completa: tras `insert("agent")`, `search("age")` debe ser `False` y `search("agent")` `True`.
- `autocomplete("", limit=3)` debe devolver las 3 primeras palabras del Trie en orden lexicográfico; `limit=0` retorna `[]`.
- Documentos insertados fuera de orden (`doc_10`, `doc_2`, `doc_1`) o con palabras repetidas en el mismo texto (`"rag rag rag"`).
- Re-indexación de un mismo `doc_id` con texto distinto: debe limpiar sus referencias anteriores en el índice.
- Consultas `search_and` / `search_or` con mayúsculas, puntuación, listas vacías o términos inexistentes.

## Cómo Probar tu Solución

```bash
uv run pytest week_00b_algorithms_dsa/alg_04_trie_and_inverted_index/test_solution.py -v
```
