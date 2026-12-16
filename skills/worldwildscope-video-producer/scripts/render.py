"""Edit an animal-facts short from a plan.json: 1080x1920, 30 fps, captions, CTA, music bed, SFX, loudness.

plan.json (paths relative to the plan's folder):
{
 "voice": "work/voice.wav", "words": "work/words.json",
 "music": null,  # or "audio/x.mp3" (only a track the user approved), "music_in": 0, "music_db": -19 (bed under the voice)
 "music_drop": 39.4,                                                   # optional: bed silent 0.3 s before this second
 "tail": 2.5,                                                          # music-only seconds after the last word
 "shots": [ {"src": "src/abc.mp4", "in": 12.4, "start": 0.0,           # start = second in the final video
             "box": [[0.0, 0.40, 0.2, 0.70, 0.9], [2.0, 0.45, 0.2, 0.75, 0.9]],  # [t_from_in, x0, y0, x1, y1] normalised
             "mode": "crop" | "blur", "zoom": [1.0, 1.08], "speed": 1.0, "audio_db": null} ],
                # each shot ends where the next starts; the last one ends at the video's end
 "highlight": ["golden", "strawberry", ...],                           # caption words in yellow (lowercase, no punctuation)
 "groups": optional list of word counts per caption (default: 1-3 words, break on punctuation),
 "cta": {"start": 56.2, "end": 59.0, "text": "FOLLOW"},                 # animated follow sticker: pops in, a pointer taps it at +0.72 s; "y": 0.40 = height (move it off faces)
                                                                        # (click SFX from sfx_library added automatically), turns FOLLOWING
 "sfx": [ {"file": "audio/whoosh.wav", "t": 3.1, "db": -18}, ... ]
}
Outputs next to the plan: clean.mp4 (no captions, for the cover), video.mp4 (final).
Usage: python render.py <plan.json> [--only-audio] [--keep]
"""
import json, math, os, re, subprocess, sys, shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
YELLOW_ASS = "&H000AD6FF&"     # #FFD60A in ASS BGR
CAP_Y = int(H * 0.68)
FONT_NAME = "Arial Black"


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode: sys.exit(f"ffmpeg failed: {' '.join(map(str, cmd))[:400]}\n{r.stderr[-1500:]}")
    return r


def probe(p):
    o = json.loads(run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                        "-show_entries", "format=duration", "-of", "json", str(p)]).stdout)
    s = o["streams"][0]
    return s["width"], s["height"], float(o["format"]["duration"])


def lin_expr(keys, var="t"):
    """piecewise-linear ffmpeg expression from [(t, v)], clamped at both ends"""
    keys = sorted(keys)
    if len(keys) == 1: return f"{keys[0][1]:.2f}"
    e = f"{keys[-1][1]:.2f}"
    for (t0, v0), (t1, v1) in reversed(list(zip(keys, keys[1:]))):
        dt = max(1e-3, t1 - t0)
        e = f"if(lt({var},{t1:.3f}),{v0:.2f}+({v1 - v0:.2f})*({var}-{t0:.3f})/{dt:.3f},{e})"
    return f"if(lt({var},{keys[0][0]:.3f}),{keys[0][1]:.2f},{e})"


def detect_bars(src, t, dur):
    """cropdetect on the segment: returns (x, y, w, h) of the picture without black bars"""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-ss", f"{t:.2f}", "-t", f"{max(1.0, dur):.2f}", "-i", str(src),
                        "-vf", "cropdetect=limit=24:round=2:reset=0", "-f", "null", "-"], capture_output=True, text=True)
    m = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", r.stderr)
    if not m: return None
    w, h, x, y = map(int, m[-1])
    return x, y, w, h


SHARP = "unsharp=5:5:0.6:5:5:0"   # crops of 1080p sources are upscaled ~1.8x: a light luma sharpen keeps fur detail
GRADES = {
    "natural_pop": "eq=contrast=1.08:saturation=1.14:brightness=0.015:gamma=1.02",
    "warm_story": "eq=contrast=1.06:saturation=1.10:brightness=0.02,colorbalance=rs=0.02:gs=0.01:bs=-0.02:rm=0.015:bm=-0.015",
    "deep_mystery": "eq=contrast=1.12:saturation=1.08:brightness=-0.01,colorbalance=bs=0.03:bm=0.02:rs=-0.01",
}


def shot_filter(sh, sw, shh, dur, bars, grade=None):
    """filter chain for one shot -> 1080x1920@30.
    full : source already ~9:16 (Flow clip, vertical phone video) -> scaled straight.
    crop : 9:16 window over the picture (black bars removed) that follows the subject box centre.
    blur : blurred cover background + whole picture centred (subject wider than the 9:16 window)."""
    z0, z1 = sh.get("zoom", [1.0, 1.06])
    sp = sh.get("speed", 1.0)
    nfr = max(1, round(dur * FPS))
    zoom = f"zoompan=z='{z0}+({z1 - z0})*on/{nfr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS}"
    bx, by, bw, bh = bars or (0, 0, sw, shh)
    pre = f"setpts=(PTS-STARTPTS)/{sp},fps={FPS},crop={bw}:{bh}:{bx}:{by}"
    mode = sh.get("mode", "crop").rstrip("!")
    g = GRADES.get(sh.get("grade") or grade)
    post = f"{SHARP},{g},setsar=1" if g else f"{SHARP},setsar=1"
    if abs(bw / bh - W / H) < 0.04 or mode == "full":
        return f"{pre},scale={W * 1.1:.0f}:{H * 1.1:.0f}:flags=lanczos,{zoom},{post}"
    if mode == "crop" and bw / bh > W / H:
        cw = min(bw, round(bh * W / H / 2) * 2)
        boxes = sh.get("box") or [[0, 0.3, 0, 0.7, 1]]
        keys = []
        for b in boxes:
            cx = (b[1] + b[3]) / 2 * sw - bx          # box is normalised to the full source frame
            keys.append((b[0] / sp, min(max(cx - cw / 2, 0), bw - cw)))
        x = lin_expr(keys)
        return f"{pre},crop={cw}:{bh}:x='{x}':y=0,scale={W * 1.1:.0f}:{H * 1.1:.0f}:flags=lanczos,{zoom},{post}"
    return (f"{pre},split=2[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},gblur=sigma=40,eq=brightness=-0.08[bg];"
            f"[b]scale={W}:-2:flags=lanczos[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,{zoom},{post}")


def render_shots(plan, root, total, tmp):
    shots = plan["shots"]
    grade = plan.get("grade")
    parts = []
    for i, sh in enumerate(shots):
        start = sh["start"]; end = shots[i + 1]["start"] if i + 1 < len(shots) else total
        # whole frames counted on the absolute timeline: rounding each shot on its own drifted the picture
        # up to 0.1 s behind the voice by the end of the tiger video
        dur = (round(end * FPS) - round(start * FPS)) / FPS
        src = root / sh["src"]
        sw, shh, sd = probe(src)
        need = dur * sh.get("speed", 1.0)
        if sh["in"] + need > sd + 0.05: print(f"  WARN shot {i}: source too short ({sh['in']}+{need:.2f} > {sd:.2f})")
        out = tmp / f"shot_{i:02d}.mp4"
        spec = json.dumps(dict(sh, _dur=round(dur, 3), _grade=grade), sort_keys=True)
        side = out.with_suffix(".json")
        if out.exists() and side.exists() and side.read_text() == spec:      # unchanged shot: reuse the render
            parts.append(out); print(f"  shot {i:02d} reused"); continue
        if sh.get("trim"):            # [x0, y0, x1, y1] fractions: cut logos/credits off the frame before anything else
            t = sh["trim"]; bars = (int(t[0] * sw) // 2 * 2, int(t[1] * shh) // 2 * 2, int((t[2] - t[0]) * sw) // 2 * 2, int((t[3] - t[1]) * shh) // 2 * 2)
        else:
            bars = detect_bars(src, sh["in"], need)
        vf = shot_filter(sh, sw, shh, dur, bars, grade=grade)
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{sh['in']:.3f}", "-t", f"{need + 0.2:.3f}", "-i", str(src),
             "-filter_complex", f"[0:v]{vf},trim=duration={dur:.4f},setpts=PTS-STARTPTS[v]", "-map", "[v]", "-an",
             "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(FPS), str(out)])
        side.write_text(spec)
        parts.append(out)
        print(f"  shot {i:02d} {start:6.2f}-{end:6.2f} ({dur:.2f}s) {sh['src']}@{sh['in']}")
    lst = tmp / "concat.txt"
    lst.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in parts))
    clean = tmp / "clean_noaudio.mp4"
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(clean)])
    return clean


def merge_tokens(words):
    """whisper splits 'full-size' into 'full' + '-size': glue such pieces back onto the previous word"""
    out = []
    for w in words:
        if out and re.match(r"^[-'’]", w["w"]):
            out[-1] = dict(out[-1], w=out[-1]["w"] + w["w"], e=w["e"])
        else:
            out.append(dict(w))
    return out


def caption_groups(words, groups=None):
    """1-3 words per caption, break after punctuation; never more than 3"""
    words = merge_tokens(words)
    out, cur = [], []
    if groups:
        k = 0
        for n in groups: out.append(words[k:k + n]); k += n
        return [g for g in out if g]
    for w in words:
        cur.append(w)
        if len(cur) == 3 or re.search(r"[.,:;!?]$", w["w"]) or (len(cur) == 2 and len(w["w"]) > 7):
            out.append(cur); cur = []
    if cur: out.append(cur)
    return out


def ass_time(t):
    t = max(0, t); h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def make_ass(words, plan, total, path):
    hl = {h.lower() for h in plan.get("highlight", [])}
    font_name = plan.get("font", FONT_NAME)
    hdr = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{font_name},92,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,7,3,5,140,170,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    gs = caption_groups(words, plan.get("groups"))
    cta = plan.get("cta") or {}
    for gi, g in enumerate(gs):
        t0 = g[0]["s"]; t1 = gs[gi + 1][0]["s"] if gi + 1 < len(gs) else min(total, g[-1]["e"] + 0.6)
        if t1 - t0 < 0.05: continue
        # word-by-word: each word appears when spoken (karaoke pop), keyword yellow with bounce
        for wi, w in enumerate(g):
            a = w["s"] if wi else t0
            b = t1 if wi == len(g) - 1 else g[wi + 1]["s"]
            txt = []
            for k, ww in enumerate(g[:wi + 1]):
                word = re.sub(r"[.,;:!?\"]+", "", ww["w"]).upper().replace("{", "").replace("}", "")   # captions carry no punctuation
                key = re.sub(r"[^a-z0-9-]", "", ww["w"].lower())
                if key in hl:
                    bounce = r"\t(0,90,\fscx118\fscy118)\t(90,200,\fscx100\fscy100)" if k == wi else ""
                    txt.append(f"{{\\c{YELLOW_ASS}{bounce}}}{word}{{\\c&H00FFFFFF&\\fscx100\\fscy100}}")
                else:
                    txt.append(word)
            pop = r"{\fscx92\fscy92\t(0,70,\fscx100\fscy100)}" if wi == 0 else ""
            lines.append(f"Dialogue: 0,{ass_time(a)},{ass_time(b)},Cap,,0,0,0,,{{\\pos({W // 2},{CAP_Y})}}{pop}{' '.join(txt)}")
    path.write_text(hdr + "\n".join(lines) + "\n", encoding="utf-8")


def _load_cta_font(size=78):
    candidates = [
        Path(__file__).resolve().parents[1] / "assets" / "fonts" / "Montserrat-ExtraBold.ttf",
        Path.cwd() / "assets" / "fonts" / "Montserrat-ExtraBold.ttf",
        Path("C:/Windows/Fonts/ariblk.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial Black.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ]
    for c in candidates:
        if c.is_file():
            return ImageFont.truetype(str(c), size)
    return ImageFont.load_default()


def make_cta_png(text, path, done=False):
    """rounded pill with a white paw + FOLLOW (red), or a check + FOLLOWING (grey) once tapped. Drawn, no emoji font."""
    font = _load_cta_font(78)
    label = "FOLLOWING" if done else text
    tw = font.getlength(label)
    pw, ph = int(tw + 230), 140
    im = Image.new("RGBA", (pw + 20, ph + 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([10, 14, pw + 10, ph + 14], radius=70, fill=(0, 0, 0, 110))
    fill = (70, 70, 76, 255) if done else (254, 44, 85, 255)
    d.rounded_rectangle([10, 8, pw + 10, ph + 8], radius=70, fill=fill, outline=(255, 255, 255, 255), width=6)
    cx, cy = 92, 8 + ph // 2 + 8
    if done:                                   # check mark
        d.line([(cx - 30, cy - 6), (cx - 8, cy + 18), (cx + 32, cy - 30)], fill="white", width=16, joint="curve")
    else:                                      # paw
        d.ellipse([cx - 26, cy - 14, cx + 26, cy + 26], fill="white")
        for dx, dy in ((-30, -24), (-11, -40), (11, -40), (30, -24)):
            d.ellipse([cx + dx - 11, cy + dy - 13, cx + dx + 11, cy + dy + 13], fill="white")
    d.text((150, 8 + ph // 2), label, font=font, fill="white", anchor="lm")
    im.save(path)
    return im.size


TAP = 0.72   # seconds after the sticker appears: the pointer taps it (click SFX here)


def make_cta_frames(text, dur, folder, y_frac=0.40):
    """the follow sticker as a short animation (PNG frames with alpha): pops in, a pointer slides in and taps it,
    the pill squeezes, a ripple spreads and it turns into FOLLOWING + check; fades out in the last 0.2 s.
    The user asked for a satisfying click on the follow (2026-12-07)."""
    folder.mkdir(exist_ok=True)
    for f in folder.glob("*.png"): f.unlink()
    a = folder / "_a.png"; b = folder / "_b.png"
    make_cta_png(text, a); make_cta_png(text, b, done=True)
    pa, pb = Image.open(a), Image.open(b)
    CW, CH = W, 460                         # canvas, placed so the pill centre sits at 40 % of the height
    cxp, cyp = CW // 2, 170
    def pointer(scale=1.0):
        pts = [(0, 0), (0, 74), (18, 57), (31, 86), (44, 80), (31, 52), (56, 52)]
        im = Image.new("RGBA", (90, 110), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        q = [(x * scale + 8, y * scale + 8) for x, y in pts]
        d.polygon([(x + 3, y + 4) for x, y in q], fill=(0, 0, 0, 120))
        d.polygon(q, fill="white", outline=(20, 20, 20, 255)); d.line(q + [q[0]], fill=(20, 20, 20, 255), width=4)
        return im
    ptr = pointer(1.15)
    n = int(round(dur * FPS))
    ease = lambda x: 1 - (1 - max(0, min(1, x))) ** 3
    for i in range(n):
        t = i / FPS
        can = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
        if t < 0.22: sc = 0.55 + 0.6 * ease(t / 0.22) if t < 0.15 else 1.1 - 0.1 * ease((t - 0.15) / 0.07)
        elif TAP <= t < TAP + 0.09: sc = 0.88
        elif TAP + 0.09 <= t < TAP + 0.2: sc = 0.88 + 0.12 * ease((t - TAP - 0.09) / 0.11)
        else: sc = 1.0
        pill = pb if t >= TAP + 0.06 else pa
        pw = max(2, int(pill.width * sc)); ph = max(2, int(pill.height * sc))
        pl = pill.resize((pw, ph), Image.LANCZOS)
        if TAP <= t < TAP + 0.45:              # ripple ring around the tap point
            k = (t - TAP) / 0.45; r = int(30 + 110 * k)
            ring = Image.new("RGBA", (CW, CH), (0, 0, 0, 0)); dr = ImageDraw.Draw(ring)
            tx, ty = cxp + pa.width // 2 - 150, cyp + 10
            dr.ellipse([tx - r, ty - r, tx + r, ty + r], outline=(255, 255, 255, int(220 * (1 - k))), width=8)
            can.alpha_composite(ring)
        can.alpha_composite(pl, (cxp - pw // 2, cyp - ph // 2))
        if 0.2 <= t < TAP + 0.5:              # pointer: slides in from lower right, taps, leaves
            tx, ty = cxp + pa.width // 2 - 150, cyp + 10
            if t < TAP: k = ease((t - 0.2) / (TAP - 0.2)); x = tx + int(260 * (1 - k)); y = ty + int(200 * (1 - k))
            else: x, y = tx, ty + (6 if t < TAP + 0.09 else 0)
            al = 1.0 if t < TAP + 0.25 else 1 - (t - TAP - 0.25) / 0.25
            pp = ptr.copy(); pp.putalpha(pp.getchannel("A").point(lambda v: int(v * max(0, al))))
            can.alpha_composite(pp, (x - 8, y - 8))
        if t > dur - 0.2:                      # fade out: no hard pop at the end
            can.putalpha(can.getchannel("A").point(lambda v, f=(dur - t) / 0.2: int(v * max(0, f))))
        can.save(folder / f"f{i:04d}.png")
    return CW, CH, int(H * y_frac) + 8 + 70 - cyp


def mix_audio(plan, root, total, tmp):
    voice = root / plan["voice"]
    inputs = ["-i", str(voice)]
    fc = ["[0:a]aresample=48000,aformat=channel_layouts=stereo,highpass=f=85,"
          "acompressor=threshold=-16dB:ratio=2.2:attack=8:release=110:makeup=1.5,"
          "alimiter=limit=0.92:attack=2:release=40:level=false[v]"]
    n = 1
    mus = plan.get("music")
    mix = ["[v]"]
    if mus:
        inputs += ["-ss", str(plan.get("music_in", 0)), "-i", str(root / mus)]
        drop = plan.get("music_drop")
        vol = f"{plan.get('music_db', -19)}dB"
        dexpr = f",volume='if(between(t,{drop - 0.35:.2f},{drop:.2f}),0.05,1)':eval=frame" if drop else ""
        fc.append(f"[{n}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{total:.3f},asetpts=PTS-STARTPTS,"
                  f"loudnorm=I=-16:TP=-2,volume={vol}{dexpr},afade=t=in:d=0.3,afade=t=out:st={total - 1.2:.2f}:d=1.2[m]")
        mix.append("[m]"); n += 1
    sfx = list(plan.get("sfx", []))
    click_candidates = [
        Path.cwd() / "sfx_library" / "ui_click_follow.mp3",
        root.parents[1] / "sfx_library" / "ui_click_follow.mp3" if len(root.parents) > 1 else root / "ui_click_follow.mp3",
        Path(__file__).resolve().parents[1] / "sfx_library" / "ui_click_follow.mp3",
    ]
    click = next((p for p in click_candidates if p.exists()), None)
    if plan.get("cta") and click and not any("click" in x["file"] for x in sfx):
        sfx.append({"file": str(click), "t": plan["cta"]["start"] + TAP, "db": plan.get("click_db", -10)})
    for k, s in enumerate(sfx):
        inputs += ["-i", str(root / s["file"])]
        tr = f",atrim=0:{s['len']}" if s.get("len") else ""
        fade = f",afade=t=out:st={max(0, s['len'] - 0.25)}:d=0.25" if s.get("len") else ""
        fc.append(f"[{n}:a]aresample=48000,aformat=channel_layouts=stereo{tr},highpass=f=70,afade=t=in:d=0.02{fade},volume={s.get('db', -18)}dB,"
                  f"adelay={int(s['t'] * 1000)}|{int(s['t'] * 1000)}[s{k}]")
        mix.append(f"[s{k}]"); n += 1
    fc.append(f"{''.join(mix)}amix=inputs={len(mix)}:normalize=0:duration=longest,atrim=0:{total:.3f},"
              f"apad=whole_dur={total:.3f}[out]")
    pre = tmp / "pre_mix.wav"
    out = tmp / "mix.wav"
    run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(fc), "-map", "[out]", "-ar", "48000", "-c:a", "pcm_f32le", str(pre)])
    m = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(pre), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    jm = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", m, re.S)
    if jm:
        st = json.loads(jm.group(0))
        ln = (f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={st['input_i']}:measured_TP={st['input_tp']}:"
              f"measured_LRA={st['input_lra']}:measured_thresh={st['input_thresh']}:offset={st['target_offset']}:linear=true,"
              f"alimiter=limit=0.88:attack=2:release=40:level=false")
    else:
        ln = "loudnorm=I=-14:TP=-1.5:LRA=11,alimiter=limit=0.88:attack=2:release=40:level=false"
    run(["ffmpeg", "-y", "-v", "error", "-i", str(pre), "-af", ln, "-ar", "48000", "-c:a", "pcm_s16le", str(out)])
    return out


def main():
    plan_p = Path(sys.argv[1]); root = plan_p.parent
    plan = json.loads(plan_p.read_text(encoding="utf-8"))
    tmp = root / plan.get("build_dir", "build"); tmp.mkdir(exist_ok=True)
    out_name = plan.get("output", "video.mp4")
    clean_name = plan.get("clean_output", "clean.mp4")
    words = json.loads((root / plan["words"]).read_text())
    total = round(words[-1]["e"] + plan.get("tail", 2.5), 2)
    print(f"total {total:.2f}s")
    audio = mix_audio(plan, root, total, tmp)
    if "--only-audio" in sys.argv: return
    clean_v = render_shots(plan, root, total, tmp)
    run(["ffmpeg", "-y", "-v", "error", "-i", str(clean_v), "-i", str(audio), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
         "-c:a", "aac", "-b:a", "192k", "-shortest", str(root / clean_name)])
    ass = tmp / "captions.ass"; make_ass(words, plan, total, ass)
    ass_esc = ass.as_posix().replace(":", chr(92) + ":")
    if plan.get("fontsdir"):
        fdir_esc = (root / plan["fontsdir"]).resolve().as_posix().replace(":", chr(92) + ":")
        vf = f"subtitles='{ass_esc}':fontsdir='{fdir_esc}'"
    else:
        vf = f"subtitles='{ass_esc}'"
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(clean_v), "-i", str(audio)]
    if plan.get("cta"):
        c = plan["cta"]; a, b = c["start"], min(c["end"], total)
        cw, ch, y = make_cta_frames(c.get("text", "FOLLOW"), b - a, tmp / "cta", c.get("y", 0.40))
        cmd += ["-framerate", str(FPS), "-i", str(tmp / "cta" / "f%04d.png")]
        # transparent lead-in instead of a timestamp offset: with a 60 s setpts offset ffmpeg showed the
        # sticker's last frame (FOLLOWING) from the start, so the pop + pointer + click never played
        fc = (f"[0:v]{vf}[c];[2:v]format=rgba,tpad=start_duration={a:.3f}:color=black@0.0[p];"
              f"[c][p]overlay=x=0:y={y}:eof_action=pass:format=auto[v]")
        cmd += ["-filter_complex", fc, "-map", "[v]", "-map", "1:a"]
    else:
        cmd += ["-vf", vf, "-map", "0:v", "-map", "1:a"]
    cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-t", f"{total:.3f}", str(root / out_name)]
    run(cmd)
    print("ok ->", root / out_name)
    if "--keep" not in sys.argv:
        for p in list(tmp.glob("shot_*.mp4")) + list(tmp.glob("shot_*.json")): p.unlink()


if __name__ == "__main__":
    main()
