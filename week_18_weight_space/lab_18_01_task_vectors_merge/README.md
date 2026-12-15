# Lab 18.01 · Task Vectors Arithmetic and TIES / DARE Merging (`lab_18_01_task_vectors_merge`)

> **Modalidad:** `implement` · **Stack:** `pytorch/post-training` (100% verificable offline en NumPy) · **Dificultad:** `medium`

## Objetivo
Implementa aritmética de **Task Vectors**, sparsificación **DARE** (Drop & Rescale $\frac{1}{1-p}$) y fusión **TIES-Merging** (Trim $\to$ Elect Sign $\to$ Disjoint Mean) sobre adaptadores LoRA en espacio de pesos $\Delta W_k = \frac{\alpha_k}{r_k} B_k A_k$.

## Contrato Técnico (`starter.py`)
1. `lora_to_delta_weight(lora_a, lora_b, *, alpha) -> np.ndarray`: reconstruye $\Delta W_k$ aditivo en la forma `(out_dim, in_dim)`.
2. `linear_task_merge(base_weight, task_vectors, weights) -> np.ndarray`: suma ponderada $W_{\text{base}} + \sum \lambda_k \tau_k$.
3. `dare_sparsify(task_vector, *, drop_rate=0.7, seed=42) -> np.ndarray`: anula fracción `drop_rate` aleatoria y reescala sobrevivientes por `1 / (1 - drop_rate)` preservando esperanza matemática.
4. `ties_merge_vectors(task_vectors, *, keep_ratio=0.3, scaling=1.0) -> np.ndarray`:
   - **Trim:** conserva en cada vector solo el `keep_ratio` de mayor magnitud absoluta.
   - **Elect Sign:** elige signo por masa neta $\sum_k \hat{\tau}_k$.
   - **Disjoint Mean:** promedia exclusivamente los valores concordantes con el signo electo (evitando cancelación destructiva `+0.8` vs `-0.3` y protegiendo coordenadas con `0` votos).
