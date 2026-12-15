# Semana 6: RAG Agéntico, Estructural y Grafos (`week_06_agentic_graph_rag`)

> **Formato de estudio (20 / 35 / 15):** 20 min cápsula conceptual · 35 min live coding sobre `starter.py` · 15 min práctica inmediata con `pytest`.


## Cápsulas Teóricas OpenMAIC (20 min)

- Ver las **4 sesiones de 20 minutos** (slides, pizarra, prompt multi-agente y pregunta relámpago) en **[`lectures/`](./lectures/README.md)**.

## Ejercicios de la Semana

| Carpeta | ID | Tipo / Modo | Stack | Dificultad | Descripción |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [`ps_078_retrieval_as_agent_tool`](./ps_078_retrieval_as_agent_tool/) | `#78` | `implement` | `live` *(live+mock)* | `medium` | Hand Retrieval to the Model as a Tool (implement | live | medium) |
| [`ps_118_multi_query_rag_fusion`](./ps_118_multi_query_rag_fusion/) | `#118` | `implement` | `stdlib` | `medium` | Ask Four Ways, Fuse the Rankings (implement | stdlib | medium) |
| [`ps_119_validate_model_metadata_filter`](./ps_119_validate_model_metadata_filter/) | `#119` | `implement` | `stdlib` | `medium` | Check the Filter the Model Wrote (implement | stdlib | medium) |
| [`ps_120_parent_document_small_to_big`](./ps_120_parent_document_small_to_big/) | `#120` | `implement` | `stdlib` | `medium` | Search Small, Return Big (implement | stdlib | medium) |
| [`ps_121_semantic_boundary_chunking`](./ps_121_semantic_boundary_chunking/) | `#121` | `implement` | `stdlib` | `medium` | Cut Where the Meaning Changes (implement | stdlib | medium) |
| [`ps_077_multi_hop_two_doc_qa`](./ps_077_multi_hop_two_doc_qa/) | `#77` | `implement` | `live` *(live+mock)* | `hard` | Answer the Question That Needs Two Documents (implement | live | hard) |
| [`ps_081_repo_scale_qa`](./ps_081_repo_scale_qa/) | `#81` | `implement` | `live` *(live+mock)* | `hard` | Answer From a Repo That Does Not Fit (implement | live | hard) |
| [`ps_123_corrective_rag_crag`](./ps_123_corrective_rag_crag/) | `#123` | `implement` | `stdlib` | `medium` | Grade the Retrieval, Then Correct It *(CRAG)* (implement | stdlib | medium) |
| [`ps_124_raptor_hierarchical_tree`](./ps_124_raptor_hierarchical_tree/) | `#124` | `implement` | `stdlib` | `medium` | Build a RAPTOR Tree and Search It Collapsed (implement | stdlib | medium) |
| [`ps_125_graphrag_community_merge`](./ps_125_graphrag_community_merge/) | `#125` | `implement` | `stdlib` | `medium` | GraphRAG: Merge the Graph, Answer the Global Question (implement | stdlib | medium) |

## Machine Problems / Laboratorios Integradores

| Carpeta | Proyecto | Alcance |
| :--- | :--- | :--- |
| [`mp04b_vectorless_rag_on_jev`](./mp04b_vectorless_rag_on_jev/) | **MP4B (Proyecto 07): Build a Vectorless RAG System on Jev** | 20 pasos · ~2h · RAG sin vectores mediante búsqueda léxica estructural y scoring de pasajes. |

## Comandos Rápidos
```bash
# Correr todos los tests offline de esta semana
uv run pytest week_06_agentic_graph_rag -m 'not live'
```
