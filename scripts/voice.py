"""Voiceover for an animal-facts short: ElevenLabs TTS -> word alignment -> dead-air trim -> tempo fit.

Engines (never Gemini TTS: the user ruled it out on 2026-12-06)
  eleven : ElevenLabs REST with the user's MAIN key (ELEVENLABS_API_KEY in the env or in ~/RobloxStories/.env).
           Plain text, eleven_multilingual_v2 (v3 + audio tags sounded slow, the user rejected it).
  file   : a take made elsewhere (e.g. the ElevenLabs creative MCP when its account has credits): --file take.mp3
Then: faster-whisper word timestamps, natural pauses rebuilt from the script punctuation (0.38 s after a sentence,
0.28 s after a comma, <= 0.12 s inside a phrase: the user found zero-pause speech rushed and robotic), tempo 1.0-1.12
(never slower) only if the speech runs past 62 s; total video 61-66 s.

Output in <workdir>: voice_raw.wav (the paid take, reused on reruns), voice.wav (48 kHz mono),
words.json [{w, s, e}], sentences.json [{text, s, e}] (one script line = one sentence = one shot)
Usage:
  python voice.py <workdir> script.txt                                      (Laura, eleven_multilingual_v2)
  python voice.py <workdir> script.txt --engine file --file take.mp3
"""
import argparse, json, os, re, subprocess, sys, urllib.error, urllib.request, wave
from pathlib import Path
import numpy as np
from scipy.signal import resample_poly

SR = 48000
VOICE_ID = "TX3LPaxmHKxFdv7VOQHJ"   # Liam - Energetic, Social Media Creator (the @zoraida voice), chosen by the user 2026-12-06
TEMPO = 1.04                        # @zoraida reads ~4 % faster than the raw ElevenLabs take (measured on the same line)
# previous voice: Laura GZ4PpFJV8ikEGUtBrjK7 (first test video)
ENV_FILES = [Path(__file__).resolve().parents[1] / ".env", Path.home() / "RobloxStories" / ".env"]


def eleven_key():
    k = os.environ.get("ELEVENLABS_API_KEY")
    for f in ENV_FILES:
        if k: break
        if f.exists():
            m = re.search(r"^ELEVENLABS_API_KEY=(\S+)", f.read_text(encoding="utf-8"), re.M)
            k = m.group(1) if m else None
    if not k: sys.exit("No ELEVENLABS_API_KEY (env or ~/RobloxStories/.env)")
    return k


def eleven_tts(text, voice_id, model):
    body = json.dumps(dict(text=text, model_id=model,
                           voice_settings=dict(stability=0.42, similarity_boost=0.8, style=0.45, use_speaker_boost=True))).encode()
    req = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}?output_format=mp3_44100_128",
                                 data=body, headers={"xi-api-key": eleven_key(), "Content-Type": "application/json"})
    try:
        mp3 = urllib.request.urlopen(req, timeout=300).read()
    except urllib.error.HTTPError as e:
        sys.exit(f"ElevenLabs {e.code}: {e.read()[:400]!r}")
    tmp = Path(os.environ.get("TEMP", ".")) / "eleven_take.mp3"; tmp.write_bytes(mp3)
    x = load_file(tmp); print(f"  ElevenLabs {model} {voice_id}: {len(x) / SR:.1f}s raw"); return x


def write_wav(path, x):
    w = wave.open(str(path), "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes()); w.close()


def load_file(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def words_of(x):
    from faster_whisper import WhisperModel
    m = WhisperModel("small.en", device="cpu", compute_type="int8")
    # pass a 16 kHz array: this faster-whisper/av combo cannot open files itself
    segs, _ = m.transcribe(resample_poly(x, 1, 3).astype(np.float32), word_timestamps=True, language="en")
    return [dict(w=w.word.strip(), s=w.start, e=w.end) for s in segs for w in s.words]


SENT_GAP, COMMA_GAP = 0.38, 0.28   # measured on @zoraida.herrera40 (2026-12-06): a breath between sentences sounds human


QUIET_DB = -45      # an ElevenLabs gap sits near -85 dB, consonants (f, s, t) stay above -40: below -45 is real silence


def frame_db(x, step=0.01):
    n = int(step * SR); k = len(x) // n
    return 20 * np.log10(np.sqrt((x[:k * n].reshape(k, n) ** 2).mean(1)) + 1e-9)


def quiet_span(x, t0, t1, min_len=0.04, floor=QUIET_DB):
    """longest run of real silence (10 ms frames below floor) inside [t0, t1] -> (start, end) in s, or None.
    Every cut goes here, never on whisper's times: whisper put 'Fans' 0.26 s late (the F was chopped),
    ended 'population' and 'staring' early (scraps of them came back after the new CTA)."""
    t0, t1 = max(0.0, t0), min(len(x) / SR, t1)
    if t1 - t0 < min_len: return None
    db = frame_db(x[int(t0 * SR):int(t1 * SR)])
    best, run = None, None
    for i, q in enumerate(list(db < floor) + [False]):
        if q and run is None: run = i
        if not q and run is not None:
            if best is None or i - run > best[1] - best[0]: best = (run, i)
            run = None
    if best is None or (best[1] - best[0]) * 0.01 < min_len: return None
    return t0 + best[0] * 0.01, t0 + best[1] * 0.01


def gap_between(x, a, b, min_len=0.08):
    """the real silence strictly between word end a and next word start b (min 80 ms avoids slicing inside /p/ /t/ /k/ stop closures)"""
    if b - a < 0.04:
        return None
    return quiet_span(x, max(0.0, a - 0.03), b + 0.05, min_len)


def tail_end(x, t):
    """where the voice really stops after the last word (whisper says t): start of the first long silence"""
    q = quiet_span(x, t - 0.1, t + 0.8, min_len=0.15)
    return min(len(x) / SR, (q[0] if q else t + 0.3) + 0.06)


KEEP = 0.06   # natural silence kept on each side of a splice


def squeeze_gaps(x, words, max_gap, sent_gap=SENT_GAP, comma_gap=COMMA_GAP):
    """shape the silences between words: after . ? ! exactly sent_gap, after , ; : exactly comma_gap,
    inside a phrase at most max_gap. Cuts only inside real silence found in the waveform (quiet_span), so no
    word loses its first or last sound; where words run together there is no cut. 8 ms fades at each splice."""
    pieces, last, sil = [], 0.0, []
    for i in range(len(words) - 1):
        a, b = words[i]["e"], words[i + 1]["s"]
        end = words[i]["w"][-1:]
        want = sent_gap if end in ".?!" else comma_gap if end in ",;:" else None
        if want is None and b - a <= max_gap: continue
        q = gap_between(x, a, b)
        if q is None: continue                                   # no real silence: leave the join untouched
        q0, q1 = q
        if want is not None:
            pieces.append((last, q0 + KEEP)); sil.append(max(0.0, want - 2 * KEEP)); last = q1 - KEEP
        elif q1 - q0 > max_gap:
            pieces.append((last, q0 + max_gap / 2)); sil.append(0.0); last = q1 - max_gap / 2
    pieces.append((last, tail_end(x, words[-1]["e"]))); sil.append(0.0)   # nothing after the last word
    f, out = int(0.025 * SR), []
    ramp_in = 0.5 - 0.5 * np.cos(np.pi * np.linspace(0, 1, f, dtype=np.float32))
    ramp_out = ramp_in[::-1]
    for idx, ((s0, s1), z) in enumerate(zip(pieces, sil)):
        if s1 <= s0 + 0.01:
            continue
        y = x[int(s0 * SR):int(s1 * SR)].copy()
        if len(y) > 2 * f:
            if idx > 0: y[:f] *= ramp_in
            y[-f:] *= ramp_out
        out += [y, np.zeros(int(z * SR), np.float32)]
    return np.concatenate(out)


def squeeze_gaps_flat(x, words, max_gap):
    """old behaviour: every silence cut to max_gap (sounded rushed and robotic on the first video)"""
    pieces, last = [], 0.0
    for i in range(len(words) - 1):
        a, b = words[i]["e"], words[i + 1]["s"]
        if b - a > max_gap:
            pieces.append((last, a + max_gap / 2)); last = b - max_gap / 2
    pieces.append((last, len(x) / SR))
    f, out = int(0.008 * SR), []
    for s0, s1 in pieces:
        y = x[int(s0 * SR):int(s1 * SR)].copy()
        if len(y) > 2 * f: y[:f] *= np.linspace(0, 1, f); y[-f:] *= np.linspace(1, 0, f)
        out.append(y)
    return np.concatenate(out)


def drop_phrases(x, words, phrases):
    """remove whole phrases from a take (to shorten without paying for a new one); returns new audio.
    Both cuts sit in real silence; a phrase at the very end is cut through to the end of the take."""
    toks = [norm(w["w"]) for w in words]
    cuts = []
    for ph in phrases:
        pt = [norm(t) for t in ph.split() if norm(t)]
        for i in range(len(toks) - len(pt) + 1):
            if toks[i:i + len(pt)] == pt:
                j = i + len(pt) - 1
                qa = gap_between(x, words[i - 1]["e"], words[i]["s"]) if i > 0 else (0.0, 0.0)
                a = (qa[0] + qa[1]) / 2 if qa else words[i]["s"] - 0.04
                if j + 1 >= len(words): b = len(x) / SR
                else:
                    qb = gap_between(x, words[j]["e"], words[j + 1]["s"])
                    b = (qb[0] + qb[1]) / 2 if qb else words[j]["e"] + 0.04
                cuts.append((a, b)); print(f"  drop '{ph}' {a:.2f}-{b:.2f}"); break
        else:
            print(f"  WARN phrase not found: {ph}")
    keep, last = [], 0.0
    for a, b in sorted(cuts): keep.append(x[int(last * SR):int(a * SR)]); last = b
    keep.append(x[int(last * SR):])
    return np.concatenate(keep)


def find_span(words, phrase):
    toks, pt = [norm(w["w"]) for w in words], [norm(t) for t in phrase.split() if norm(t)]
    for i in range(len(toks) - len(pt) + 1):
        if toks[i:i + len(pt)] == pt: return i, i + len(pt) - 1
    sys.exit(f"phrase not found in take: {phrase}")


def speech_end(x, t, floor_db=-42, hold=0.08, max_extra=0.7):
    """whisper ends words early ('population' -> 'populate'): walk on from t until the voice really stops
    (hold s below floor_db), so a splice never clips the last syllable"""
    step = int(0.01 * SR); i = int(t * SR); quiet = 0; limit = min(len(x), int((t + max_extra) * SR))
    while i < limit:
        seg = x[i:i + step]
        quiet = quiet + 1 if 20 * np.log10(np.sqrt((seg ** 2).mean()) + 1e-9) < floor_db else 0
        if quiet * 0.01 >= hold: return i / SR - hold + 0.04
        i += step
    return limit / SR


def insert_lines(x, words, extra_x, extra_words, inserts):
    """splice sentences from a second take (same voice/model) into the main take.
    inserts: list of 'AFTER PHRASE=>SENTENCE TO INSERT'. Cuts happen in the real silence after the anchor phrase;
    the inserted piece runs from the silence before its first word to the silence after its last one."""
    plan = []
    for spec in inserts:
        after, sent = [t.strip() for t in spec.split("=>")]
        _, j = find_span(words, after)
        if j + 1 < len(words):
            q = gap_between(x, words[j]["e"], words[j + 1]["s"]); cut = (q[0] + q[1]) / 2 if q else words[j]["e"] + 0.05
        else:
            cut = tail_end(x, words[j]["e"])
        a, b = find_span(extra_words, sent)
        qa = gap_between(extra_x, extra_words[a - 1]["e"], extra_words[a]["s"]) if a > 0 else None
        s0 = qa[1] - KEEP if qa else max(0.0, extra_words[a]["s"] - 0.08)
        if b + 1 < len(extra_words):
            qb = gap_between(extra_x, extra_words[b]["e"], extra_words[b + 1]["s"]); s1 = qb[0] + KEEP if qb else extra_words[b]["e"] + 0.05
        else:
            s1 = tail_end(extra_x, extra_words[b]["e"])
        seg = extra_x[int(s0 * SR):int(s1 * SR)].copy()
        f = int(0.008 * SR); seg[:f] *= np.linspace(0, 1, f); seg[-f:] *= np.linspace(1, 0, f)
        plan.append((cut, seg)); print(f"  insert after '{after}' @ {cut:.2f}s: '{sent}' ({len(seg) / SR:.2f}s)")
    out, last = [], 0.0
    gap = np.zeros(int(0.12 * SR), np.float32)
    for cut, seg in sorted(plan, key=lambda p: p[0]):
        out += [x[int(last * SR):int(cut * SR)], gap, seg, gap]; last = cut
    rest = x[int(last * SR):]
    # after the last word of the take only silence may follow (scraps of a dropped ending sounded robotic)
    out.append(rest if words[-1]["e"] > last + 0.05 else np.zeros(0, np.float32))
    return np.concatenate(out)


def tempo(x, factor):
    if abs(factor - 1) < 0.005: return x
    raw = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                          "-af", f"atempo={factor:.4f}", "-f", "f32le", "-"], input=x.tobytes(), capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def apply_preset(x, factor, preset):
    """Apply optional voice mastering preset (e.g. fenrir_1b Hz EQ + +2.5% pitch + gentle compression)."""
    if preset == "default":
        return tempo(x, factor)
    if preset == "fenrir_1b":
        net_tempo = factor / 1.025
        af = (
            "highpass=f=85,"
            "equalizer=f=160:width_type=o:width=1.2:g=2.2,"
            "equalizer=f=420:width_type=o:width=1.2:g=-2.4,"
            "equalizer=f=3400:width_type=o:width=1.4:g=3.0,"
            "highshelf=f=9500:g=2.2,"
            "acompressor=threshold=-18dB:ratio=2.0:attack=6:release=90:makeup=1.5,"
            f"asetrate={SR}*1.025,aresample={SR},"
            f"atempo={net_tempo:.4f}"
        )
        raw = subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
             "-af", af, "-f", "f32le", "-"],
            input=x.tobytes(), capture_output=True, check=True
        ).stdout
        return np.frombuffer(raw, np.float32).copy()
    raise ValueError(f"Unknown preset: {preset}")


def norm(w): return re.sub(r"[^a-z0-9]", "", w.lower())


def snap_to_script(words, text):
    """captions must show the script's spelling, not whisper's guesses ('Casaranga' -> 'Kaziranga'):
    align heard words to script words (difflib) and copy the script text onto them, keeping the timings"""
    import difflib
    sw = text.split()
    sm = difflib.SequenceMatcher(None, [norm(w["w"]) for w in words], [norm(t) for t in sw], autojunk=False)
    out = [dict(w) for w in words]
    for op, a0, a1, b0, b1 in sm.get_opcodes():
        if op == "replace" and a1 - a0 == b1 - b0:
            for k in range(a1 - a0): out[a0 + k]["w"] = sw[b0 + k]
        elif op == "replace" and a1 - a0 == 1:     # one heard token for several script words: keep timing, join text
            out[a0]["w"] = " ".join(sw[b0:b1])
        elif op == "replace":                      # several heard tokens for fewer script words
            # 'full' + '-size' -> 'full-size': the merged word must END where the last heard token ends, or the
            # gap code sees silence where '-size' is and cuts it (the tiger video's garbled 'full-size Bengal')
            n_sc, n_h = b1 - b0, a1 - a0
            for k in range(n_sc):
                h0 = a0 + k * n_h // n_sc; h1 = a0 + (k + 1) * n_h // n_sc - 1
                out[h0]["w"] = sw[b0 + k]; out[h0]["e"] = words[h1]["e"]
                for h in range(h0 + 1, h1 + 1): out[h]["w"] = ""
    return [w for w in out if w["w"]]


def sentences_of(lines, words):
    """map each script line onto the aligned words; tolerant to whisper splitting/merging a token ('2020', 'full-size')"""
    out, k = [], 0
    for li, line in enumerate(lines):
        if k >= len(words): break
        last_tok, n, start = norm(line.split()[-1]), len(line.split()), k
        cand = [j for j in range(max(start, start + n - 3), min(len(words), start + n + 3)) if norm(words[j]["w"]) == last_tok]
        end = cand[0] if cand else min(len(words) - 1, start + n - 1)
        if li == len(lines) - 1: end = len(words) - 1
        out.append(dict(text=line, s=round(words[start]["s"], 3), e=round(words[end]["e"], 3))); k = end + 1
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("workdir"); ap.add_argument("script")
    ap.add_argument("--engine", default="eleven", choices=["eleven", "file"])
    ap.add_argument("--voice", default=VOICE_ID); ap.add_argument("--model", default="eleven_multilingual_v2", help="v2 = fluid pace; v3 read ~30 %% slower with long pauses")
    ap.add_argument("--tagged", help="same script with v3 audio tags, sent to TTS"); ap.add_argument("--file")
    ap.add_argument("--max-gap", type=float, default=0.12, help="longest silence inside a phrase")
    ap.add_argument("--sent-gap", type=float, default=SENT_GAP, help="pause after . ? ! (s)")
    ap.add_argument("--comma-gap", type=float, default=COMMA_GAP, help="pause after , ; : (s)")
    ap.add_argument("--target", type=float, default=0, help="speech length in s (0 = auto: fit into 56-58.5 s)")
    ap.add_argument("--max-tempo", type=float, default=1.12)
    ap.add_argument("--tempo", type=float, default=TEMPO, help="fixed tempo (Liam/@zoraida style = 1.04); overrides --target")
    ap.add_argument("--preset", default="default", choices=["default", "fenrir_1b"], help="voice mastering preset (default or fenrir_1b)")
    ap.add_argument("--insert-take", help="second take (same voice and model) holding extra sentences")
    ap.add_argument("--insert", action="append", default=[], help="'AFTER PHRASE=>NEW SENTENCE' (repeatable); add it to script.txt too")
    ap.add_argument("--drop", action="append", default=[], help="phrase to cut out of the take (repeatable); also delete it from script.txt")
    o = ap.parse_args()
    wd = Path(o.workdir); wd.mkdir(parents=True, exist_ok=True)
    lines = [l.strip() for l in Path(o.script).read_text(encoding="utf-8").splitlines() if l.strip()]
    text = " ".join(lines)
    raw_path = wd / "voice_raw.wav"
    if o.engine == "file": x = load_file(o.file); write_wav(raw_path, x)
    elif raw_path.exists(): x = load_file(raw_path); print("  reuse voice_raw.wav (delete it to pay for a new take)")
    else:
        tts_text = " ".join(Path(o.tagged).read_text(encoding="utf-8").split()) if o.tagged else text
        x = eleven_tts(tts_text, o.voice, o.model); write_wav(raw_path, x)
    w = words_of(x)
    if o.drop:
        x = drop_phrases(x, w, o.drop); w = words_of(x)
    if o.insert:
        ex = load_file(o.insert_take)
        x = insert_lines(x, w, ex, words_of(ex), o.insert); w = words_of(x)
    print(f"  raw {len(x) / SR:.2f}s, {len(w)} words heard / {len(text.split())} in script")
    x = squeeze_gaps(x, snap_to_script(w, text), o.max_gap, o.sent_gap, o.comma_gap)
    d = len(x) / SR
    target = o.target or min(max(d, 56.0), 62.0)
    # never slow the voice down (the user wants a fluid, natural pace): too short = add a line, not stretch it
    f = o.tempo or min(o.max_tempo, max(1.0, d / target))
    if d < 56.0: print(f"  WARNING speech is {d:.1f}s after trimming: add ~{(57.5 - d) * 3:.0f} words (--insert) to reach 61-63 s total")
    x = apply_preset(x, f, o.preset)
    print(f"  squeezed {d:.2f}s -> tempo x{f:.3f} ({o.preset}) -> {len(x) / SR:.2f}s")
    w = snap_to_script(words_of(x), text)
    x = x / max(1e-6, np.abs(x).max()) * 0.89
    _db = frame_db(x)
    for _i in range(1, len(_db)):
        if _db[_i - 1] < -70 and _db[_i] > -30:
            _n = int(0.018 * SR); _s = _i * (SR // 100)
            if _s + _n <= len(x):
                x[_s:_s + _n] *= (0.5 - 0.5 * np.cos(np.pi * np.linspace(0, 1, _n, dtype=np.float32)))
    write_wav(wd / "voice.wav", x)
    (wd / "words.json").write_text(json.dumps(w, indent=0))
    st = sentences_of(lines, w)
    (wd / "sentences.json").write_text(json.dumps(st, indent=1))
    if len(w) != len(text.split()):
        print(f"  NOTE heard {len(w)} words, script has {len(text.split())}: check sentences.json "
              "(an extra word at the end = a scrap of a dropped line came back)")
    db = frame_db(x)
    hard = [round(i / 100, 2) for i in range(1, len(db)) if (db[i - 1] > -30 and db[i] < -70) or (db[i - 1] < -70 and db[i] > -30)]
    if hard: print(f"  FAIL hard joins (a word cut mid-sound) at {hard}: listen there and fix before rendering")
    else: print("  splices clean: every cut sits in real silence")
    for s in st: print(f"  {s['s']:6.2f}-{s['e']:6.2f} {s['text']}")


if __name__ == "__main__":
    main()
