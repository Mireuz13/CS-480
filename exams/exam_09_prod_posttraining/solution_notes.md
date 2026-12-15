# Notas de Solución y Rúbrica — Prueba Quincenal 09

## Estación 1 — Autopsia de Bugs (10 pts)
1. **Infraestructura K8s / LLM (4 pts):**
   - `alive = ready` mata pods sanos en **CrashLoopBackOff** apenas fallan las sondas iniciales durante el warm-up de carga de pesos (`startup_grace_seconds`). Liveness debe mantenerse `True` durante startup grace; solo `ready=False`.
   - `2 if cpu_pct < 20.0` encoge el cluster a `2` pods mientras `500` requests I/O-bound esperan en cola con CPU idle (~8%). Debe escalar por `(queue_depth + in_flight) / target_concurrency`, nunca frenado por baja CPU.
2. **Álgebra Errónea en Fusión LoRA (3 pts):**
   - $(0.5(B_1 + B_2))(0.5(A_1 + A_2)) = 0.25(B_1 A_1 + B_2 A_2 + \mathbf{B_1 A_2 + B_2 A_1})$. Los términos cruzados $B_1 A_2, B_2 A_1$ proyectan subespacios incompatibles generando basura.
   - Correcto: reconstruir $\Delta W_k = \frac{\alpha}{r} B_k A_k$ y fusionar en el espacio completo con **TIES** (Trim -> Elect Sign -> Disjoint Mean).
3. **SFT Loss Masking `-100` (3 pts):**
   - El modelo desperdicia gradiente imitando prompts de usuario y salidas largas de herramientas, y aprende a **alucinar mensajes de `tool` o `user`** en inferencia. Deben ir en `-100` todos los tokens que no sean contenido generado por `assistant` + su token de parada EOT (`-100` solo apaga gradiente, el *attention* forward sigue leyendo el contexto entero!).

## Estación 2 — Trade-offs (10 pts)
1. **Trifecta + FrugalGPT:** Redacción previa de secretos + aislamiento/validación de IPI + firewall egress domain allowlist + aprobación humana ante taint mixto; caché semántico particionado por `tenant_id` (evita fuga cross-tenant); cascada cheapest-first con scorer de confianza calibrado reduciendo costos masivamente escalando solo consultas complejas.
2. **GRPO / RLVR:** Elimina red crítica estimando ventajas dentro de grupos $G$ por prompt; filtrar grupos $\sigma_G = 0$; oráculos en sandbox inmutable bloqueando tampering de tests (`sys.exit(0)`), loops y exceso de tokens, monitoreando recompensa vs longitud media.
3. **TIES vs Router:** Para `60%` queries híbridas, activar solo *coding* o solo *RAG* sacrifica la otra mitad de la consulta; TIES unifica ambos subespacios sin latencia de despacho (validado siempre con benchmark estratificado tipo MP10 verificando cero regresiones en slices críticos).

## Estación 3 — Cirugía de Código (`merge_fencing_and_grpo`)
- Solución correcta combina:
  1. `reconstruct_and_ties_merge`: reconstruye `(alpha/r) B @ A` por adaptador y ejecuta **Trim -> Elect Sign -> Disjoint Mean** sin `NaN`.
  2. `compute_safe_grpo_advantages`: retorna ceros exactos en grupos de varianza nula ($\sigma < 10^{-7}$), nunca divide entre cero ni amplifica ruido `1e-12`.
  3. `validate_fenced_commit`: bloquea tokens obsoletos (`token < max_accepted_token`) frente a líderes zombie tras pausas TTL.
