# Esquema de `plan.json`, Diseño Sonoro y Paquete de Entrega

## 1. Flujo de Voz Estándar (`DT-02 Fenrir 1B`, `0` créditos)

1. Escribir `script.txt` con **una oración por línea** (`~165–220 palabras` en inglés estadounidense para lograr `63–65 s` reales tras ajuste de ritmo y pausas; comprobar duración objetivo en la primera pasada).
2. Generar locución limpia con **Gemini TTS** (`flow_narrate` -> `engine: "gemini"`, `voice: "Fenrir"`, costo `0` créditos) o pasar una toma grabada equivalente.
3. Procesar obligatoriamente con `scripts/voice.py`:
   ```bash
   python scripts/voice.py _produccion/<slug>/work _produccion/<slug>/script.txt --engine file --file <ruta_narration.m4a> --preset fenrir_1b --tempo 1.09 --sent-gap 0.27 --comma-gap 0.17
   ```
   El preset `fenrir_1b` aplica filtro paso-alto `< 85 Hz`, realce de presencia `3.4 kHz`, aire `9.5 kHz`, compresión suave y `+2.5 %` de tono, y reconstruye pausas exactas desde la puntuación del guion con `faster-whisper`.
4. **Control de `work/words.json`:** Revisar si algún token salió con duración `0.00 s` (`s == e`) o dígito convertido (p. ej. `50` vs `fifty`). Ajustar la ventana `[s, e]` mirando la energía real del `voice.wav` si un subtítulo parpadea al `0.0 s`.

*(Alternativa secundaria: `--engine eleven` con clave `ELEVENLABS_API_KEY` y voz `TX3LPaxmHKxFdv7VOQHJ` si se solicita explícitamente).*

---

## 2. Música Instrumental y Efectos Sonoros Orgánicos

### Camas musicales (`audio/music_library/`)
- Pistas instrumentales **sin letra**, convertidas a **`48 kHz WAV` (`pcm_s16le`)** y aceleradas **`x1.05`**:
  ```bash
  ffmpeg -y -i raw/pista.mp3 -af "asetrate=<sample_rate>*1.05,aresample=48000" -c:a pcm_s16le audio/music_library/music_ejemplo_x105.wav
  ```
- Medir el RMS real de la pista para fijar `music_in` justo donde entra el pulso sostenido dejando `>= 65 s` útiles. Volumen en mezcla: **`-16.0 dB` a `-19.0 dB`** bajo la voz.
- Usar `"music_drop"` exactamente al inicio de la frase de giro (`~34–38 s`) para cortar la música `0.35 s` y maximizar el contraste dramático.

### Efectos sonoros (`audio/sfx_library/` y `sfx_library/`)
- Usar **6 a 9 SFX orgánicos** por video (`48 kHz WAV`), normalizados a `-3 dB`, sin solapar salvo la combinación de giro (`tension_riser_short.wav` acabando en `music_drop` + `deep_sub_cinematic_hit.wav` justo en el drop).
- **Aprobados (estilo documental):** `air_swish_soft.wav`, `tension_riser_short.wav`, `deep_sub_cinematic_hit.wav`, `reverse_cymbal_swell.wav`, `subtle_thud_hit.wav`, `forest_wind_leaves_bed.wav`, `footsteps_grass_run.wav`, `savannah_sprint_dust_paws.wav`, `predator_panting_exhausted.wav`, `underwater_bubbles_soft.wav`, `water_plop_clean.wav`, `leaf_rustle_bush.mp3` y `ui_click_follow.mp3` *(inyectado automáticamente por `render.py` en `cta.start + 0.72 s` si existe `sfx_library/ui_click_follow.mp3`)*.
- **Prohibidos (suenan artificiales o *cringe*):** `soft_pop_accent.wav`, `camera_shutter_soft.wav`, `shimmer_reveal.wav` o pops agudos de interfaz.

---

## 3. Estructura Comentada de `plan.json`

Todos los caminos (`voice`, `words`, `music`, `fontsdir`, `sfx[].file`, `shots[].src`) son relativos a la carpeta que contiene `plan.json`:

```json
{
 "voice": "work/voice.wav",
 "words": "work/words.json",
 "music": "../../audio/music_library/music_bladerunner2049_x105.wav",
 "music_in": 14.5,
 "music_db": -17.0,
 "music_drop": 36.16,
 "tail": 0.6,
 "grade": "natural_pop",
 "font": "Montserrat ExtraBold",
 "fontsdir": "../../assets/fonts",
 "highlight": ["mantis", "jumping", "spider", "fifty", "milliseconds", "follow"],
 "cta": {
  "start": 60.9,
  "end": 64.15,
  "text": "FOLLOW",
  "y": 0.18
 },
 "sfx": [
  { "file": "../../audio/sfx_library/air_swish_soft.wav", "t": 0.05, "db": -18 },
  { "file": "../../sfx_library/leaf_rustle_bush.mp3", "t": 1.55, "len": 1.5, "db": -20 },
  { "file": "../../audio/sfx_library/tension_riser_short.wav", "t": 33.86, "db": -17 },
  { "file": "../../audio/sfx_library/deep_sub_cinematic_hit.wav", "t": 36.16, "db": -15 }
 ],
 "shots": [
  {
   "src": "src/clip_a_4k.mp4",
   "in": 0.5,
   "start": 0.0,
   "mode": "crop",
   "zoom": [1.0, 1.06],
   "box": [
    [0.0, 0.33, 0.05, 0.63, 0.95],
    [1.1, 0.33, 0.05, 0.63, 0.95],
    [2.3, 0.33, 0.05, 0.63, 0.95]
   ]
  },
  {
   "src": "flow/diagram_1_2k.mp4",
   "in": 0.1,
   "start": 9.44,
   "mode": "full",
   "zoom": [1.0, 1.04]
  },
  {
   "src": "src/clip_bbc_corner_4k.mp4",
   "in": 171.6,
   "start": 48.68,
   "trim": [0.11, 0.0, 1.0, 1.0],
   "mode": "crop",
   "zoom": [1.0, 1.06],
   "box": [
    [0.0, 0.43, 0.05, 0.73, 0.95],
    [1.2, 0.43, 0.05, 0.73, 0.95],
    [2.5, 0.43, 0.05, 0.73, 0.95]
   ]
  }
 ]
}
```

### Notas clave de configuración
- **`grade` disponibles:** `"natural_pop"` (estándar naturaleza vibrante), `"warm_story"` (cálido) o `"deep_mystery"` (frío / océano / nocturno).
- **`mode`:** usar siempre `"crop"` (recorte 9:16 desde 4K horizontal) o `"full"` (ya en `1080×1920`). Nunca usar `"blur"`.
- **`cta.y`:** `0.18`–`0.22` (zona superior limpia) o `~0.58`, siempre lejos de caras y de subtítulos (`CAP_Y = 0.68 * H`).

---

## 4. Estructura del Paquete Final (`videos/<YYYY-MM-DD>/<HH-MM AM/PM - Título>/`)

Cada entrega lista para publicar incluye exactamente **3 archivos**:
1. `<Título en inglés>.mp4` (copia exacta de `video.mp4` verificado `1080×1920 @ 30 fps`, H.264 + AAC `48 kHz`).
2. `<Título en inglés> - Preview.jpg` (portada `1080×1920` generada desde `clean.mp4` sin subtítulos via `thumbnail.py --style brush`).
3. `nota.txt`: únicamente un párrafo descriptivo en inglés estadounidense listo para copiar y pegar + **una línea con máximo 5 hashtags específicos de búsqueda** (prohibidos `#fyp`, `#foryou`, `#viral`, `#animals`).

Además, entregar aparte en el resumen o tablero al operador un **Comentario Fijado conversacional** sugerido en inglés (y opcionalmente enviarlo al publicar con `youtube_manager.py comment`).
