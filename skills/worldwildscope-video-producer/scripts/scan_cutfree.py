"""Scan 4K/HD source clips for cut-free intervals and verify 9:16 crop motion.

Subcommands:
  spans : Map all internal scene-cut-free intervals (start, end, length) for a file or folder.
  check : Verify a candidate segment (--in, --dur, --cx) has zero internal cuts and enough vertical crop motion (>= 8.5).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np


def _probe_duration(video_path: Path) -> float:
    """Return media duration in seconds via ffprobe."""
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(video_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 or not res.stdout.strip():
        raise RuntimeError(f"ffprobe failed on {video_path}: {res.stderr.strip()}")
    return float(res.stdout.strip())


def find_cutfree_spans(video_path: Path, min_len: float = 3.0, threshold: float = 0.22) -> list[list[float]]:
    """Return [[start, end, length], ...] cut-free intervals inside a video."""
    dur = _probe_duration(video_path)
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-i",
        str(video_path),
        "-an",
        "-vf",
        f"fps=10,scale=320:180,select='gt(scene,{threshold})',showinfo",
        "-f",
        "null",
        "-",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 and "pts_time:" not in res.stderr and "Duration:" not in res.stderr:
        raise RuntimeError(f"ffmpeg scan failed on {video_path}: {res.stderr[-400:]}")
    cuts = [0.0]
    cuts.extend(round(float(m.group(1)), 2) for m in re.finditer(r"pts_time:([\d\.]+)", res.stderr))
    cuts.append(round(dur, 2))

    margin = 0.15
    spans: list[list[float]] = []
    for a, b in zip(cuts, cuts[1:]):
        if b - a >= min_len:
            s0 = round(a + margin, 2)
            s1 = round(b - margin, 2)
            if s1 > s0:
                spans.append([s0, s1, round(s1 - s0, 2)])
    return spans


def check_segment(
    video_path: Path,
    start_s: float,
    dur_s: float,
    cx: float,
    threshold: float = 0.20,
    sheet_path: Path | None = None,
) -> dict:
    """Check one candidate segment for internal scene jumps and 9:16 crop motion."""
    x_frac = max(0.0, min(1.0 - (9 / 16) ** 2, cx - 0.5 * (9 / 16) ** 2))
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-ss",
        f"{start_s:.3f}",
        "-t",
        f"{dur_s:.3f}",
        "-i",
        str(video_path),
        "-an",
        "-vf",
        f"crop=ih*9/16:ih:{x_frac:.4f}*iw:0,scale=180:320,fps=10,select='gt(scene,{threshold})',showinfo",
        "-f",
        "null",
        "-",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    cut_offsets = [round(float(m.group(1)), 2) for m in re.finditer(r"pts_time:([\d\.]+)", res.stderr)]

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video: {video_path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    crop_w = int(height * 9 / 16)
    x0 = max(0, min(width - crop_w, int(cx * width - crop_w / 2)))

    prev_gray = None
    diffs: list[float] = []
    preview_frames: list[np.ndarray] = []
    steps = np.arange(0.15, max(0.3, dur_s - 0.1), 0.45)

    for idx, dt in enumerate(steps):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int((start_s + dt) * fps))
        ok, frame = cap.read()
        if not ok:
            continue
        crop = frame[:, x0 : x0 + crop_w]
        gray = cv2.resize(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY), (90, 160))
        if prev_gray is not None:
            diffs.append(float(np.mean(np.abs(gray.astype(float) - prev_gray.astype(float)))))
        prev_gray = gray
        if sheet_path is not None and idx in (0, len(steps) // 2, len(steps) - 1):
            thumb = cv2.resize(crop, (270, 480))
            cv2.putText(thumb, f"@{start_s:.1f}+{dt:.1f}s", (8, 464), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
            preview_frames.append(thumb)
    cap.release()

    crop_mv = round(float(np.mean(diffs)) if diffs else 0.0, 2)
    if sheet_path is not None and preview_frames:
        sheet_path.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(sheet_path), np.hstack(preview_frames))

    return {
        "video": str(video_path),
        "in": start_s,
        "dur": dur_s,
        "cx": cx,
        "has_cut": bool(cut_offsets),
        "cut_offsets": cut_offsets,
        "crop_mv": crop_mv,
        "pass_motion": crop_mv >= 8.5,
        "sheet": str(sheet_path) if sheet_path else None,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Find cut-free intervals and verify 9:16 crop motion.")
    sub = ap.add_subparsers(dest="command", required=True)

    sp = sub.add_parser("spans", help="Extract cut-free timestamp intervals from video(s)")
    sp.add_argument("target", help="Video file or directory containing .mp4 files")
    sp.add_argument("--output", required=True, help="Output JSON file path")
    sp.add_argument("--min-len", type=float, default=3.0, help="Minimum interval length in seconds (default: 3.0)")
    sp.add_argument("--threshold", type=float, default=0.22, help="ffmpeg scene change threshold (default: 0.22)")

    ck = sub.add_parser("check", help="Check a candidate shot window and cropped vertical motion")
    ck.add_argument("video", help="Source video path")
    ck.add_argument("--in", dest="start_s", type=float, required=True, help="Start timestamp in source video (s)")
    ck.add_argument("--dur", type=float, required=True, help="Segment duration (s)")
    ck.add_argument("--cx", type=float, required=True, help="Normalized subject horizontal center (0..1)")
    ck.add_argument("--threshold", type=float, default=0.20, help="ffmpeg cropped scene threshold (default: 0.20)")
    ck.add_argument("--output", help="Optional JSON output path")
    ck.add_argument("--sheet", help="Optional 3-frame contact sheet output (.jpg)")

    args = ap.parse_args()

    try:
        if args.command == "spans":
            target = Path(args.target)
            videos = [target] if target.is_file() else sorted(target.glob("*.mp4"))
            if not videos:
                print(f"No .mp4 files found at {target}", file=sys.stderr)
                return 1
            data = {v.name: find_cutfree_spans(v, min_len=args.min_len, threshold=args.threshold) for v in videos}
            out_path = Path(args.output)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            with out_path.open("w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            print(f"Scanned {len(videos)} file(s). Spans written to: {out_path}")
            return 0

        res = check_segment(
            Path(args.video),
            start_s=args.start_s,
            dur_s=args.dur,
            cx=args.cx,
            threshold=args.threshold,
            sheet_path=Path(args.sheet) if args.sheet else None,
        )
        if args.output:
            out_path = Path(args.output)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            with out_path.open("w", encoding="utf-8") as f:
                json.dump(res, f, indent=2)
        print(
            f"cut={res['has_cut']} offsets={res['cut_offsets']} "
            f"crop_mv={res['crop_mv']} pass_motion={res['pass_motion']}"
        )
        return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
