# Configuración Lista para OpenMAIC — Semana 1 · Sesión 2

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica en pizarra el ciclo completo desde mensajes estructurados (Chat Templates Jinja2 con roles system/user/assistant/tool y add_generation_prompt), pasando por tokenización BPE y sus fallos de round-trip decode(encode(x)), hasta el muestreo numéricamente estable con log-sum-exp (temperature, top_k, top_p) y el cálculo exacto de costos por 1M tokens (uncached input, cached input, output y reasoning).
2. Compañera Estudiante Escéptica ("Sofía"): En el minuto 10 desafía al profesor argumentando que float64 es suficiente sin restar max(logits) y que decode(encode(x), skip_special_tokens=True) es siempre una función identidad exacta, forzando la demostración numérica en pizarra y los ejemplos de tokens especiales borrados y fusiones BPE en fronteras.

Estructura estricta:
- Escena 1 (2 min): Los 4 fallos reales de producción (factura 12x mayor, round-trip BPE roto, chat sin add_generation_prompt y OverflowError en exp(850)).
- Escena 2 (6 min): Diagrama Mermaid del pipeline turno completo y analogía de la imprenta internacional con taxímetro de 4 tarifas.
- Escena 3 (6 min): Traza paso a paso de log-sum-exp + top_p, fórmula de costo sin doble cobro de caché y debate con Sofía.
- Escena 4 (4 min): Tabla de los 3 casos borde silenciosos (doble cobro cached/reasoning/escala 1M, add_generation_prompt y rol tool en Jinja2, temperature=0 y top_p < p_top1).
- Escena 5 (2 min): Quiz relámpago numérico en pantalla y llamado a abrir week_01_model_apis/ps_064_price_a_call/starter.py, ps_012_tokenizer_roundtrip/starter.py, ps_014_format_chat_template/starter.py y ps_066_sample_next_token/starter.py.
```
