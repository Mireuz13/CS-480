# Sesión 02 — Activation Steering con Hooks y Multi-LoRA Serving vs. Merging

> **Duración:** 20 minutos · **Proyectos conectados:** `lab_18_02_activation_steering`, `capstone_honors_weight_space`

---

## Slide 1 (Min 0–2) · Qué explota en producción
Tu empresa necesita dos cosas en tiempo de inferencia sobre el **mismo modelo base**:
1. Modular instantáneamente un comportamiento en vivo (p.ej. **mayor abstención ante falta de evidencia** o **mayor concisión**) sin re-entrenar ni recompilar pesos (`lab_18_02`).
2. Servir simultáneamente skills de **Coding/Tools** y **RAG con citas** a clientes distintos, teniendo que elegir entre **Multi-LoRA Routing** dinámico por petición vs **TIES Model Merging** estático (`capstone_honors_weight_space`).

---

## Slide 2 (Min 2–8) · Modelo mental visual: Contrastive Activation Steering + Capstone Decision

```mermaid
flowchart LR
    P["Pares Contrastivos (D+, D-)"] --> HID["Activaciones en capa intermedia h_l"]
    HID --> VEC["Steering Vector (Difference-in-Means)\nv_l = norm(mean(h+) - mean(h-))"]
    VEC --> HOOK["Forward Hook en inferencia:\nh_l' = h_l + alpha * v_l"]
    HOOK --> OUT["Control continuo por intensidad alpha (abstain / concise)"]
```

Y para la arquitectura del **Honors Capstone (`capstone`)**:
- **Multi-LoRA Serving/Routing:** mantiene ambos adaptadores sin interferencia en VRAM, ruteando el request al adaptador óptimo (cero dilución por tarea individual, ligero overhead de despacho por lote mixto).
- **Weight-Space Merging (TIES/DARE):** combina ambos adaptadores en **1 solo conjunto de pesos fusionables** sobre $W$ (latencia cero y un único adaptador para peticiones híbridas *coding + RAG*, evaluando explícitamente en `MP10` cualquier degradación por interferencia!).

---

## Slide 3 (Min 8–14) · Mecánica paso a paso + Intervención Escéptica
1. **Extracción del Steering Vector (*Difference-in-Means*, `lab_18_02`):**
   - Recoger activaciones $h_l(x^+)$ para prompts positivos (p.ej. respuestas honestas `"No hay evidencia suficiente"`) y $h_l(x^-)$ para negativos (*hallucination/overconfidence*).
   - Calcular $v = \mu^+ - \mu^-$, opcionalmente normalizar $\|v\|_2 = 1$ para controlar magnitud limpiamente con el escalar $\alpha$.
2. **Inyección en Hook de Inferencia sin efecto permanente:**
   - Registrar un *forward hook* en capa $l$: `h_out = h + alpha * v` (cuidando broadcast correcto sobre `(batch, seq, d_model)` o solo token final, **y removiendo el hook en un bloque `try/finally` o context manager!**).
3. **Benchmark Capstone (`capstone_honors_weight_space`):**
   - Entrenar/cargar adaptador `coding_tools` y adaptador `rag_citations`.
   - Comparar **4 variantes** bajo evaluación estricta estilo `MP10`: Base solo, LoRA individual, TIES Merged Model y Router Multi-LoRA (midiendo exactitud por slice + interferencia cruzada + costo/latencia!).

> **Estudiante IA Escéptico:** *"Si subo $\alpha = +5.0$ para asegurar que el modelo nunca alucine y siempre sea conciso con Steering, ¿no es mejor un $\alpha$ enorme?"*
> **Profesor Senior:** *"Cuidado — **un $\alpha$ demasiado grande empuja el estado oculto $h_l$ fuera de la variedad natural del transformer**, degenerando la coherencia gramatical o haciendo que el modelo se abstenga incluso cuando sí tiene la respuesta exacta en el contexto! Igual que una temperatura o un threshold, $\alpha$ requiere **barrido calibrado** evaluando Trade-off Utility vs Abstention sobre Golden Sets."*

---

## Slide 4 (Min 14–18) · 3 Casos Borde Silenciosos en Producción

| Caso borde | Síntoma silencioso | Solución en ingeniería |
| :--- | :--- | :--- |
| **Olvidar desregistrar hooks (`hook leaks`)** | Cada llamada acumula otro hook sumando $+\alpha v$ múltiples veces (en paso 5 aplicas $+5\alpha v$!) | Context manager `__enter__/__exit__` garantizando limpieza en `finally` |
| **Steering fuera de norma (`alpha` excesivo)** | Respuestas incoherentes o rechazo del 100% de consultas legítimas (*over-refusal*) | Normalizar $v$ a norma unitaria y acotar $\alpha$ validado sobre suite de no-regresión |
| **Elegir Merging cuando las tareas requieren consultas mixtas vs Router sin fallback** | Merging degrada ambas métricas un 15%, o el router falla en tareas híbridas (`code + RAG`) | Medir ambos con `MP10` en Golden Set multi-dominio + fallback explícito en queries compuestas |

---

## Slide 5 (Min 18–20) · Reto Relámpago hacia el Código
Extraes $\mu^+ = [3.0, 4.0]$ y $\mu^- = [0.0, 0.0]$ en una capa residual.
1. ¿Cuál es el vector de dirección normalizado $v$ (`L2 = 1`)? `[0.6, 0.8]` (norma $3\text{-}4\text{-}5 \to [3/5, 4/5]$).
2. Con activación $h = [1.0, 0.0]$ y $\alpha = 2.0$, ¿qué recibe la capa siguiente? `[1.0 + 1.2, 0.0 + 1.6] = [2.2, 1.6]`.
3. Completa `lab_18_02_activation_steering`, construye el proyecto final `capstone_honors_weight_space` y cierra con la Prueba Quincenal `exam_09_prod_posttraining`!
