#!/usr/bin/env python3
"""Scaffolds OpenMAIC 20-minute lecture capsules across all 21 weeks of CS-480."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path("/home/edo/ai/Proyectos/cs480-agentic-engineering")
MANIFEST_PATH = ROOT / "docs" / "course_manifest.json"

# 4 sesiones semanales (Lunes a Jueves, formato 20/35/15) alineadas con el ritual semanal del syllabus
WEEK_SESSIONS: dict[str, list[tuple[str, str, str]]] = {
    "week_00a_python_mastery": [
        ("session_01_data_model_protocols", "Modelo de Datos de Python, Dunders y Protocolos Estructurales", "py_01 .. py_04"),
        ("session_02_decorators_generators", "Decoradores con Estado y Pipelines en Streaming O(1)", "py_05 .. py_07"),
        ("session_03_asyncio_concurrency", "Concurrencia con Asyncio, TaskGroups y el Impacto del GIL", "py_08 .. py_09"),
        ("session_04_exceptions_observability_io", "Jerarquía de Excepciones, ContextVars y Pathlib Seguro", "py_10 .. py_12"),
    ],
    "week_00b_algorithms_dsa": [
        ("session_01_lru_sliding_window_topk", "LRU Cache O(1), Ventana Deslizante y Top-K en Streams", "alg_01 .. alg_03"),
        ("session_02_tries_inverted_index_graphs", "Índices Invertidos, BFS/DFS y Detección de Ciclos en Agentes", "alg_04 .. alg_05"),
        ("session_03_dags_astar_beam_search", "Planificación en DAGs, Enrutamiento A* y Beam Search", "alg_06 .. alg_08"),
        ("session_04_dp_knapsack_diff_bandits", "Context Packing (Knapsack 0/1), Fuzzy Diff (LCS) y Bandits/MCTS", "alg_09 .. alg_12"),
    ],
    "week_00c_stack_warmup": [
        ("session_01_pydantic_dirty_json", "Validación Estricta con Pydantic v2, JSON Schema y Parsing Defensivo", "w00_01 .. w00_06"),
        ("session_02_httpx_sse_streaming", "Clientes Asíncronos HTTPX, Códigos 429/5xx y Streams SSE", "w00_07 .. w00_09"),
        ("session_03_numpy_tokenizers_sqlite", "Álgebra Vectorizada en NumPy, Tokenizers HF y Persistencia SQLite", "w00_10 .. w00_12"),
        ("session_04_pytest_mocking_frameworks", "Testing Determinista sin Red (Mocking) y Hola Mundo en Frameworks", "w00_13 .. w00_14"),
    ],
    "week_01_model_apis": [
        ("session_01_structured_json_extraction", "Extracción y Validación Determinista de JSON desde Respuestas LLM", "ps_001, ps_002, ps_060"),
        ("session_02_tokenization_pricing_sampling", "Tokenización, Chat Templates, Muestreo y Costo Real por Llamada", "ps_064, ps_012, ps_014, ps_066"),
        ("session_03_retries_batching_ratelimits", "Resiliencia en Producción: Exponential Backoff y Rate-Limited Batching", "ps_003, ps_038"),
        ("session_04_streaming_incremental_json", "Ensamblaje de Streams SSE y Parsing Incremental de JSON", "ps_065, ps_036, mp01"),
    ],
    "week_02_context_engineering": [
        ("session_01_conversation_state_recovery", "Estado Conversacional, Auto-Reparación JSON y Respuestas Truncadas", "ps_061, ps_062, ps_063"),
        ("session_02_token_budgets_compaction", "Presupuesto de Contexto, Trimming y Compactación con Memoria de Decisiones", "ps_039, ps_035, ps_069"),
        ("session_03_lost_in_the_middle_fewshot", "Lost in the Middle (Paper 01) y Selección Dinámica de Few-Shot", "ps_068, ps_070"),
        ("session_04_prompt_caching_and_leaks", "Arquitectura de Prefijos para KV/Prompt Cache Hits y Fugas de System Prompt", "ps_071, ps_067, mp02"),
    ],
    "week_03_retrieval_basics": [
        ("session_01_embeddings_dense_search", "Espacios Vectoriales, Similitud Coseno y Top-K Denso (Paper 02: RAG)", "ps_004, ps_005, ps_006"),
        ("session_02_chunking_and_provenance", "Estrategias de Chunking y Trazabilidad de Metadatos (Provenance)", "ps_007, ps_112"),
        ("session_03_bm25_and_hybrid_rrf", "BM25 desde Cero y Fusión Híbrida con Reciprocal Rank Fusion (RRF)", "ps_040, ps_047"),
        ("session_04_retrieval_metrics_recall_mrr", "Evaluación Científica de Recuperación: Recall@k y MRR", "ps_024, mp03_part1"),
    ],
    "week_04_advanced_retrieval": [
        ("session_01_query_rewriting_prefiltering", "Query Rewriting y Pre-Filtrado por Metadatos antes del Ranking", "ps_072, ps_075, ps_076"),
        ("session_02_cross_encoder_reranking", "Bi-Encoders vs. Cross-Encoders: Reranking de Alta Precisión", "ps_037, ps_073"),
        ("session_03_hyde_hypothetical_documents", "HyDE: Buscar con la Respuesta Hipotética en el Espacio Denso", "ps_117"),
        ("session_04_colbert_late_interaction", "Interacción Tardía (ColBERT MaxSim): Puntuando Token por Token", "ps_122, mp03_part2"),
    ],
    "week_05_rag_grounding": [
        ("session_01_grounded_rag_citations", "Pipeline RAG con Citas Verificables por Oración", "ps_008, ps_053, ps_074"),
        ("session_02_abstention_and_self_rag", "Abstención Calibrada y Gating Adaptativo (Paper 03: Self-RAG)", "ps_026, ps_080"),
        ("session_03_conflicting_docs_autopsy", "Resolución de Documentos Contradictorios y Autopsia de RAG Roto", "ps_079, ps_009"),
        ("session_04_reference_free_rag_eval", "Evaluación de Fidelidad RAG sin Respuesta de Referencia", "ps_126, mp04a"),
    ],
    "week_06_agentic_graph_rag": [
        ("session_01_agentic_retrieval_rag_fusion", "Retrieval como Herramienta del Agente y Multi-Query RAG-Fusion", "ps_078, ps_118, ps_119"),
        ("session_02_small_to_big_semantic_cuts", "Parent-Document (Small-to-Big) y Corte por Frontera Semántica", "ps_120, ps_121"),
        ("session_03_multihop_crag", "Razonamiento Multi-Hop a Escala de Repo y Corrective RAG (CRAG)", "ps_077, ps_081, ps_123"),
        ("session_04_raptor_and_graphrag", "Árboles Jerárquicos RAPTOR y Síntesis Global con GraphRAG", "ps_124, ps_125, mp04b"),
    ],
    "week_07_tool_specs": [
        ("session_01_tool_dispatch_reflection", "Despacho de Herramientas e Inspección Dinámica a JSON Schema", "ps_021, ps_101"),
        ("session_02_argument_validation_routing", "Rechazo de Argumentos Alucinados y Enrutamiento Preciso", "ps_022, ps_025"),
        ("session_03_tool_description_engineering", "Ingeniería de Descripciones y Filtrado Dinámico del Toolset", "ps_102, ps_103"),
        ("session_04_self_healing_tool_errors", "Diseño de Errores Accionables para Auto-Corrección del Modelo", "ps_104, mp05_part1"),
    ],
    "week_08_tool_execution": [
        ("session_01_workspace_confinement", "Fronteras de Seguridad en Archivos y Prevención de Path Traversal", "ps_054"),
        ("session_02_parallel_execution_timeouts", "Ejecución Paralela de Herramientas con Timeouts Aislados", "ps_048"),
        ("session_03_idempotency_deduplication", "Idempotencia en Efectos Secundarios y Deduplicación de Llamadas", "ps_105, ps_107"),
        ("session_04_output_budget_tree_diff", "Truncamiento Inteligente de Salidas y Diff Mínimo de Directorios", "ps_116, ps_109, mp05_part2"),
    ],
    "week_09_agent_loop": [
        ("session_01_react_and_tool_loops", "Sinergia Razonamiento-Acción (Paper 04: ReAct) y Bucle Nativo", "ps_010, ps_113"),
        ("session_02_budgets_human_in_the_loop", "Frenos de Presupuesto en Dólares y Aprobación Humana (HITL)", "ps_049, ps_057"),
        ("session_03_virtual_context_memgpt", "LLMs como Sistemas Operativos y Memoria Jerárquica (Paper 05: MemGPT)", "ps_044, mp06"),
        ("session_04_sdk_and_langgraph_state", "OpenAI Agents SDK, Grafos de Estado en LangGraph y Bugs de Memoria", "ps_011, ps_029, ps_030, mp07"),
    ],
    "week_10_coding_agents": [
        ("session_01_self_consistency_voting", "Self-Consistency (Paper 07): Votar sobre la Respuesta, no la Prosa", "ps_015, ps_115, ps_094"),
        ("session_02_ralph_loops_plan_files", "Ralph Loops: Ejecución Autónoma Guiada por Archivos de Plan", "ps_031, ps_114"),
        ("session_03_surgical_code_edits", "Aplicación Quirúrgica de Parches sin Corromper el Código Fuente", "ps_106"),
        ("session_04_automated_bug_repair", "Sesiones de Diagnóstico y Reparación Autónoma con Tests", "ps_032, ps_033, ps_034, ps_082, mp09"),
    ],
    "week_11_multi_agent": [
        ("session_01_autonomous_repo_forensics", "Investigación Forense Autónoma sobre Logs, Migraciones y Deploys", "ps_083 .. ps_088"),
        ("session_02_handoffs_context_hygiene", "Handoffs a Especialistas y Principio de Contexto Mínimo", "ps_042, ps_090"),
        ("session_03_fanout_budgets_consensus", "Fan-Out/Merge bajo Presupuesto y Consenso con Subagentes Defectuosos", "ps_050, ps_089, ps_091"),
        ("session_04_fault_tolerant_supervisors", "Supervisores Tolerantes a Fallos y Scratchpads Concurrentes", "ps_092, ps_093, mp08"),
    ],
    "week_12_mcp_sandboxing": [
        ("session_01_mcp_jsonrpc_lifecycle", "Protocolo MCP por Dentro: Handshake JSON-RPC, Tools y Notificaciones", "ps_018, ps_019, ps_020"),
        ("session_02_mcp_client_discovery", "Descubrimiento Dinámico e Invocación desde un Cliente MCP", "ps_051"),
        ("session_03_untrusted_mcp_vetting", "Auditoría de Servidores MCP No Confiables y Tool Poisoning", "ps_108"),
        ("session_04_shell_tool_sandboxing", "Sandboxing de Ejecución Shell y Listas Blancas de Comandos", "ps_055, minilab_12"),
    ],
    "week_13_evals_tracing": [
        ("session_01_golden_sets_regression_gates", "Golden Sets, Detección de Regresiones y Suites Caza-Mutantes", "ps_027, ps_041, ps_043"),
        ("session_02_llm_as_a_judge_biases", "LLM-as-a-Judge y Mitigación de Sesgo de Posición (Paper 06: MT-Bench)", "ps_016, ps_110"),
        ("session_03_human_judge_calibration", "Calibración Estadística del Juez LLM frente a Anotadores Humanos", "ps_111"),
        ("session_04_trace_divergence_loop_ traps", "Forense de Trazas: Primer Turno Divergente y Detección de Loops", "ps_045, ps_046, mp10"),
    ],
    "week_14_security_cost": [
        ("session_01_indirect_prompt_injection", "La Trifecta Letal e Indirect Prompt Injection (Paper 08)", "ps_056, ps_017, ps_058, ps_059"),
        ("session_02_semantic_caching_cascades", "Caché Semántico y Cascadas de Modelos (Paper 09: FrugalGPT)", "ps_023, ps_052"),
        ("session_03_overflow_context_batch_pad", "Map-Reduce sobre Contextos Gigantes y Padding Seguro en Batches", "ps_028, ps_013, minilab_14"),
    ],
    "week_15_distributed_prod": [
        ("session_01_work_queues_healthchecks", "Workers sobre Colas de Trabajo y Health Checks con Warm-Up", "ps_095, ps_096"),
        ("session_02_llm_autoscaling_shutdown", "Autoscaling por Concurrencia/Cola (no CPU) y Graceful Shutdown", "ps_097, ps_098"),
        ("session_03_leases_circuit_breakers", "Elección de Líder con Leases y Retries detrás de un Circuit Breaker", "ps_099, ps_100, minilab_15"),
    ],
    "week_16_sft_lora": [
        ("session_01_lora_math_architecture", "Matemática de Bajo Rango: W' = W + (alpha/r)BA y Congelamiento de Gradientes", "lab_16_01"),
        ("session_02_trace_distillation_masking", "Destilación de Trazas Agénticas y Loss Masking (-100) en Chat Templates", "lab_16_02"),
        ("session_03_qlora_nf4_eval", "QLoRA (NF4 + Paged Optimizers) y Evaluación Rigurosa con MP10", "lab_16_03"),
    ],
    "week_17_rl_grpo": [
        ("session_01_dpo_vs_rlvr_grpo", "De DPO a RLVR y GRPO: Optimización de Políticas sin Red Crítica", "mp11"),
        ("session_02_verifiable_rewards_hacking", "Diseño de Recompensas Verificables y Prevención de Reward Hacking", "lab_17_01"),
    ],
    "week_18_weight_space": [
        ("session_01_task_vectors_model_merging", "Aritmética de Task Vectors y Fusión en Espacio de Pesos (TIES / DARE)", "lab_18_01"),
        ("session_02_activation_steering_serving", "Activation Steering con Hooks y Multi-LoRA Serving vs. Merging", "lab_18_02, capstone"),
    ],
}


def main() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    total_capsules = 0

    for w in manifest["weeks"]:
        w_slug = w["week_dir"]
        sessions = WEEK_SESSIONS.get(w_slug, [])
        lectures_dir = ROOT / w_slug / "lectures"
        lectures_dir.mkdir(parents=True, exist_ok=True)

        w["lectures"] = []
        idx_lines = [
            f"# Cápsulas Teóricas OpenMAIC (20 min) — `{w_slug}`",
            "",
            "> **Diseño Anti-TDAH (Bloque 1 del formato `20 / 35 / 15`):** Cada cápsula dura **máximo 20 minutos** (3 micro-bloques de 6 min + pregunta relámpago de 2 min) y está diseñada para importarse o proyectarse directamente en **[OpenMAIC](https://github.com/THU-MAIC/OpenMAIC)** (pizarra virtual, slides, narración multi-agente y mini-quiz).",
            "",
            "| Sesión | Carpeta | Idea Central (1 sola idea por clase) | Laboratorios Conectados |",
            "| :-: | :--- | :--- | :--- |",
        ]

        for i, (s_slug, s_title, s_labs) in enumerate(sessions, start=1):
            total_capsules += 1
            s_dir = lectures_dir / s_slug
            s_dir.mkdir(parents=True, exist_ok=True)
            w["lectures"].append({
                "dir": s_slug,
                "title": s_title,
                "connected_labs": s_labs,
            })
            idx_lines.append(f"| **{i}** | [`{s_slug}`](./{s_slug}/) | {s_title} | `{s_labs}` |")

            # Do not overwrite canonical session if already populated
            prompt_file = s_dir / "openmaic_prompt.md"
            slides_file = s_dir / "slides_and_whiteboard.md"
            quiz_file = s_dir / "lightning_quiz.json"

            if not slides_file.exists():
                slides_file.write_text(
                    f"# Cápsula OpenMAIC (20 min): {s_title}\n\n"
                    f"- **Semana:** `{w_slug}` ({w['title']})\n"
                    f"- **Laboratorios conectados (Bloques 2 y 3):** `{s_labs}`\n\n"
                    f"> **Estado:** Pendiente de generación detallada por **Gemini 4 Hydrogen (Max Thinking)** siguiendo la estructura canónica en `week_01_model_apis/lectures/session_01_structured_json_extraction/`.\n\n"
                    f"## Estructura Obligatoria de 20 Minutos\n"
                    f"1. **Min 00–02 — Qué se rompe en producción sin esto:** Fallo real concreto.\n"
                    f"2. **Min 02–08 — Micro-bloque 1 (Modelo Mental Visual en Pizarra):** Diagrama + analogía física/sistemas (cero muros de texto).\n"
                    f"3. **Min 08–14 — Micro-bloque 2 (Mecánica Paso a Paso):** Traza visual de entrada -> transformación -> salida.\n"
                    f"4. **Min 14–18 — Micro-bloque 3 (Casos Borde y Trampas):** Los 3 errores silenciosos que cazarás en el IDE.\n"
                    f"5. **Min 18–20 — Pregunta Relámpago (Puente al Live Coding):** 1 reto de predicción antes de abrir `starter.py`.\n",
                    encoding="utf-8",
                )
            if not prompt_file.exists():
                prompt_file.write_text(
                    f"# Prompt / Fuente de Clase para OpenMAIC — {s_title}\n\n"
                    f"> Sube `slides_and_whiteboard.md` como documento fuente en **OpenMAIC** y pega este prompt de dirección escénica para generar la sala interactiva con Profesor IA + Pizarra + Compañero escéptico.\n\n"
                    f"Pendiente de generación por **Gemini 4 Hydrogen (Max Thinking)**.\n",
                    encoding="utf-8",
                )
            if not quiz_file.exists():
                quiz_file.write_text(
                    json.dumps(
                        {
                            "session": s_slug,
                            "title": s_title,
                            "duration_minutes": 2,
                            "status": "pending_hydrogen_generation",
                            "questions": [],
                        },
                        indent=2,
                        ensure_ascii=False,
                    )
                    + "\n",
                    encoding="utf-8",
                )

        idx_lines.extend([
            "",
            "## Cómo Ejecutar esta Clase en OpenMAIC",
            "Consulta la guía rápida en [`../../docs/OPENMAIC_GUIDE.md`](../../docs/OPENMAIC_GUIDE.md).",
            "",
        ])
        (lectures_dir / "README.md").write_text("\n".join(idx_lines), encoding="utf-8")

        # Link lectures/ in the week README if not linked yet
        w_readme = ROOT / w_slug / "README.md"
        if w_readme.exists():
            txt = w_readme.read_text(encoding="utf-8")
            marker = "## Cápsulas Teóricas OpenMAIC (20 min)"
            if marker not in txt:
                lecture_block = (
                    "\n## Cápsulas Teóricas OpenMAIC (20 min)\n\n"
                    f"- Ver las **{len(sessions)} sesiones de 20 minutos** (slides, pizarra, prompt multi-agente y pregunta relámpago) en **[`lectures/`](./lectures/README.md)**.\n"
                )
                txt = txt.replace("## Ejercicios de la Semana", lecture_block + "\n## Ejercicios de la Semana", 1)
                w_readme.write_text(txt, encoding="utf-8")

    manifest["totals"]["openmaic_capsules"] = total_capsules
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Scaffolded {total_capsules} OpenMAIC 20-minute lecture capsules across {len(manifest['weeks'])} weeks.")


if __name__ == "__main__":
    main()
