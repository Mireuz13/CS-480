# Sesión 02 — Caché Semántico y Cascadas de Modelos (Paper 09: FrugalGPT)

> **Duración:** 20 minutos · **Ejercicios asociados:** `ps_023_semantic_response_cache`, `ps_052_frugal_model_cascade`  
> **Paper base:** *FrugalGPT: How to Use Large Language Models While Reducing Cost and Improving Performance* (Chen, Zaharia & Zou, 2023)

---

## Slide 1 (Min 0–2) · Qué explota en producción
Tu aplicación envía **el 100% de las consultas** directamente a un modelo frontera (`$30 / 10M tokens`) cuando el modelo pequeño cuesta `$0.20 / 10M tokens` (**$150\times$ más barato**):
- Un cliente pregunta `"How do I reset my password?"` y otro pregunta `"Password reset steps please"` -> pagas inferencia LLM dos veces sin caché semántico (`ps_023`).
- El 75% de las consultas son rutinarias y el modelo barato ya las resuelve bien, pero envías todo al modelo caro disparando la factura (`$21k+/mes`) y la latencia (`ps_052`).

**Resultado FrugalGPT:** En HEADLINES, las cascadas de LLM **reducen costos hasta un 98%** igualando la exactitud de GPT-4, o mejoran **`+4%` de exactitud al mismo presupuesto**.

---

## Slide 2 (Min 2–8) · Modelo mental visual: Cache-First + FrugalGPT Cascade

```mermaid
flowchart LR
    Q["Query q + Scope/Namespace"] --> SC{"1. Caché Semántico (ps_023)\nsim(q, entry) >= tau & no expirado?"}
    SC -- "HIT (0 USD, ~2ms)" --> RET["Devolver respuesta cacheada"]
    SC -- "MISS" --> M1["2. Tier 1: Modelo Barato ($)\ngenerate(q) -> (a1, score1)"]
    M1 --> GATE{"3. Reliability Scorer (ps_052)\nscore1 >= threshold tau?"}
    GATE -- "Sí (acepta ~70-85%)" --> STORE["Guardar en Caché + Responder"]
    GATE -- "No (caso difícil)" --> M2["4. Tier 2: Modelo Fuerte ($$$)\ngenerate(q) -> a2"]
    M2 --> STORE
```

FrugalGPT sistematiza **3 palancas de eficiencia**:
1. **Prompt Adaptation:** prompts cortos o batched (`ps_094`) que reducen tokens de entrada.
2. **LLM Approximation / Caching (`ps_023`):** reutilizar respuestas previas ante consultas semánticamente equivalentes (*cosine similarity* + aislamiento estricto de tenant/rol/parámetros!).
3. **LLM Cascade (`ps_052`):** secuencia ordenada de modelos $M_1 \to M_2 \to \dots \to M_L$ gobernada por una función de confianza $g(q, y_i) \ge \tau_i$.

---

## Slide 3 (Min 8–14) · Mecánica paso a paso + Intervención Escéptica
1. **Caché Semántico Seguro (`ps_023`):**
   - Representar cada entrada con `(namespace/tenant_id, system_prompt_hash, normalized_embedding, response, expires_at)`.
   - Al consultar `lookup(query, namespace)`: filtrar **primero** por `namespace` y TTL vigente, calcular similitud coseno contra entradas vivas; si `max_sim >= threshold`, retornar hit ahorrando 1 llamada completa.
   - Eviction política `LRU`/capacidad acotada para no crecer infinito.
2. **Cascada FrugalGPT (`ps_052`):**
   - Probar modelos en orden creciente de costo.
   - Evaluar salida con un `scorer` rápido determinista o verificador de confianza (`parse_valid & confidence >= tau`).
   - Escalar **únicamente** lo incierto al modelo caro; medir *blended cost*, *escalation rate* y *accuracy retention* frente a llamar siempre al modelo caro (`oracle_all_strong`).

> **Estudiante IA Escéptico:** *"En una cascada, si fallar con el modelo barato igual me obliga luego a pagar el modelo caro, ¿no termino pagando barato + caro en los casos difíciles y empeorando latencia?"*
> **Profesor Senior:** *"Correcto — en la minoría que escala (`e.g. 15–20%`), pagas `$0.01 + $1.00 = $1.01`. Pero como el otro `80–85%` de queries termina en el tier de `$0.01` sin tocar jamás el tier de `$1.00`, el **costo promedio ponderado** cae de `$1.00` a **`$0.21`** (~80% de ahorro). La clave matemática es un threshold $\tau$ bien calibrado donde el costo de escalamiento extra sea mucho menor al ahorro del exit temprano."*

---

## Slide 4 (Min 14–18) · 3 Casos Borde Silenciosos en Producción

| Caso borde | Síntoma silencioso | Solución en ingeniería |
| :--- | :--- | :--- |
| **Fuga cross-tenant en caché semántico** | Cliente B pregunta `"What is my refund balance?"` y recibe la respuesta cacheada del Cliente A | Clave de partición obligatoria `(tenant_id, model_policy_hash)` antes de buscar vecinos |
| **Falsos hits en antónimos / entidades distintas** | `"Enable TLS on prod"` vs `"Disable TLS on prod"` o `"2024"` vs `"2025"` tienen altísimo coseno si threshold es muy bajo | Umbral conservador (`>= 0.90–0.95`) + chequeo opcional de entidades/negación + normalización |
| **Scorer ingenuo que siempre acepta al modelo débil** | Cascada ahorra 95% de dinero pero hunde precisión por aceptar alucinaciones seguras | Validación estricta de formato/invariantes + umbral $\tau$ calibrado sobre set de validación |

---

## Slide 5 (Min 18–20) · Reto Relámpago hacia el Código
Tienes 100 consultas: el modelo barato cuesta `$0.01`/query y resuelve correctamente `80` con confianza `>= 0.85`; el modelo caro cuesta `$0.20`/query.
1. ¿Cuánto cuesta enviar todo al modelo caro? **`$20.00`**.
2. ¿Cuánto cuesta la cascada? `100 * $0.01 + 20 * $0.20 = $1.00 + $4.00 = $5.00` (**`75%` de ahorro**!).
3. Implementa ambos optimizadores en `ps_023_semantic_response_cache` y `ps_052_frugal_model_cascade`.
