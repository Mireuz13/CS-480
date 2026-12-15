# Estación 1 — Autopsia de Bugs Silenciosos (15 min)

Analiza este pipeline combinado de **Inferencia Distribuida + Post-Training (LoRA & Merge)** que pasa pruebas simples unitarias y colapsa silenciosamente en producción:

```python
class ProdWorker:
    def check_health(self, elapsed_s: float, ready: bool, queue_depth: int, cpu_pct: float) -> dict:
        # (A) Check para Kubernetes y autoscaler
        alive = ready  # liveness
        replicas = 2 if cpu_pct < 20.0 else max(2, queue_depth // 5)
        return {"alive": alive, "ready": ready, "desired_replicas": replicas}


def merge_two_loras(base_w: np.ndarray, lora1: tuple, lora2: tuple, alpha: float, rank: int) -> np.ndarray:
    a1, b1 = lora1  # (r, d_in), (d_out, r)
    a2, b2 = lora2
    # (B) Fusión en espacio LoRA
    a_mix = 0.5 * a1 + 0.5 * a2
    b_mix = 0.5 * b1 + 0.5 * b2
    return base_w + (alpha / rank) * (b_mix @ a_mix)


def sft_labels_from_turn(role: str, token_ids: list[int]) -> list[int]:
    # (C) Dataset SFT sin perder texto de herramientas
    return list(token_ids)
```

## Preguntas de Diagnóstico (Responde con precisión)
1. **Fallo `(A)` Infraestructura en Nube:** Señala **dos roturas catastróficas** en `check_health`: qué pasa durante los primeros `30s` de warm-up si `ready=False`, y qué hace el autoscaler cuando llegan `500` requests LLM I/O-bound manteniendo `cpu_pct = 8%`.
2. **Fallo `(B)` Álgebra Weight-Space:** ¿Por qué promediar por separado `0.5*(a1+a2)` y `0.5*(b1+b2)` destruye ambos adaptadores? Escribe la expansión algebraica con los términos cruzados espurios y muestra cómo reconstruir y aplicar TIES correctamente.
3. **Fallo `(C)` SFT Loss Masking:** ¿Qué dos síntomas graves aparecen en entrenamiento e inferencia si devolvemos `list(token_ids)` sin `-100` para mensajes de `system`, `user` y `tool`?
