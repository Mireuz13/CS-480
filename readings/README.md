# Lecturas del Curso CS-480: Papers Fundamentales de Sistemas Agénticos

> **Método de lectura para Ingeniería (Anti-TDAH, 25 min por paper):**
> 1. **Min 0–5:** Lee solo *Abstract*, *Figura 1* (arquitectura) y *Conclusión*. Responde en 1 frase: *¿Qué fallo de producción resuelve este paper?*
> 2. **Min 5–15:** Lee la sección del **algoritmo / método** y traduce sus ecuaciones o diagramas a estructuras de datos en Python.
> 3. **Min 15–25:** Revisa las **ablaciones y modos de fallo** (tablas de error). Conéctalo directamente con el *Problem Set* de esa semana.

---

## Parte A: Las 6 Lecturas Obligatorias Troncales (`readings/mandatory/`)

| # | Archivo PDF | Paper Original (Autores / Año) | Semana Asignada | Ejercicios y Evaluaciones Vinculados Directamente |
| :-: | :--- | :--- | :--- | :--- |
| **1** | [`01_Lost_in_the_Middle_LongContext_Agent.pdf`](./mandatory/01_Lost_in_the_Middle_LongContext_Agent.pdf) | **Lost in the Middle: How Language Models Use Long Contexts** *(Liu et al., Stanford, 2023)* | **Semana 2** (`week_02_context_engineering`) | `ps_070_position_context_lost_in_middle`, `ps_035_stay_under_token_budget`, `mp02_prompt_token_efficiency`, `exam_03_context_retrieval` |
| **2** | [`02_RAG_Knowledge_Intensive_NLP_Agent.pdf`](./mandatory/02_RAG_Knowledge_Intensive_NLP_Agent.pdf) | **Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks** *(Lewis et al., FAIR, 2020)* | **Semanas 3 y 5** (`week_03_retrieval_basics` / `week_05_rag_grounding`) | `ps_008_build_first_rag_pipeline`, `ps_053_answer_with_citations_or_abstain`, `mp04a_grounded_rag_system`, `exam_04_rag_grounding` |
| **3** | [`03_Self_RAG_Reflective_Retrieval_Agent.pdf`](./mandatory/03_Self_RAG_Reflective_Retrieval_Agent.pdf) | **Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection** *(Asai et al., UW, 2023)* | **Semanas 5 y 6** (`week_05_rag_grounding` / `week_06_agentic_graph_rag`) | `ps_080_adaptive_retrieval_gating`, `ps_074_verify_sentence_citations`, `ps_123_corrective_rag_crag`, `exam_05_agentic_rag_tools` |
| **4** | [`04_ReAct_Reasoning_and_Acting_Agent.pdf`](./mandatory/04_ReAct_Reasoning_and_Acting_Agent.pdf) | **ReAct: Synergizing Reasoning and Acting in Language Models** *(Yao et al., Princeton & Google, ICLR 2023)* | **Semana 9** (`week_09_agent_loop`) | `ps_113_plain_text_react_loop`, `ps_010_build_tool_calling_agent_loop`, `mp06_agent_from_scratch`, `exam_06_loops_concurrency` |
| **5** | [`05_MemGPT_LLMs_as_Operating_Systems_Agent.pdf`](./mandatory/05_MemGPT_LLMs_as_Operating_Systems_Agent.pdf) | **MemGPT: Towards LLMs as Operating Systems** *(Packer et al., UC Berkeley, 2023)* | **Semanas 9 y 10** (`week_09_agent_loop` / `week_10_coding_agents`) | `ps_044_selective_long_term_memory`, `ps_069_compact_long_conversation`, `mp09_pi_style_coding_agent`, `exam_07_coding_multiagent` |
| **6** | [`06_LLM_as_a_Judge_MT_Bench_Agent.pdf`](./mandatory/06_LLM_as_a_Judge_MT_Bench_Agent.pdf) | **Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena** *(Zheng et al., LMSYS / UC Berkeley, 2023)* | **Semana 13** (`week_13_evals_tracing`) | `ps_016_llm_as_a_judge_scorer`, `ps_110_position_bias_swap_judge`, `ps_111_calibrate_judge_against_humans`, `mp10_eval_harness`, `exam_08_mcp_evals` |

---

## Parte B: 3 Lecturas Complementarias de Producción y Seguridad (`readings/complementary/`)

| # | Archivo PDF | Paper Original (Autores / Año) | Semana Asignada | Ejercicios y Evaluaciones Vinculados Directamente |
| :-: | :--- | :--- | :--- | :--- |
| **7** | [`07_Self_Consistency_CoT_Agents.pdf`](./complementary/07_Self_Consistency_CoT_Agents.pdf) | **Self-Consistency Improves Chain of Thought Reasoning in Language Models** *(Wang et al., Google Brain, ICLR 2023)* | **Semana 10** (`week_10_coding_agents`) | `ps_015_self_consistency_majority_vote`, `ps_115_vote_on_answer_not_reasoning`, `ps_091_consensus_with_faulty_subagent` |
| **8** | [`08_Indirect_Prompt_Injection_Agent.pdf`](./complementary/08_Indirect_Prompt_Injection_Agent.pdf) | **Not What You've Signed Up For: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection** *(Greshake et al., 2023)* | **Semana 14** (`week_14_security_cost`) | `ps_017_defend_indirect_prompt_injection`, `ps_058_gate_data_exfiltration_tool`, `ps_059_fix_web_page_hijacked_agent`, `minilab_14_security_cost_audit`, `exam_09_prod_posttraining` |
| **9** | [`09_FrugalGPT_Model_Cascades_Agent.pdf`](./complementary/09_FrugalGPT_Model_Cascades_Agent.pdf) | **FrugalGPT: How to Use Large Language Models While Reducing Cost and Improving Performance** *(Chen, Zaharia & Zou, Stanford, 2023)* | **Semana 14** (`week_14_security_cost`) | `ps_052_frugal_model_cascade`, `ps_023_semantic_response_cache`, `minilab_14_security_cost_audit`, `exam_09_prod_posttraining` |

---

## Preguntas Guía de Ingeniería por Paper (Checkpoints para Pruebas Quincenales)

1. **Lost in the Middle:** ¿Por qué la curva de exactitud en función de la posición del documento relevante tiene forma de `U` (primacía + recencia) y cómo debes ordenar los *chunks* recuperados tras el *reranking* en `ps_070`?
2. **RAG (Lewis et al.):** ¿Cuál es la diferencia arquitectónica entre *RAG-Sequence* y *RAG-Token*, y por qué en producción moderna desacoplamos el índice no paramétrico de los pesos generativos?
3. **Self-RAG:** ¿Cómo funcionan los tokens de reflexión (`Retrieve`, `ISREL`, `ISSUP`, `ISUSE`) y cómo implementas esa misma lógica crítica sin reentrenar pesos en `ps_080` y `ps_123` (CRAG)?
4. **ReAct:** ¿Qué modos de fallo exhibe *Chain-of-Thought* puro (alucinación factual) frente a *Action-only* (falta de planificación), y cómo un bucle `Thought -> Action -> Observation` permite recuperación ante errores de herramientas?
5. **MemGPT:** ¿Cómo se mapea la jerarquía de memoria de un sistema operativo (*Main Context / RAM* vs. *External Context / Disk*) a herramientas de paginación invocadas por el propio LLM mediante *interrupts* y *function calls*?
6. **LLM-as-a-Judge:** ¿Cuáles son los **3 sesgos sistemáticos** de un juez LLM (*position bias*, *verbosity bias*, *self-enhancement bias*) y por qué `ps_110` exige evaluar `(A, B)` y `(B, A)` antes de declarar un ganador?
7. **Self-Consistency:** ¿Por qué marginalizar sobre múltiples cadenas de razonamiento muestreadas con `temperature > 0` supera al decoding *greedy*, y por qué se debe votar sobre la **respuesta normalizada** (`ps_115`) y no sobre el texto del razonamiento?
8. **Indirect Prompt Injection:** ¿Por qué la frontera entre **datos** (documentos web, correos, resultados de herramientas) e **instrucciones** colapsa en un LLM, y cómo se rompe la *trifecta letal* (datos no confiables + acceso a datos privados + canal de exfiltración)?
9. **FrugalGPT:** ¿Cómo calibras el *scoring function* de confianza en una cascada de modelos (`modelo pequeño -> modelo grande`) para reducir el costo >80% sin degradar la calidad final?
