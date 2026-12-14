"""Gemini as eyes: list the usable moments of each source video, with the subject's bounding box.

For every src/<id>.mp4 -> src/<id>.moments.json:
  [{start, end, what, animal, wow_score 1-10, boxes: [{t, x0, y0, x1, y1}] (normalised, at start/middle/end),
    has_watermark, has_text, text_region, shot_type}]
Long videos are analysed at 1 fps, shorts at 2 fps. Uses GEMINI_API_KEY (gemini-3.8 -> 3.7 -> 3.6 -> 3.5 flash; each has its own free quota).
Usage: python find_moments.py <video_dir> "<topic: what animal / what we need>" [ids...]
"""
import json, os, subprocess, sys, time
from pathlib import Path
from google import genai
from google.genai import types

MODELS = ["gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.6-flash", "gemini-3.5-flash"]   # free tier: each model has its own daily quota
PROMPT = """You are the footage researcher for a TikTok animal-facts video about: {topic}.
Watch this source video (duration {dur:.1f} s). List EVERY usable shot segment (2-8 s each) that shows an animal clearly.
Skip segments with a person talking to camera, title cards, black frames, heavy graphics.
Return ONLY a JSON list, each item:
{{"start": s, "end": s, "what": short description of the action, "animal": e.g. "golden tiger" / "orange tiger" / "white tiger",
 "shot_type": "close-up" | "medium" | "wide", "wow_score": 1-10 (how striking for a scroller),
 "boxes": [{{"t": s, "x0": 0-1, "y0": 0-1, "x1": 0-1, "y1": 0-1}}] bounding box of the MAIN animal at the segment start, middle and end
   (normalised to the full frame, x to the right, y down),
 "has_watermark": bool, "has_text": bool, "text_region": "top" | "bottom" | "corner" | "none"}}
Timestamps must be exact seconds of THIS video."""


def dur_of(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                                capture_output=True, text=True).stdout)


def main():
    vd, topic, ids = Path(sys.argv[1]), sys.argv[2], sys.argv[3:]
    c = genai.Client(api_key=os.environ["GEMINI_API_KEY"], http_options=types.HttpOptions(api_version="v1beta"))
    vids = [vd / f"{i}.mp4" for i in ids] if ids else sorted(vd.glob("*.mp4"))
    for p in vids:
        out = p.with_suffix(".moments.json")
        if out.exists(): print("skip", p.name); continue
        d = dur_of(p)
        f = c.files.upload(file=str(p))
        while f.state.name == "PROCESSING": time.sleep(4); f = c.files.get(name=f.name)
        fps = 1 if d > 180 else 2
        for attempt in range(6):
            try:
                r = c.models.generate_content(model=MODELS[min(attempt, len(MODELS) - 1)], contents=types.Content(parts=[
                    types.Part(file_data=types.FileData(file_uri=f.uri, mime_type=f.mime_type), video_metadata=types.VideoMetadata(fps=fps)),
                    types.Part(text=PROMPT.format(topic=topic, dur=d))]),
                    config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.2, max_output_tokens=32768))
                m = json.loads(r.text); break
            except Exception as e:
                print("  retry", attempt + 1, str(e)[:100]); time.sleep(15)
        else:
            print("FAILED", p.name); continue
        out.write_text(json.dumps(m, indent=1))
        print(f"{p.name}: {len(m)} moments, wow>=6: {sum(1 for x in m if x.get('wow_score', 0) >= 6)}")
        try: c.files.delete(name=f.name)
        except Exception: pass


if __name__ == "__main__":
    main()
