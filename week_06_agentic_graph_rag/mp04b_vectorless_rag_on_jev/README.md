# MP4B (Proyecto 07): Build a Vectorless RAG System on Jev

- **Semana:** `week_06_agentic_graph_rag` (Semana 6: RAG Agéntico, Estructural y Grafos)
- **Alcance:** 20 pasos · ~2h · RAG **sin vectores** (*Vectorless RAG*): parser jerárquico de documentos Markdown (respetando bloques de código cercados), índice estructural **BM25 + boost de jerarquía/título** con pre-filtering por tenant, expansión padre-hijo dentro de presupuesto de tokens, salto multi-hop por referencias cruzadas y verificación de citas.

## Arquitectura Vectorless
```text
Markdown Manual (Jev Docs)
  └─► parse_hierarchical_sections (ignora `#` dentro de ```code```!)
        └─► VectorlessIndex (BM25 cuerpo + b=0.75 + Título/Path Boost + Pre-filter tenant)
              ├─► Hop 1: Top-K secciones estructurales
              ├─► (Opcional) Hop 2 por referencia cruzada / drill-down
              └─► assemble_budgeted_context (dedupe + max_tokens) -> Respuesta citada & verificada
```

## Etapas en [`starter.py`](./starter.py)
1. **Etapa 1 — Parser Jerárquico Seguro:** `parse_hierarchical_sections(doc_id, markdown, *, tenant="public")` construyendo `HierarchicalSection` con `section_path` completo (`Root > Child`) sin confundir comentarios `#` dentro de bloques ```` ``` ````.
2. **Etapa 2 — Tokenización Técnica e Índice BM25 Estructural:** `tokenize_technical` (conservando códigos `ERR_KRONOS_91` y rutas) + `VectorlessIndex.search` con pre-filtering de `tenant`/`category`, normalización de longitud (`b=0.75`) y ponderación de coincidencia en título/jerarquía.
3. **Etapa 3 — Ensamblado de Contexto Padre-Hijo Acotado:** `assemble_budgeted_context` deduplicando `section_id` y respetando `max_tokens`.
4. **Etapa 4 — Motor Vectorless RAG Multi-Pasos:** `run_vectorless_rag` integrando seguimiento de referencias cruzadas, validación estricta de citas `[section_id]` y abstención calibrada.

## Ejecución de pruebas
```bash
uv run pytest week_06_agentic_graph_rag/mp04b_vectorless_rag_on_jev/ -v -m "not live"
```
