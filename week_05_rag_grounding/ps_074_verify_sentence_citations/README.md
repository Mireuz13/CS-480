# #74 — Check Every Sentence Has a Source

- **Semana:** `week_05_rag_grounding` (Semana 5: RAG Base, Grounding y Abstención)
- **Modo:** `implement` | **Stack:** `live` | **Dificultad:** `medium`
- **Cápsula asociada:** [`session_01_grounded_rag_citations`](../lectures/session_01_grounded_rag_citations/slides_and_whiteboard.md)

## Objetivo
Implementar un verificador **oración por oración** que audite respuestas RAG más allá de una simple comprobación por regex global: proteger decimales/versiones (`v1.2`), abreviaturas (`ej.`, `Dr.`) y URLs al segmentar oraciones; validar que toda oración factual cite al menos un documento real; detectar IDs fantasma (`[doc_c]`), y comprobar soporte semántico (*entailment*) contra el **conjunto unido** de los pasajes citados en esa oración (capturando alucinaciones tipo *Plausible but not supported* de Paper 03 Tabla 6).

## Contrato Técnico
En [`starter.py`](./starter.py) debes completar:
1. `split_sentences(text: str) -> list[str]`: segmenta un párrafo en oraciones sin romper en decimales (`3.5`, `v1.2`), abreviaturas comunes (`ej.`, `Dr.`, `Sr.`, `Sra.`, `etc.`, `U.S.`, `EE.UU.`) ni URLs (`https://api.v1.example.com`).
2. `is_abstention_or_boilerplate(sentence: str) -> bool`: identifica frases explícitas de abstención/aviso de falta de evidencia para no penalizarlas por carecer de cita.
3. `verify_sentence_citations(answer, retrieved_docs, entailment_checker)`:
   - Evalúa cada oración: extrae sus citas (`[doc_a]`, `[doc_a][doc_b]`, `[doc_a, doc_b]`).
   - Rechaza oraciones factuales sin cita (`missing_citation`), con algún ID ausente en `retrieved_docs` (`phantom_citation`), o donde `entailment_checker.is_supported(claim_without_citations, combined_cited_passages)` retorne `False` (`unsupported_claim`).
   - Evalúa la oración multi-cita contra la unión de **todos** los pasajes citados en esa oración (`"\n".join(retrieved_docs[cid] for cid in valid_cited)`).

## Ejecución de pruebas
```bash
uv run pytest week_05_rag_grounding/ps_074_verify_sentence_citations/test_solution.py -v -m "not live"
```
