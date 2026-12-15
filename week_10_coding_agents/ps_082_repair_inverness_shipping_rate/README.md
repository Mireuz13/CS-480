# PS-082 · Fix Inverness Shipping Rate Bug (`repair_inverness_shipping_rate`)

> **Modalidad:** `repair session` · **Categoría:** `stdlib` · **Dificultad:** `hard`

## Problema
En producción UK e-commerce, los envíos a **Inverness (`IV1`..`IV63`)** y otros códigos postales de *Scottish Highlands & Islands* están saliendo con tarifa `"standard"` (£4.99) en lugar de `"highlands"` (£14.99), causando pérdidas reales en logística. Mientras tanto, códigos de 1 letra (`E1`, `M1`, `G2`, `N1`) y casos simples pasan sin alertas.

`starter.py` sufre **tres bugs silenciosos combinados**:
1. El regex de extracción de distrito usa `^([A-Z])(\d+)` (solo 1 letra de área), fallando silenciosamente en áreas de **2 letras** como `IV`, `HS`, `KW`, `ZE`.
2. Toma `postcode.split()[0]`, fallando si el cliente escribe el código sin espacio (`"IV11AA"`).
3. Compara distritos como strings (`"31" <= "9" <= "38"`), clasificando mal códigos como `AB9` vs `AB31-38` o `PA3` vs `PA20-49`.

## Contrato Técnico
Repara `starter.py` implementando correctamente:
- `parse_uk_outcode(postcode: str) -> tuple[str, int]`: extrae `(area, district)` validando el formato UK (`inward` `\d[A-Z]{2}` opcional o completo, manejando ausencia de espacios e insensibilidad a mayúsculas).
- `classify_shipping_zone(postcode: str) -> Literal["standard", "highlands", "northern_ireland"]`:
  - `"northern_ireland"`: área `BT`
  - `"highlands"`: `IV` (`1..63`), `HS` (`1..9`), `KW` (`1..17`), `ZE` (`1..3`), `AB` (`31..38`, `41..56`), `FK` (`17..21`), `KA` (`27..28`), `PA` (`20..49`, `60..78`), `PH` (`17..26`, `30..44`, `49..50`), `IM` (`1..99`, Isle of Man tier), `TR` (`21..25`)
  - `"standard"`: resto de códigos UK válidos.
- `calculate_shipping_cost(postcode: str, weight_kg: float) -> Decimal`.
