#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Сведение звука фильма по audio/events.json: голос (обработка: тон, компрессор, де-эссер, щелчки), музыка под голосом
на 18–22 дБ (в немых паузах поднимается), редкие тихие эффекты Mixkit только в паузах речи, ровная фоновая подложка,
мастер -14 LUFS, true peak <= -1,2 dBTP. Все планки проверяются в конце; не прошло — код выхода 1 и список причин.

  python tools/mix.py                   # audio/events.json -> audio/mix.wav (+ stem_voice/music/fx.wav, mix_report.json)
  python tools/mix.py other.json out.wav

events.json (секунды фильма):
{"dur": 61.4,
 "voice": {"file": "voice/narr.wav"},                    # из voice.py build (уже во времени фильма); или "phrases": [[a,b,t],...]
 "lines": [{"file": "voice/x.wav", "t": 13.5, "db": 0}],  # необязательно: отдельные реплики поверх
 "music": [{"file": "audio/music/Voltaic.mp3", "from": 0, "to": 29.5, "beat_at": 7.15,
            "dips": [[6.86, 7.15, 0.0]], "muffle": [[11.15, 12.08]], "fade_out": 0.35}],
 "sfx": [{"t": 7.15, "name": "big_impact", "cls": "hit", "align": "peak", "pre": 0.06, "maxd": 1.0, "tail": 1.3, "why": "..."}],
 "amb": [[0, "city"], [10.4, "wind"]], "amb_src": {"city": ["amb_city", 4500, 0.0], "wind": ["amb_wind", 3000, 1.0]}}
Ключи эффекта: cls hit|mid|soft, d (дБ к уровню класса), pan, maxd, start, rate, rev, lp, tail, riser+pre, align='peak'+pre,
fin, flat, tailok. Подробно — references/style.md, раздел «Звук».
"""
import numpy as np, soundfile as sf, librosa, sys, os, json, warnings
from scipy.signal import lfilter, resample_poly, firwin, sosfilt, butter
from scipy.ndimage import minimum_filter1d, uniform_filter1d, binary_closing
warnings.filterwarnings('ignore')
sys.stdout.reconfigure(encoding='utf-8', line_buffering=True)
SR = 48000
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = lambda *p: os.path.join(ROOT, *p)
def load(path, mono=False):
    y, _ = librosa.load(path, sr=SR, mono=mono)
    if y.ndim == 1: y = np.stack([y, y])
    return y.astype(np.float32)
def fade(y, a=0.005, b=0.02):
    n = y.shape[1]; na = min(int(a * SR), n // 2); nb = min(int(b * SR), n // 2)
    y = y.copy()
    if na: y[:, :na] *= np.linspace(0, 1, na)
    if nb: y[:, -nb:] *= np.linspace(1, 0, nb)
    return y
def put(bus, y, t, gain_db=0.0, pan=0.0):
    i = int(round(t * SR))
    if i < 0: y = y[:, -i:]; i = 0
    n = min(y.shape[1], bus.shape[1] - i)
    if n <= 0: return
    g = 10 ** (gain_db / 20); l = g * min(1, 1 - pan); r = g * min(1, 1 + pan)
    bus[0, i:i + n] += y[0, :n] * l; bus[1, i:i + n] += y[1, :n] * r
_cache = {}
def sfx(name, maxd=None, start=0.0, rate=1.0, rev=False, trim=True):
    key = (name, maxd, start, rate, rev)
    if key in _cache: return _cache[key]
    y = load(A('audio', 'sfx', name + '.mp3'))
    if trim:
        m = np.abs(y).max(0); idx = np.where(m > 0.02 * m.max())[0]
        if len(idx): y = y[:, max(0, idx[0] - 200):]
    if start: y = y[:, int(start * SR):]
    if rate != 1.0: y = np.stack([librosa.resample(c, orig_sr=SR, target_sr=int(SR / rate)) for c in y])
    if maxd: y = y[:, :int(maxd * SR)]
    if rev: y = y[:, ::-1]
    y = fade(y, 0.003, min(0.25, y.shape[1] / SR * 0.4))
    pk = np.abs(y).max();  y = y / pk * 0.7 if pk > 0 else y
    _cache[key] = y; return y


def biquad(kind, f0, gdb, q=0.707):
    A_ = 10 ** (gdb / 40); w = 2 * np.pi * f0 / SR; cw, sw = np.cos(w), np.sin(w); al = sw / (2 * q); sq = 2 * np.sqrt(A_) * al
    if kind == 'peak':
        b = [1 + al * A_, -2 * cw, 1 - al * A_]; a = [1 + al / A_, -2 * cw, 1 - al / A_]
    elif kind == 'low':
        b = [A_ * ((A_ + 1) - (A_ - 1) * cw + sq), 2 * A_ * ((A_ - 1) - (A_ + 1) * cw), A_ * ((A_ + 1) - (A_ - 1) * cw - sq)]
        a = [(A_ + 1) + (A_ - 1) * cw + sq, -2 * ((A_ - 1) + (A_ + 1) * cw), (A_ + 1) + (A_ - 1) * cw - sq]
    return np.array(b) / a[0], np.array(a) / a[0]
def env_rms(x, win, hop):
    p = np.concatenate([[0], np.cumsum(x.astype(np.float64) ** 2)]); idx = np.arange(0, len(x), hop)
    a = np.clip(idx - win // 2, 0, len(x)); b = np.clip(idx + win // 2, 0, len(x))
    return np.sqrt((p[b] - p[a]) / np.maximum(1, b - a) + 1e-14)
def ar_smooth(gdb, att, rel, hop):
    ka = np.exp(-hop / (att * SR)); kr = np.exp(-hop / (rel * SR)); out = np.empty_like(gdb); v = 0.0
    for i, x in enumerate(gdb):
        k = ka if x < v else kr; v = k * v + (1 - k) * x; out[i] = v
    return out
def tone(y):
    # measured LTAS vs the reference separated narration (re 1.25 kHz): ours had +6..+9 dB at 100-500 Hz, -4..-5 dB at 3-5 kHz and a
    # +14 dB whistle at 8 kHz (TTS "с"); this pulls it about two thirds of the way, keeping the warmth at 150-250 Hz
    y = sosfilt(butter(2, 75, 'highpass', fs=SR, output='sos'), y, axis=1)
    for f in (biquad('low', 420, -5.0, 0.6), biquad('peak', 450, -3.0, 1.0), biquad('peak', 4300, 4.5, 0.8), biquad('peak', 8000, -2.0, 1.4)):
        y = lfilter(*f, y, axis=1)
    # phase rotator (3 second-order all-passes 120/250/500 Hz): the TTS waveform is lopsided; this lowers the frequent peaks
    # by ~2 dB (p99.9 crest 16.4 -> 14.5 dB) without changing the spectrum, so the voice limiter works ~2 dB less
    for f0 in (120, 250, 500):
        w = 2 * np.pi * f0 / SR; al = np.sin(w) / 1.2; cw = np.cos(w)
        y = lfilter(np.array([1 - al, -2 * cw, 1 + al]) / (1 + al), np.array([1 + al, -2 * cw, 1 - al]) / (1 + al), y, axis=1)
    return y.astype(np.float32)
def compress(y, ratio=2.5, att=0.006, rel=0.12, knee=6.0):
    # RMS (10 ms) feed-forward, threshold 2 dB over the median speech level: ~3-5 dB on the loud words, closer to the reference evenness
    hop = 48; e = 20 * np.log10(env_rms(y.mean(0), 480, hop)); sp_ = e > e.max() - 30; thr = np.median(e[sp_]) + 2
    over = e - thr
    gr = np.where(over < -knee / 2, 0, np.where(over > knee / 2, over * (1 - 1 / ratio), (1 - 1 / ratio) * (over + knee / 2) ** 2 / (2 * knee)))
    gdb = ar_smooth(-gr, att, rel, hop)
    return (y * np.interp(np.arange(y.shape[1]), np.arange(len(gdb)) * hop, 10 ** (gdb / 20))).astype(np.float32), gdb
def deess(y, thr=-3.0, ratio=6.0, maxgr=18.0, lo=5800, hi=11500, look=0.002, att=0.0008, rel=0.035, floor=-30.0, body=0.4, bodymax=5.0):
    # split-band dynamic de-esser. Detector: 5-9 kHz vs 1-4 kHz (5 ms RMS, 0.5 ms hop). Only the lo..hi band (linear-phase
    # FIR split, exact reconstruction at unity gain) is turned down by (ratio_db - thr)(1 - 1/ratio), max maxgr dB, 2 ms
    # lookahead, 0.8 ms attack / 35 ms release. While it works, the 3.8-5.6 kHz body of the "с" is lifted by 0.4 x the cut (max
    # +5 dB): the sibilant keeps its loudness but moves from a thin 8 kHz whistle to the reference darker 4-5 kHz "s" - no lisp.
    m = y.mean(0); hop = 24; win = 240
    es = env_rms(sosfilt(butter(4, [5000, 9000], 'bandpass', fs=SR, output='sos'), m), win, hop)
    em = env_rms(sosfilt(butter(2, [1000, 4000], 'bandpass', fs=SR, output='sos'), m), win, hop)
    rdb = 20 * np.log10(es / em); lvl = 20 * np.log10(es)
    gdb = -np.clip((rdb - thr) * (1 - 1 / ratio), 0, maxgr) * (lvl > np.percentile(lvl, 99.5) + floor)
    L = int(look * SR / hop); gdb = ar_smooth(np.concatenate([gdb[L:], np.zeros(L)]), att, rel, hop)
    g = np.interp(np.arange(y.shape[1]), np.arange(len(gdb)) * hop, 10 ** (gdb / 20))
    T = 255; h = firwin(T, [lo, hi], pass_zero=False, fs=SR); d = (T - 1) // 2
    band = np.stack([np.convolve(c, h)[d:d + y.shape[1]] for c in y])
    hb = firwin(T, [3800, 5600], pass_zero=False, fs=SR); bb = np.stack([np.convolve(c, hb)[d:d + y.shape[1]] for c in y])
    gb = np.interp(np.arange(y.shape[1]), np.arange(len(gdb)) * hop, 10 ** (np.minimum(bodymax, -gdb * body) / 20))
    return (y - band + band * g + bb * (gb - 1)).astype(np.float32), gdb
def declick(y, passes=2):
    # the TTS source has sub-millisecond HF spikes (11 in narr_v1.wav) that the presence lift makes more audible: each one
    # gets a 3 ms Hann dip to -20 dB in the part of the signal above 4.5 kHz (linear-phase split, nothing else changes)
    T = 255; h = firwin(T, 4500, fs=SR); d = (T - 1) // 2; n0 = 0
    for _ in range(passes):
        ck = click_times(y)
        if not len(ck): break
        n0 += len(ck); low = np.stack([np.convolve(c, h)[d:d + y.shape[1]] for c in y]); hi_ = y - low
        w = int(0.003 * SR); dipw = 1 - 0.9 * np.hanning(w); gc = np.ones(y.shape[1], np.float32)
        for s_ in (ck * SR).astype(int):
            a_ = max(0, s_ - w // 2); b_ = min(len(gc), a_ + w); gc[a_:b_] = np.minimum(gc[a_:b_], dipw[:b_ - a_])
        y = (low + hi_ * gc).astype(np.float32)
    return y, n0
def click_times(y, ratio=10.0, floor=0.02):
    # click = high-passed (>6 kHz) sample peak more than `ratio` x its +-10 ms RMS and above `floor`
    hp = sosfilt(butter(4, 6000, 'highpass', fs=SR, output='sos'), y, axis=1); a = np.abs(hp).max(0)
    w = int(0.01 * SR); c = np.concatenate([[0], np.cumsum(a.astype(np.float64) ** 2)])
    idx = np.arange(len(a)); lo_ = np.clip(idx - w, 0, len(a)); hi_ = np.clip(idx + w, 0, len(a))
    k = (a > ratio * np.sqrt((c[hi_] - c[lo_]) / (hi_ - lo_))) & (a > floor * np.abs(y).max())
    return np.where(k)[0] / SR
def sib_stats(y):
    # sibilance bar: 20 ms frames of speech, 10*log10(E 5-10 kHz / E 1-4 kHz); the reference narration: p95 +5.4 dB, ours v2 +17.8 dB
    m = y.mean(0); hop, n = 480, 1024; nf = (len(m) - n) // hop; f = np.fft.rfftfreq(n, 1 / SR)
    S = np.array([np.abs(np.fft.rfft(m[i * hop:i * hop + n] * np.hanning(n))) ** 2 for i in range(nf)])
    l = 10 * np.log10(S.sum(1) + 1e-12); s_ = binary_closing(l > np.percentile(l, 97) - 28, np.ones(15, bool))
    r = 10 * np.log10((S[:, (f >= 5000) & (f < 10000)].sum(1) + 1e-12) / (S[:, (f >= 1000) & (f < 4000)].sum(1) + 1e-12))[s_]
    return np.percentile(r, 95), np.percentile(r, 99)
def shelf_hi(f0, gdb, q=0.707):
    A_ = 10 ** (gdb / 40); w = 2 * np.pi * f0 / SR; cw, sw = np.cos(w), np.sin(w); al = sw / (2 * q); sq = 2 * np.sqrt(A_) * al
    b = [A_ * ((A_ + 1) + (A_ - 1) * cw + sq), -2 * A_ * ((A_ - 1) + (A_ + 1) * cw), A_ * ((A_ + 1) + (A_ - 1) * cw - sq)]
    a = [(A_ + 1) - (A_ - 1) * cw + sq, 2 * ((A_ - 1) - (A_ + 1) * cw), (A_ + 1) - (A_ - 1) * cw - sq]
    return np.array(b) / a[0], np.array(a) / a[0]
# v5 multiband de-esser: (lo, hi, threshold dB of band-vs-1..4 kHz, ratio, max cut dB). Band A 5-8 kHz takes the TTS
# whistle (raw "с" peaks at 8 kHz, the reference at 5 kHz with a dip at 6-8); band B 8-12 kHz is only trimmed, so "с" keeps the
# high edge that separates it from "ш"/"щ" (whose energy is 2.5-5 kHz). Tuned in review/r5_sound/vgrid3.py.
DEESS_BANDS = [(5000, 8000, -15.0, 6.0, 12.0), (8000, 12000, -9.0, 3.0, 6.0)]
VOICE_SHELF = (5000, -3.0)
def deess_mb(y, bands=DEESS_BANDS, floor=-30.0, look=0.002, att=0.0008, rel=0.04, shelf=VOICE_SHELF):
    m = y.mean(0); hop = 24; win = 240; T = 255; d = (T - 1) // 2; L = int(look * SR / hop); out = y.copy(); grs = []
    em = env_rms(sosfilt(butter(2, [1000, 4000], 'bandpass', fs=SR, output='sos'), m), win, hop)
    for (lo, hi, thr, ratio, mx) in bands:
        es = env_rms(sosfilt(butter(4, [lo, hi], 'bandpass', fs=SR, output='sos'), m), win, hop)
        rdb = 20 * np.log10(es / em); lvl = 20 * np.log10(es)
        gdb = -np.clip((rdb - thr) * (1 - 1 / ratio), 0, mx) * (lvl > np.percentile(lvl, 99.5) + floor)
        gdb = ar_smooth(np.concatenate([gdb[L:], np.zeros(L)]), att, rel, hop); grs.append(gdb)
        g = np.interp(np.arange(y.shape[1]), np.arange(len(gdb)) * hop, 10 ** (gdb / 20))
        h = firwin(T, [lo, hi], pass_zero=False, fs=SR); band = np.stack([np.convolve(c, h)[d:d + y.shape[1]] for c in y])
        out = out - band * (1 - g)
    if shelf: out = lfilter(*shelf_hi(*shelf), out, axis=1)
    return out.astype(np.float32), np.minimum(*grs) if len(grs) > 1 else grs[0]
def rev_sib(y, gate=None):
    # the reviewer's sibilance number (review/r5/work/audio.py): share of 5-9 kHz in >80 Hz, 2048-sample frames with RMS >= 0.02, p95
    a = y.mean(0); N_ = 2048; f = np.fft.rfftfreq(N_, 1 / SR); sh = []
    for i in range(0, len(a) - N_, N_):
        x = a[i:i + N_] * np.hanning(N_)
        if np.sqrt(np.mean(x ** 2)) < 0.02: continue
        S = np.abs(np.fft.rfft(x)) ** 2; sh.append(S[(f > 5000) & (f < 9000)].sum() / S[f > 80].sum())
    return float(np.percentile(sh, 95))

def env_follow(x, att=0.01, rel=0.25):
    e = np.abs(x).max(0); k = int(0.02 * SR); e = np.convolve(e, np.ones(k) / k, 'same')
    out = np.zeros_like(e); a = np.exp(-1 / (att * SR)); r = np.exp(-1 / (rel * SR)); v = 0.0
    for i in range(0, len(e), 64):
        x0 = e[i:i + 64].max(); v = a * v + (1 - a) * x0 if x0 > v else r * v + (1 - r) * x0; out[i:i + 64] = v
    return out
def beat_offset(path, target_len, search=(8, 80)):
    y, _ = librosa.load(path, sr=22050, mono=True)
    tempo, beats = librosa.beat.beat_track(y=y, sr=22050, units='time')
    rms = librosa.feature.rms(y=y, hop_length=512)[0]; tt = np.arange(len(rms)) * 512 / 22050
    best = None
    for b in beats:
        if b < search[0] or b > search[1]: continue
        m = rms[(tt >= b) & (tt < b + target_len)].mean()
        if best is None or m > best[0]: best = (m, b)
    if best is None: best = (0, float(beats[0]) if len(beats) else 0.0)
    return float(np.atleast_1d(tempo)[0]), beats, best[1]

# ---------- loudness / dynamics helpers ----------
def lufs(y):
    # BS.1770-4 integrated loudness (48 kHz K-weighting, 400 ms blocks, 75% overlap, abs + relative gate)
    z = lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, 0.73248077421585], y, axis=1)
    z = lfilter([1.0, -2.0, 1.0], [1, -1.99004745483398, 0.99007225036621], z, axis=1)
    p = (z.astype(np.float64) ** 2).sum(0); n = int(0.4 * SR); h = int(0.1 * SR); c = np.concatenate([[0], np.cumsum(p)])
    idx = np.arange(0, len(p) - n + 1, h); ms = (c[idx + n] - c[idx]) / n; l = -0.691 + 10 * np.log10(ms + 1e-20)
    g = ms[l > -70]; gi = -0.691 + 10 * np.log10(g.mean()); g = ms[(l > -70) & (l > gi - 10)]
    return -0.691 + 10 * np.log10(g.mean())
def tpeak(y):
    return max(np.abs(resample_poly(c, 4, 1)).max() for c in y)
def limiter(y, ceil_db=-1.2, look=0.005, rel=0.12, blk=16):
    # lookahead brick-wall limiter on 4x-oversampled peaks: gain reaches its minimum before the peak (linear ramp),
    # exponential release; no waveshaping, so no distortion and no pumping at the 1-3 dB of reduction used here
    ceil = 10 ** (ceil_db / 20)
    pk = np.max([np.abs(resample_poly(c, 4, 1)).reshape(-1, 4).max(1)[:y.shape[1]] for c in y], 0)
    nb = int(np.ceil(len(pk) / blk)); pk = np.pad(pk, (0, nb * blk - len(pk))).reshape(nb, blk).max(1)
    req = np.minimum(1.0, ceil / np.maximum(pk, 1e-9)); L = max(1, int(look * SR / blk))
    req = minimum_filter1d(req, 2 * L + 1)
    a = np.exp(-1 / (rel * SR / blk)); g = np.empty(nb); v = 1.0
    for k in range(nb):
        v = min(req[k], 1.0 - (1.0 - v) * a); g[k] = v
    g = np.minimum(uniform_filter1d(g, L + 1), g * 0 + 1)
    gs = np.interp(np.arange(y.shape[1]), np.arange(nb) * blk + blk / 2, g)
    return (y * gs).astype(np.float32), 20 * np.log10(g.min())
def rbj(kind, f0, gdb, q=0.707):
    A = 10 ** (gdb / 40); w = 2 * np.pi * f0 / SR; cw, sw = np.cos(w), np.sin(w); al = sw / (2 * q)
    if kind == 'peak':
        b = [1 + al * A, -2 * cw, 1 - al * A]; a = [1 + al / A, -2 * cw, 1 - al / A]
    else:  # high shelf
        sq = 2 * np.sqrt(A) * al
        b = [A * ((A + 1) + (A - 1) * cw + sq), -2 * A * ((A - 1) + (A + 1) * cw), A * ((A + 1) + (A - 1) * cw - sq)]
        a = [(A + 1) - (A - 1) * cw + sq, 2 * ((A - 1) - (A + 1) * cw), (A + 1) - (A - 1) * cw - sq]
    return np.array(b) / a[0], np.array(a) / a[0]
EQ_BUS = rbj('peak', 2900, -3.5, 0.9)          # 3.5 dB dip centred between 2 and 4 kHz on the whole effects bus
SHELF = rbj('shelf', 5000, -4.0)                # gentle roll-off of the hiss in whooshes / wind
HARSH = ('whoosh', 'swoosh', 'wind', 'rocket', 'pop_whoosh', 'chalk', 'fast_write', 'pencil', 'sparkle')
def env_db(y, win=0.05, hop=0.01, i0=0):
    p = (y.astype(np.float64) ** 2).mean(0); n = int(win * SR); h = int(hop * SR)
    if len(p) < n: p = np.pad(p, (0, n - len(p)))
    c = np.concatenate([[0], np.cumsum(p)]); idx = np.arange(0, len(p) - n + 1, h)
    return 10 * np.log10((c[idx + n] - c[idx]) / n + 1e-14), (i0 + idx + n / 2) / SR


def tail_of(y, sec, wet=0.22, lp=2800):
    # synthetic room/air tail: the hit convolved with 2 decorrelated decaying noise bursts, low-passed (no new event)
    n = int(sec * SR); rng = np.random.default_rng(7); env = np.exp(-np.arange(n) / SR * 6.9 / sec)
    out = []
    for c in range(2):
        ir = rng.standard_normal(n) * env; ir[:int(0.012 * SR)] = 0; ir /= np.sqrt((ir ** 2).sum())
        out.append(np.pad(np.convolve(y[c], ir), (0, 1))[:y.shape[1] + n])
    t_ = sosfilt(butter(2, lp, 'lowpass', fs=SR, output='sos'), np.stack(out), axis=1)
    yy = np.concatenate([y, np.zeros((2, n), np.float32)], 1)
    return fade(yy + wet * t_ * np.abs(y).max() / max(1e-9, np.abs(t_).max()), 0.001, sec * 0.5).astype(np.float32)


def amb_take(name, lp, need):
    y = load(A('audio', 'sfx', name + '.mp3'))
    y = sosfilt(butter(2, [90, lp], 'bandpass', fs=SR, output='sos'), y, axis=1).astype(np.float32)
    w = int(0.5 * SR); r = np.array([np.sqrt((y[:, k:k + w] ** 2).mean() + 1e-12) for k in range(0, y.shape[1] - w, w // 2)])
    best, s0 = 1e9, 0
    for k in range(0, max(1, len(r) - int(need / 0.25))):             # the calmest stretch: smallest loud-to-median spread
        seg = r[k:k + int(need / 0.25)]; sc = np.percentile(seg, 98) / np.median(seg)
        if sc < best: best, s0 = sc, k
    y = y[:, s0 * (w // 2):]
    while y.shape[1] < N: y = np.concatenate([y, y[:, ::-1]], 1)       # mirrored, so no seam; repeat for long films
    y = y[:, :N]
    e_ = uniform_filter1d(np.sqrt((y ** 2).mean(0)), int(0.4 * SR)) + 1e-9   # flatten passing cars etc. to +-1.5 dB
    gl = np.clip(np.median(e_) / e_, 10 ** (-12 / 20), 10 ** (6 / 20))        # bumps down and dips up: a flat bed
    y = y * gl
    e2 = uniform_filter1d(np.sqrt((y ** 2).mean(0)), int(0.15 * SR)) + 1e-9    # then 150 ms: within +-2 dB of its median
    y = y * uniform_filter1d(np.clip(np.median(e2) / e2, 10 ** (-12 / 20), 10 ** (6 / 20)), int(0.05 * SR))
    y = y * np.clip(10 ** (2 / 20) * np.median(e2) / (uniform_filter1d(np.sqrt((y ** 2).mean(0)), int(0.15 * SR)) + 1e-9), 0, 1)
    return y.astype(np.float32)

def cap_bus(y, cap, passes=3):
    gtot = np.ones(y.shape[1], np.float32)
    for _ in range(passes):
        fe_, ft_ = env_db(y * gtot)
        m_ = min(len(fe_), len(cap)); need = np.minimum(0.0, cap[:m_] - fe_[:m_] - 0.3)
        need = minimum_filter1d(need, 7); need = uniform_filter1d(need, 3)
        gtot = gtot * np.interp(np.arange(y.shape[1]) / SR, ft_[:m_], 10 ** (need / 20)).astype(np.float32)
    return gtot

# ======================================================================================= сведение по audio/events.json
EVP = next((a for a in sys.argv[1:] if a.endswith('.json')), A('audio', 'events.json'))
EVJ = json.load(open(EVP, encoding='utf-8'))
DUR = float(EVJ['dur']); N = int(DUR * SR)
OUT = next((a for a in sys.argv[1:] if a.endswith('.wav')), A('audio', 'mix.wav'))

# ---------- голос ----------
VJ = EVJ.get('voice', {'file': 'voice/narr.wav'})
nar = load(A(VJ['file']))
voice = np.zeros((2, N), np.float32)
def gap(t, w=0.12):   # ближайшая тихая точка около t (резать фразы между слогами)
    a = int(max(0, (t - w)) * SR); b = int(min(nar.shape[1] / SR, t + w) * SR); win = int(0.012 * SR)
    e = np.convolve(np.abs(nar[0, a:b]), np.ones(win) / win, 'same'); return (a + int(np.argmin(e))) / SR
if VJ.get('phrases'):      # [[начало в файле, конец в файле, секунда фильма], ...] — перестановка фраз под монтаж
    for (a, b, t) in VJ['phrases']:
        a2 = gap(a, 0.1) if a > 0.05 else 0.0; b2 = gap(b + 0.05, 0.12)
        put(voice, fade(nar[:, int(a2 * SR):int(b2 * SR)], 0.008, 0.03), t, 0.0)
else:                      # voice/narr.wav из tools/voice.py build уже в времени фильма
    put(voice, nar[:, :N], float(VJ.get('at', 0.0)), 0.0)
for ln in EVJ.get('lines', []):
    put(voice, fade(load(A(ln['file']))), float(ln['t']), float(ln.get('db', 0.0)))
voice *= 0.92 / max(1e-6, np.abs(voice).max())
SIB0 = sib_stats(voice)
voice = tone(voice); voice, CGR = compress(voice); voice, DGR = deess_mb(voice); voice, NCLK = declick(voice, passes=4)
voice *= 0.92 / max(1e-6, np.abs(voice).max())

# ---------- музыка ----------
def dip(g, t, a, b, depth, fa=0.04, fb=0.08):
    g *= 1 - (1 - depth) * np.clip((t - a) / fa, 0, 1) * np.clip((b - t) / fb, 0, 1)
music = np.zeros((2, N), np.float32)
for m in EVJ.get('music', []):
    path = A(m['file']); a = float(m.get('from', 0.0)); b = min(float(m.get('to', DUR)), DUR); L = b - a
    if not os.path.exists(path):   # трек не скачался: берём близкий по настроению из скачанных
        alt = {'Ether_Vox': ['Overworld', 'Hitman'], 'Movement_Proposition': ['Hitman', 'Overworld'], 'Getting_it_Done': ['Pump', 'Voltaic'],
               'Bossa_Antigua': ['Pump', 'Overworld'], 'Rocket_Power': ['Voltaic', 'Pump']}.get(os.path.basename(path)[:-4], []) + ['Voltaic', 'Hitman', 'Overworld', 'Pump']
        alt = [A('audio', 'music', x + '.mp3') for x in alt if os.path.exists(A('audio', 'music', x + '.mp3'))]
        if not alt: print('нет музыки', path); continue
        print('нет', path, '-> замена', alt[0]); path = alt[0]; m = {**m, 'offset': None}
    off = m.get('offset')
    if off is None:
        try:
            bpm, beats, off = beat_offset(path, min(L, 30), tuple(m.get('search', [8, 80])))
            if 'beat_at' in m:   # сильная доля трека точно на событие (удар, старт)
                k = np.argmin(np.abs(beats - (off + m['beat_at'] - a))); off = beats[k] - (m['beat_at'] - a)
        except Exception as ex:
            print('beat_offset:', ex, '-> offset 0'); off = 0.0
    y = load(path); i0 = int(max(0.0, off) * SR); need = int((L + 0.1) * SR)
    y = y[:, i0:]
    while y.shape[1] < need: y = np.concatenate([y, y], 1)      # короткий трек — повтор
    y = y[:, :need]; t1 = np.arange(y.shape[1]) / SR + a; g = np.ones(y.shape[1], np.float32)
    for (x0, x1, depth) in m.get('dips', []): dip(g, t1, x0, x1, depth)
    for (x0, x1) in m.get('muffle', []):     # «зависание»: музыка глохнет фильтром, а не пропадает
        hang = np.clip((t1 - x0) / 0.15, 0, 1) * np.clip((x1 - t1) / 0.04, 0, 1)
        y = y * (1 - hang) + sosfilt(butter(2, 650, 'lowpass', fs=SR, output='sos'), y, axis=1).astype(np.float32) * hang * 1.15
    g *= np.clip((b - t1) / max(0.01, float(m.get('fade_out', 0.35))), 0, 1)
    g *= np.clip((t1 - a) / max(0.01, float(m.get('fade_in', 0.02))), 0, 1)
    put(music, (y * g).astype(np.float32), a, float(m.get('db', 0.0)))
if np.abs(music).max() > 0: music *= 0.8 / np.abs(music).max()
duck = env_follow(voice); duck = np.clip(duck / 0.12, 0, 1)
music *= (10 ** (-11.5 / 20)) * (1 - 0.5 * duck)

# ---------- уровень голоса и речь ----------
V_TARGET, MIX_TARGET = -14.5, -14.0
vg = 1.0; voice_raw = voice.copy()
for _ in range(3):
    vl, vgr = limiter(voice * vg, -1.5, 0.005, 0.08)
    vg *= 10 ** ((V_TARGET - lufs(vl)) / 20)
voice, vgr = limiter(voice * vg, -1.5, 0.005, 0.08)
VI = lufs(voice)
ve, vt = env_db(voice)
sp = ve > np.median(ve[ve > ve.max() - 45]) - 15
sp = binary_closing(sp, np.ones(13, bool))
VREF = float(np.median(ve[sp]))
HF = butter(4, [2000, 8000], 'bandpass', fs=SR, output='sos')
VH, vht = env_db(sosfilt(HF, voice, axis=1), 0.02, 0.01)
VH_CONS = np.median(VH[np.interp(vht, vt, sp.astype(float)) > 0.5]) - 10

# ---------- музыка под голосом на MUSIC_UNDER дБ (K-взвешенно, блоки 400 мс, только где идёт речь) ----------
def kweight(y):
    z = lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, 0.73248077421585], y, axis=1)
    return lfilter([1.0, -2.0, 1.0], [1, -1.99004745483398, 0.99007225036621], z, axis=1)
def under_speech(v, mu):
    a, b = env_db(kweight(v), 0.4, 0.1)[0], env_db(kweight(mu), 0.4, 0.1)[0]
    tt_ = np.arange(len(a)) * 0.1 + 0.2; s_ = np.interp(tt_, vt, sp.astype(float)) > 0.9
    if s_.sum() < 3 or not np.isfinite(b[s_]).any(): return None
    return float(10 * np.log10(np.mean(10 ** (a[s_] / 10))) - 10 * np.log10(np.mean(10 ** (b[s_] / 10)) + 1e-20))
MUSIC_UNDER = float(EVJ.get('music_under_db', 20.0))
HAS_MUSIC = np.abs(music).max() > 0
if HAS_MUSIC:
    for _ in range(3):
        d_ = under_speech(voice, music)
        if d_ is None: break
        music *= 10 ** ((d_ - MUSIC_UNDER) / 20)
LIFT = float(EVJ.get('music_gap_lift_db', 5.0))     # в немых паузах музыка поднимается (бит действия)
from scipy.ndimage import binary_erosion, label
quiet = ~sp; lab, nl = label(quiet)
for k_ in range(1, nl + 1):
    if (lab == k_).sum() < 60: quiet[lab == k_] = False
quiet = binary_erosion(quiet, np.ones(31, bool), border_value=1)
GAPW = np.convolve(quiet.astype(float), np.ones(31) / 31, 'same')
gapw = np.interp(np.arange(N) / SR, vt, GAPW)
music *= (10 ** (LIFT * gapw / 20)).astype(np.float32)

# ---------- эффекты ----------
# класс: 'hit' — сюжетный удар, только в паузе речи; 'mid' — мягкий свист/подъём в паузе; 'soft' — может касаться речи.
# Уровень (дБ к типичной речи VREF, 50 мс RMS): тихо и редко — самый громкий удар на 9 дБ ниже голоса.
REL = {'hit': -9.0, 'mid': -13.0, 'soft': -16.0}
SPEECH_CAP, CONS_CAP, ONSET_CAP = -13.0, -10.0, -15.0
fx = np.zeros((2, N), np.float32); LOG = []; PROBLEMS = []
for ev in EVJ.get('sfx', []):
    kw = {k: v for k, v in ev.items() if k not in ('t', 'name', 'cls', 'd', 'pan', 'why')}
    t = float(ev['t']); name = ev['name']; cls = ev.get('cls', 'soft'); d = float(ev.get('d', 0.0)); pan = float(ev.get('pan', 0.0))
    if not os.path.exists(A('audio', 'sfx', name + '.mp3')):
        PROBLEMS.append(f'нет файла audio/sfx/{name}.mp3 (python tools/mk.py get <номер>={name})'); continue
    lp = kw.pop('lp', None); tl = kw.pop('tail', None); riser = kw.pop('riser', False); pre = kw.pop('pre', 1.0)
    align = kw.pop('align', None); fin = kw.pop('fin', None); flat = kw.pop('flat', False); tailok = kw.pop('tailok', False)
    if align == 'peak':
        maxd = kw.pop('maxd', None); y = sfx(name, **kw)
        ev_ = uniform_filter1d(np.abs(y).max(0), int(0.05 * SR)); p_ = int(np.argmax(ev_)); a_ = max(0, p_ - int(pre * SR))
        y = y[:, a_:p_ + int((maxd or 1.0) * SR)]; y = fade(y, min(0.004, pre * 0.5), min(0.25, y.shape[1] / SR * 0.4)); t = t - (p_ - a_) / SR
    else:
        y = sfx(name, **kw)
    if riser:
        ev_ = uniform_filter1d(np.abs(y).max(0), int(0.02 * SR)); p_ = int(np.argmax(ev_)); a_ = max(0, p_ - int(pre * SR))
        y = y[:, a_:p_ + int(0.012 * SR)].copy(); n_ = y.shape[1]
        se = uniform_filter1d(np.sqrt((y ** 2).mean(0)), int(0.05 * SR)) + 1e-9
        ramp = se.max() * 10 ** (np.linspace(-18, 0, n_) / 20)
        y *= np.clip(ramp / se, 0, 2.0).astype(np.float32); y = fade(y, 0.002, 0.012); t = t - (p_ - a_) / SR
    if flat:
        se = uniform_filter1d(np.sqrt((y ** 2).mean(0)), int(0.15 * SR)) + 1e-9; ref = np.percentile(se, 80)
        y = (y * uniform_filter1d(np.clip(ref / se, 10 ** (-15 / 20), 10 ** (12 / 20)), int(0.05 * SR))).astype(np.float32)
    if fin:
        nf = min(int(fin * SR), y.shape[1]); y = y.copy(); y[:, :nf] *= (10 ** (np.linspace(-30, 0, nf) / 20)).astype(np.float32)
    if tl: y = tail_of(y, tl)
    if name.startswith(HARSH): y = lfilter(*SHELF, y, axis=1).astype(np.float32)
    if lp: y = sosfilt(butter(4, lp, 'lowpass', fs=SR, output='sos'), y, axis=1).astype(np.float32)
    y = np.concatenate([y, np.zeros((2, int(0.03 * SR)), np.float32)], 1)
    y = lfilter(*EQ_BUS, y, axis=1).astype(np.float32)
    i = int(round(t * SR))
    if i >= N: continue
    if i < 0: y = y[:, -i:]; i = 0
    n = min(y.shape[1], N - i); y = y[:, :n]
    l = 10 ** (-pan / 20) if pan > 0 else 1.0; r = 10 ** (pan / 20) if pan < 0 else 1.0
    y = y * np.array([[l], [r]], np.float32)
    fe, ft = env_db(y, i0=i); lvl = fe.max()
    g = REL.get(cls, -16.0) + d - lvl + VREF
    spv = np.zeros_like(sp) if tailok else sp
    k = np.clip(np.searchsorted(vt, ft), 0, len(vt) - 1); on = fe > lvl - 20; spk = on & spv[k]
    cap_note = ''
    wv = (vt >= t - 0.02) & (vt <= t + 0.25) & spv
    if wv.sum() >= 3:
        if cls == 'hit': PROBLEMS.append(f'удар {name} в {t:.2f} с попадает на речь — перенесите в паузу или сделайте soft')
        lim0 = np.median(ve[wv]) + ONSET_CAP - fe[ft <= t + 0.25].max()
        if g > lim0: g = lim0; cap_note = 'cap'
        spk = spk | (on & (ft <= t + 0.25))
    if spk.sum() >= 2:
        lim = (np.maximum(ve[k][spk], VREF - 6) + SPEECH_CAP) - fe[spk]
        if g > lim.min(): g = lim.min(); cap_note = 'cap'
        fh, _ = env_db(sosfilt(HF, y, axis=1), 0.02, 0.01); j0 = int(round(i / SR / 0.01))
        vh = VH[j0:j0 + len(fh)]; mm_ = min(len(vh), len(fh)); vh, fh = vh[:mm_], fh[:mm_]; cm = vh > VH_CONS
        if cm.any():
            lim2 = (vh[cm] + CONS_CAP) - fh[cm]
            if g > lim2.min(): g = lim2.min(); cap_note = 'cons'
    y = y * 10 ** (g / 20); fx[:, i:i + n] += y
    pe, pt = env_db(y, i0=i)
    LOG.append((t, name, cls, round(lvl + g - VREF, 1), int(spk.sum() >= 2), cap_note, round(float(pt[np.argmax(pe)]), 2)))

# ---------- фоновая подложка (город, ветер, комната): одна ровная, на ~40 дБ ниже голоса, кроссфейды 0,6 с ----------
AMB_REL = -40.0; XF = 0.6
LOC = [tuple(x) for x in EVJ.get('amb', [])]
AMB_SRC = {k: tuple(v) for k, v in EVJ.get('amb_src', {}).items()}
amb = np.zeros((2, N), np.float32); tt = np.arange(N) / SR
for key, (nm_, lp_, off_) in AMB_SRC.items():
    if not os.path.exists(A('audio', 'sfx', nm_ + '.mp3')): PROBLEMS.append(f'нет подложки audio/sfx/{nm_}.mp3'); continue
    w_ = np.zeros(N, np.float32)
    for j_, (a_, k_) in enumerate(LOC):
        if k_ != key: continue
        b_ = LOC[j_ + 1][0] if j_ + 1 < len(LOC) else DUR + 1
        w_ = np.maximum(w_, np.clip((tt - a_ + XF / 2) / XF, 0, 1) * np.clip((b_ - tt + XF / 2) / XF, 0, 1))
    if not w_.any(): continue
    w_ = np.sqrt(np.clip(w_, 0, 1))
    y = amb_take(nm_, lp_, DUR); y = lfilter(*EQ_BUS, y, axis=1).astype(np.float32)
    le, _ = env_db(y); g = VREF + AMB_REL + off_ - np.median(le)
    amb += y * w_ * 10 ** (g / 20)
amb[:, :int(0.02 * SR)] *= np.linspace(0, 1, int(0.02 * SR))

# ---------- потолок шины эффектов: планка качества в коде ----------
VMED = float(np.median(ve[ve > ve.max() - 35]))
p_v = 10 ** (ve / 10); V400 = 10 * np.log10(np.convolve(p_v, np.ones(40) / 40, 'same') + 1e-14)
spk_m = binary_closing(sp, np.ones(13, bool)); spk_m = np.convolve(spk_m.astype(float), np.ones(11), 'same') > 0
CAP = np.full(len(ve), VMED - 8.5)
CAP = np.where(spk_m, np.minimum(CAP, V400 - 14.0), CAP)
GCAP = cap_bus(fx, CAP - 0.5)
fx = fx * GCAP
fx = fx + amb

# ---------- мастер: -14 LUFS ----------
for _ in range(2):
    dg = MIX_TARGET + 0.2 - lufs(voice + music + fx)
    vg *= 10 ** (dg / 20); voice, vgr = limiter(voice_raw * vg, -1.5, 0.005, 0.08)
    voice, NCLK2 = declick(voice, passes=3)
    music *= 10 ** (dg / 20); fx *= 10 ** (dg / 20); amb *= 10 ** (dg / 20)
mix = voice + music + fx
out_mix, mgr = limiter(mix, -1.3, 0.005, 0.12)
os.makedirs(os.path.dirname(OUT), exist_ok=True)
sf.write(OUT, out_mix.T, SR, subtype='PCM_16')
for nm, s in (('voice', voice), ('music', music), ('fx', fx)): sf.write(A('audio', f'stem_{nm}.wav'), s.T, SR, subtype='PCM_16')

# ---------- самопроверка ----------
def env50(y):
    a = y.mean(0); h = int(0.05 * SR); f = len(a) // h; return 20 * np.log10(np.sqrt((a[:f * h].reshape(f, h) ** 2).mean(1)) + 1e-9)
v50 = env50(voice); f50 = env50(fx); vact = v50 > v50.max() - 35; vmed = float(np.median(v50[vact]))
EV = []   # слышимые события: +10 дБ над минимумом предыдущих 0,3 с, громче -45 dBFS
for i in range(6, len(f50)):
    if f50[i] > -45 and f50[i] - f50[i - 6:i].min() > 10 and (not EV or i * 0.05 - EV[-1] > 0.3): EV.append(round(float(i * 0.05), 2))
v400 = 10 * np.log10(np.convolve(10 ** (v50 / 10), np.ones(8) / 8, 'same') + 1e-12); mm = min(len(v50), len(f50))
spk5 = vact[:mm] & (v50[:mm] > vmed - 12); dsp = (v400[:mm] - f50[:mm])[spk5] if spk5.any() else np.array([99.0])
am50 = env50(amb); AMBX = []
for i in range(6, len(am50)):
    if am50[i] > -80 and am50[i] - am50[i - 6:i].min() > 6: AMBX.append(round(float(i * 0.05), 2))
MU = under_speech(voice, music) if HAS_MUSIC else None
SIBR = rev_sib(out_mix); clicks = click_times(out_mix)
L_MIX = lufs(out_mix); TP = 20 * np.log10(tpeak(out_mix))
EV_MAX = max(6, int(round(16 * DUR / 60)))
for x in LOG: print(f'{x[0]:6.2f}  {x[1]:<14} {x[2]:<4}  {x[3]:6.1f} дБ к голосу  на речи {x[4]}  пик {x[6]:6.2f}  {x[5]}')
rep = {'lufs': round(L_MIX, 2), 'true_peak': round(TP, 2), 'voice_lufs': round(lufs(voice), 2),
       'music_under_voice_db': None if MU is None else round(MU, 1), 'fx_events': len(EV), 'fx_events_max': EV_MAX, 'fx_event_times': EV,
       'fx_max_vs_voice_db': round(float(f50.max() - vmed), 1), 'fx_under_speech_min_db': round(float(dsp.min()), 1),
       'amb_max_vs_voice_db': round(float(am50.max() - vmed), 1), 'amb_onsets': AMBX, 'sibilance': round(SIBR, 3), 'clicks': len(clicks),
       'problems': PROBLEMS}
json.dump(rep, open(A('audio', 'mix_report.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=float)
print(json.dumps(rep, ensure_ascii=False, indent=1, default=float))
FAIL = list(PROBLEMS)
if len(EV) > EV_MAX: FAIL.append(f'слишком много слышимых эффектов: {len(EV)} > {EV_MAX} (~15 в минуту) — уберите лишние')
if f50.max() > vmed - 8.0: FAIL.append('эффект ближе 8 дБ к голосу')
if dsp.min() < 13.0: FAIL.append('под речью эффекты ближе 13 дБ к голосу')
if am50.max() > vmed - 30 or AMBX: FAIL.append('подложка громкая или с всплесками')
if MU is not None and not (18.0 <= MU <= 22.0): FAIL.append(f'музыка под голосом {MU:.1f} дБ, нужно 18–22')
if SIBR >= 0.30: FAIL.append('голос шипит (свистящие)')
if not (-14.3 <= L_MIX <= -13.7): FAIL.append(f'громкость {L_MIX:.2f} LUFS, нужно -14 ± 0,3')
if TP > -1.2: FAIL.append(f'true peak {TP:.2f} dBTP > -1.2')
if len(clicks) > 3: FAIL.append(f'щелчки: {len(clicks)}')
if FAIL:
    print('\nНЕ ПРОШЛО:'); [print('  -', f) for f in FAIL]; sys.exit(1)
print('ok', OUT)
