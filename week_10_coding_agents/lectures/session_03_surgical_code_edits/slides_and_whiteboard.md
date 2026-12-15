# Sesión 03 — Edición Quirúrgica de Código sin Destruir Archivos

> **Duración:** 20 minutos · **Ejercicio asociado:** `ps_106_safe_code_edit_application`

---

## Slide 1 (Min 0–2) · Qué explota en producción
Un agente de código pide modificar 3 líneas dentro de un archivo de 900 líneas usando `str.replace(old, new)` sin restricciones:
- `old` aparece **2 veces** en el archivo (`str.replace` muta ambos métodos silenciosamente, rompiendo una ruta de autenticación intacta).
- O `old` tiene distinta indentación por 2 espacios y `str.replace` no hace nada o escribe el archivo truncado si el agente intenta reescribir todo el archivo de memoria (*lazy truncation* `# ... rest of code ...`).

**Regla de hierro de Coding Agents:** *Un patch quirúrgico es una transacción atómica sobre contexto único; si no matchea exactamente una vez o falla un edit de un lote, se aborta sin tocar el archivo.*

---

## Slide 2 (Min 2–8) · Modelo mental visual: Embudo de seguridad del Edit Engine

```mermaid
flowchart TD
    IN["Edit(old_text, new_text, replace_all=False)"] --> NONEMPTY{"¿old_text vacío?"}
    NONEMPTY -- "Sí" --> REJ0["Rechazar: anchor inválido"]
    NONEMPTY -- "No" --> EXACT["Buscar coincidencias exactas en archivo"]
    EXACT -- "count == 1" --> APPLY["Aplicar reemplazo preservando EOL"]
    EXACT -- "count > 1 y not replace_all" --> AMBIG["Rechazar: ambiguo (N matches)"]
    EXACT -- "count == 0" --> NORM["Fallback seguro: normalizar espacios trailing por línea"]
    NORM -- "count == 1" --> APPLY_INDENT["Aplicar manteniendo indentación y EOL originales"]
    NORM -- "count != 1" --> FAIL["Rechazar: no encontrado (rollback completo si es lote)"]
```

Nunca reemplaces silenciosamente `0` ocurrencias ni `>1` ocurrencias ambiguas. Y si recibes **un lote de 4 ediciones**, valida/aplica sobre un buffer en memoria y persiste **todo o nada** (*atomic batch*).

---

## Slide 3 (Min 8–14) · Mecánica paso a paso + Intervención Escéptica
1. **Detectar formato del archivo:** preservar finales de línea (`\r\n` vs `\n`) y salto final; evitar contaminar *diffs* de Git convirtiendo CRLF a LF sin querer.
2. **Validar unicidad:** contar ocurrencias de `old_text`. Si `count > 1` y `replace_all=False`, lanzar error informativo pidiendo más líneas de contexto circundante.
3. **Fallback conservador (opcional y acotado):** si la coincidencia exacta falla por espacios al final de línea (*trailing whitespace*), normalizar derecha por línea; si sigue siendo ambiguo o `0`, **fallar fuerte**.
4. **Lotes atómicos:** aplicar edición $1 \to 2 \to \dots \to k$ sobre un `working_text` en memoria. Si falla la edición $k$, el archivo original en disco permanece intacto.

> **Estudiante IA Escéptico:** *"¿Por qué no dejar que el modelo use números de línea (`lines 42..48`)? Así es imposible que sea ambiguo."*
> **Profesor Senior:** *"Los LLMs son pésimos contando líneas tras editar la línea 12: la edición #2 del mismo turno llega con los números desplazados en +4 y destroza la función vecina. El anclaje por contenido único (`old_text` exacto con 3 líneas de contexto) es invariante a desplazamientos pequeños y te avisa al instante si cambió la estructura."*

---

## Slide 4 (Min 14–18) · 3 Casos Borde Silenciosos en Producción

| Caso borde | Síntoma silencioso | Solución en ingeniería |
| :--- | :--- | :--- |
| **Edición ambigua sin `replace_all`** | `str.replace` cambia 3 funciones iguales cuando el agente solo quería arreglar una | Exigir `count == 1` salvo que `replace_all=True` explícito |
| **Fallo parcial en multi-edit** | Aplican 2 de 3 cambios dejando el módulo sintácticamente roto en medio del refactor | Evaluar todo el lote en memoria antes de escribir; rollback total ante error |
| **Contaminación de `\r\n` -> `\n` o indentación** | Diff gigante ilegible en Windows repos o `IndentationError` en Python | Detectar EOL original, restaurarlo en `new_text` y no mezclar tabs/spaces |

---

## Slide 5 (Min 18–20) · Reto Relámpago hacia el Código
Recibes dos edits sobre `service.py`:
- Edit 1: reemplazar `return None` por `raise KeyError("missing")` (aparece 3 veces en el archivo).
- Edit 2: reemplazar la firma `def get_item(id: int):` por `def get_item(item_id: int):` (aparece 1 vez).

1. ¿Qué debe devolver tu motor de edición si `replace_all=False`? Error explícito por ambigüedad en Edit 1 y **cero cambios aplicados** incluso para Edit 2 (atomicidad).
2. Ve a `ps_106_safe_code_edit_application/starter.py` e implementa el motor quirúrgico seguro.
