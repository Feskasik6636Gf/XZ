"""Prepare a narration take for the edit, one language at a time.

Chain (in this order):
  1. Fixed gain to -18 LUFS integrated: ONE gain for the whole take, never a per-take loudness normaliser
     (loudnorm pumps the level between phrases).
  2. Pause trimming: silences longer than --cut are shortened to --hold (pauses over 0.7 s keep --hold-long),
     with 4 ms fades on every cut. The head silence is cut so the voice starts ~20 ms in (the frame-0 hit lands
     with it); the tail keeps 0.25 s.
  3. Optional speed-up with ffmpeg `atempo` (WSOLA: same pitch, no artefacts). Never rubberband: it makes the
     voice sound strange. --speed sets the factor; with --text (or --words) and no --speed it is computed so the
     take reaches --wps words per second, never slower than the original and at most --tmax.
  4. Optional word timestamps with faster-whisper -> words_<lang>.json: [{"w": word, "a": start_s, "b": end_s}]
     (used for word-by-word subtitles and for anchoring hits to words).
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from scipy import signal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from loudness import integrated, read_audio, stereo, true_peak, write_wav  # noqa: E402

SR = 48000


def lufs_mono(z):
    return integrated(stereo(z), SR)


def trim_pauses(x, sil_db, cut, hold, hold_long):
    hop = int(0.01 * SR)
    rms = np.sqrt(np.convolve(x ** 2, np.ones(hop * 3) / (hop * 3), mode="same"))[::hop]
    silent = rms < 10 ** (sil_db / 20)
    keep = np.ones(len(x), bool)
    gaps = []
    i = 0
    while i < len(silent):
        if silent[i]:
            j = i
            while j < len(silent) and silent[j]:
                j += 1
            dur = (j - i) * 0.01
            if i == 0:  # head: the voice starts ~20 ms in
                keep[: int(max(0, j * 0.01 - 0.02) * SR)] = False
            elif j >= len(silent):  # tail: keep 0.25 s
                keep[int((i * 0.01 + 0.25) * SR):] = False
            elif dur > cut:
                h = hold_long if dur > 0.7 else hold
                a0 = int((i * 0.01 + h / 2) * SR)
                keep[a0:a0 + int((dur - h) * SR)] = False
                gaps.append(round(dur, 2))
            i = j
        else:
            i += 1
    fade = np.ones(len(x))
    f = int(0.004 * SR)
    for e in np.nonzero(np.diff(keep.astype(int)))[0]:
        if keep[e]:
            fade[max(0, e - f + 1):e + 1] *= np.linspace(1, 0, min(f, e + 1))
        else:
            seg = fade[e + 1:e + 1 + f]
            seg *= np.linspace(0, 1, len(seg))
    return (x * fade)[keep], gaps


def transcribe(y, lang, model_name, prompt):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise SystemExit("word timestamps need faster-whisper:  pip install faster-whisper   "
                         "(or run with --no-words to skip this step)")
    a16 = signal.resample_poly(y.astype(np.float32), 1, 3)  # 48 kHz -> 16 kHz
    model = WhisperModel(model_name, device="cpu", compute_type="int8")
    segs, _ = model.transcribe(a16, word_timestamps=True, initial_prompt=prompt or None, language=lang)
    return [{"w": w.word.strip(), "a": round(w.start, 3), "b": round(w.end, 3)} for s in segs for w in s.words]


def main():
    ap = argparse.ArgumentParser(
        description="Voice prep: fixed gain to -18 LUFS, pause trimming, optional atempo speed-up, optional "
                    "faster-whisper word timestamps.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__ + """
examples:
  python voice_prep.py take_en.mp3 --out voice_en.wav --lang en --text script_en.txt
  python voice_prep.py take_en.wav --out voice_en.wav --lang en --speed 1.12 --words-out words_en.json
  python voice_prep.py take_de.wav --out voice_de.wav --lang de --speed 1.0 --no-words

Pace: about 3.75 words per second for English; languages with longer words (e.g. Spanish) feel the same at ~3.95.
requires: ffmpeg on the PATH; pip install numpy scipy   (optional: faster-whisper for word timestamps)""")
    ap.add_argument("input", help="raw voice take (any format ffmpeg reads)")
    ap.add_argument("--out", required=True, help="output WAV (48 kHz mono float)")
    ap.add_argument("--lang", default="en", help="language code for whisper (default en)")
    ap.add_argument("--speed", type=float, help="fixed atempo factor (e.g. 1.1); default: automatic from --text/--words, else 1.0")
    ap.add_argument("--text", help="script text file: word count for the automatic speed and the whisper prompt")
    ap.add_argument("--words", type=int, help="word count of the script (instead of --text)")
    ap.add_argument("--wps", type=float, default=3.75, help="target words per second for the automatic speed (default 3.75)")
    ap.add_argument("--tmax", type=float, default=1.38, help="maximum automatic speed-up (default 1.38)")
    ap.add_argument("--sil-db", type=float, default=-38.0, help="silence threshold in dBFS after the gain (default -38)")
    ap.add_argument("--cut", type=float, default=0.22, help="pauses longer than this are shortened (default 0.22 s)")
    ap.add_argument("--hold", type=float, default=0.16, help="what a shortened pause keeps (default 0.16 s)")
    ap.add_argument("--hold-long", type=float, default=0.30, help="what a pause over 0.7 s keeps (default 0.30 s)")
    ap.add_argument("--fps", type=float, default=30.0, help="frame rate for the printed frame numbers (default 30)")
    ap.add_argument("--no-words", action="store_true", help="skip the faster-whisper word timestamps")
    ap.add_argument("--words-out", help="word timestamps JSON (default: words_<lang>.json next to --out)")
    ap.add_argument("--model", help="faster-whisper model (default small.en for English, small otherwise)")
    ap.add_argument("--prompt", help="whisper initial prompt (default: the start of --text, helps spelling)")
    a = ap.parse_args()

    if not shutil.which("ffmpeg"):
        raise SystemExit("ffmpeg is required on the PATH")
    x, _ = read_audio(a.input, SR)
    x = x.mean(axis=0)
    l0 = lufs_mono(x)
    if not np.isfinite(l0):
        raise SystemExit(f"the take is silent: {a.input}")
    g = 10 ** ((-18 - l0) / 20)
    x = x * g

    fit, gaps = trim_pauses(x, a.sil_db, a.cut, a.hold, a.hold_long)

    text = ""
    if a.text:
        with open(a.text, encoding="utf-8") as fh:
            text = fh.read()
    nw = a.words or len(text.replace("…", " ").split())
    if a.speed:
        tempo = a.speed
    elif nw:
        tempo = max(1.0, min(a.tmax, (len(fit) / SR) / (nw / a.wps)))
    else:
        tempo = 1.0

    out_dir = os.path.dirname(os.path.abspath(a.out))
    os.makedirs(out_dir, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        fit_p = os.path.join(td, "fit.wav")
        write_wav(fit_p, np.clip(fit, -1, 1)[None, :], SR, bits=24)
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", fit_p, "-af", f"atempo={tempo:.4f}", "-ar", str(SR),
                            "-ac", "1", "-c:a", "pcm_f32le", a.out], capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit(f"ffmpeg atempo failed: {r.stderr.strip()[:300]}")
    y, _ = read_audio(a.out, SR)
    y = y.mean(axis=0)
    dur = len(y) / SR
    print(f"{a.lang}: raw {len(x) / SR:.2f} s, gain {20 * np.log10(g):+.1f} dB, {len(gaps)} pauses cut "
          f"(median {np.median(gaps) if gaps else 0:.2f} s), fit {len(fit) / SR:.2f} s, tempo {tempo:.3f}, "
          f"final {dur:.2f} s = {round(dur * a.fps)} f"
          + (f", {nw / dur:.2f} words/s" if nw else "")
          + f", {lufs_mono(y):.1f} LUFS, true peak {true_peak(stereo(y), SR):.1f} dBTP")
    print(f"wrote {a.out}")

    if a.no_words:
        return
    model = a.model or ("small.en" if a.lang == "en" else "small")
    prompt = a.prompt or " ".join(text.split()[:60])
    words = transcribe(y, a.lang, model, prompt)
    wp = a.words_out or os.path.join(out_dir, f"words_{a.lang}.json")
    with open(wp, "w", encoding="utf-8") as fh:
        json.dump(words, fh, indent=0, ensure_ascii=False)
    print(f"{len(words)} words -> {wp}")
    print(" ".join(f"{w['w']}@{w['a'] * a.fps:.0f}" for w in words[:40]) + (" ..." if len(words) > 40 else ""))


if __name__ == "__main__":
    main()
