# Estación 2 — Decisiones de Arquitectura y Trade-offs (15 min)

## Escenario de Producción
Tu empresa adopta servidores MCP comunitarios para dar herramientas shell/archivo a sus agentes de soporte y monta un pipeline CI que usa `LLM-as-a-Judge` antes de desplegar nuevos prompts.

## Preguntas de Arquitectura
1. **Seguridad MCP y Tool Poisoning:**
   - Un auditor junior sugiere revisar solo que `tool["description"]` no tenga palabras prohibidas y ejecutar `subprocess.run(cmd, shell=True)` tras una *blocklist* de `rm -rf`. Señala **dos bypasses concretos** en cada componente y describe la defensa correcta (vetting recursivo + hash pinning + sandbox allowlist).
2. **Métricas de Calibración vs Raw Agreement:**
   - En un conjunto de evaluación donde `90%` de las respuestas humanas son `PASS`, el nuevo juez obtiene `90%` de *raw agreement*. Explica por qué **Cohen's Kappa** ($\kappa$) puede valer `0.0` aquí y qué protocolo usarías para calibrar el umbral antes del rollout.
3. **Evaluación Offline vs Juez Pairwise 2x:**
   - Compara el trade-off costo/precisión entre: (a) deterministic Golden Set + tests caza-mutantes, (b) Reference-guided LLM Judge (Zheng et al. Table 4: error cae `70% -> 15%` en math), y (c) Swap Pairwise Judge en cada commit vs nightly eval.
