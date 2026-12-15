# PS-087 · Find the Migration That Added One Column (`agent_find_column_migration`)

> **Modalidad:** `your agent` · **Categoría:** `stdlib` · **Dificultad:** `easy`

## Problema
Un repositorio tiene decenas de migraciones SQL numeradas (`1_init.sql`, `2_...`, `10_...`). Construye un agente que inspeccione las migraciones en **orden numérico real** e identifique exactamente qué archivo introdujo la columna `<column_name>` en la tabla `<table_name>`.

## Reglas Forenses
1. Ordena versiones numéricamente (`2_` antes que `10_`), no lexicográficamente.
2. Ignora comentarios SQL (`-- ...` y `/* ... */`).
3. Reconoce `CREATE TABLE <table> (... <col> ...)` y `ALTER TABLE <table> ADD [COLUMN] <col> ...`, ignorando otras tablas, índices (`CREATE INDEX`) o migraciones que solo modifican/comentan la columna después.
