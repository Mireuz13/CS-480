# Sesión 01 — Golden Sets, Detección de Regresiones y Suites Caza-Mutantes

> **Duración:** 20 minutos · **Ejercicios asociados:** `ps_027_score_against_golden_set`, `ps_041_catch_version_regression`, `ps_043_write_bug_catching_eval_tests`

---

## Slide 1 (Min 0–2) · Qué explota en producción
Subes un ajuste inofensivo de prompt (*"sé más conciso"*) o cambias de modelo `v1 -> v2`:
- Los 5 ejemplos manuales del chat parecen verse "más limpios".
- En producción al día siguiente: la extracción JSON de montos negativos falla 18%, los tickets de reembolso dejan de citar IDs y la latencia p95 cae solo porque la precisión colapsó silenciosamente (*silent regression*).
- Peor aún: las pruebas unitarias escritas para el prompt (`assert response != ""`) pasan incluso contra versiones rotas (**mutantes que sobreviven**).

---

## Slide 2 (Min 2–8) · Modelo mental visual: Golden Set & Gate de Regresión

```mermaid
flowchart LR
    G[("Golden Set Estratificado\n(casos normales, bordes, críticos)")] --> E1["Candidato v1 (Baseline)"]
    G --> E2["Candidato v2 (Nuevo Prompt/Modelo)"]
    E1 & E2 --> SC["Scorers Deterministas\n(exact, JSON schema, invariantes)"]
    SC --> CMP{"Comparador de Regresión (ps_041)\n- Drop en score global\n- CERO regresiones en casos críticos\n- Drop significativo por segmento"}
    CMP -- "Regresión detectada" --> BLOCK["BLOCK Deploy + Diff caso a caso"]
    CMP -- "Mejora o estable" --> SHIP["PROMOTE v2"]
```

Una suite real de evaluación (`ps_043`) debe demostrar **sensibilidad de mutación**: pasar 100% en la implementación sana (`no false positives`) y atrapar bugs reales inyectados (**mutantes**).

---

## Slide 3 (Min 8–14) · Mecánica paso a paso + Intervención Escéptica
1. **Curar Golden Sets estratificados (`ps_027`):** etiquetar casos por categoría (`normal`, `edge`, `critical`) y ponderar métricas (`accuracy`, `pass_rate_by_slice`, `latency`). Un promedio global puede ocultar que `critical` cayó de 100% a 50%!
2. **Gate de comparación `v_base` vs `v_cand` (`ps_041`):**
   - Detectar **regresiones netas** (`cand_score < base_score - tolerance`).
   - Detectar **regresiones enmascaradas (*flip losses*)**: si 4 casos antes pasaban y ahora fallan mientras otros 4 pasan por accidente, la tasa global parece igual `80% == 80%`, pero rompiste casos críticos existentes!
3. **Evaluar la calidad de tus propios tests (`ps_043`):** corre tu batería de tests contra la implementación sana **y** contra $K$ mutantes sutiles (bugs de signo, off-by-one, olvido de edge case). Mide el *mutation score* (`killed / total`).

> **Estudiante IA Escéptico:** *"Si `v2` sube el accuracy global de 82% a 87%, ¿por qué me importa que 2 casos viejos de `critical` hayan fallado?"*
> **Profesor Senior:** *"En ingeniería de producto, los usuarios confían en lo que ya funcionaba ayer. Una regresión en un flujo crítico (`refund` o `auth`) aunque suba un benchmark cosmético destruye confianza y rompe integraciones aguas abajo. Por eso se monitorean transiciones `PASS -> FAIL` explícitamente, no solo promedios."*

---

## Slide 4 (Min 14–18) · 3 Casos Borde Silenciosos en Producción

| Caso borde | Síntoma silencioso | Solución en ingeniería |
| :--- | :--- | :--- |
| **Regresión enmascarada por promedio (*Simpson / Churn*)** | 5 casos `PASS -> FAIL` compensados por 5 `FAIL -> PASS`: promedio idéntico, clientes furiosos | Trackear específicamente regresiones por caso (`baseline=PASS & cand=FAIL`) + peso crítico |
| **Tests débiles (tautologías / solo humo)** | La suite pasa con mutantes rotos que devuelven constantes o ignoran campos clave | Validación de mutantes (`mutation testing`, `ps_043`) exigiendo 100% de detección sin falsos positivos |
| **Golden Set contaminado con datos fáciles solamente** | `98%` en eval sintético, `60%` en tráfico real | Estratificar por segmentos difíciles y capturar regresiones de producción en el Golden Set |

---

## Slide 5 (Min 18–20) · Reto Relámpago hacia el Código
Comparas `v1` vs `v2` sobre 10 casos: ambos aciertan `8/10` (`80%`), pero `v2` falló `c_02` (etiquetado `critical`) que `v1` acertaba.
1. ¿Aprueba el gate de despliegue? **No**, porque hubo una regresión crítica (`PASS -> FAIL`) aunque el promedio siga en `80%`.
2. Empieza con `ps_027_score_against_golden_set`, continúa con `ps_041_catch_version_regression` y pon a prueba tu ojo diseñando aserciones en `ps_043_write_bug_catching_eval_tests`.
