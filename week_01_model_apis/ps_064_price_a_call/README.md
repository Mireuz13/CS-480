# `#64` — Price a Call (`ps_064_price_a_call`)

- **Semana:** `week_01_model_apis` · **Modo:** `implement` · **Stack:** `stdlib` (`decimal.Decimal`) · **Dificultad:** `easy`

## Objetivo (En 2 líneas)
Calcular el costo exacto en USD con `decimal.Decimal` por cada llamada a un LLM diferenciando las 4 tarifas (`uncached_input`, `cached_input`, `output` y `reasoning` por 1M tokens) sin cobrar dos veces los tokens cacheados, y acumular sesiones multi-turno en `CostTracker`.

## ¿Qué se rompe en producción sin esto?
Las APIs de modelos reportan `prompt_tokens` / `input_tokens` como el **total de entrada**, que ya incluye los `cached_tokens`; multiplicar `input_tokens * tarifa_input` + `cached_tokens * tarifa_cache` cobra los tokens cacheados **dos veces**. Además, usar `float` binario acumula deriva de centavos (`0.1 + 0.2 != 0.3`), dividir entre `1_000` en lugar de `1_000_000` multiplica la factura por 1000x y olvidar `reasoning_tokens` oculta el costo real de modelos razonadores.

```text
Usage reportado: input_tokens=500_000 (incluye cached=400_000), output=10_000, reasoning=40_000
Tarifas / 1M:    input=$2.00 | cached=$0.50 | output=$10.00 | reasoning=$10.00

  uncached_input = 500_000 - 400_000 = 100_000   (¡jamás cobrar 400K dos veces!)
  total_cost = (100K * $2.00 + 400K * $0.50 + 10K * $10.00 + 40K * $10.00) / 1_000_000
             = $0.20 + $0.20 + $0.10 + $0.40 = $0.90 exactos (Decimal)
```

## Contrato de Clases y Funciones (`starter.py`)

1. **Estructuras de datos (ya definidas o con validación en `starter.py`):**
   - `ModelPricing` (`@dataclass(frozen=True, slots=True)`): `input_per_1m`, `cached_input_per_1m`, `output_per_1m`, `reasoning_per_1m` (todos `Decimal` finitos `>= 0`).
   - `TokenUsage` (`@dataclass(frozen=True, slots=True)`): `input_tokens`, `cached_input_tokens`, `output_tokens`, `reasoning_tokens` (`int >= 0`, y `cached_input_tokens <= input_tokens`).
   - `CallCostBreakdown` (`@dataclass(frozen=True, slots=True)`): desglose de tokens no cacheados/cacheados/output/reasoning, costos por componente, `total_cost` y `cache_savings`.
   - `DEFAULT_PRICING_TABLE: dict[str, ModelPricing]`: tabla base por modelo.

2. **Funciones y acumulador a implementar:**
   - `normalize_usage(usage: TokenUsage | Mapping[str, Any]) -> TokenUsage`:
     - Convierte diccionarios planos (`input_tokens`, `cached_input_tokens`, `output_tokens`, `reasoning_tokens`) o estilo OpenAI (`prompt_tokens`, `prompt_tokens_details.cached_tokens`, `completion_tokens`, `completion_tokens_details.reasoning_tokens`) en `TokenUsage` validado.
   - `price_model_call(usage, model, pricing_table=None) -> CallCostBreakdown`:
     - Busca `model` en `pricing_table` (o `DEFAULT_PRICING_TABLE` si es `None`); si no existe lanza `KeyError`.
     - Calcula `uncached_input_tokens = input_tokens - cached_input_tokens`.
     - Calcula cada costo con `(Decimal(tokens) * rate_per_1m) / Decimal(1_000_000)`.
   - `CostTracker(pricing_table=None, *, budget_usd=None)`:
     - `record(usage, model, *, pricing_table=None) -> CallCostBreakdown`: calcula y registra la llamada.
     - Propiedades/métodos: `calls`, `call_count`, `total_cost`, `total_cache_savings`, `total_uncached_input_tokens`, `total_cached_input_tokens`, `total_output_tokens`, `total_reasoning_tokens`, `cost_by_model()`, `remaining_budget()`, `is_over_budget()`, `reset()`.

## Casos Borde que tu Código Debe Resistir
- `cached_input_tokens == input_tokens` (100% cache hit -> `uncached_input_tokens == 0`, cero costo no-cacheado).
- `cached_input_tokens > input_tokens` o conteos negativos / booleanos -> lanza `ValueError`.
- Sumas decimales repetidas (ej. `0.0001` x 3000 llamadas) sin error de representación IEEE-754.
- Formatos de `usage` anidados de OpenAI (`prompt_tokens_details` y `completion_tokens_details`) con claves faltantes (default `0`).
- Modelo desconocido en la tabla lanzando `KeyError` claro y presupuesto `budget_usd` negativo lanzando `ValueError`.

## Cómo Probar tu Solución

```bash
uv run pytest week_01_model_apis/ps_064_price_a_call/test_solution.py -v
```
