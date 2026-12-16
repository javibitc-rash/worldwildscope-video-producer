# Skill: WorldWildScope — Producción Autónoma de Shorts (Fauna y Ciencia)

Paquete portable listo para compartir e instalar en **Antigravity**, **Gemini CLI** o **Gemini Web / Gems**. Reúne el flujo completo de producción vertical (`1080×1920 @ 30 fps`, `63–65 s`), guionizado con rigor científico, ganchos 100 % reales en 4K, diagramas anatómicos 2K (`0` créditos), voz `Fenrir 1B`, mezcla `-14 LUFS`, auditoría técnica/visual cuadro a cuadro y empaquetado de portada y publicación.

> **Privacidad:** este paquete **no incluye** claves API, archivos OAuth (`client_secret.json` / `token.json`), IDs de canal privado ni pistas de música/SFX con derechos de autor.

---

## Instalación en 3 Pasos

1. **Prepara las herramientas base en tu equipo:** Python `3.10+`, `ffmpeg` + `ffprobe`, `yt-dlp` y `Node.js` (para MCPs como Flow MCP). Crea un `.venv` e instala `requirements.txt`:
   ```bash
   pip install -r worldwildscope-video-producer/requirements.txt
   ```
2. **Copia la carpeta `worldwildscope-video-producer/` en tu agente:**
   - **Antigravity (proyecto):** `<tu-proyecto>/.agents/skills/worldwildscope-video-producer/`
   - **Antigravity (global):** `~/.gemini/config/skills/worldwildscope-video-producer/`
   - **Gemini CLI (proyecto):** `<tu-proyecto>/.gemini/skills/worldwildscope-video-producer/`
   - **Gemini CLI (global):** `~/.gemini/skills/worldwildscope-video-producer/`
   - **Gemini Web / Gem:** pega `SKILL.md` en instrucciones y adjunta los 4 archivos de `references/` como conocimiento.
3. **Añade tu librería local de audio:** crea `audio/music_library/` (instrumentales `x1.05` WAV 48 kHz) y `audio/sfx_library/` + `sfx_library/` en la raíz de tu workspace siguiendo [references/plan-schema-and-audio.md](./references/plan-schema-and-audio.md) y [references/setup-guide.md](./references/setup-guide.md).

---

## Contenido del Paquete

- `SKILL.md` — reglas maestras del estudio, estructura narrativa de 7 tramos y flujo de 9 pasos.
- `requirements.txt` — dependencias Python verificadas (`faster-whisper`, `opencv-python-headless`, `pillow`, `scipy`, `google-genai`, `google-api-python-client`, etc.).
- `assets/fonts/Montserrat-ExtraBold.ttf` — tipografía abierta (SIL OFL) lista para subtítulos, botón `FOLLOW` y respaldos multiplataforma.
- `references/hook-playbook.md` — auditoría de 8 videos virales (`2,8M`–`34,3M`) y los 4 arquetipos reales para `0:00–0:03`.
- `references/scientific-diagrams-and-qa.md` — regla de 3 filtros para diagramas 2K, protocolos Flow MCP, control de calidad preventivo/visual y aprendizajes de retención.
- `references/plan-schema-and-audio.md` — esquema completo de `plan.json`, parámetros `Fenrir 1B`, camas musicales `x1.05`, SFX permitidos/prohibidos y formato de `nota.txt`.
- `references/setup-guide.md` — guía completa de instalación multiplataforma (Windows, macOS, Linux) y configuración opcional de Flow MCP / YouTube API.
- `scripts/` — utilitarios portables del pipeline: `scan_cutfree.py`, `voice.py`, `render.py`, `qa.py`, `thumbnail.py`, `find_moments.py`, `frame_boxes.py`, `analyze_reference.py`, `youtube_manager.py`.
