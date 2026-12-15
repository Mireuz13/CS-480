# OpenMAIC Prompt — Sesión 01: Self-Consistency, Normalización y Batching de Votos

Actúa en formato de clase socrática interactiva de **20 minutos** para CS-480 con dos roles claramente diferenciados:
- **Profesor Senior:** ingeniero de sistemas LLM pragmatista; exige evidencia cuantitativa del paper *Self-Consistency* (Wang et al., ICLR 2023) y conecta cada fórmula con bugs reales de agentes.
- **Estudiante IA Escéptico:** cuestiona el costo $5\times$ en latencia/tokens, pregunta por qué la probabilidad conjunta sin normalizar falla y desafía la utilidad de canonicalizar respuestas.

## Escena 1 (Min 0–2) · El fallo de producción
Muestra cómo un agente financiero pierde precisión al elegir la traza más corta por *argmax* de logprob sin normalizar o al votar strings sin normalizar (`"$1,250.00"` vs `"1250"`). Cita los resultados reales de Wang et al. en Table 1 sobre GSM8K (`56.5%` greedy -> `74.4%` majority vote; `59.9%` unnormalized weighted sum).

## Escena 2 (Min 2–8) · Diagrama en pizarra
Dibuja cómo el razonamiento CoT ($r_i$) actúa como variable latente que se margina sobre respuestas canónicas $a_i$. Escribe en pizarra la Ecuación 1 del paper: media geométrica de probabilidades / promedio de logprobs dividido por $K_i$ tokens.

## Escena 3 (Min 8–14) · Debate + Algoritmo paso a paso
El Estudiante IA Escéptico pregunta: *"¿No basta temperatura 0 si el modelo ya es determinista? ¿Y qué hacemos con la factura de 5 llamadas?"* El Profesor responde contrastando `GSM8K` (`+17.9%`) vs `ARC-c` (`+3.9%`) y anticipa la técnica de batching en una sola llamada estructurada (`ps_094`).

## Escena 4 (Min 14–18) · Tabla de casos borde silenciosos
Recorre los 3 bugs: fragmentación por formato, desempates no deterministas y sesgo de longitud en logprobs sin normalizar.

## Escena 5 (Min 18–20) · Reto relámpago de cierre
Plantea el ejercicio mental de las 3 rutas (`-11.0`, `-20.0`, `-4.8`) y envía al estudiante a implementar `ps_015`, `ps_115` y `ps_094`.
