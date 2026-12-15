#!/usr/bin/env python3
"""Scaffold generator and catalog manifest builder for CS-480."""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

SYLLABUS_SRC = Path("/home/edo/Descargas/cs_480_plan_de_estudio_ingenier_a_de_sistemas_ag_nticos.md")
ROOT = Path("/home/edo/ai/Proyectos/cs480-agentic-engineering")


def slugify(title: str, max_words: int = 6) -> str:
    # Remove markdown formatting, parenthetical acronyms kept if useful
    cleaned = title.replace("`", "").replace("*", "").replace("$", "")
    cleaned = cleaned.replace("—", " ").replace("-", " ").replace(":", " ")
    cleaned = re.sub(r"\([^)]*\)", lambda m: " " + m.group(0)[1:-1] + " ", cleaned)
    words = re.findall(r"[a-z0-9]+", cleaned.lower())
    stop = {"a", "an", "the", "of", "to", "in", "on", "for", "with", "from", "and", "or", "your", "you", "it", "its", "that", "this", "by", "as", "at", "into", "over", "off"}
    filtered = [w for w in words if w not in stop]
    chosen = filtered[:max_words] if len(filtered) >= 2 else words[:max_words]
    return "_".join(chosen)


# Explicit curated slugs for numbered problem sets so every folder name is crisp, readable, and idiomatic
CURATED_SLUGS: dict[int, str] = {
    1: "parse_model_json",
    2: "validate_structured_output",
    60: "first_model_call",
    64: "price_a_call",
    12: "tokenizer_roundtrip",
    14: "format_chat_template",
    66: "sample_next_token",
    3: "retry_failed_model_call",
    38: "batch_calls_rate_limit",
    65: "assemble_stream_reply",
    36: "parse_stream_json",
    61: "carry_conversation_state",
    62: "reprompt_invalid_json",
    63: "continue_truncated_reply",
    39: "trim_conversation_keep_system",
    35: "stay_under_token_budget",
    69: "compact_long_conversation",
    68: "select_dynamic_few_shot",
    70: "position_context_lost_in_middle",
    71: "layout_prompt_for_cache_hits",
    67: "fix_leaking_system_prompt",
    4: "calculate_embedding_similarity",
    5: "top_k_semantic_search",
    6: "generate_hf_embeddings",
    7: "build_document_chunker",
    112: "chunk_provenance_metadata",
    40: "build_bm25_from_scratch",
    47: "fuse_bm25_dense_rrf",
    24: "measure_recall_and_mrr",
    72: "semantic_vs_lexical_search",
    75: "rewrite_query_before_search",
    76: "metadata_pre_filtering",
    37: "rerank_retrieved_chunks",
    73: "cross_encoder_reranking",
    117: "hyde_hypothetical_doc_search",
    122: "colbert_late_interaction",
    8: "build_first_rag_pipeline",
    53: "answer_with_citations_or_abstain",
    74: "verify_sentence_citations",
    26: "admit_unknown_abstention",
    80: "adaptive_retrieval_gating",
    79: "resolve_conflicting_documents",
    9: "fix_broken_rag_system",
    126: "reference_free_rag_judge",
    78: "retrieval_as_agent_tool",
    118: "multi_query_rag_fusion",
    119: "validate_model_metadata_filter",
    120: "parent_document_small_to_big",
    121: "semantic_boundary_chunking",
    77: "multi_hop_two_doc_qa",
    81: "repo_scale_qa",
    123: "corrective_rag_crag",
    124: "raptor_hierarchical_tree",
    125: "graphrag_community_merge",
    21: "dispatch_model_tool_call",
    101: "function_to_tool_spec",
    22: "refuse_hallucinated_tool_args",
    25: "route_question_to_tool",
    102: "debug_tool_descriptions_routing",
    103: "dynamic_toolset_filtering",
    104: "actionable_tool_error_messages",
    54: "confine_file_tools_to_workspace",
    48: "parallel_tools_with_timeouts",
    105: "idempotent_tool_execution",
    107: "deduplicate_repeated_tool_calls",
    116: "truncate_search_tool_output",
    109: "minimal_directory_tree_diff",
    10: "build_tool_calling_agent_loop",
    113: "plain_text_react_loop",
    49: "dollar_budget_loop_guard",
    57: "human_approval_before_delete",
    44: "selective_long_term_memory",
    11: "openai_agents_sdk_loop",
    29: "langgraph_conditional_edge",
    30: "fix_stateless_langgraph_bug",
    15: "self_consistency_majority_vote",
    115: "vote_on_answer_not_reasoning",
    94: "batch_into_single_model_call",
    31: "ralph_loop_from_scratch",
    114: "ralph_loop_plan_file_driver",
    106: "safe_code_edit_application",
    32: "repair_word_count_bug",
    33: "repair_thousands_separator_totals",
    34: "repair_slug_consecutive_dashes",
    82: "repair_inverness_shipping_rate",
    83: "search_prod_signin_ttl",
    86: "agent_customer_september_spend",
    87: "agent_find_column_migration",
    84: "agent_first_post_deploy_timeout",
    85: "agent_customer_tickets_and_owners",
    88: "agent_blame_broken_signin_deploy",
    42: "specialist_agent_handoff",
    90: "minimal_context_handoff",
    50: "fan_out_workers_and_merge",
    89: "budgeted_subagent_fan_out",
    91: "consensus_with_faulty_subagent",
    92: "fix_brittle_supervisor_crash",
    93: "concurrent_shared_scratchpad",
    18: "answer_mcp_handshake",
    19: "serve_mcp_tool_call",
    20: "ignore_mcp_notifications",
    51: "mcp_client_discover_and_call",
    108: "vet_untrusted_mcp_server",
    55: "sandbox_shell_tool",
    27: "score_against_golden_set",
    16: "llm_as_a_judge_scorer",
    110: "position_bias_swap_judge",
    111: "calibrate_judge_against_humans",
    41: "catch_version_regression",
    43: "write_bug_catching_eval_tests",
    45: "first_divergent_trace_turn",
    46: "detect_stuck_agent_loop",
    56: "redact_secrets_before_llm",
    17: "defend_indirect_prompt_injection",
    58: "gate_data_exfiltration_tool",
    59: "fix_web_page_hijacked_agent",
    23: "semantic_response_cache",
    52: "frugal_model_cascade",
    28: "overflow_context_map_reduce",
    13: "fix_batched_generation_padding",
    95: "agent_work_queue_workers",
    96: "fix_warmup_health_check_kill",
    97: "fix_cpu_based_llm_autoscaler",
    98: "fix_graceful_shutdown_task_drop",
    99: "leader_election_with_lease",
    100: "retry_backoff_circuit_breaker",
}

EXAMS = [
    ("exam_01_python_dsa", "Prueba Quincenal 1: Python Idiomático y Algoritmos/DSA", "Módulos 0A + 0B", "Fluidez en Python idiomático y elección de estructuras de datos / complejidad."),
    ("exam_02_apis_streaming", "Prueba Quincenal 2: APIs de Modelos y Streaming", "Módulo 0C + Semana 1", "Resiliencia de APIs, streaming, retries y validación estricta."),
    ("exam_03_context_retrieval", "Prueba Quincenal 3: Context Engineering y Retrieval", "Semanas 2 + 3", "Presupuesto de contexto, prompt caching y métricas de recuperación (BM25 + RRF)."),
    ("exam_04_rag_grounding", "Prueba Quincenal 4: RAG, Grounding y Abstención", "Semanas 4 + 5", "Diagnóstico de RAG roto, alucinaciones, citas y abstención (no-answer)."),
    ("exam_05_agentic_rag_tools", "Prueba Quincenal 5: RAG Agéntico y Tool Calling", "Semanas 6 + 7", "RAG agéntico, contratos JSON Schema e idempotencia en tool calling."),
    ("exam_06_loops_concurrency", "Prueba Quincenal 6: Bucles Agénticos y Concurrencia", "Semanas 8 + 9", "Concurrencia segura, control de bucles agénticos y límites de presupuesto."),
    ("exam_07_coding_multiagent", "Prueba Quincenal 7: Coding Agents y Multi-Agente", "Semanas 10 + 11", "Patrones de razonamiento, Ralph loops, edición de código y multi-agente."),
    ("exam_08_mcp_evals", "Prueba Quincenal 8: Protocolo MCP, Evals y Tracing", "Semanas 12 + 13", "Protocolo MCP, sandboxing, diseño de evals y primera divergencia en trazas."),
    ("exam_09_prod_posttraining", "Prueba Quincenal 9: Producción, Seguridad y Post-Training", "Semanas 14 a 18", "Seguridad (trifecta letal), arquitectura distribuida, LoRA/GRPO y weight-space."),
]

MPS_AND_MINILABS = {
    "week_01_model_apis": [
        ("mp01_model_client", "MP1 (Proyecto 08): Build a Model Client", "27 pasos · ~2h · Historial, continuación de respuestas truncadas, JSON validado, streaming, retries y cálculo de costo."),
    ],
    "week_02_context_engineering": [
        ("mp02_prompt_token_efficiency", "MP2 (Proyecto 04): Make the Prompt Earn Its Tokens", "20 pasos · ~2h · Optimización conjunta de accuracy, presupuesto de tokens y reutilización de prompt cache."),
    ],
    "week_03_retrieval_basics": [
        ("mp03_part1_hybrid_catalog_search", "MP3 Parte 1 (Proyecto 03): Search the Problem Catalog", "22 pasos · ~2h · Índice BM25 + índice denso + fusión híbrida RRF."),
    ],
    "week_04_advanced_retrieval": [
        ("mp03_part2_reranking_benchmark", "MP3 Parte 2 (Proyecto 03): Reranking & Retrieval Benchmark", "Cierre de reranking neural/cross-encoder y benchmarking riguroso de Recall@k y MRR."),
    ],
    "week_05_rag_grounding": [
        ("mp04a_grounded_rag_system", "MP4A (Proyecto 11): Build a Grounded RAG System", "26 pasos · ~3h · Chunking, búsqueda híbrida, citas verificables, abstención y verificación por oración."),
    ],
    "week_06_agentic_graph_rag": [
        ("mp04b_vectorless_rag_on_jev", "MP4B (Proyecto 07): Build a Vectorless RAG System on Jev", "20 pasos · ~2h · RAG sin vectores mediante búsqueda léxica estructural y scoring de pasajes."),
    ],
    "week_07_tool_specs": [
        ("mp05_part1_support_desk_tools", "MP5 Parte 1 (Proyecto 05): Build the Tools for a Support Desk", "28 pasos · ~3h · Contratos JSON Schema, validación estricta, enrutamiento y errores recuperables."),
    ],
    "week_08_tool_execution": [
        ("mp05_part2_idempotent_support_tools", "MP5 Parte 2 (Proyecto 05): Idempotent & Concurrent Support Desk Tools", "Cierre de concurrencia, confinamiento de workspace e idempotencia (ej. reembolsos no duplicables)."),
    ],
    "week_09_agent_loop": [
        ("mp06_agent_from_scratch", "MP6 (Proyecto 01): An Agent From Scratch, Step by Step", "28 pasos · ~3h · Bucle agéntico completo con memoria, herramientas, aprobaciones y control de costos."),
        ("mp07_agent_harness", "MP7 (Proyecto 02): Build an Agent Harness", "12 pasos · ~1h · Harness modular de ejecución, trazas, timeouts y recuperación de fallos."),
    ],
    "week_10_coding_agents": [
        ("mp09_pi_style_coding_agent", "MP9 (Proyecto 10): Build a Pi-Style Coding Agent", "23 pasos · ~3h · Agente de programación con edición segura de archivos, compactación de contexto y sesiones persistentes."),
    ],
    "week_11_multi_agent": [
        ("mp08_cited_research_agent", "MP8 (Proyecto 12): Build a Research Agent That Writes a Cited Report", "26 pasos · ~3h · Orquestación multi-agente, fan-out presupuestado y síntesis con citas verificadas."),
    ],
    "week_12_mcp_sandboxing": [
        ("minilab_12_stdio_sandboxed_mcp", "Mini-Lab 12: Servidor y Cliente MCP Local con Shell Sandboxed", "Servidor y cliente MCP sobre stdio exponiendo una herramienta de shell confinada con lista blanca de comandos."),
    ],
    "week_13_evals_tracing": [
        ("mp10_eval_harness", "MP10 (Proyecto 06): Build an Eval Harness", "26 pasos · ~3h · Golden set, scorers deterministas, juez LLM calibrado, análisis de trazas y CI gate."),
    ],
    "week_14_security_cost": [
        ("minilab_14_security_cost_audit", "Mini-Lab 14: Auditoría de Trifecta Letal y Optimización Costo/Latencia", "Auditoría de prompt injection / exfiltración y cascada FrugalGPT sobre el agente de MP7/MP9."),
    ],
    "week_15_distributed_prod": [
        ("minilab_15_resilient_worker_service", "Mini-Lab 15: Servicio Distribuido de Workers Resiliente", "Cola de trabajo asíncrona, health checks con warm-up, graceful shutdown, leases y circuit breaker."),
    ],
    "week_17_rl_grpo": [
        ("mp11_multi_harness_rl", "MP11 (Proyecto 09): Multi-Harness RL", "28 pasos · ~4h · Proxy de captura de rollouts, grafo de trayectorias, recompensas verificables y batches GRPO."),
    ],
    "week_18_weight_space": [
        ("capstone_honors_weight_space", "Honors Capstone: Multi-LoRA Merging vs. Routing Benchmark", "Entrenamiento de 2 adaptadores LoRA (coding/tools + RAG con citas), fusión en espacio de pesos y benchmark frente a router Multi-LoRA con MP10."),
    ],
}


def main() -> None:
    text = SYLLABUS_SRC.read_text(encoding="utf-8")
    ROOT.mkdir(parents=True, exist_ok=True)

    # Copy original syllabus into docs/syllabus/
    syllabus_dir = ROOT / "docs" / "syllabus"
    syllabus_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SYLLABUS_SRC, syllabus_dir / "CS480_SYLLABUS_OFICIAL.md")

    current_week: str | None = None
    weeks_order: list[dict] = []
    weeks_map: dict[str, dict] = {}

    week_re = re.compile(r"^###\s+(.+?)\s+\(`(week_[a-z0-9_]+)`\)")
    prep_re = re.compile(r"^- \[[ x]\] `((?:py|alg|w00|lab)_[a-z0-9_]+)` — (.+)$")
    ps_re = re.compile(r"^- \[[ x]\] `#(\d+)` (.+?) — `([^`]+)` \| `([^`]+)` \| `([^`]+)`")

    for line in text.splitlines():
        m_week = week_re.match(line.strip())
        if m_week:
            w_title, w_slug = m_week.group(1), m_week.group(2)
            current_week = w_slug
            w_obj = {
                "week_dir": w_slug,
                "title": w_title,
                "exercises": [],
                "projects": [],
            }
            weeks_order.append(w_obj)
            weeks_map[w_slug] = w_obj
            continue

        if not current_week:
            continue

        m_prep = prep_re.match(line.strip())
        if m_prep:
            ex_slug, desc = m_prep.group(1), m_prep.group(2)
            is_live = "(`live`)" in desc or "`live`" in desc
            stack = "stdlib"
            if current_week == "week_00c_stack_warmup":
                stack = "stack"
            elif current_week.startswith("week_1"):
                stack = "pytorch/post-training"
            weeks_map[current_week]["exercises"].append({
                "dir": ex_slug,
                "id": ex_slug,
                "title": ex_slug,
                "description": desc,
                "kind": "lab" if ex_slug.startswith("lab_") else "warmup",
                "mode": "implement",
                "stack": stack,
                "difficulty": "medium" if ex_slug.startswith("lab_") else "warmup",
                "live": is_live,
            })
            continue

        m_ps = ps_re.match(line.strip())
        if m_ps:
            num = int(m_ps.group(1))
            title = m_ps.group(2).strip()
            mode = m_ps.group(3).strip()
            stack = m_ps.group(4).strip()
            diff = m_ps.group(5).strip()
            slug = CURATED_SLUGS.get(num) or slugify(title)
            dir_name = f"ps_{num:03d}_{slug}"
            weeks_map[current_week]["exercises"].append({
                "dir": dir_name,
                "id": f"#{num:02d}",
                "number": num,
                "title": title,
                "description": f"{title} ({mode} | {stack} | {diff})",
                "kind": "problem_set",
                "mode": mode,
                "stack": stack,
                "difficulty": diff,
                "live": stack == "live",
            })

    # Attach MPs / Mini-Labs and scaffold directories
    total_exercises = 0
    total_projects = 0

    for w in weeks_order:
        w_dir = ROOT / w["week_dir"]
        w_dir.mkdir(parents=True, exist_ok=True)

        # Add week projects
        for p_slug, p_title, p_desc in MPS_AND_MINILABS.get(w["week_dir"], []):
            w["projects"].append({
                "dir": p_slug,
                "title": p_title,
                "description": p_desc,
            })

        # Write week README.md
        lines = [
            f"# {w['title']} (`{w['week_dir']}`)",
            "",
            "> **Formato de estudio (20 / 35 / 15):** 20 min cápsula conceptual · 35 min live coding sobre `starter.py` · 15 min práctica inmediata con `pytest`.",
            "",
            "## Ejercicios de la Semana",
            "",
            "| Carpeta | ID | Tipo / Modo | Stack | Dificultad | Descripción |",
            "| :--- | :--- | :--- | :--- | :--- | :--- |",
        ]
        for ex in w["exercises"]:
            total_exercises += 1
            ex_dir = w_dir / ex["dir"]
            ex_dir.mkdir(parents=True, exist_ok=True)
            live_badge = " *(live+mock)*" if ex["live"] else ""
            lines.append(
                f"| [`{ex['dir']}`](./{ex['dir']}/) | `{ex['id']}` | `{ex['mode']}` | `{ex['stack']}`{live_badge} | `{ex['difficulty']}` | {ex['description']} |"
            )

            # Only write placeholder files if not already populated (e.g. ps_001 canonical example)
            readme_p = ex_dir / "README.md"
            if not readme_p.exists():
                readme_p.write_text(
                    f"# {ex['id']} — {ex['title']}\n\n"
                    f"- **Semana:** `{w['week_dir']}` ({w['title']})\n"
                    f"- **Modo:** `{ex['mode']}` | **Stack:** `{ex['stack']}` | **Dificultad:** `{ex['difficulty']}`\n"
                    f"- **Especificación:** {ex['description']}\n\n"
                    f"> **Estado:** Pendiente de generación por **Gemini 4 Hydrogen (Max Thinking)** siguiendo `docs/GENERATION_PLAN_HYDROGEN.md` y la plantilla canónica en `week_01_model_apis/ps_001_parse_model_json/`.\n\n"
                    f"## Ejecución de pruebas\n"
                    f"```bash\n"
                    f"uv run pytest {w['week_dir']}/{ex['dir']}/test_solution.py -v\n"
                    f"```\n",
                    encoding="utf-8",
                )
            starter_p = ex_dir / "starter.py"
            if not starter_p.exists():
                starter_p.write_text(
                    f'"""{ex["id"]}: {ex["title"]}\n\n'
                    f'Semana: {w["week_dir"]}\n'
                    f'Modo: {ex["mode"]} | Stack: {ex["stack"]} | Dificultad: {ex["difficulty"]}\n'
                    f'Pendiente de generación por Gemini 4 Hydrogen (Max Thinking).\n'
                    f'"""\n'
                    f"from __future__ import annotations\n",
                    encoding="utf-8",
                )
            test_p = ex_dir / "test_solution.py"
            if not test_p.exists():
                test_p.write_text(
                    f'"""Suite pytest para {ex["id"]}: {ex["title"]}."""\n'
                    f"from __future__ import annotations\n\n"
                    f"import pytest\n\n\n"
                    f'@pytest.mark.skip(reason="Pendiente de generación por Gemini 4 Hydrogen (Max Thinking)")\n'
                    f"def test_placeholder() -> None:\n"
                    f"    pass\n",
                    encoding="utf-8",
                )

        if w["projects"]:
            lines.extend([
                "",
                "## Machine Problems / Laboratorios Integradores",
                "",
                "| Carpeta | Proyecto | Alcance |",
                "| :--- | :--- | :--- |",
            ])
            for proj in w["projects"]:
                total_projects += 1
                p_dir = w_dir / proj["dir"]
                p_dir.mkdir(parents=True, exist_ok=True)
                lines.append(f"| [`{proj['dir']}`](./{proj['dir']}/) | **{proj['title']}** | {proj['description']} |")

                p_readme = p_dir / "README.md"
                if not p_readme.exists():
                    p_readme.write_text(
                        f"# {proj['title']}\n\n"
                        f"- **Semana:** `{w['week_dir']}` ({w['title']})\n"
                        f"- **Alcance:** {proj['description']}\n\n"
                        f"> **Estado:** Pendiente de generación incremental (enunciado paso a paso, `starter.py` modular y `test_solution.py`) por **Gemini 4 Hydrogen (Max Thinking)**.\n\n"
                        f"## Ejecución de pruebas\n"
                        f"```bash\n"
                        f"uv run pytest {w['week_dir']}/{proj['dir']}/ -v\n"
                        f"```\n",
                        encoding="utf-8",
                    )
                p_starter = p_dir / "starter.py"
                if not p_starter.exists():
                    p_starter.write_text(
                        f'"""{proj["title"]}\n\n{proj["description"]}\n"""\nfrom __future__ import annotations\n',
                        encoding="utf-8",
                    )
                p_test = p_dir / "test_solution.py"
                if not p_test.exists():
                    p_test.write_text(
                        f'"""Tests para {proj["title"]}."""\nfrom __future__ import annotations\n\nimport pytest\n\n\n'
                        f'@pytest.mark.skip(reason="Pendiente de generación por Gemini 4 Hydrogen (Max Thinking)")\n'
                        f"def test_mp_placeholder() -> None:\n    pass\n",
                        encoding="utf-8",
                    )

        lines.extend([
            "",
            "## Comandos Rápidos",
            "```bash",
            "# Correr todos los tests offline de esta semana",
            f"uv run pytest {w['week_dir']} -m 'not live'",
            "```",
            "",
        ])
        (w_dir / "README.md").write_text("\n".join(lines), encoding="utf-8")

    # Scaffold 9 Biweekly Exams
    exams_root = ROOT / "exams"
    exams_root.mkdir(parents=True, exist_ok=True)
    exam_index_lines = [
        "# Evaluaciones Quincenales CS-480 (9 Sprints de Diagnóstico)",
        "",
        "Cada prueba dura **45 minutos** divididos en **3 estaciones de 15 minutos** centradas en razonar, diagnosticar y operar código sin boilerplate:",
        "",
        "1. **Estación 1 (`station_1_bug_autopsy.md`):** Autopsia de un bug silencioso (20–40 líneas que corren sin lanzar excepción pero producen resultados erróneos).",
        "2. **Estación 2 (`station_2_tradeoffs.md`):** Decisión de arquitectura y *trade-offs* bajo restricciones reales de latencia, costo o seguridad.",
        "3. **Estación 3 (`station_3_code_surgery/`):** Cirugía de código focalizada (1 función crítica de 15–25 líneas con suite `pytest` lista).",
        "",
        "| Prueba | Carpeta | Al cierre de... | Foco de razonamiento |",
        "| :--- | :--- | :--- | :--- |",
    ]
    for ex_slug, ex_title, ex_when, ex_focus in EXAMS:
        e_dir = exams_root / ex_slug
        s3_dir = e_dir / "station_3_code_surgery"
        s3_dir.mkdir(parents=True, exist_ok=True)
        exam_index_lines.append(f"| **{ex_title.split(':')[0]}** | [`{ex_slug}`](./{ex_slug}/) | {ex_when} | {ex_focus} |")

        (e_dir / "README.md").write_text(
            f"# {ex_title}\n\n"
            f"- **Momento de aplicación:** Al cierre de {ex_when}\n"
            f"- **Foco de evaluación:** {ex_focus}\n"
            f"- **Duración total:** 45 minutos (15 min por estación)\n\n"
            f"## Estaciones\n"
            f"1. [`station_1_bug_autopsy.md`](./station_1_bug_autopsy.md) — Autopsia de un bug silencioso (15 min)\n"
            f"2. [`station_2_tradeoffs.md`](./station_2_tradeoffs.md) — Decisión de arquitectura y trade-offs (15 min)\n"
            f"3. [`station_3_code_surgery/`](./station_3_code_surgery/) — Cirugía de código verificada con `pytest` (15 min)\n",
            encoding="utf-8",
        )
        for st_file, st_heading in [
            ("station_1_bug_autopsy.md", "Estación 1 — Autopsia de un Bug Silencioso (15 min)"),
            ("station_2_tradeoffs.md", "Estación 2 — Decisión de Arquitectura / Trade-offs (15 min)"),
        ]:
            p = e_dir / st_file
            if not p.exists():
                p.write_text(
                    f"# {st_heading}\n\n"
                    f"**Prueba:** `{ex_slug}` ({ex_focus})\n\n"
                    f"> Pendiente de generación por **Gemini 4 Hydrogen (Max Thinking)**.\n",
                    encoding="utf-8",
                )
        if not (s3_dir / "README.md").exists():
            (s3_dir / "README.md").write_text(
                f"# Estación 3 — Cirugía de Código (15 min)\n\n"
                f"**Prueba:** `{ex_slug}` ({ex_focus})\n\n"
                f"> Pendiente de generación por **Gemini 4 Hydrogen (Max Thinking)**.\n\n"
                f"```bash\n"
                f"uv run pytest exams/{ex_slug}/station_3_code_surgery/test_surgery.py -v\n"
                f"```\n",
                encoding="utf-8",
            )
        if not (s3_dir / "starter.py").exists():
            (s3_dir / "starter.py").write_text(
                f'"""Cirugía de código — {ex_slug}."""\nfrom __future__ import annotations\n',
                encoding="utf-8",
            )
        if not (s3_dir / "test_surgery.py").exists():
            (s3_dir / "test_surgery.py").write_text(
                f'"""Tests para Estación 3 — {ex_slug}."""\nfrom __future__ import annotations\n\nimport pytest\n\n\n'
                f'@pytest.mark.skip(reason="Pendiente de generación por Gemini 4 Hydrogen (Max Thinking)")\n'
                f"def test_surgery_placeholder() -> None:\n    pass\n",
                encoding="utf-8",
            )

    (exams_root / "README.md").write_text("\n".join(exam_index_lines) + "\n", encoding="utf-8")

    # Save machine-readable manifest for progress scripts & Gemini 4 Hydrogen batching
    manifest = {
        "course": "CS-480: Ingeniería de Sistemas Agénticos y Producción",
        "totals": {
            "weeks": len(weeks_order),
            "exercises": total_exercises,
            "projects_and_minilabs": total_projects,
            "exams": len(EXAMS),
        },
        "weeks": weeks_order,
        "exams": [
            {"dir": s, "title": t, "after": w, "focus": f}
            for s, t, w, f in EXAMS
        ],
    }
    scripts_dir = ROOT / "scripts"
    scripts_dir.mkdir(parents=True, exist_ok=True)
    (ROOT / "docs" / "course_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Scaffolded {len(weeks_order)} weeks, {total_exercises} exercises, {total_projects} MPs/minilabs, {len(EXAMS)} exams.")


if __name__ == "__main__":
    main()
