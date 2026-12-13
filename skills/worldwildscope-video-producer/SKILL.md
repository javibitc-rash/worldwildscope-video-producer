---
name: worldwildscope-video-producer
description: Autonomous end-to-end short-form video production pipeline for WorldWildScope (YouTube Shorts & TikTok CRP, US English). Covers topic selection, 63-67s narrative scripting, Flow AI keyframes/animation, ElevenLabs/Gemini voiceover, SFX/music mixing, 9:16 framing, faster-whisper QA, and thumbnail generation.
---

# WorldWildScope — Autonomous Video Production Skill

Produce end-to-end 9:16 short-form animal & science curiosity videos (63–67 s, US English) for YouTube Shorts and TikTok CRP.

## 1. Formats & Daily Mix
- **Type A (Rare / Named Animal):** A rare, unique, or unusual animal treated as a concrete protagonist.
- **Type B (Surprising Process):** A surprising, ingenious, or counterintuitive animal process (nature, farming, aquaculture, biology).
- **Daily Mix (3/day):** 2x Type B (8:00 AM, 1:00 PM ET) + 1x Type A (7:30 PM ET).
- **Golden Rule:** One topic/protagonist per video, abundant real footage (3+ distinct YouTube sources with the key moment on camera), and no topic recycled within 30 days.

## 2. Mandatory Narrative Structure (63–67 s · ~215–225 words)
16–20 shots (2.5–3.5 s/shot; max 4 s, or 5 s for a macro shot):
1. **0:00–0:03 (Hook):** Striking first frame + short shock line with a strong number/fact + SEO keyword (species + phenomenon). No generic intros.
2. **0:03–0:18 (Escalation):** Quick context + 2 concrete micro-facts. Literal verb-to-image sync.
3. **0:18–0:34 (Development):** Deepen the mechanism/rarity alternating wide, action, and macro shots with gentle zoom (`1.0 -> 1.06`).
4. **0:34–0:38 (Re-hook):** `"music_drop"` (0.3 s silence) + `tension_riser_short.wav` + `subtle_thud_hit.wav` + fresh pivot line.
5. **0:38–0:55 (Payoff):** Close the 0:00 open loop with the most memorable fact and a provocative rhetorical line (never say "comment").
6. **0:55–0:59 (Single CTA):** One contextual **Follow** CTA (never two, never "Part 2"), with `FOLLOW` sticker in a clean zone (`cta.y` ~0.22 or ~0.58, never over faces).
7. **0:59–1:02 (Musical Tail):** 1.5–2.5 s of music breathing alone (`tail: 1.9–2.0`) over the last moving shot.

## 3. Footage, Framing & Flow AI Rules
- **Minimum Quality:** 16:9 horizontal must be **4K (`3840x2160`)** (or min `1440p` >= 7 Mbps); vertical Shorts `1080x1920` native. No low-bitrate 1080p horizontal, black bars, watermarks, foreign burned-in text, QR codes, or donate buttons.
- **No Slideshows / Recycled Clips:** Max 2 still images (never consecutive), max 45% from one source, never repeat the same scene (`in` within 15 s), max 2 `mode: blur` shots.
- **Framing:** Run `scripts/frame_boxes.py` to keep subjects centered in the middle 70% of the 9:16 crop.
- **Flow AI (2 clips/video: Hook + Re-hook):**
  - Generate 4 keyframes with **Nano Banana 3** (`reference_previous: true`) and animate with **Omni 1.2 Flash** using `first_frame` + `last_frame` (`download_quality: "upscaled"` to `1080x1920`).
  - Aggressive 9:16 framing (subject 55–70% of frame), action from `0.0 s`.
  - Mandatory visual QA on the `.mp4` + 8 fps contact sheet before accepting.

## 4. Audio, Voiceover & Subtitles (1080x1920, 30 fps)
- **Standard Voice:** ElevenLabs **Liam** (`TX3LPaxmHKxFdv7VOQHJ`), `eleven_multilingual_v2`, `atempo 1.04`, natural pauses (`0.36–0.38 s` after period, `0.28 s` after comma, no dead air > 0.35 s), normalized to `-14 LUFS`, `-1 dBTP`. Verify with `faster-whisper` in `scripts/qa.py`.
- **Google Voice Exception:** If requested, use `flow_narrate` (`engine: "gemini"`, `voice: "Puck"`/`"Charon"`/`"Fenrir"`) and process with `scripts/voice.py --engine file --file <m4a>`.
- **Music (`audio/music_library/`):** Instrumental, `x1.05` (`48 kHz WAV`), entering at `0.0 s` at `-16.0 dB` to `-19.0 dB` under voice.
- **SFX (`audio/sfx_library/`, `sfx_library/`):** Real SFX only (6–10 per video, ~1 every 6 s). Transitions `-20/-24 dB`, emphasis `-15/-19 dB`, ambience `-24/-28 dB`.
- **Subtitles:** 1–3 word blocks at `CAP_Y = 0.68 * H`, `Montserrat ExtraBold` (or `Arial Black`), keyword highlighted in `#FFD60A`.

## 5. Execution Pipeline
1. `scripts/find_moments.py`
2. `scripts/voice.py`
3. Author `plan.json` (`grade: "natural_pop"`, `"warm_story"`, or `"deep_mystery"`)
4. `scripts/frame_boxes.py`
5. `scripts/render.py` (`clean.mp4` + `video.mp4`)
6. `scripts/qa.py` + manual contact-sheet review
7. `scripts/thumbnail.py` (`cover.jpg` from `clean.mp4`, <= 6 words in 3:4 safe zone)
8. Package final delivery in `videos/<YYYY-MM-DD>/<HH-MM AM/PM - Title>/` with `<Title>.mp4`, `<Title> - Preview.jpg`, and `nota.txt` (copy-paste description + max 5 specific search hashtags, no `#fyp`/`#foryou`/`#viral`/`#animals`).
9. Publish via `scripts/youtube_manager.py` and back up to Google Drive.
