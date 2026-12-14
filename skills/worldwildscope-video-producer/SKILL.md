---
name: worldwildscope-video-producer
description: Autonomous end-to-end short-form video production pipeline for WorldWildScope (YouTube Shorts & TikTok CRP, US English). Covers topic selection, 63-67s narrative scripting, 4-step Flow AI hook protocol, DT-02 Fenrir 1B voiceover, organic SFX/music mixing, 9:16 framing, faster-whisper QA, and thumbnail generation.
---

# WorldWildScope — Autonomous Video Production Skill

Produce end-to-end 9:16 short-form animal & science curiosity videos (63–67 s, US English) for YouTube Shorts and TikTok CRP.

## 1. Formats & Daily Mix
- **Type A (Rare / Named Animal):** A rare, unique, or unusual animal treated as a concrete protagonist.
- **Type B (Surprising Process):** A surprising, ingenious, or counterintuitive animal process (nature, farming, aquaculture, biology).
- **Daily Mix (3/day):** 2x Type B (8:00 AM, 1:00 PM ET) + 1x Type A (7:30 PM ET).
- **Golden Rule:** One topic/protagonist per video, abundant real footage (3+ distinct YouTube sources with the key moment on camera), and no topic recycled within 30 days.

## 2. Mandatory Narrative Structure (63–67 s · ~200–225 words)
18–22 shots (2.8–3.5 s/shot average; avoid ~1 s micro-cuts, max 4 s or 5 s for macro):
1. **0:00–0:03 (Hook):** Striking first frame + short shock line with a strong number/fact + SEO keyword (species + phenomenon). No generic intros ("This is...", "Today we...").
2. **0:03–0:18 (Escalation):** Quick context + 2 concrete micro-facts. Literal verb-to-image sync.
3. **0:18–0:34 (Development):** Deepen the mechanism/rarity alternating nature action and anatomy/detail shots with gentle zoom (`1.0 -> 1.06`).
4. **0:34–0:38 (Re-hook):** `"music_drop"` (0.3 s silence) + `tension_riser_short.wav` + `deep_sub_cinematic_hit.wav` + fresh pivot line.
5. **0:38–0:55 (Payoff + Interaction Trigger):** Close the 0:00 open loop with the most memorable fact and an everyday comparison or organic debatable question (never say "comment"). Include a suggested conversational **Pinned Comment** alongside `nota.txt`.
6. **0:55–0:59 (Single CTA):** One contextual **Follow** CTA (never two, never "Part 2", never childish tone), with `FOLLOW` sticker in a clean zone (`cta.y` ~0.22 or ~0.58, never over faces).
7. **0:59–1:02 (Musical Tail):** 1.5–2.5 s of music breathing alone (`tail: 1.9–2.0`) over the last moving shot.

## 3. Footage, Framing & 4-Step Flow AI Hook Protocol
- **Minimum Quality:** 16:9 horizontal must be **4K (`3840x2160`)** (or min `1440p` >= 7 Mbps); vertical Shorts `1080x1920` native. No low-bitrate 1080p horizontal, black bars, watermarks, foreign burned-in text, QR codes, AI compilation clips, or donate buttons.
- **No Slideshows / Recycled Clips:** Max 2 still images (never consecutive), max 45% from one source, never repeat the same scene (`in` within 15 s), max 2 `mode: blur` shots.
- **Framing:** Run `scripts/frame_boxes.py` to keep subjects centered in the middle 70% of the 9:16 crop.
- **Mandatory 4-Step Hook Protocol (1 Flow clip at start — 12 credits):**
  1. **Mute Test & Hybrid Framing:** Combine an impossible camera angle (prey POV, underwater, under snow, ground-level macro) with active hunting/interaction from Frame 0. Ensure clean physical separation (~15–20 cm of water/air/terrain) between predator and prey/target, occupying 55–70% of the 9:16 frame.
  2. **Free Frame-0 Exploration (0 credits, Nano Banana 3):** Generate 2–3 rival 9:16 concepts (`download_quality: "upscaled"`), inspect for clean separation and intact anatomy, and animate ONLY the strongest one.
  3. **Animate with `first_frame` ONLY (NO `last_frame`):** Use **Omni 1.2 Flash** (`720p`, `upscaled`) for a single unstoppable trajectory. Interpolate 24 -> **30 fps** (`minterpolate`) and audit an **8 fps contact sheet**; discard if anatomy merges or morphs.
  4. **Cut at Peak Energy (`2.6–3.5 s`):** Cut straight from Flow climax to real 4K footage; never stretch low-energy tails to 4.0 s.

## 4. Audio, Voiceover & Subtitles (1080x1920, 30 fps)
- **Standard Voice (`DT-02 Fenrir 1B`, 0 credits):** Gemini TTS **`Fenrir`** via `flow_narrate` (`engine: "gemini"`), processed with `scripts/voice.py --engine file --file <m4a> --preset fenrir_1b --tempo 1.08–1.09 --sent-gap 0.28 --comma-gap 0.18` (`<85 Hz` cut, `3.4 kHz` presence, `9.5 kHz` air, soft compression, `+2.5%` pitch). Verify with `faster-whisper` in `scripts/qa.py`, mix to `-14 LUFS`, peak `<= -1.0 dBTP`. ElevenLabs **Liam** (`TX3LPaxmHKxFdv7VOQHJ`) is secondary fallback if requested.
- **Music (`audio/music_library/`):** Instrumental `x1.05` (`48 kHz WAV`), entering at `0.0 s` at `-16.0 dB` to `-19.0 dB` under voice.
- **Organic SFX (`audio/sfx_library/`, `sfx_library/`):** Real documentary foley and clean sub hits only (`6–9` per video, no overlap except riser + hit at re-hook). Forbidden generic UI/cringe SFX (`soft_pop_accent.wav`, `camera_shutter_soft.wav`, `shimmer_reveal.wav`).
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
