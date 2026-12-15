# Honors Capstone · Multi-LoRA Merging vs. Routing Benchmark (`capstone_honors_weight_space`)

> **Proyecto Final Integrador (Semana 18):** Comparación cuantitativa en producción entre fusión en espacio de pesos (**TIES-Merging**) y despacho dinámico (**Multi-LoRA Routing**) sobre dos adaptadores entrenados (*Coding/Tools* + *Cited RAG*), auditados con una matriz estilo `MP10`.

## Arquitectura del Capstone
1. **Entrenamiento de Adaptadores LoRA Especializados (`train_domain_lora`):** entrena dos adaptadores LoRA congelando el mismo modelo base `W_base`:
   - `coding_tools` (dominio herramientas/patches).
   - `rag_citations` (dominio grounding y citas verificadas).
2. **Estrategias en Espacio de Pesos (`build_linear_avg_weight`, `build_ties_merged_weight`):**
   - Reconstruye $\Delta W_k = \frac{\alpha}{r} B_k A_k$ sin mezclar subespacios erróneamente.
   - Aplica **TIES-Merging** (Trim $\to$ Elect Sign $\to$ Disjoint Mean) para preservar habilidades complementarias sin interferencia destructiva de signos ni dilución por ruido.
3. **Router Dinámico Multi-LoRA (`MultiLoRARouter`):** enruta cada consulta al adaptador especialista más apropiado sin pérdida en dominios puros, asumiendo overhead de despacho y el límite en consultas híbridas simultáneas (`hybrid_code_rag`).
4. **Benchmark Cuantitativo MP10 (`run_capstone_benchmark`):** compara `base`, `linear_avg`, `ties_merged` y `multi_lora_router` midiendo score por slice (`coding_tools`, `rag_citations`, `hybrid_code_rag`), latencia de despacho y seleccionando la recomendación óptima según el mix de tráfico en producción.
