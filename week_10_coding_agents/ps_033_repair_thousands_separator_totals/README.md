# PS-033 · Fix Totals Wrong Over $999 (`repair_thousands_separator_totals`)

> **Modalidad:** `repair session` · **Categoría:** `stdlib` · **Dificultad:** `medium`

## Problema
El sumador de facturas en `starter.py` funciona perfecto para montos como `$49.95` o `$899`, pero falla silenciosamente cuando aparece una factura de **`$1,000` o más**: su expresión regular corta el número en la coma de miles (`"$1,250.50"` se parsea como `1.0`!).

## Contrato Técnico
Repara `starter.py` para que:
1. `parse_currency_amount(text: str) -> Decimal`:
   - Extraiga correctamente importes con o sin comas de miles (`$1,250.50`, `-$45.00`, `($1,200.00)`, `USD 12,345.67`).
   - Rechace strings sin importe monetario válido con `ValueError`.
2. `sum_invoice_totals(lines: Sequence[str]) -> Decimal`:
   - Sume con precisión exacta `Decimal` (sin errores de punto flotante binario) el monto por línea de factura/descuento, redondeado a 2 decimales (`0.01`).
   - Ignore líneas en blanco o comentarios (`# ...`).
