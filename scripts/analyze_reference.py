"""Analiza los videos de research/snugbarn/videos/*.mp4.

1) ffmpeg: cortes de escena exactos y silencios (dead air) -> mediciones objetivas.
2) Gemini (video + audio a 5 fps): desglose segundo a segundo del gancho, guion,
   ritmo, edicion, sonido y por que retiene.
Salida: analysis/<id>.json  y  analysis/<id>.md
Variables: WORK_DIR (carpeta con videos/ y analysis/, por defecto la actual),
STATS_TSV (tabla de metricas opcional), GEMINI_MODEL.
Uso:  python analyze_reference.py            (todos los mp4 sin analizar)
      python analyze.py <id> ...   (solo esos)
"""
import json, os, re, subprocess, sys, time
from pathlib import Path
from google import genai
from google.genai import types

ROOT = Path(os.environ.get("WORK_DIR", Path.cwd()))
VID = ROOT / "videos"
OUT = ROOT / "analysis"
OUT.mkdir(exist_ok=True)
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.1-pro-preview")
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"],
                      http_options=types.HttpOptions(api_version="v1beta"))

stats = {}
_tsv = Path(os.environ.get("STATS_TSV", ROOT / "stats_96_videos.tsv"))
for line in (_tsv.read_text(encoding="utf-8").splitlines()[1:] if _tsv.exists() else []):
    a = line.split("\t")
    stats[a[0]] = dict(created=a[1], dur=int(a[2]), views=int(a[3]), likes=int(a[4]),
                       comments=int(a[5]), shares=int(a[6]), saves=int(a[7]), caption=a[8])


def ffmpeg_metrics(path):
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                "-of", "csv=p=0", str(path)], capture_output=True, text=True).stdout)
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-filter:v",
                        "select='gt(scene,0.30)',showinfo", "-an", "-f", "null", "-"],
                       capture_output=True, text=True)
    cuts = [round(float(x), 2) for x in re.findall(r"pts_time:([\d.]+)", r.stderr)]
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af",
                        "silencedetect=noise=-35dB:d=0.35", "-vn", "-f", "null", "-"],
                       capture_output=True, text=True)
    st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    sil = [(round(s, 2), round(e, 2)) for s, e in zip(st, en + [dur] * (len(st) - len(en)))]
    shots = [0.0] + cuts + [dur]
    lens = [round(b - a, 2) for a, b in zip(shots, shots[1:])]
    return dict(duration=round(dur, 2), cut_times=cuts, n_shots=len(lens),
                avg_shot_len=round(dur / len(lens), 2), shot_lengths=lens,
                silences=sil, dead_air_total=round(sum(e - s for s, e in sil), 2))


PROMPT = """You are a senior short-form video strategist (TikTok, US audience) and a film editor.
Watch AND listen to this whole TikTok video from the animal-facts channel @snugbarn.
Performance: {views:,} views, {likes:,} likes, {shares:,} shares, {saves:,} saves, {comments:,} comments.
Caption: "{caption}"
Objective measurements from ffmpeg (trust these for timing): {ff}

Return ONLY valid JSON with these keys:
- "hook": {{"first_frame": what is on screen at 0.0s, "first_words": exact first spoken line,
   "on_screen_text": text overlay in the first 2s, "hook_type": curiosity gap / visual shock / cute / question / etc,
   "why_it_stops_the_scroll": one paragraph}}
- "transcript": list of {{"t": start second, "text": spoken line}} (full voiceover, verbatim)
- "timeline": list of {{"start": s, "end": s, "visual": what we see (clip source type: real footage / stock / AI / zoo cam),
   "camera": framing/motion, "edit": cut/zoom/speed ramp/transition, "text_overlay": captions style and words,
   "audio": voice/music/sfx at that moment, "retention_purpose": why this beat exists}}  (one row per shot)
- "voice": {{"type": human / AI TTS, "gender_age", "accent", "pace_wpm": estimate, "tone", "energy_changes"}}
- "music": {{"present": bool, "style", "volume_vs_voice", "changes"}}
- "sfx": list of sound effects heard with timestamps (empty list if none)
- "captions_style": font, color, position, words per screen, animation, highlights
- "script_structure": the beats (hook / setup / fact 1 / fact 2 / twist / payoff / loop / CTA) with seconds
- "loop_or_ending": how the video ends and whether it loops back
- "weak_points": list of concrete problems with timestamps (dead air, slow shots, repeated footage, low-res, weak beats)
- "why_it_performed": paragraph linking content choices to the metrics above
- "improve_for_us_audience": list of specific upgrades (SFX at exact seconds, cut tighter where, better hook line, etc.)
- "replication_template": a reusable shot-by-shot recipe for a NEW original video in this format
"""


def analyze(vid):
    path = VID / f"{vid}.mp4"
    out_json = OUT / f"{vid}.json"
    if out_json.exists():
        print("skip", vid); return
    ff = ffmpeg_metrics(path)
    meta = stats.get(vid, dict(views=0, likes=0, shares=0, saves=0, comments=0, caption=""))
    print(f"{vid}: {ff['n_shots']} planos, plano medio {ff['avg_shot_len']}s, silencio {ff['dead_air_total']}s")
    f = client.files.upload(file=str(path))
    while f.state.name == "PROCESSING":
        time.sleep(3); f = client.files.get(name=f.name)
    for attempt in range(6):
        try:
            model = MODEL if attempt < 2 else "gemini-3.5-flash-lite"
            resp = _gen(f, ff, meta, model)
            parsed = json.loads(resp.text); break
        except Exception as e:
            if attempt == 5 or not any(c in str(e) for c in ("503", "429", "500", "UNAVAILABLE", "delimiter", "Expecting", "Unterminated")):
                raise
            print("  reintento", attempt + 1, str(e)[:60]); time.sleep(20)
    data = {"id": vid, "stats": meta, "ffmpeg": ff, "model": model, "gemini": parsed[0] if isinstance(parsed, list) else parsed}
    out_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    client.files.delete(name=f.name)
    print("  ok ->", out_json.name)


def _gen(f, ff, meta, model):
    return client.models.generate_content(
        model=model,
        contents=types.Content(parts=[
            types.Part(file_data=types.FileData(file_uri=f.uri, mime_type=f.mime_type),
                       video_metadata=types.VideoMetadata(fps=5)),
            types.Part(text=PROMPT.format(ff=json.dumps(ff), **meta)),
        ]),
        config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.2,
                                           max_output_tokens=32768),
    )


if __name__ == "__main__":
    ids = sys.argv[1:] or sorted(p.stem for p in VID.glob("*.mp4"))
    for v in ids:
        try:
            analyze(v)
        except Exception as e:
            print("ERROR", v, e)
