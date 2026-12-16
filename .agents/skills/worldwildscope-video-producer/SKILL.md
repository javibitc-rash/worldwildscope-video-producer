---
name: worldwildscope-video-producer
description: >-
  Autonomous end-to-end production pipeline for viral short-form wildlife and
  science curiosity videos (63-65 s, 1080x1920 vertical for TikTok CRP and
  YouTube Shorts). Use when asked to plan topics, research 4K footage, script
  or voiceover wildlife/science Shorts, build real 0-3s hooks, generate and
  audit 2K anatomical diagrams, render vertical edits with dynamic subtitles
  and organic SFX, run visual/audio QA, generate brush covers, or schedule
  uploads. Compatible with Antigravity, Gemini CLI, and Gemini Gems.
---

# WorldWildScope — Autonomous Short-Form Wildlife & Science Studio

Produce end-to-end `1080×1920 @ 30 fps` vertical videos (`63–65 s`, US English output) combining verified 4K wildlife action, scientific 2K anatomical diagrams, `0`-credit Gemini `Fenrir 1B` voiceover, instrumental `x1.05` music beds, organic documentary SFX, and automated visual/audio QA.

> **Language rule:** Communicate with the user strictly in Spanish (avoiding unnecessary English loanwords unless referring to code/files), while producing **all final deliverables** (script, voiceover, subtitles, cover title, description, 5 hashtags, and suggested pinned comment) in US English unless requested otherwise.

## 1. Format, Pillars & Publishing Cadence
- **Single Winning Format ("Mecánica Extrema Animal"):** Every episode pairs extreme physical action or biomechanics with verifiable biological science. Rotate protagonists across 3 pillars: **terrestrial predators**, **extreme insects/arthropods**, and **extreme ocean life**.
- **Cadence:** 2–3 videos/day strictly in US Eastern peak windows (**8:00 AM**, **1:00–2:00 PM**, **7:30 PM ET**). Never publish late at night or recycle a topic within 30 days.
- **Topic viability:** Require **3+ distinct 4K YouTube sources** showing the core behavior on camera before committing a topic.

## 2. Narrative Blueprint (`63–65 s` · `18–22` shots)
Keep pacing balanced (`2.8–3.5 s` average/shot; never `< 2.0 s` micro-cuts or `> 4.0 s` shots):
1. **`0:00–0:03` (100 % Real Hook · `0` AI video):** Open straight on gripping 4K camera action (`0` or max `1` cut in `0:00–0:03.5`), zero intros ("Today we...", "This is..."), paired with a shock fact + SEO keyword. See [references/hook-playbook.md](./references/hook-playbook.md).
2. **`0:03–0:18` (Escalation):** Fast context + 2 concrete biological measurements; ideas match on-screen action.
3. **`0:18–0:34` (Deep Mechanism):** Alternate real action, macro shots (`zoom 1.0 -> 1.06`), and 1–2 scientific 2K anatomical diagrams.
4. **`0:34–0:38` (Re-hook):** Trigger `"music_drop"` (`0.35 s` bed drop) + `tension_riser_short.wav` + `deep_sub_cinematic_hit.wav` with a fresh plot twist.
5. **`0:38–0:55` (Payoff + Comment Trigger):** Pay off the `0:00` open loop and close on an everyday comparison or organic debatable question (never say "comment"). Write a conversational **Pinned Comment** alongside `nota.txt`.
6. **`0:55–0:59` (Single CTA):** One contextual **Follow** CTA (`FOLLOW` sticker at `y: 0.18–0.22` or `~0.58`, never over faces/eyes).
7. **`0:59–1:05` (Short Musical Tail):** `tail: 0.6` seconds over the final moving shot (`63–65 s` total ensures `> 60 s` real duration after TikTok CRP compression).

## 3. Footage, Real Hooks & Scientific Diagrams
- **Minimum Video Spec:** `3840×2160` (4K) or `>= 1440p` horizontal cropped to full-screen `9:16` (`mode: "crop"`), or native `1080×1920` (`mode: "full"`).
- **Hard Bans:** **0** `mode: "blur"` shots, **0** watermarks/foreign burned-in text/QR codes (use `"trim": [x0, y0, x1, y1]` to exclude fixed corner logos like `[0.11, 0.0, 1.0, 1.0]`), **<= 45 %** shots from one source, **<= 2** low-motion shots (never back-to-back), and never reuse a source within `15 s` without a verified cut in between.
- **Zero-Credit 2K Anatomical Diagrams (`Nano Banana 3`):** Up to 2 vertical 2K schematics (`0:09–0:50`, never consecutive) obeying the **3-Filter Scientific Audit** (literature check before scripting -> anatomical cross-sections over multi-animal open chases -> gaze/vector/limb/dark-lower-third audit). Full Flow MCP & visual QA protocol in [references/scientific-diagrams-and-qa.md](./references/scientific-diagrams-and-qa.md).

## 4. Audio, Voiceover & Styling
- **Voice (`DT-02 Fenrir 1B`, `0` credits):** Generate US English narration via Gemini TTS (`flow_narrate` `engine: "gemini"`, `voice: "Fenrir"`), process with `./scripts/voice.py --engine file --file <m4a> --preset fenrir_1b --tempo 1.09 --sent-gap 0.27 --comma-gap 0.17`.
- **Music & SFX:** Instrumental `x1.05` `48 kHz WAV` at `-16` to `-19 dB` under voice starting on the real beat cue (`music_in`); **6–9 organic documentary SFX** (never generic UI pops like `soft_pop_accent.wav` or `shimmer_reveal.wav`). Master mix hits **`-14.0 LUFS`**, peak `<= -1.0 dBTP`.
- **Subtitles:** 1–3 word chunks at `CAP_Y = 0.68 * H`, `Montserrat ExtraBold` (`./assets/fonts/Montserrat-ExtraBold.ttf`), keyword highlights in `#FFD60A`. Complete `plan.json` schema & audio rules in [references/plan-schema-and-audio.md](./references/plan-schema-and-audio.md).

## 5. End-to-End Execution Pipeline
First-time environment setup (FFmpeg, `yt-dlp`, Python `.venv`, Flow MCP, companion install steps): [references/setup-guide.md](./references/setup-guide.md).

1. **Research & Science First:** Verify peer-reviewed biological/veterinary facts and download `3+` clean 4K sources into `_produccion/<slug>/src/` with `yt-dlp`.
2. **Script & Voiceover:** Write `_produccion/<slug>/script.txt` (1 sentence/line, `~165–220` words), narrate with Gemini `Fenrir`, run [scripts/voice.py](./scripts/voice.py), and verify `work/words.json` for zero-duration tokens or numeric mismatches.
3. **Audit Footage Before Planning:** Run [scripts/scan_cutfree.py](./scripts/scan_cutfree.py) (`spans` then `check --cx ...`) and inspect visual sheets (`0.2..0.8` grid) — or use [scripts/find_moments.py](./scripts/find_moments.py) when using Gemini Vision API. Ensure `has_cut == false` and `crop_mv >= 8.5`.
4. **Scientific Diagrams (`0` credits):** Generate 1–2 vertical 2K anatomical schematics via `Nano Banana 3`, audit anatomy & spatial vectors visually, and render subtle `5 s` zoom clips (`1080×1920 @ 30 fps`) into `flow/`.
5. **Plan & Frame Boxes:** Author `plan.json` (`grade: "natural_pop"`, `"warm_story"`, or `"deep_mystery"`); refine crop boxes via visual grid or [scripts/frame_boxes.py](./scripts/frame_boxes.py).
6. **Render:** Run [scripts/render.py](./scripts/render.py) on `plan.json` to emit `clean.mp4` and `video.mp4`.
7. **Automated & Visual QA:** Run [scripts/qa.py](./scripts/qa.py) (`--no-gemini` if avoiding API quota) confirming `PASS` (`fails: []`), then visually inspect a `0.4 s` hook strip (`0–3.6 s`) and 3 frames per rendered shot across all `18–22` shots of `video.mp4`. Fix and re-render any cut/text/framing flaw.
8. **Cover & Delivery Package:** Run [scripts/thumbnail.py](./scripts/thumbnail.py) (`clean.mp4`, `--style brush`, `<= 6` words inside safe 3:4 top zone, never over eyes), inspect `cover.jpg`, then export `<Title>.mp4`, `<Title> - Preview.jpg`, and `nota.txt` (US English copy/paste description + max 5 specific search hashtags; no `#fyp`/`#foryou`/`#viral`/`#animals`) into `videos/<YYYY-MM-DD>/<HH-MM AM/PM - Title>/`.
9. **Publish (Optional):** Schedule upload and post the suggested Pinned Comment via [scripts/youtube_manager.py](./scripts/youtube_manager.py), or benchmark competitor pacing with [scripts/analyze_reference.py](./scripts/analyze_reference.py).

## 6. Common Mistakes to Avoid
- Opening `0:00–0:03` with AI video or corporate logos instead of real 4K camera action.
- Leaving `mode: "blur"` vertical letterboxes or failing to `trim` corner TV bugs (`BBC`).
- Placing multi-animal AI chases inside diagrams where spatial directions invert; stick to crisp anatomical cutaways.
- Skipping `scan_cutfree.py` before `render.py`, causing internal flash cuts or consecutive static shots in `qa.py`.
- Covering animal eyes with `thumbnail.py` brush banners, or putting Spanish/comment-begging into `nota.txt`.
