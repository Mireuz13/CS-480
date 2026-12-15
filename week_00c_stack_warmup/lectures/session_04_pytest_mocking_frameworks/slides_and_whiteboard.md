# Cápsula OpenMAIC (20 min): Testing Determinista sin Red (Mocking) y Hola Mundo en Frameworks

- **Curso:** CS-480 · **Módulo 0C (`week_00c_stack_warmup`) · Sesión 4 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *Un sistema agéntico profesional se verifica offline en milisegundos aislando la red con `pytest` (`monkeypatch`, `AsyncMock`, `httpx.MockTransport`), y tanto OpenAI Agents SDK (bucle implícito) como LangGraph (grafo explícito de estado) ejecutan la misma máquina `LLM -> Tool -> Observation -> LLM`.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_00c_stack_warmup/w00_13_pytest_mocking/starter.py` y `w00_14_frameworks_hello_world/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En un repo sin tests offline ni comprensión de frameworks:
  1) pytest llama a la API real en cada commit    ──► 💥 Lento (30s), caro ($$) y flaky por red
  2) Intentar provocar un HTTP 429 en API real    ──► 💥 Imposible de reproducir de forma determinista
  3) monkeypatch al módulo equivocado             ──► 💥 El test golpea la red real silenciosamente!
  4) Usar LangGraph / Agents SDK como caja mágica ──► 💥 Bucle infinito de tool calls sin saber dónde cortar
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar un **simulador de vuelo** conectado al cable de salida de un agente: el botón rojo dice `MockTransport / monkeypatch (0 ms, $0)` vs. una nube tormentosa llamada `Red Real (flaky)`.
- Al lado, dibujar **un mismo ciclo `LLM -> Tool -> LLM`** visto bajo dos carcasas: `OpenAI Agents SDK` (caja automática) y `LangGraph` (tablero de estado explícito).

### Guion de Voz (Profesor IA)
> "En CS-480 no puedes esperar a tener créditos de API ni conexión perfecta para verificar si tus reintentos `429`, tu parser JSON o tu flujo de herramientas funcionan. Hoy cerramos el calentamiento del stack aprendiendo a aislar la red de forma 100% determinista con `pytest`, `monkeypatch` y `httpx.MockTransport`, y destripamos la anatomía mínima de un agente con una herramienta en OpenAI Agents SDK frente a LangGraph."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: La Jaula Determinista y las Dos Caras del Bucle

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    subgraph Offline["1. Testing Sin Red (w00_13)"]
        T["pytest (-m 'not live')"] --> M["monkeypatch / MockTransport"]
        M -->|"200 / 429 / 500 fijos"| C["Cliente Agente"]
    end
    subgraph Frameworks["2. Mismo Bucle, 2 APIs (w00_14)"]
        OAI["OpenAI Agents SDK: Agent + @function_tool + Runner.run"] --> LOOP["LLM -> Tool -> Obs -> Fin"]
        LG["LangGraph: StateGraph + Nodos + Arista Condicional"] --> LOOP
    end
```

### Analogía Clave
- **Simulador de vuelo + transmisión automática vs. manual:**
  1. **`httpx.MockTransport` y `monkeypatch` (`w00_13`):** En lugar de despegar al aeropuerto real, conectas el cable HTTP del avión a un generador de escenarios deterministas (`200`, `429`, `500`, timeouts) y verificas URL, headers y payload JSON sin red.
  2. **OpenAI Agents SDK (`Agent` + `@function_tool` + `Runner`):** Transmisión automática: declaras instrucciones, modelo y herramientas Python tipadas; `Runner.run()` ejecuta el ciclo hasta entregar la respuesta final.
  3. **LangGraph (`StateGraph` + `State` + `Conditional Edge`):** Transmisión manual con telemetría: defines un `TypedDict` de estado compartido (`messages`), un nodo `agent` que invoca al LLM, un nodo `tools` y una arista condicional que decide si volver al LLM o ir a `END`.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Mecánica Paso a Paso y Debate

### Visual Comparativo en Pizarra
```text
1) Inyección determinista con httpx.MockTransport (0 red, 0 flaky):
   def handler(request: httpx.Request) -> httpx.Response:
       assert request.headers["Authorization"] == "Bearer test-key"
       return httpx.Response(429, headers={"Retry-After": "1"})
   client = httpx.AsyncClient(transport=httpx.MockTransport(handler))

2) Anatomía mínima 1 Agente + 1 Herramienta:
   [OpenAI Agents SDK]                          [LangGraph]
   @function_tool                               @tool
   def get_clima(ciudad: str) -> str: ...       def get_clima(ciudad: str) -> str: ...
   agent = Agent(name="A", tools=[get_clima])   g = StateGraph(State)  # nodo "llm" <-> "tools"
   res = await Runner.run(agent, "Lima?")       g.add_conditional_edges("llm", tools_condition)
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Mateo) pregunta:** *"Profe, si al final voy a probar mi agente contra el modelo real con `@pytest.mark.live`, ¿para qué perder tiempo escribiendo `MockTransport` o `monkeypatch`? Y si `api_client.py` hizo `from httpx import AsyncClient`, ¿puedo hacer `monkeypatch.setattr("httpx.AsyncClient", FakeClient)` y ya intercepta todo, cierto?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué el test offline es obligatorio:** Intenta forzar deterministamente una secuencia `429 -> 500 -> 200` en la API real durante CI: tardarías minutos, gastarías dinero y fallaría cuando cambie la carga del proveedor. Con `MockTransport` pruebas las ramas críticas en 5 milisegundos bajo `-m "not live"`, y reservas `@pytest.mark.live` solo para validación ocasional con clave real.
  2. **La trampa clásica de `monkeypatch` (lugar de uso vs. definición):** Traza las referencias en memoria: cuando `api_client.py` ejecuta `from httpx import AsyncClient`, guarda su propia referencia local `api_client.AsyncClient`. Si parchas `"httpx.AsyncClient"`, ¡`api_client.py` sigue llamando a la clase real y toca la red! Debes parchar **donde se importa** (`"api_client.AsyncClient"`) o, mejor aún, inyectar `transport=httpx.MockTransport(...)`.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. `monkeypatch` al origen en vez de al módulo consumidor** | `from httpx import AsyncClient` en `mod.py` y `monkeypatch.setattr("httpx.AsyncClient", ...)` | `mod.AsyncClient` conserva la referencia real y dispara llamadas de red reales. Parcha `"mod.AsyncClient"` o inyecta `httpx.MockTransport` por parámetro. |
| **2. Usar `MagicMock` sobre `async def` y mutar `os.environ` directo** | `mock_fn = MagicMock(return_value="ok")` donde el código hace `await mock_fn()`, o `os.environ["API_KEY"] = "x"` | `await MagicMock()` lanza `TypeError: object MagicMock can't be used in 'await' expression`; usa `AsyncMock` y `monkeypatch.setenv("API_KEY", "x")` para restaurar el entorno automáticamente tras el test. |
| **3. Herramienta sin tipo/docstring o grafo LangGraph sin salida `END` / `recursion_limit`** | `@function_tool def f(x): ...` sin tipos, o arista condicional en `StateGraph` sin ruta a `END` | Tanto OpenAI Agents SDK como LangGraph generan el JSON Schema de la tool desde los *type hints* y docstrings; sin ellos el LLM alucina argumentos. En LangGraph, una arista mal cerrada cicla hasta golpear `GraphRecursionError`. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Observa este test de `pytest` sobre `weather_client.py`:

```python
# weather_client.py
from httpx import AsyncClient

async def fetch_weather(url: str) -> int:
    async with AsyncClient() as client:
        return (await client.get(url)).status_code

# test_weather.py
def test_fetch(monkeypatch):
    monkeypatch.setattr("httpx.AsyncClient", FakeAsyncClient)
    ...
```

¿Qué sucede al correr `uv run pytest -m "not live"` y cuál es la alternativa más limpia en arquitectura?

- **A)** `FakeAsyncClient` intercepta todas las llamadas de `weather_client.py` sin tocar la red
- **B)** `weather_client.AsyncClient` **no fue parcheado** (el test intenta ir a la red real); se corrige parcheando `"weather_client.AsyncClient"` o inyectando `httpx.MockTransport` en el cliente
- **C)** `pytest` exige que `OpenAI Agents SDK` y `LangGraph` estén conectados a internet para validar el grafo
- **D)** `MagicMock` puede sustituir a cualquier corrutina `async def` sin usar `AsyncMock`

*(Respuesta correcta: **B**. Abre ahora `week_00c_stack_warmup/w00_13_pytest_mocking/starter.py` y cierra el módulo con `w00_14_frameworks_hello_world/starter.py`).*
