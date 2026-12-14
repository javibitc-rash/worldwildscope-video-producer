"""Fill plan.json shot boxes: Gemini finds the subject in 3 frames (start/mid/end) of every shot.

For each shot without "box" (or all with --force) it grabs frames at in, in+dur/2, in+dur (input seek: fast and frame-accurate in ffmpeg >= 2.1; output seek decodes the whole file), sends
them all in ONE Gemini request with the animal to look for, and writes
  "box": [[t_rel, x0, y0, x1, y1], ...]  and  "mode": "crop" | "blur"
"blur" is chosen when the subject is wider than the 9:16 window (it would be cut off), so render.py shows the
whole frame over a blurred copy instead. Uses GEMINI_API_KEY (gemini-3.8 -> 3.7 -> 3.6 -> 3.5 flash).
Usage: python frame_boxes.py <plan.json> "golden tiger" [--force]
"""
import json, os, subprocess, sys, tempfile, time
from pathlib import Path
from google import genai
from google.genai import types


def frame(src, t, out):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(src), "-frames:v", "1",
                    "-vf", "scale=640:-2", "-q:v", "3", str(out)], check=True)
    return out.read_bytes()


def size(src):
    o = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                   "stream=width,height", "-of", "json", str(src)], capture_output=True, text=True).stdout)
    return o["streams"][0]["width"], o["streams"][0]["height"]


def main():
    plan_p = Path(sys.argv[1]); root = plan_p.parent; animal = sys.argv[2]; force = "--force" in sys.argv
    plan = json.loads(plan_p.read_text(encoding="utf-8"))
    shots = plan["shots"]
    words = json.loads((root / plan["words"]).read_text())
    total = words[-1]["e"] + plan.get("tail", 2.5)
    tmp = Path(tempfile.mkdtemp())
    parts, index = [], []
    for i, sh in enumerate(shots):
        if sh.get("box") and not force: continue
        if sh.get("mode") == "full": continue
        end = shots[i + 1]["start"] if i + 1 < len(shots) else total
        dur = (end - sh["start"]) * sh.get("speed", 1.0)
        for k, rel in enumerate((0.05, dur / 2, max(0.1, dur - 0.1))):
            b = frame(root / sh["src"], sh["in"] + rel, tmp / f"{i}_{k}.jpg")
            parts += [types.Part(text=f"IMAGE shot={i} t={rel:.2f}"), types.Part(inline_data=types.Blob(mime_type="image/jpeg", data=b))]
            index.append((i, rel))
    if not index: print("nothing to do"); return
    parts.append(types.Part(text=f"""For EVERY image above, give the bounding box of the main {animal} (the whole visible animal)
AND of its head, normalised 0-1 to the full image (x to the right, y down). If several, box the one nearest the camera.
Return ONLY JSON: [{{"shot": n, "t": t, "found": bool, "x0":, "y0":, "x1":, "y1":, "hx0":, "hx1":,
"watermark_or_text": "where, or none"}}]"""))
    c = genai.Client(api_key=os.environ["GEMINI_API_KEY"], http_options=types.HttpOptions(api_version="v1beta"))
    models = ["gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.6-flash", "gemini-3.5-flash", "gemini-3.5-flash"]
    for attempt in range(len(models)):
        try:
            r = c.models.generate_content(model=models[attempt],
                                          contents=types.Content(parts=parts),
                                          config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.1))
            res = json.loads(r.text); break
        except Exception as e:
            print("  retry", str(e)[:100]); time.sleep(15)
    else:
        sys.exit("Gemini failed")
    by = {}
    for x in res:
        if x.get("found") and all(x.get(k) is not None for k in ("x0", "y0", "x1", "y1")):
            v = [float(x[k]) for k in ("x0", "y0", "x1", "y1")]
            v += [float(x["hx0"]) if x.get("hx0") is not None else v[0], float(x["hx1"]) if x.get("hx1") is not None else v[2]]
            if max(v) > 1.5: v = [q / 640 if j % 2 == 0 or j >= 4 else q / 360 for j, q in enumerate(v)] if max(v) <= 640 else [q / 1000 for q in v]
            by.setdefault(int(x["shot"]), []).append([round(float(x["t"]), 2)] + [round(q, 3) for q in v])
        if x.get("watermark_or_text", "none") not in ("none", "", None): print(f"  shot {x['shot']} t={x['t']}: text/watermark {x['watermark_or_text']}")
    for i, boxes in by.items():
        sh = shots[i]; sw, shh = size(root / sh["src"])
        boxes.sort()
        win = (shh * 9 / 16) / sw                      # 9:16 window width as a fraction of the frame width
        widest = max(b[3] - b[1] for b in boxes)
        # where the 9:16 window goes: centre on the body, but keep the head inside the central 70 % of the window
        out = []
        for t, x0, y0, x1, y1, hx0, hx1 in boxes:
            c = (x0 + x1) / 2
            lo, hi = hx1 - 0.85 * win + 0.0, hx0 + 0.85 * win      # window centre range that keeps the head in the middle 70 %
            lo, hi = hx1 - win / 2 + 0.15 * win - win / 2 + win / 2, hx0 + win / 2 - 0.15 * win
            c = min(max(c, lo), hi) if lo <= hi else (hx0 + hx1) / 2
            out.append([t, round(c - 0.001, 3), y0, round(c + 0.001, 3), y1])   # render.py only uses the box centre
        sh["box"] = out
        sh["box_raw"] = boxes
        if sh.get("mode") not in ("crop!", "blur!"):  # "!" = keep the mode written in the plan
            # blur-fill only for wide group/full-body shots the 9:16 window would butcher; close-ups crop on the head
            sh["mode"] = "blur" if widest > win * 2.2 and min(b[6] - b[5] for b in boxes) < win * 0.6 else "crop"
        print(f"  shot {i:02d} {sh['src']}@{sh['in']}: body {widest:.2f} head {max(b[6] - b[5] for b in boxes):.2f} window {win:.2f} -> {sh['mode']}")
    missing = [i for i in range(len(shots)) if i not in by and not shots[i].get("box") and shots[i].get("mode") != "full"]
    if missing: print("  WARNING animal not found in shots", missing)
    plan_p.write_text(json.dumps(plan, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
