# #09 — Fix a Broken RAG System *(Modo Debug)*

- **Semana:** `week_05_rag_grounding` (Semana 5: RAG Base, Grounding y Abstención)
- **Modo:** `debug` | **Stack:** `pytorch` (inferencia determinista y masked pooling) | **Dificultad:** `hard`
- **Cápsula asociada:** [`session_03_conflicting_docs_autopsy`](../lectures/session_03_conflicting_docs_autopsy/slides_and_whiteboard.md)

## Diagnóstico del Incidente en Producción
El código de [`starter.py`](./starter.py) **no lanza excepciones de sintaxis** y pasa pruebas ingenuas sin filtros ni padding, pero contiene **4 bugs silenciosos clásicos de un pipeline RAG neural en producción**:

1. **Modo entrenamiento (`training=True`) activo durante inferencia:** El encoder aplica dropout aleatorio en cada llamada (`encode_text`), haciendo que la misma consulta genere embeddings distintos entre ejecuciones.
2. **Mean pooling contaminado por padding (`<pad>`) y falta de normalización L2:** Promedia sobre toda la longitud incluyendo tokens con `attention_mask=0` y calcula producto punto sin normalizar (dejando que documentos largos o de norma alta secuestren el score).
3. **Chunking sin solapamiento (`overlap=0`):** Corta entidades o cifras críticas justo en la frontera entre chunks.
4. **Post-filtering en lugar de Pre-filtering + ordenamiento sin mitigar Lost-in-the-Middle:** Toma el `top_k` global antes de filtrar `tenant`, devolviendo `[]` cuando los documentos públicos dominan los primeros lugares.

## Misión
Inspecciona [`starter.py`](./starter.py), identifica la causa raíz de los 4 fallos observando qué tests de [`test_solution.py`](./test_solution.py) fallan sobre él, y corrígelos todos sin romper la API pública.

## Ejecución de pruebas
```bash
uv run pytest week_05_rag_grounding/ps_009_fix_broken_rag_system/test_solution.py -v
```
