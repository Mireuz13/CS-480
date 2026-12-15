# `#66` — Sample the Next Token (`ps_066_sample_next_token`)

- **Semana:** `week_01_model_apis` · **Modo:** `implement` · **Stack:** `stdlib` · **Dificultad:** `medium`

## Objetivo (En 2 líneas)
Convertir un vector de *logits* crudos (`Sequence[float]` o `dict[str, float]`) en una distribución de probabilidad estable mediante el truco *log-sum-exp* (`softmax`), aplicar poda `top_k` y *nucleus sampling* (`top_p`), y muestrear el siguiente token de forma determinista con semilla (`rng`).

## ¿Qué se rompe en producción sin esto?
Un `math.exp(z)` ingenuo sin restar `max(logits)` lanza `OverflowError` apenas un logit supera `~710` (o produce `0.0 / 0.0` cuando todos los logits son muy negativos), `temperature == 0.0` divide por cero al hacer `logits / temperature`, y un `top_p` mal implementado devuelve una lista vacía cuando el primer token ya supera el umbral `p`.

```text
Logits crudos: [950.0, 949.0, 800.0]   (temperature=1.0, top_p=0.5)
      │
      ├──► Ingenuo: math.exp(950.0)          ──► 💥 OverflowError / inf / NaN
      │
      └──► Estable: shifted = z - max(z)     ──► [0.0, -1.0, -150.0]
                    softmax(shifted)         ──► [0.7311, 0.2689, ~0.0]
                    filter_top_p(0.5)        ──► conserva al menos #1 -> [1.0, 0.0, 0.0] ✅
```

## Contrato de Funciones (`starter.py`)

Todas las funciones aceptan tanto `Sequence[float]` (retornando `list[float]` o índice `int`) como `Mapping[str, float]` / `dict[str, float]` (retornando `dict[str, float]` o clave `str`):

1. `softmax(logits, temperature=1.0)`
   - Requiere `temperature > 0.0`, entrada no vacía sin `NaN` ni `+inf`, y al menos un logit finito (permite `-inf` para tokens enmascarados).
   - Resta `max_logit = max(finitos)` antes de calcular `math.exp((z - max_logit) / temperature)` y normaliza para que la suma sea `1.0`.

2. `filter_top_k(probs, top_k)`
   - Requiere `top_k >= 1`. Conserva los `top_k` tokens más probables (desempate estable por orden de aparición), pone el resto en `0.0` y renormaliza la distribución para que sume `1.0`.

3. `filter_top_p(probs, top_p)` (*Nucleus Sampling*)
   - Requiere `0.0 < top_p <= 1.0`. Ordena los tokens por probabilidad descendente (desempate estable por orden de aparición) y conserva el prefijo mínimo cuya suma acumulada sea `>= top_p`, **siempre conservando al menos 1 token**. Pone el resto en `0.0` y renormaliza a `1.0`.

4. `sample_next_token(logits, *, temperature=1.0, top_k=None, top_p=None, rng=None)`
   - Si `temperature == 0.0`: decodificación *greedy* determinista (retorna el token con mayor logit, usando el orden de aparición como desempate estable).
   - Si `temperature > 0.0`: aplica `softmax(..., temperature)` -> `filter_top_k` (si no es `None`) -> `filter_top_p` (si no es `None`) y muestrea un token usando `rng` (o un `random.Random()` nuevo si `rng is None`).

## Casos Borde que tu Código Debe Resistir
- Logits extremos positivos (`[1000.0, 999.0]`) o muy negativos (`[-1000.0, -1001.0]`) sin `OverflowError` ni `ZeroDivisionError`.
- Tokens enmascarados con `float("-inf")` mezclados con logits finitos (deben recibir probabilidad `0.0`); si todos son `-inf` o hay `NaN`/`+inf`, lanzar `ValueError`.
- `temperature == 0.0` con empates exactos (`{"b": 5.0, "a": 5.0}` -> retorna `"b"` de forma estable sin dividir por cero).
- `top_p` menor que la probabilidad del token más probable (ej. `top_p=0.3` sobre `[0.8, 0.2]` -> conserva el primer token con probabilidad `1.0`, nunca vacío).
- Muestreo reproducible: dos llamadas con `random.Random(42)` producen exactamente la misma secuencia de tokens.

## Cómo Probar tu Solución

```bash
uv run pytest week_01_model_apis/ps_066_sample_next_token/test_solution.py -v
```
