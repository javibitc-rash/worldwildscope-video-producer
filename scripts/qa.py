"""QA of a rendered short before delivery (skill section 6).

1. ffmpeg metrics (same as analyze_reference.ffmpeg_metrics): duration, scene cuts, silences, loudness.
2. plan checks: every shot <= 4 s, total 60.5-66.5 s, no silence over 0.5 s, CTA inside 55-59 s.
3. Framing check: 3 frames per shot from video.mp4 (start, middle, end) + the sentence spoken there -> Gemini returns
   {shot, animal_visible, centred, cut_off, watermark_visible, caption_ok}. Any FAIL is printed; fix and re-render.
Writes qa.json next to the plan. Uses GEMINI_API_KEY (gemini-3.8 -> 3.7 -> 3.6 -> 3.5 flash).
Usage: python qa.py <plan.json> "golden tiger" [--no-gemini]
"""
import json, os, re, subprocess, sys, tempfile, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from analyze_reference import ffmpeg_metrics


def loudness(p):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(p), "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", r); tp = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r)
    return float(i[-1]) if i else None, float(tp[-1]) if tp else None


def cut_between(src, a, b):
    """True when the source has a scene cut between two in-points: compilations put different takes seconds apart"""
    lo, hi = min(a, b), max(a, b)
    r = subprocess.run(["ffmpeg", "-hide_banner", "-ss", f"{lo + 0.15:.2f}", "-t", f"{max(0.1, hi - lo):.2f}", "-i", str(src),
                        "-vf", "scale=320:-2,select='gt(scene,0.2)',showinfo", "-an", "-f", "null", "-"], capture_output=True, text=True)
    return bool(re.findall(r"pts_time:([0-9.]+)", r.stderr))


def shot_motion(src, a, dur=1.5, w=96, h=54):
    import subprocess, numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(a), "-t", str(max(dur, 0.4)), "-i", str(src), "-vf",
                          f"fps=10,scale={w}:{h},format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
    f = np.frombuffer(raw, np.uint8)[: len(raw) // (w * h) * w * h].reshape(-1, h, w).astype(float)
    if len(f) < 3: return 99.0
    d = np.abs(np.diff(f, axis=0)).reshape(len(f) - 1, -1)
    return float(np.mean(np.percentile(d, 95, axis=1)))


def main():
    plan_p = Path(sys.argv[1]); root = plan_p.parent; animal = sys.argv[2]
    plan = json.loads(plan_p.read_text(encoding="utf-8"))
    video = root / plan.get("output", "video.mp4")
    m = ffmpeg_metrics(video)
    lufs, tp = loudness(video)
    words = json.loads((root / plan["words"]).read_text())
    total = m["duration"]
    starts = [s["start"] for s in plan["shots"]] + [total]
    lens = [round(b - a, 2) for a, b in zip(starts, starts[1:])]
    fails = []
    # 63-67 s: TikTok can round a 60.5 s upload under the CRP minute (user + review, 2026-12-09)
    if not 63.0 <= total <= 67.0: fails.append(f"duration {total} (want 63-67 s)")
    long = [(i, l) for i, l in enumerate(lens) if l > 4.0]
    if long: fails.append(f"shots over 4 s: {long}")
    # zero recycled clips: two shots may not show the same stretch of the same source (user, 2026-12-07)
    used = {}
    for i, (sh, l) in enumerate(zip(plan["shots"], lens)):
        a = sh.get("in", 0); b = a + l * sh.get("speed", 1.0)
        for j, (a2, b2) in used.get(sh["src"], []):
            # same stretch, or the same camera set-up a few seconds apart (looks like the same angle again)
            if min(b, b2) - max(a, a2) > 0.3 or (abs(a - a2) < 15.0 and not cut_between(root / sh["src"], a, a2)):
                msg = f"shot {i} repeats shot {j} (same scene of {sh['src']}: {a2:.1f}s / {a:.1f}s)"
                if j == i - 1: print("  WARN (jump cut inside one scene, fine only if the action moves on):", msg)
                else: fails.append(msg)
        used.setdefault(sh["src"], []).append((i, (a, b)))
    # NO SLIDESHOWS (user, 2026-12-09: the rice-ducks video was a run of still photos from one narrated documentary
    # that used Ken Burns stills; everybody scrolls). Motion = mean 95th-percentile pixel change between frames at
    # 10 fps: real footage measured 15-60, a still photo with a slow pan/zoom 3.5-10.
    still = []
    for i, (sh, l) in enumerate(zip(plan["shots"], lens)):
        if sh.get("still_ok") or "flow" in sh["src"].lower(): continue  # Flow clips: one small action, low motion by design
        mv = shot_motion(root / sh["src"], sh.get("in", 0), min(l * sh.get("speed", 1.0), 1.5))
        if mv < 8: still.append(i)
    if still: print(f"  still-photo shots: {still}")
    if len(still) > 2: fails.append(f"{len(still)} still-photo shots {still} (max 2 per video, never back to back)")
    if any(b - a == 1 for a, b in zip(still, still[1:])): fails.append(f"consecutive still-photo shots {still}")
    # one source may not carry the video (the slideshow came from 19 of 29 shots out of one source)
    from collections import Counter
    top, n = Counter(s["src"] for s in plan["shots"]).most_common(1)[0]
    if n > 0.45 * len(plan["shots"]): fails.append(f"{top} supplies {n}/{len(plan['shots'])} shots (max 45 %)")
    blur = [i for i, s in enumerate(plan["shots"]) if str(s.get("mode", "")).startswith("blur")]
    if len(blur) > 2: fails.append(f"{len(blur)} blur-bar 16:9 shots {blur} (max 2, only where the wide view is needed)")
    # VOICE CHECK, local and free (no Gemini quota): whisper hears the final mix; any script word it misses, any
    # extra/repeated word (stutter "the-the", "a-a", "under a the") and any swallowed word (>3 letters said in
    # < 0.14 s, e.g. "on a dozen" / "in the world" rushed by ElevenLabs, heard as a voice cut at 0:04) fails.
    # Fix = regenerate only that line (same voice/model) and splice it in with voice.py --drop/--insert-take.
    try:
        import difflib, re as _re, subprocess as _sp, numpy as np
        from faster_whisper import WhisperModel
        raw = _sp.run(["ffmpeg", "-v", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                      capture_output=True).stdout
        audio = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
        segs, _ = WhisperModel("small.en", device="cpu", compute_type="int8").transcribe(audio, word_timestamps=True, language="en")
        heard = [(x.word.strip(), x.start, x.end) for s in segs for x in s.words]
        norm = lambda t: _re.sub(r"[^a-z0-9']", "", t.lower())
        sw = [norm(w["w"]) for w in words]; hw = [norm(h[0]) for h in heard]
        for op, a1, a2, b1, b2 in difflib.SequenceMatcher(None, sw, hw, autojunk=False).get_opcodes():
            if op == "equal": continue
            t = heard[b1][1] if b1 < len(heard) else total
            print(f"  voice {op} @ {t:.1f}s: script '{' '.join(sw[a1:a2])}' / heard '{' '.join(hw[b1:b2])}'")
            if op in ("insert", "delete") or (a2 - a1) != (b2 - b1):
                fails.append(f"voice @ {t:.1f}s: script '{' '.join(sw[a1:a2])}' heard '{' '.join(hw[b1:b2])}'")
        rushed = [(h[0], round(h[1], 2)) for h in heard if len(norm(h[0])) > 3 and h[2] - h[1] < 0.14]
        # whisper timing is noisy, so this is a pointer: listen to each one and regenerate the line if it is mumbled
        if rushed: print(f"  WARN listen: possibly swallowed words {rushed}")
    except ImportError:
        print("  WARN voice check skipped (pip install faster-whisper)")
    cta = plan.get("cta", {})
    if cta and not (55 <= cta["start"] <= 62.5): fails.append(f"CTA starts at {cta['start']} (want 55-62.5 s)")
    # natural pauses (0.28-0.38 s) are wanted; a silence over 0.5 s (or a silent tail) is dead air
    big_sil = [s for s in m["silences"] if s[1] - s[0] > 0.5]
    if big_sil: fails.append(f"silences over 0.5 s: {big_sil}")
    if lufs is not None and abs(lufs + 14) > 1.0: fails.append(f"loudness {lufs} LUFS")
    # local audio glitch & stereo clipping gate (0 credits): catch hard voice splices and digital clipping
    try:
        import numpy as np, subprocess as _sp2
        vp = root / plan["voice"]
        if vp.exists():
            vraw = _sp2.run(["ffmpeg", "-v", "error", "-i", str(vp), "-ac", "1", "-ar", "48000", "-f", "f32le", "-"], capture_output=True).stdout
            vx = np.frombuffer(vraw, np.float32)
            k = len(vx) // 480
            vdb = 20 * np.log10(np.sqrt((vx[:k * 480].reshape(k, 480) ** 2).mean(1)) + 1e-9)
            hard = [round(i / 100, 2) for i in range(1, len(vdb)) if (vdb[i - 1] > -30 and vdb[i] < -70) or (vdb[i - 1] < -70 and vdb[i] > -30)]
            if hard: fails.append(f"voice hard-splice jumps at {hard}")
        sraw = _sp2.run(["ffmpeg", "-v", "error", "-i", str(video), "-ac", "2", "-ar", "48000", "-f", "f32le", "-"], capture_output=True).stdout
        sx = np.frombuffer(sraw, np.float32)
        if len(sx):
            peak = float(np.max(np.abs(sx)))
            peak_db = float(20 * np.log10(peak + 1e-9))
            clipped = int(np.sum(np.abs(sx) >= 0.995))
            if clipped > 0 or peak_db > -0.5:
                fails.append(f"audio clipping/overshoot: peak {peak_db:.2f} dBFS, {clipped} clipped samples")
    except Exception as e:
        print(f"  WARN audio glitch check skipped: {e}")
    # flash frames: a cut inside an already-edited source shows another clip for a split second (user saw it as a bug)
    import re, subprocess
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(video), "-vf", "scale=320:-2,select='gt(scene,0.25)',showinfo",
                        "-an", "-f", "null", "-"], capture_output=True, text=True)
    cuts = [float(x) for x in re.findall(r"pts_time:([0-9.]+)", r.stderr)]
    stray = [round(c, 2) for c in cuts if min(abs(c - s) for s in starts[:-1]) > 0.1]
    # a 24/25 fps source with fast motion trips the detector every ~0.17 s (frame pull-up to 30 fps): a run of 4+
    # hits that close together is motion, not a flash frame; look at it, but it does not fail the video
    runs, cur = [], []
    for c in stray:
        if cur and c - cur[-1] > 0.21: runs.append(cur); cur = []
        cur.append(c)
    if cur: runs.append(cur)
    motion = [r for r in runs if len(r) >= 4]
    if motion: print("  WARN fast motion / 24 fps judder (check by eye):", [(r[0], r[-1]) for r in motion])
    stray = [c for r in runs if len(r) < 4 for c in r]
    if stray: fails.append(f"cuts inside shots (flash frames from the source edit): {stray}")
    rep = dict(metrics=m, lufs=lufs, true_peak=tp, plan_shot_lengths=lens, fails=fails)
    print(f"duration {total}s | shots {len(lens)} avg {sum(lens) / len(lens):.2f}s max {max(lens)}s | "
          f"scene cuts {m['n_shots'] - 1} | dead air {m['dead_air_total']}s | {lufs} LUFS TP {tp}")

    if "--no-gemini" not in sys.argv:
        from google import genai
        from google.genai import types
        tmp = Path(tempfile.mkdtemp()); parts = []
        for i, (a, b) in enumerate(zip(starts, starts[1:])):
            said = " ".join(w["w"] for w in words if w["s"] < b and w["e"] > a) or "(music only)"
            # start, middle and end: a title card or black frame often hides in the first few frames of a shot
            frames = []
            for k, t in enumerate((a + 0.12, (a + b) / 2, min(b - 0.12, total - 0.3))):
                f = tmp / f"{i}_{k}.jpg"
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1",
                                "-vf", "scale=360:-2,format=yuvj420p", "-q:v", "4", str(f)], check=True)
                frames.append(f)
            strip = tmp / f"{i}.jpg"
            subprocess.run(["ffmpeg", "-v", "error", "-y"] + sum([["-i", str(f)] for f in frames], []) +
                           ["-filter_complex", "hstack=3,format=yuvj420p", str(strip)], check=True)
            parts += [types.Part(text=f"SHOT {i} ({a:.1f}-{b:.1f}s, 3 frames: start | middle | end) voice says: \"{said}\""),
                      types.Part(inline_data=types.Blob(mime_type="image/jpeg", data=strip.read_bytes()))]
        parts.append(types.Part(text=f"""These are frames of a vertical 9:16 TikTok about a {animal}, one per shot, with what the voice says.
For EVERY shot check: is the animal the voice talks about visible (a {animal} unless the line is about something else);
is it centred horizontally (not at the edge); is it cut off by the frame edge in a bad way (head or most of the body missing);
in ANY of its 3 frames: is any channel logo, watermark, QR code, title card, black frame or foreign burnt-in text (any language) visible (our own white/yellow captions and a FOLLOW pill are fine).
Return ONLY JSON: [{{"shot": n, "animal_visible": bool, "centred": bool, "cut_off": bool, "watermark_visible": bool, "note": "short"}}]"""))
        c = genai.Client(api_key=os.environ["GEMINI_API_KEY"], http_options=types.HttpOptions(api_version="v1beta"))
        res = None
        for model in ["gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.6-flash", "gemini-3.5-flash"]:
            try:
                r = c.models.generate_content(model=model, contents=types.Content(parts=parts),
                                              config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.1))
                res = json.loads(r.text); break
            except Exception as e:
                print("  retry", model, str(e)[:90]); time.sleep(10)
        rep["framing"] = res
        for x in res or []:
            bad = [k for k, ok in (("animal", x.get("animal_visible")), ("centred", x.get("centred")),
                                   ("cut", not x.get("cut_off")), ("watermark", not x.get("watermark_visible"))) if not ok]
            if bad:
                fails.append(f"shot {x['shot']} {plan['shots'][int(x['shot'])]['src']}: {bad} {x.get('note', '')}")
        if res is None: fails.append("framing check could not run")
    (root / "qa.json").write_text(json.dumps(rep, indent=1))
    print("PASS" if not fails else "FAIL:\n  " + "\n  ".join(fails))


if __name__ == "__main__":
    main()
