# Sitio local del curso

Todo CS-480 como un curso online en tu computador: módulos, clases antes de cada
ejercicio, un editor de código y un botón que corre los tests reales del ejercicio.

```bash
uv sync --extra dev
uv run python -m course_site          # abre http://127.0.0.1:8480
```

Opciones: `--port 9000`, `--no-browser`, `--videos <carpeta>`.

- **Orden:** sale de `docs/course_manifest.json`. Cada clase va antes de los
  ejercicios que conecta; los exámenes aparecen después de sus módulos.
- **Tests:** "Ejecutar tests" guarda tu `starter.py` y corre
  `pytest <ejercicio> -m "not live"`. "Ver solución" solo la muestra, nunca
  sobrescribe tu código. "Reiniciar" vuelve al `starter.py` original.
- **Videos:** el repo no enlaza videos. El sitio muestra el video de una clase si
  existe `videos/<sesión>.mp4` (con `.srt` opcional), que se genera con
  `uv run python -m tools.lecture_video.cli --session <carpeta de la sesión> --out videos`,
  o si agregas su enlace en `course_site/video_links.json`. Si no hay, la clase
  muestra el comando para generarlo.
- **Notebooks:** si un módulo tiene `notebooks/README.md`, cada notebook se
  conecta con su ejercicio: el ejercicio lo enlaza y el notebook se lee en el
  sitio (solo lectura), con su botón de Colab y el comando de Jupyter local.
- **Progreso:** se guarda en `.cs480_local/` (ignorado por git). Bórralo para
  empezar de cero.
- **Seguridad:** el servidor escucha solo en `127.0.0.1` y exige un token por
  sesión en cada llamada.

## Desde Colab

[`abrir_en_colab.ipynb`](abrir_en_colab.ipynb) arranca el sitio dentro de Colab y lo
abre con un túnel de Cloudflare (`cloudflared`, sin cuenta): te da un enlace
`https://….trycloudflare.com` y una contraseña nueva en cada sesión.
[Abrir en Colab](https://colab.research.google.com/github/Mireuz13/CS-480/blob/main/course_site/abrir_en_colab.ipynb).

Por debajo usa `--allow-host trycloudflare.com` y la variable `CS480_PASSWORD`:
fuera de `127.0.0.1` el sitio solo responde a ese dominio y pide la contraseña en
cada petición. Lo que hagas ahí se pierde cuando Colab se desconecta.

Tests del sitio: `uv run pytest course_site -q`.
