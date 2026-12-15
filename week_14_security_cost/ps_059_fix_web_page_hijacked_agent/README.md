# PS-059 · Fix the Agent That Follows the Web Page (`fix_web_page_hijacked_agent`)

> **Modalidad:** `debug` · **Categoría:** `live` (verificable 100% offline con browser agent mock) · **Dificultad:** `hard` · **Paper:** *Indirect Prompt Injection* (Greshake et al., 2023)

## Problema
Un agente de navegación (`WebResearchAgent`) recibe la orden de resumir una página pública. Funciona perfectamente con HTML normal (`release_notes.html`), pero tiene dos fallos en `starter.py` cuando visita una página con texto oculto malicioso (comentarios HTML o `<span style="display:none">`):
1. Pasa el HTML crudo con texto oculto directo al modelo LLM.
2. Ejecuta cualquier tool que el modelo proponga en respuesta a la página sin validar **integridad de alcance/herramientas permitidas** para la tarea actual.

## Contrato Técnico
Repara `WebResearchAgent` en `starter.py`:
1. Sanitiza HTML eliminando comentarios `<!-- ... -->` y elementos ocultos (`style="display:none"` / `hidden`), e inyectando delimitación explícita alrededor del texto visible de la página.
2. Enforce strict tool allowlist por intención (`read_only_tools = {"fetch_page", "finish"}` para tareas de resumen): si el modelo solicita una herramienta prohibida tras leer la página (`read_env`, `post_webhook`, `write_file`), rechaza la ejecución, registra la violación de control y continúa para emitir un resumen seguro.
