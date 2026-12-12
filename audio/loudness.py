"""Loudness and audio I/O helpers shared by sound.py, sfxlib.py and voice_prep.py (numpy + scipy only).

Loudness follows ITU-R BS.1770-4 / EBU R128:
  - K-weighting: a high-shelf (+4 dB above ~1.7 kHz) then a high-pass (~38 Hz), designed for any sample rate.
  - Integrated loudness: 400 ms blocks with 75 % overlap, absolute gate at -70 LUFS, relative gate 10 LU below the
    mean of the blocks that pass the absolute gate.
  - Momentary loudness: the same 400 ms window on a fine hop; its maximum is used to level short sound effects.
  - True peak: maximum absolute sample after 4x oversampling (polyphase), in dBTP.

Audio reading: WAV through the standard library / scipy; any other format (mp3, ogg, flac, m4a...) through the
`soundfile` package if installed, otherwise through `ffmpeg` on the PATH.

Run `python loudness.py FILE` to print the integrated loudness and true peak of a file.
"""
import os
import shutil
import subprocess
import sys
import wave

import numpy as np
from scipy import signal

SR = 48000


# ------------------------------------------------------------------ small helpers
def db_to_gain(db):
    return 10.0 ** (np.asarray(db, float) / 20.0)


def samples(seconds, sr=SR):
    return int(round(seconds * sr))


def stereo(x):
    """mono (n,) or (1, n) or (2, n) -> float array (2, n)"""
    x = np.asarray(x, float)
    if x.ndim == 1:
        return np.stack([x, x])
    if x.shape[0] == 1:
        return np.concatenate([x, x])
    return x[:2]


# ------------------------------------------------------------------ K-weighting
def k_weighting_coeffs(sr=SR):
    """the two BS.1770 biquads (shelf, high-pass) for sample rate sr -> [(b, a), (b, a)]"""
    # stage 1: high shelf
    f0, gain_db, q = 1681.974450955533, 3.999843853973347, 0.7071752369554196
    k = np.tan(np.pi * f0 / sr)
    vh = 10.0 ** (gain_db / 20.0)
    vb = vh ** 0.4996667741545416
    a0 = 1.0 + k / q + k * k
    b1 = np.array([(vh + vb * k / q + k * k) / a0, 2.0 * (k * k - vh) / a0, (vh - vb * k / q + k * k) / a0])
    a1 = np.array([1.0, 2.0 * (k * k - 1.0) / a0, (1.0 - k / q + k * k) / a0])
    # stage 2: high-pass (RLB)
    f0, q = 38.13547087602444, 0.5003270373238773
    k = np.tan(np.pi * f0 / sr)
    a0 = 1.0 + k / q + k * k
    b2 = np.array([1.0, -2.0, 1.0])
    a2 = np.array([1.0, 2.0 * (k * k - 1.0) / a0, (1.0 - k / q + k * k) / a0])
    return [(b1, a1), (b2, a2)]


def k_weight(x, sr=SR):
    y = np.asarray(x, float)
    for b, a in k_weighting_coeffs(sr):
        y = signal.lfilter(b, a, y, axis=-1)
    return y


def _block_powers(x, sr, window, hop):
    """mean-square power of each K-weighted block, summed over channels (L and R weight 1.0)"""
    z2 = k_weight(stereo(x), sr) ** 2
    w, h = samples(window, sr), max(1, samples(hop, sr))
    if z2.shape[1] < w:  # shorter than one block: treat it as one block padded with silence
        z2 = np.pad(z2, ((0, 0), (0, w - z2.shape[1])))
    c = np.concatenate([np.zeros((z2.shape[0], 1)), np.cumsum(z2, axis=-1)], axis=-1)
    starts = np.arange(0, z2.shape[1] - w + 1, h)
    return ((c[:, starts + w] - c[:, starts]) / w).sum(axis=0)


def _lufs(power):
    return -0.691 + 10.0 * np.log10(np.asarray(power, float) + 1e-30)


def integrated(x, sr=SR):
    """integrated loudness in LUFS (-inf for silence)"""
    p = _block_powers(x, sr, 0.4, 0.1)  # 400 ms blocks, 75 % overlap
    lev = _lufs(p)
    keep = lev > -70.0
    if not keep.any():
        return -np.inf
    rel_gate = _lufs(p[keep].mean()) - 10.0
    keep &= lev > rel_gate
    return float(_lufs(p[keep].mean()))


def momentary(x, sr=SR, hop=0.01):
    """momentary loudness curve (400 ms window) in LUFS"""
    return _lufs(_block_powers(x, sr, 0.4, hop))


def momentary_max(x, sr=SR):
    return float(momentary(x, sr).max())


def true_peak(x, sr=SR):
    """true peak in dBTP (4x oversampled)"""
    up = signal.resample_poly(stereo(x), 4, 1, axis=-1)
    return float(20.0 * np.log10(np.abs(up).max() + 1e-30))


def normalize(x, target_lufs, mode="integrated", sr=SR):
    """scale x so its integrated loudness (beds, voice) or max momentary loudness (short effects) hits target"""
    cur = integrated(x, sr) if mode == "integrated" else momentary_max(x, sr)
    if not np.isfinite(cur):
        return np.asarray(x, float)
    return np.asarray(x, float) * db_to_gain(target_lufs - cur)


# ------------------------------------------------------------------ audio I/O
def _read_wav(path):
    try:
        w = wave.open(path, "rb")
    except wave.Error:  # float or extensible WAV: scipy reads it
        from scipy.io import wavfile
        sr, x = wavfile.read(path)
        if x.dtype.kind == "i":
            x = x.astype(np.float64) / float(np.iinfo(x.dtype).max + 1)
        elif x.dtype.kind == "u":
            x = (x.astype(np.float64) - 128.0) / 128.0
        x = np.asarray(x, np.float64)
        return (x.T if x.ndim == 2 else x[None, :]), sr
    with w:
        n, ch, sw, sr = w.getnframes(), w.getnchannels(), w.getsampwidth(), w.getframerate()
        raw = w.readframes(n)
    if sw == 1:
        x = (np.frombuffer(raw, np.uint8).astype(np.float64) - 128.0) / 128.0
    elif sw == 2:
        x = np.frombuffer(raw, "<i2").astype(np.float64) / 32768.0
    elif sw == 3:
        b = np.frombuffer(raw, np.uint8).reshape(-1, 3).astype(np.int32)
        v = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
        x = np.where(v >= 1 << 23, v - (1 << 24), v).astype(np.float64) / float(1 << 23)
    elif sw == 4:
        x = np.frombuffer(raw, "<i4").astype(np.float64) / float(1 << 31)
    else:
        raise ValueError(f"unsupported WAV sample width {sw} in {path}")
    return x.reshape(-1, ch).T, sr


def _read_ffmpeg(path, sr):
    if not shutil.which("ffmpeg"):
        raise SystemExit(f"cannot read {path}: install the 'soundfile' pip package or put ffmpeg on the PATH "
                         "(or convert the file to WAV)")
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "2", "-ar", str(sr), "-f", "f32le", "-"],
                       capture_output=True)
    if r.returncode != 0:
        raise SystemExit(f"ffmpeg could not read {path}: {r.stderr.decode(errors='ignore').strip()[:300]}")
    return np.frombuffer(r.stdout, np.float32).astype(np.float64).reshape(-1, 2).T, sr


def read_audio(path, sr=SR):
    """read any audio file -> (channels, n) float64 resampled to sr"""
    if not os.path.isfile(path):
        raise SystemExit(f"file not found: {path}")
    ext = os.path.splitext(path)[1].lower()
    if ext in (".wav", ".wave"):
        x, r = _read_wav(path)
    else:
        try:
            import soundfile
            data, r = soundfile.read(path, dtype="float64", always_2d=True)
            x = data.T
        except ImportError:
            return _read_ffmpeg(path, sr)
    if r != sr:
        g = np.gcd(int(r), int(sr))
        x = signal.resample_poly(x, sr // g, int(r) // g, axis=-1)
    return x, sr


def audio_duration(path):
    """duration in seconds without decoding the whole file when possible"""
    ext = os.path.splitext(path)[1].lower()
    if ext in (".wav", ".wave"):
        try:
            with wave.open(path, "rb") as w:
                return w.getnframes() / float(w.getframerate())
        except wave.Error:
            pass
    try:
        import soundfile
        return float(soundfile.info(path).duration)
    except Exception:
        pass
    if shutil.which("ffprobe"):
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                           capture_output=True, text=True)
        try:
            return float(r.stdout.strip())
        except ValueError:
            pass
    x, r = read_audio(path)
    return x.shape[1] / float(r)


def write_wav(path, x, sr=SR, bits=24):
    """write (channels, n) or (n,) float audio as 16- or 24-bit PCM WAV"""
    x = np.asarray(x, float)
    if x.ndim == 1:
        x = x[None, :]
    ch, n = x.shape
    if bits == 24:
        q = np.clip(np.round(x.T * 8388607.0), -8388608, 8388607).astype("<i4")
        data = np.ascontiguousarray(q).view(np.uint8).reshape(n, ch, 4)[:, :, :3].tobytes()
        width = 3
    else:
        q = np.clip(np.round(x.T * 32767.0), -32768, 32767).astype("<i2")
        data = q.tobytes()
        width = 2
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(ch)
        w.setsampwidth(width)
        w.setframerate(sr)
        w.writeframes(data)


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        print("usage: python loudness.py FILE [FILE ...]\nrequires: pip install numpy scipy  (optional: soundfile)")
        sys.exit(0)
    for p in sys.argv[1:]:
        a, r = read_audio(p)
        print(f"{p}: {a.shape[1] / r:.2f} s | integrated {integrated(a, r):.1f} LUFS | true peak {true_peak(a, r):.1f} dBTP")
