# Sesión 04 — Reparación Automatizada de Bugs y Arquitectura Pi-Style

> **Duración:** 20 minutos · **Ejercicios asociados:** `ps_032_repair_word_count_bug`, `ps_033_repair_thousands_separator_totals`, `ps_034_repair_slug_consecutive_dashes`, `ps_082_repair_inverness_shipping_rate`, `mp09_pi_style_coding_agent`

---

## Slide 1 (Min 0–2) · Qué explota en producción
Cuatro bugs reales que destruyen métricas y facturación aunque el linter y los tests triviales pasen en verde:
1. Contar líneas en vez de palabras (`word_count`, `ps_032`).
2. Parsear `"$1,250.50"` partiendo o cortando en la coma (`1.25` o `1`, `ps_033`).
3. Dejar `--` y bordes `-hola-` en slugs SEO (`ps_034`).
4. Cobrar tarifa doméstica errónea a Inverness (`"IV1 1AA"`, Highlands escocesas) porque `"I"` o un prefijo corto ocultó `"IV"` (`ps_082`).

**Moraleja:** *Un coding agent mediocre parchea síntomas (`if text == "IV1": return 25`); un coding agent senior reproduce el invariante roto con tests y corrige el algoritmo raíz.*

---

## Slide 2 (Min 2–8) · Modelo mental visual: Ciclo Pi-Style (`MP09`)

```mermaid
flowchart LR
    OBS["1. Reproducir fallo: pytest en rojo"] --> LOC["2. Localizar módulo + invariante roto"]
    LOC --> EDIT["3. Patch quirúrgico mínimo (ps_106)"]
    EDIT --> COMP["4. Compactar historial de traza si crece"]
    COMP --> VER["5. Re-ejecutar suite completa (no solo test nuevo)"]
    VER -- "Regresión" --> EDIT
    VER -- "Todo verde" --> SAVE["6. Actualizar PLAN / sesión y cerrar"]
```

En un agente estilo *Pi* (`mp09`):
- Pocas herramientas muy bien diseñadas (`read`, `edit`, `bash`/`test`).
- **Compresión disciplinada** de salidas largas de terminal para no ahogar el contexto.
- Cero ediciones "a ciegas": toda hipótesis pasa por el ciclo **Rojo -> Diagnóstico -> Patch Mínimo -> Verde**.

---

## Slide 3 (Min 8–14) · Mecánica paso a paso + Intervención Escéptica
1. **Escribir/ejecutar test reproductor primero:** aislar el input exacto que rompe (`"$1,250.50"`, `"IV2 4BB"`, `"Hello -- World!"`).
2. **Descartar falsos positivos de regex/prefijos:**
   - En miles (`ps_033`): distinguir coma separadora de miles (`1,250.50`) de coma decimal o múltiples cantidades.
   - En postcodes (`ps_082`): ordenar prefijos **del más específico (más largo / rango exacto)** al más general, separando letras de área (`IV`, `HS`, `KW`, `ZE`) antes de digitos.
3. **Verificar no-regresión:** asegurar que `"London SW1A"` o `"$99.95"` sigan intactos tras reparar `"IV1"` o `"$1,250.50"`.
4. **Compactar trazas (`mp09`):** resumir stack traces repetidas guardando archivo:línea y primer error clave.

> **Estudiante IA Escéptico:** *"Si tengo que arreglar `IV1` en `ps_082`, ¿no es más rápido para el agente agregar una línea `if postcode.startswith('IV'):` arriba de todo?"*
> **Profesor Senior:** *"Exacto, ese es el truco favorito de los agentes perezosos... y falla en cuanto aparece `IV` junto a otros códigos de Highlands o casos en minúscula/sin espacio (`iv30`). Arreglar la regla general de extracción de área postal + precedencia de tabla resuelve toda la familia de bugs sin deuda técnica."*

---

## Slide 4 (Min 14–18) · 3 Casos Borde Silenciosos en Producción

| Caso borde | Síntoma silencioso | Solución en ingeniería |
| :--- | :--- | :--- |
| **Hardcoding del caso de prueba** | Pasa el ejemplo del bug report pero falla en `"IV63"`, `"$12,345.00"` o tres guiones seguidos `"a---b"` | Generalizar regex/normalizador (`re.sub(r"-+", "-", ...).strip("-")`) y tabla por área |
| **Prefix shadowing en tablas de ruteo** | Comparar `"I"` o un prefijo de 1 letra antes que `"IV"` intercepta todos los códigos que empiezan por I | Extraer el **área alfabética completa** (`re.match(r"^[A-Z]+", ...)`), nunca mirar solo `code[0]` |
| **Bucle de reparación sin contexto compactado** | El agente pega 500 líneas de traceback por intento y satura el límite de tokens en el intento 4 | Truncar salidas de test manteniendo cabecera, assertions fallidas y líneas relevantes |

---

## Slide 5 (Min 18–20) · Reto Relámpago hacia el Código
Tienes 4 tickets de reparación en cola: `ps_032` (`word_count`), `ps_033` (`>$999` totals), `ps_034` (slugs `--`) y `ps_082` (`Inverness IV`).
1. En todos ellos `starter.py` **ya corre sin errores de sintaxis**. Tu misión es usar `pytest` primero para atrapar el bug silencioso y luego corregirlo limpiamente.
2. Al dominar las 4 reparaciones, integra edición quirúrgica + compactación + loop de tests en `mp09_pi_style_coding_agent`.
