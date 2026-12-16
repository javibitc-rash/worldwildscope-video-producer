# Guía de Instalación y Uso (Antigravity, Gemini CLI y Gemini Gems)

Esta skill es **100 % portable** y no contiene claves API, tokens OAuth, IDs de canal privado ni archivos de música con derechos de autor.

---

## 1. Prerrequisitos del Sistema

Instala estas herramientas y asegúrate de que queden en el `PATH` del sistema:
1. **Node.js (LTS 20+)** — necesario para servidores MCP (`flow-mcp` / Playwright): https://nodejs.org/
2. **FFmpeg + `ffprobe`** (`ffmpeg -version` y `ffprobe -version`): https://ffmpeg.org/
3. **`yt-dlp`** (`yt-dlp --version`): https://github.com/yt-dlp/yt-dlp
4. **Python 3.10 – 3.12**

### Entorno Python del proyecto (Windows / macOS / Linux)
En la raíz de tu carpeta de trabajo crea el entorno virtual e instala las dependencias incluidas en `requirements.txt`:

```bash
# Linux / macOS
python3 -m venv .venv
source .venv/bin/activate
pip install -r .agents/skills/worldwildscope-video-producer/requirements.txt

# Windows (PowerShell)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r .agents\skills\worldwildscope-video-producer\requirements.txt
```

---

## 2. Configurar Google Flow MCP (Opcional, para voz Gemini gratuita y diagramas 2K)

1. Sigue la instalación oficial de **Flow MCP** (`https://github.com/GTAI-1/flow-mcp`).
2. Regístralo en tu `~/.gemini/antigravity/mcp_config.json` (Antigravity) o `~/.gemini/settings.json` (Gemini CLI):
   ```json
   {
     "mcpServers": {
       "flow": {
         "command": "npx",
         "args": ["-y", "flow-mcp"]
       }
     }
   }
   ```
3. Inicia sesión una vez en Google Flow siguiendo el comando de login que indique `flow-mcp` y deja un proyecto abierto en Chrome para generar locuciones `Fenrir` y diagramas `Nano Banana 3` a **0 créditos**.

---

## 3. Instalar la Skill en tu Herramienta

Descomprime `worldwildscope-video-producer-skill.zip` (contiene la carpeta raíz `worldwildscope-video-producer/`):

### A. Antigravity
- **Por proyecto (recomendado):** coloca la carpeta en `<tu-proyecto>/.agents/skills/worldwildscope-video-producer/`
- **Global (todos tus proyectos):** colócala en `~/.gemini/config/skills/worldwildscope-video-producer/`

### B. Gemini CLI
- **Por proyecto:** coloca la carpeta en `<tu-proyecto>/.gemini/skills/worldwildscope-video-producer/`
- **Global:** colócala en `~/.gemini/skills/worldwildscope-video-producer/`

### C. Gemini Web / Gems
1. Crea un nuevo Gem en Gemini web.
2. Copia el contenido de `SKILL.md` (sin el encabezado YAML inicial) en las **Instrucciones** del Gem.
3. Sube los archivos de `references/` (`hook-playbook.md`, `scientific-diagrams-and-qa.md`, `plan-schema-and-audio.md`, `setup-guide.md`) en **Conocimiento / Archivos de referencia**. *(En modo web el modelo te entregará el guion, las consultas 4K, el `plan.json` y el `nota.txt` listos para correr los scripts locales en tu PC).*

---

## 4. Estructura de Carpetas en tu Espacio de Trabajo

En la raíz donde producirás tus videos, crea estas carpetas locales:

```text
mi-estudio-videos/
├── .agents/skills/worldwildscope-video-producer/   # esta skill (incluye fuente Montserrat)
├── audio/
│   ├── music_library/   # tus pistas instrumentales x1.05 en WAV 48 kHz
│   └── sfx_library/     # efectos de sonido orgánicos foley WAV 48 kHz
├── sfx_library/         # opcional: coloca aquí ui_click_follow.mp3 para el sticker FOLLOW
├── credentials/         # opcional: tu client_secret.json OAuth propio de Google Cloud
├── _produccion/         # carpetas temporales por video (script.txt, plan.json, src/, work/)
├── videos/              # entregas finales listas para subir (YYYY-MM-DD/<Hora - Título>/)
└── banco-de-temas.md    # tu tablero de temas (pendientes, entregados y publicados)
```

---

## 5. Variables de Entorno y Permisos de YouTube (Solo si automatizas subida)

- **`GEMINI_API_KEY`:** necesaria únicamente si ejecutas `find_moments.py`, `frame_boxes.py`, `analyze_reference.py` o `qa.py` con auditoría Gemini activa *(para trabajar sin gasto en `qa.py`, usa siempre el flag `--no-gemini`)*.
- **`ELEVENLABS_API_KEY`:** opcional solo si usas `--engine eleven` en lugar de `--engine file` + Gemini TTS `Fenrir`.
- **YouTube (`youtube_manager.py`):** coloca tu propio `client_secret.json` (OAuth 2.0 App de Escritorio de Google Cloud Console) en `credentials/client_secret.json` y ejecuta:
  ```bash
  python .agents/skills/worldwildscope-video-producer/scripts/youtube_manager.py auth
  ```
  El token se guardará en `./credentials/token.json` (nunca dentro de la carpeta de la skill).
