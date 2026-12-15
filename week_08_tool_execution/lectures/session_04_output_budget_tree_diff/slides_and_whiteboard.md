# Cápsula 4 (20 min) — Truncamiento Inteligente de Salidas y Diff Mínimo de Directorios

- **Semana:** 8 · `week_08_tool_execution`
- **Laboratorios:** `ps_116_truncate_search_tool_output`, `ps_109_minimal_directory_tree_diff`, `mp05_part2_idempotent_support_tools`
- **Duración total:** 20 minutos exactos (Diseño Anti-TDAH `20 / 35 / 15`)

---

## Slide 1 · Min 00:00 – 02:00 · Gancho Real: El `grep` de 400 KB y el Resync que Copió Todo

```text
Escenario A — Herramienta de Búsqueda sin Límite de Salida (ps_116):
  El agente busca `grep("import ")` en un monorepo y devuelve 18,000 líneas (450,000 caracteres!).
  💥 Un corte ciego `output[:4000]` corta una ruta/número a mitad de línea y NO avisa al modelo cuánto se omitió!
  ──► El agente cree que el repositorio solo tiene esos 40 archivos!

Escenario B — Sincronización de Árboles de Archivos por Fuerza Bruta (ps_109):
  Para actualizar 2 archivos cambiados entre `source/` y `target/`, un script ingenuo borra todo y copia 500 MB!
  💥 Destruye rendimiento e invalida mtimes/cachés sin necesidad cuando solo hacían falta 3 operaciones mínimas!
```

**Hoy aprendemos:** Truncar salidas de herramientas preservando **integridad de línea, diversidad entre archivos y resumen de omisión (`ps_116`)**, calcular el **diff mínimo de ediciones de directorios (`ps_109`)**, e integrar seguridad de ejecución en **`mp05_part2_idempotent_support_tools`**.

---

## Slide 2 · Min 02:00 – 08:00 · Micro-Bloque 1: Truncado Consciente del Contexto y Diff Canónico de Árboles

```mermaid
flowchart LR
    subgraph TR["Truncado Seguro (ps_116)"]
        RAW["1,200 matches en 15 archivos"] --> GRP["Balanceo Round-Robin por archivo (evita que 1 log se coma todo!)"]
        GRP --> CUT["Corte en frontera de ítem/línea dentro de max_chars"]
        CUT --> FOOT["Pie obligatorio: '... [truncated: omitted X items / Y chars from N files]'"]
    end
    subgraph DF["Diff Mínimo (ps_109)"]
        S["Árbol Before vs After"] --> CMP["Comparar paths relativos + hash/contenido"]
        CMP --> OPS["Solo ops necesarias: delete_file / mkdir / create_file / update_file (sin no-ops!)"]
    end
```

**Analogía de Sistemas:** `ps_116` es como la página 1 de resultados de búsqueda (`git grep` paginado + estadísticas `"Showing 12 of 840 matches; refine your query"`): nunca imprimes medio renglón mutilado ni dejas creer al usuario que solo había 12 coincidencias. Y `ps_109` es **`rsync --checksum`**, generando el conjunto mínimo de operaciones sin tocar archivos idénticos.

---

## Slide 3 · Min 08:00 – 14:00 · Micro-Bloque 2: Trampas de Truncado/Diff y Debate con Mateo

### Visual Comparativo en Pizarra
```text
1) Truncado por archivo en `ps_116` (`max_chars = 180`):
   File A tiene 30 matches; File B tiene 2 matches clave.
   ❌ Truncado plano lineal: mete 6 líneas de File A, corta File B fuera -> modelo jamás ve File B!
   ✅ Round-Robin por archivo / score dentro del presupuesto + footer de omisión:
      Muestra los mejores hits de File A Y File B + "... [omitted 29 matches; narrow query]"!

2) Orden de operaciones seguro en `ps_109` (`tree_diff`):
   - Archivo igual en ambos árboles (`content_A == content_B`): **0 operaciones** (idempotente!).
   - Archivo A existía, ahora B tiene ese path como **directorio** (conflicto tipo archivo<->dir):
     Orden obligatorio: **`delete_file("foo")` PRIMERO, luego `mkdir("foo")`**! (Si intentas `mkdir("foo")` antes -> `FileExistsError`!).
   - Al aplicar el diff en orden -> `target == desired` byte por byte!
```

### Interacción en Sala (Compañero IA Escéptico)
- **Estudiante IA (Mateo) pregunta:** *"Profe, en `ps_116`, si el presupuesto es `max_chars = 200`, ¿el pie explicativo (`... omitted 40 matches`) cuenta DENTRO de los `200` caracteres máximos o puede pasarse un poco por fuera? Y en `ps_109`, si un directorio tenía archivos anidados y se elimina completo, ¿basta emitir `delete_file` de hijos y luego `rmdir` o cómo garantizo un diff realmente mínimo?"*
- **Respuesta del Profesor IA en Pizarra:**
  1. **El presupuesto `max_chars` es un invariante DURO (`len(output) <= max_chars` SIEMPRE):** Debes reservar primero el espacio del footer de truncamiento (`budget_items = max_chars - len(footer)`) para garantizar que el resultado entero **jamás supere `max_chars`** — si un solo ítem es más grande que el presupuesto total, recórtalo limpiamente dejando espacio para el aviso de truncamiento.
  2. **Minimalidad en `ps_109`:** Jamás emitas `update_file` para archivos con contenido idéntico ni recrees directorios ya existentes; ordena eliminaciones de archivos/directorios sobrantes de **hojas hacia padres** (deepest-first) antes de crear directorios nuevos (shallowest-first) y archivos modificados/nuevos!

---

## Slide 4 · Min 14:00 – 18:00 · Micro-Bloque 3: Los 3 Casos Borde Silenciosos

| Caso Borde | Entrada Trampa | Qué DEBE pasar |
| :--- | :--- | :--- |
| **1. `len(footer) > max_chars` o ítem único gigantesco (`ps_116`)** | Línea de 5,000 caracteres minified JS bajo `max_chars = 100` | Garantizar invariante `len(result) <= max_chars` siempre: truncar la línea dejando sufijo compacto (`...[truncated]`) para no desbordar jamás la cota. |
| **2. Monopolio de un solo archivo ruidoso (`ps_116`)** | `bundle.min.js` tiene 200 matches primero y `auth.py` tiene 1 match | Intercalar round-robin por `file_path` (o límite `max_per_file`) para preservar cobertura representativa de archivos distintos. |
| **3. Cambio de tipo archivo ↔ directorio en `ps_109`** | En `before`, `"app"` era archivo (`"old"`); en `after`, `"app/main.py"` es archivo dentro de carpeta `"app"` | Ordenar `delete_file("app")` **antes** de `create_file("app/main.py")` (sin operaciones redundantes sobre subárboles idénticos). |

---

## Slide 5 · Min 18:00 – 20:00 · Pregunta Relámpago (Puente al Live Coding)

### Reto en Pantalla (2 minutos)
Tienes dos snapshots en `ps_109`:
- `before = {"src/a.py": "v1", "src/b.py": "v1", "legacy": "txt"}`
- `after  = {"src/a.py": "v1", "src/b.py": "v2", "legacy/run.py": "new"}`

¿Cuál es la secuencia mínima y segura de operaciones (`delete` / `update` / `create`)?

- **A)** Borrar todos los archivos de `before` y crear `src/a.py`, `src/b.py` y `legacy/run.py` desde cero (6 operaciones)
- **B)** `create_file("legacy/run.py")` primero -> `delete_file("legacy")` después
- **C)** Solo **3 operaciones en orden seguro**: **`delete_file("legacy")`**, **`update_file("src/b.py", "v2")`** y **`create_file("legacy/run.py", "new")`** (dejando `src/a.py` sin tocar porque es idéntico y resolviendo antes el conflicto archivo→carpeta en `"legacy"`)
- **D)** Solo `update_file("src/b.py", "v2")` porque `"legacy"` tiene el mismo prefijo

*(Respuesta correcta: **C**. Abre ahora `week_08_tool_execution/ps_116_truncate_search_tool_output/starter.py`, `ps_109_minimal_directory_tree_diff/starter.py` y luego cierra la semana con `mp05_part2_idempotent_support_tools/starter.py`).*
