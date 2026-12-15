# Guía de Clases Interactivas de 20 Minutos con OpenMAIC

> **Bloque 1 del Formato Anti-TDAH (`20 / 35 / 15`):** Todas las semanas del curso (`week_00a` a `week_18`) incluyen una subcarpeta **`lectures/`** con **77 cápsulas de 20 minutos** preparadas para **[OpenMAIC](https://github.com/THU-MAIC/OpenMAIC)** (*Open Multi-Agent Interactive Classroom*: pizarra, slides, voz e interacción multi-agente).

---

## 1. ¿Dónde están las clases de 20 minutos?

Dentro de cada semana encontrarás su carpeta `lectures/`:

```text
week_01_model_apis/
└── lectures/
    ├── README.md                                  # Índice de las sesiones de 20 min de la semana
    ├── session_01_structured_json_extraction/     # ✅ Cápsula canónica 100% completa
    │   ├── slides_and_whiteboard.md               # Guion cronometrado (5 slides + trazos de pizarra)
    │   ├── openmaic_prompt.md                     # Prompt escénico (Profesor IA + Estudiante escéptico)
    │   └── lightning_quiz.json                    # Preguntas relámpago (Min 18–20) antes de abrir el IDE
    ├── session_02_tokenization_pricing_sampling/
    ├── session_03_retries_batching_ratelimits/
    └── session_04_streaming_incremental_json/
```

---

## 2. Cómo Levantar OpenMAIC Localmente (Docker o Node)

Si el estudiante o profesor quiere correr la sala virtual **OpenMAIC** en su máquina para ver la pizarra animada, voz TTS y compañeros IA:

### Opción A: Con Docker (1 comando, recomendado)
```bash
git clone https://github.com/THU-MAIC/OpenMAIC.git ~/openmaic
cd ~/openmaic
cp .env.example .env   # Configura tu GEMINI_API_KEY u OPENAI_API_KEY
docker compose up -d
# Abre http://localhost:3000 en tu navegador
```

### Opción B: Con Node.js / pnpm
```bash
git clone https://github.com/THU-MAIC/OpenMAIC.git ~/openmaic
cd ~/openmaic
pnpm install
pnpm dev
# Abre http://localhost:3000
```

---

## 3. Cómo Cargar Cualquier Sesión de CS-480 en OpenMAIC (en 30 segundos)

1. Abre **OpenMAIC** (`http://localhost:3000`) y haz clic en **Create Classroom**.
2. Sube el archivo **`slides_and_whiteboard.md`** de la sesión que toca hoy (por ejemplo: `week_01_model_apis/lectures/session_01_structured_json_extraction/slides_and_whiteboard.md`).
3. Copia y pega las instrucciones de **`openmaic_prompt.md`** para que OpenMAIC configure los dos agentes de la sala (**Profesor de Ingeniería** + **Compañero Escéptico**) y respete el tope estricto de **20 minutos**.
4. Al llegar al **Minuto 18–20** (Pregunta Relámpago), pasa inmediatamente a **Antigravity** o **VS Code** para el **Bloque 2 (Live Coding de 35 min)** sobre `starter.py`.

> **¿Sin OpenMAIC instalado?** Todo estudiante puede igualmente abrir `slides_and_whiteboard.md` directamente en el visor Markdown/Mermaid de **VS Code** o pedirle a **Antigravity**: *"Usa `tutor-socratico` para dictarme de forma interactiva la cápsula `lectures/session_01_...`"*.
