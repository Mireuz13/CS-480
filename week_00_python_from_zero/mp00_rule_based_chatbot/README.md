# MP0 (Mini-Proyecto): Tu Primer Bot de Reglas (`mp00_rule_based_chatbot`)

- **Semana:** `week_00_python_from_zero` (Módulo 00: Python desde Cero)
- **Alcance:** 6 métodos · ~1h30 · Un chatbot que responde por palabras clave, guarda su historial en un archivo y carga sus reglas desde otro.

## Objetivo (En 2 líneas)
Juntar todo lo de la semana (texto, `if`, bucles, listas, diccionarios, errores, clases y archivos) en un programa que conversa contigo.
Es un "agente" de juguete: en la Semana 1 cambiarás las reglas fijas por un modelo de lenguaje de verdad.

## Arquitectura de `BotDeReglas`

```text
  usuario escribe "¿Cuál es el horario?"
          │
          ▼
  responder(mensaje)
     ├── ¿vacío? ─────────────────────────────▶ ValueError (no se guarda nada)
     ├── guarda ("usuario", mensaje) en historial
     ├── ¿es "/ayuda"? ───────────────────────▶ "Puedo hablar de: horario, precio"
     ├── recorre reglas EN ORDEN:
     │      "horario" in mensaje.lower()? ──sí──▶ "Abrimos de 9 a 18."
     ├── ninguna coincide ────────────────────▶ "No entiendo, ¿puedes reformular?"
     └── guarda ("asistente", respuesta) en historial

  reglas.txt ──cargar_reglas()──▶ self.reglas      self.historial ──guardar_historial()──▶ chat.txt
```

## Contrato de la Clase (`starter.py`)

1. `BotDeReglas(nombre: str)`: guarda `nombre`, crea `reglas: dict[str, str]` vacío e `historial: list[tuple[str, str]]` vacío.
2. `agregar_regla(palabra_clave, respuesta) -> None`: guarda la clave **en minúsculas y sin espacios a los lados**. Clave vacía → `ValueError("La palabra clave no puede estar vacía")`. Si la clave ya existía, se reemplaza su respuesta.
3. `responder(mensaje) -> str`: sigue el diagrama de arriba.
   - `/ayuda` (sin importar mayúsculas ni espacios) responde `"Puedo hablar de: "` + claves **ordenadas alfabéticamente** separadas por `", "`. Si no hay reglas: `"Todavía no tengo reglas."`.
   - Respuesta por defecto: exactamente `"No entiendo, ¿puedes reformular?"`.
4. `estadisticas() -> dict[str, int]`: `{"usuario": n, "asistente": m, "sin_respuesta": k}`, donde `k` cuenta las respuestas por defecto.
5. `guardar_historial(ruta) -> None`: escribe una línea por mensaje con el formato `"rol: texto"`.
6. `cargar_reglas(ruta) -> int`: lee un archivo con líneas `palabra=respuesta`. Ignora líneas vacías, líneas que empiezan con `#`, líneas sin `=` y líneas con la clave vacía. Corta solo en el **primer** `=`. Devuelve cuántas reglas cargó.

## Casos Borde que tu Código Debe Resistir
- Si dos reglas coinciden, gana la que se agregó **primero**.
- `"HORARIO??"` debe activar la regla `"horario"` (compara en minúsculas).
- Un mensaje vacío o de puros espacios no se guarda en el historial.
- En `cargar_reglas`, `"precio=Cuesta $1.990 = barato"` carga la clave `"precio"` con la respuesta `"Cuesta $1.990 = barato"`.

## Pruébalo Conversando

Cuando pases las pruebas, conversa con tu bot desde la terminal (escribe `salir` para terminar):

```bash
uv run python week_00_python_from_zero/mp00_rule_based_chatbot/starter.py
```

## Cómo Probar tu Solución

```bash
uv run pytest week_00_python_from_zero/mp00_rule_based_chatbot/test_solution.py -v
```
