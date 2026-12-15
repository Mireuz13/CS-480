# PS-052 · Try the Small Model First (`frugal_model_cascade`)

> **Modalidad:** `optimize` · **Categoría:** `live` (verificable 100% offline con tiers mock) · **Dificultad:** `medium` · **Paper:** *FrugalGPT* (Chen, Zaharia & Zou, 2023)

## Problema
`starter.py` ya funciona y obtiene 100% de exactitud porque **envía todas las consultas directo al modelo más caro (`$0.30/query`)**. Tu misión es implementar una **cascada FrugalGPT**: consultar primero los modelos en orden creciente de costo y aceptar en cuanto un verificador de confiabilidad alcance `>= confidence_threshold`, escalando al modelo fuerte solo las consultas difíciles o dudosas.

## Requisitos Cuantitativos (verificados por `test_solution.py`)
1. Exactitud global sobre el lote de pruebas `>= 0.90`.
2. **Reducción agresiva de costo:** gasto total de la cascada `<= 40%` respecto a llamar al modelo fuerte en todas las consultas (`<= $1.20` vs `$3.00` en el lote de 10 queries).
3. Al menos el `70%` de las consultas quedan resueltas por el modelo económico sin escalar al modelo caro.
