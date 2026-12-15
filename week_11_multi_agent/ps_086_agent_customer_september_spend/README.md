# PS-086 · Calculate One Customer's September Spend (`agent_customer_september_spend`)

> **Modalidad:** `your agent` · **Categoría:** `stdlib` · **Dificultad:** `easy`

## Problema
Construye un agente investigador que calcule el **gasto neto en septiembre** de un cliente consultando una API paginada de clientes y transacciones.

## Reglas Forenses
1. Resuelve al cliente por email o ID mediante `find_customer`.
2. Recorre **todas las páginas** de `list_transactions` (`has_more=True`).
3. Filtra por ventana UTC semiabierta **`[YYYY-09-01T00:00:00Z, YYYY-10-01T00:00:00Z)`** convirtiendo correctamente timestamps con offset (ej. `+02:00` o `-05:00`).
4. Considera solo movimientos con `status == "settled"` (descarta `"pending"` o `"failed"`).
5. `net_spend_cents = gross_charges_cents - refunds_cents` (reembolsos `"refund"` se descuentan; cargos `"charge"` se suman).
