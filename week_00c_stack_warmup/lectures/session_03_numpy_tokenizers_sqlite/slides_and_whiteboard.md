# Cápsula OpenMAIC (20 min): Álgebra Vectorizada en NumPy, Tokenizers HF y Persistencia SQLite

- **Curso:** CS-480 · **Módulo 0C (`week_00c_stack_warmup`) · Sesión 3 de 4**
- **Duración estricta:** 20 minutos (3 micro-bloques visuales + 1 pregunta relámpago)
- **Idea Central Única:** *La memoria y recuperación de un agente descansan en tres pilares deterministas: similitud coseno vectorizada sin bucles y blindada contra norma cero en NumPy, tokenización BPE consciente de espacios iniciales y tokens especiales en `AutoTokenizer`, y persistencia `sqlite3` con transacciones, parámetros `?` y últimos $N$ turnos en orden cronológico.*
- **Puente inmediato al IDE (Bloque 2 Live Coding):** `week_00c_stack_warmup/w00_10_cosine_similarity_numpy/starter.py` .. `w00_12_sqlite_chat_history/starter.py`

---

## Slide 1 · Min 00:00 – 02:00 · ¿Qué se rompe en producción sin esto?

### Visual en Slide (Cero muros de texto)
```text
En tu prototipo (10 docs, texto limpio, 1 usuario honesto):
  for d in docs: dot(q, d) / (norm(q) * norm(d))    ──► OK en 1 ms ✅
  decode(encode(text)) == text                     ──► Casi siempre ✅
  f"SELECT ... WHERE session_id = '{sid}'"         ──► Funciona hoy ✅

En producción (100k vectores, código Python, historial multi-turno):
  1) Vector nulo [0, 0, ...] en docs               ──► 💥 0/0 = NaN -> np.argmax([0.9, NaN]) elige NaN!
  2) Asumir BPE invariante al espacio inicial      ──► 💥 "hola" != " hola" rompe budgets y round-trips
  3) SQL con f-strings o ORDER BY DESC sin revertir──► 💥 SQL Injection y turnos al revés en el prompt!
```

### Acción de Pizarra (OpenMAIC Whiteboard)
- Dibujar **3 trampas rojas**: un `NaN` coronado como ganador de `argmax`, una palabra partida distinta con y sin espacio (`"def"` vs `" def"`), y un historial enviado de fin a principio al LLM.
- Escribir encima en verde: **"Vectoriza sin `for`, respeta BPE, parametriza y reordena SQL"**.

### Guion de Voz (Profesor IA)
> "Un agente con memoria RAG y chat persistente falla por tres bugs silenciosos clásicos: un vector de norma cero convierte un `argmax` en `NaN`; asumir que `AutoTokenizer` corta por espacios como `.split()` destruye tus cálculos de tokens en código indentado; y consultar SQLite sin parámetros `?` o sin reordenar los últimos $N$ turnos le entrega la conversación al revés al LLM o expone la base de datos a inyección SQL."

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Tres Motores de Datos (Vector, Subpalabra, Disco)

### Visual en Slide (Diagrama Mermaid)
```mermaid
flowchart LR
    T["Texto / Código"] -->|"AutoTokenizer (BPE)"| IDs["IDs + Round-trip"]
    Q["Query (D,) + Docs (N,D)"] -->|"docs @ query / normas seguras"| SIM["Scores (N,) sin NaN"]
    M["Turnos del Agente"] -->|"with conn + ? + ORDER ASC"| DB["SQLite (Últimos N cronológicos)"]
```

### Analogía Clave
- **Archivista en 3 estaciones de alta precisión:**
  1. **Prensa hidráulica NumPy (`w00_10`):** En vez de medir 100 o 100,000 documentos uno por uno con `for` en Python, multiplicas toda la matriz `docs @ query` de golpe en C/BLAS y proteges los denominadores iguales a cero antes de dividir.
  2. **Troqueladora BPE `AutoTokenizer` (`w00_11`):** No separa por espacios; fusiona el espacio previo con la palabra (`"hola"` vs `" hola"` producen IDs distintos) y añade tokens de control (`[CLS]`, `<s>`) si no los controlas.
  3. **Bóveda contable `sqlite3` (`w00_12`):** Agrupa inserciones con `executemany` dentro de una transacción atómica (`with conn:`), blinda entradas con `?` (jamás f-strings) y recupera los últimos $N$ mensajes **volteándolos** al orden cronológico real.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Mecánica Paso a Paso y Debate

### Visual Comparativo en Pizarra
```text
1) Similitud coseno vectorizada segura (sin bucles for):
   dot   = docs @ query                                  # (N, D) @ (D,) -> (N,)
   denom = np.linalg.norm(docs, axis=1) * np.linalg.norm(query)
   cos   = np.divide(dot, denom, out=np.zeros_like(dot, dtype=float), where=denom != 0)

2) BPE Round-trip en AutoTokenizer:
   ids_a = tok.encode("print(1)", add_special_tokens=False)
   ids_b = tok.encode(" print(1)", add_special_tokens=False)  # ¡Primer ID cambia por el espacio!
   text  = tok.decode(ids_b, skip_special_tokens=True, clean_up_tokenization_spaces=False)

3) Últimos N turnos cronológicos con SQL parametrizado:
   SELECT role, content FROM (
       SELECT id, role, content, created_at FROM messages
       WHERE session_id = ? ORDER BY created_at DESC, id DESC LIMIT ?
   ) ORDER BY created_at ASC, id ASC;
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Sofía) pregunta:** *"Profe, ¿para qué complicarme con `np.divide(..., where=denom != 0)` si con 100 documentos un `for` tarda nada y `np.nan_to_num` borra los `NaN` después? ¡Y en SQLite, si pido `ORDER BY created_at DESC LIMIT 5`, ya me trae los 5 más recientes!"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **Por qué evitar el bucle `for` y no esperar al `NaN`:** Escalar de 100 a 50,000 embeddings con un `for` en Python multiplica la latencia decenas de veces frente a `docs @ query`. Además, dividir primero por `0.0` dispara `RuntimeWarning` y contamina logs; usando `np.divide(..., where=denom != 0)` o enmascarando el denominador evitas el `NaN` de raíz (recuerda que `np.argmax([0.8, np.nan])` devuelve el índice del `NaN`!).
  2. **Por qué `DESC LIMIT 5` directo rompe al LLM:** Traza en pizarra 6 turnos `[t1..t6]`. `ORDER BY created_at DESC LIMIT 3` devuelve `[t6, t5, t4]` — ¡le muestras al modelo la respuesta del asistente *antes* que la pregunta del usuario! La subconsulta toma los 3 más recientes (`DESC LIMIT ?`) y el `SELECT` externo los reordena (`ASC`) agregando `id` como desempate ante timestamps idénticos.

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. Norma cero en `query` o en un documento (`np.linalg.norm == 0`)** | `query = np.array([0.0, 0.0])` o documento vacío `[0.0, 0.0]` en `docs` | Sin guarda `denom != 0`, obtienes `NaN` y `argmax` lo elige como mejor coincidencia. El score debe ser exactamente `0.0` (float) sin `RuntimeWarning`. |
| **2. Espacios iniciales, `add_special_tokens` y `clean_up_tokenization_spaces` en BPE** | `tok.decode(tok.encode("def f():\n    return 1"))` con defaults | Con `add_special_tokens=True` aparecen `[CLS]`/`[SEP]` o `<s>` en el round-trip; además, en BPE `"x"` y `" x"` tienen IDs distintos y `clean_up_tokenization_spaces=True` altera puntuación en código. Controla ambos flags explícitamente. |
| **3. SQL Injection, transacciones incompletas y empates de `created_at` en `sqlite3`** | `session_id = "s1' OR '1'='1"` o 2 inserciones en el mismo instante sin `with conn:` | Jamás interpolar strings: usar siempre placeholders `(session_id, limit)`. Usar `with conn:` alrededor de `executemany` para garantizar `ROLLBACK` si falla a mitad, y desempatar `ORDER BY created_at ..., id ...` para preservar el orden real. |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Tienes una matriz `docs` de `(3, 2)` y una tabla SQLite `messages` con 4 filas insertadas en orden `(m1, m2, m3, m4)` en el mismo segundo:

```python
docs = np.array([[1.0, 0.0], [0.0, 0.0], [0.8, 0.6]])
query = np.array([1.0, 0.0])
# SQL ejecutado tal cual:
# "SELECT content FROM messages WHERE session_id = ? ORDER BY created_at DESC LIMIT 2"
```

Si **olvidaste proteger `norm == 0`** en NumPy y **no reordenaste ascendente** tras el `LIMIT 2` en SQLite, ¿qué falla silenciosamente?

- **A)** `docs[1]` obtiene score `0.0` y SQLite devuelve `["m3", "m4"]`
- **B)** `docs[1]` produce `NaN` (corrompiendo `argmax`/`argsort`) y SQLite devuelve `["m4", "m3"]` en orden inverso (o ambiguo sin desempate por `id`)
- **C)** NumPy lanza `ZeroDivisionError` automáticamente y detiene el proceso
- **D)** SQLite lanza `SyntaxError` porque falta una f-string en `WHERE session_id`

*(Respuesta correcta: **B**. Abre ahora `week_00c_stack_warmup/w00_10_cosine_similarity_numpy/starter.py` y continúa con `w00_11_hf_tokenizer_roundtrip/starter.py` y `w00_12_sqlite_chat_history/starter.py`).*
