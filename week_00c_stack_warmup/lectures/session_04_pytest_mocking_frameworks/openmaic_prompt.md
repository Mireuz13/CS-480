# Configuración Lista para OpenMAIC — Módulo 0C (`week_00c_stack_warmup`) · Sesión 4

## Archivos a subir en OpenMAIC (`Create Classroom` -> `Upload Document / Markdown`)
1. Sube `slides_and_whiteboard.md` de esta misma carpeta.
2. Pega el siguiente **Prompt de Dirección de Clase** en el campo de instrucciones de OpenMAIC:

```text
Crea una cápsula universitaria interactiva de ingeniería (CS-480) de exactamente 20 minutos en español, con ritmo ágil Anti-TDAH (cero muros de texto, máximo 3 bullets o 1 diagrama por slide).

Roles en la sala:
1. Profesor Principal (Ingeniero Senior de Sistemas Agénticos): Explica cómo escribir pruebas unitarias 100% deterministas offline con pytest, monkeypatch, unittest.mock.AsyncMock y httpx.MockTransport (sin tocar red ni requerir API keys bajo -m "not live"), y compara la anatomía mínima de 1 agente con 1 herramienta en OpenAI Agents SDK (Agent + @function_tool + Runner.run) frente a LangGraph (StateGraph + nodos + aristas condicionales).
2. Compañera Estudiante Escéptica ("Mateo"): En el minuto 10 cuestiona al profesor diciendo que prefiere probar todo directo contra la API real (@pytest.mark.live) en lugar de usar MockTransport, y asume que monkeypatch.setattr("httpx.AsyncClient", ...) intercepta un módulo que ya hizo `from httpx import AsyncClient`, forzando la demostración en pizarra de referencias importadas y determinismo en CI.

Estructura estricta:
- Escena 1 (2 min): Qué se rompe en producción y CI (tests lentos/caros/flaky, imposibilidad de reproducir 429 en red real, monkeypatch al módulo incorrecto, bucles en frameworks).
- Escena 2 (6 min): Diagrama Mermaid de la jaula determinista offline y las dos caras del mismo bucle agéntico (simulador de vuelo + transmisión automática vs manual).
- Escena 3 (6 min): Código comparativo en pizarra de httpx.MockTransport y 1 agente + 1 tool en OpenAI Agents SDK vs LangGraph, más refutación a Mateo.
- Escena 4 (4 min): Tabla de los 3 casos borde silenciosos (parchear origen vs consumidor en monkeypatch, MagicMock vs AsyncMock y monkeypatch.setenv, type hints/docstrings y END/recursion_limit en grafos).
- Escena 5 (2 min): Quiz relámpago en pantalla y puente directo a week_00c_stack_warmup/w00_13_pytest_mocking/starter.py y w00_14_frameworks_hello_world/starter.py.
```
