#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Автопроверки против планки (references/QUALITY.md). Код выхода 1 = не прошло.

  python tools/check.py qa out/film_video.log          # лог рендера: T-позы, руки сквозь головы, нет клипа/модели, подписи у края
  python tools/check.py measure out/film.mp4 [--holds 12.3,40.1]   # картинка: яркость, насыщенность, движение, статика, склейки
  python tools/check.py sheet out/film.mp4 [--every 6] [--cols 6] [--from 0 --to 20]   # контактные листы -> out/sheets/*.jpg
  python tools/check.py phone out/film.mp4 12.4 30.1   # кадры уменьшенные до 640 px (читается ли на телефоне) -> out/phone/*.jpg
--holds: секунды начала СЫГРАННЫХ удержаний (слеза, шок крупно) — их статика разрешена (0,8–1,2 с).
"""
import json, os, re, subprocess, sys
import numpy as np

sys.stdout.reconfigure(encoding='utf-8', line_buffering=True)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FPS = 40

def flag(name, default=None):
    a = sys.argv
    return a[a.index(name) + 1] if name in a and a.index(name) + 1 < len(a) else default

def frames(path, w=480, h=270, t0=None, t1=None):
    cmd = ['ffmpeg', '-v', 'error']
    if t0 is not None: cmd += ['-ss', str(t0)]
    cmd += ['-i', path]
    if t1 is not None: cmd += ['-t', str(t1 - (t0 or 0))]
    cmd += ['-vf', f'scale={w}:{h}', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    raw = subprocess.run(cmd, capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)

# ------------------------------------------------------------------ qa
QA_BAD = [(r'QA_TPOSE', 'T-поза (руки горизонтально в стороны)'), (r'QA_HIT', 'рука сквозь голову/торс'),
          (r'\[cast\] no clip', 'нет такого клипа (имя с опечаткой) — стоит Idle'), (r'bind pose caught', 'поймана поза привязки'),
          (r'\[kit\] (no model|missing model)', 'модель не загружена'), (r'missing set asset', 'нет файла модели набора'),
          (r'QA_TEXT', 'подпись выходит из безопасной зоны кадра'), (r'\[words\]', 'нет слова в words.json'),
          (r'ASSET FAIL|A delayRender\(\) .{0,80}was called but not cleared|Timeout exceeded|Error:', 'ошибка загрузки/рендера')]
QA_SOFT = [(r'QA_SOLE', 'подошвы ниже земли (ок, если персонаж намеренно приседает/тонет; иначе поднять)')]

def qa(log):
    s = open(log, encoding='utf-8', errors='replace').read()
    s = re.sub(r'\x1b\[[0-9;]*m', '', s)
    bad = 0
    for pat, what in QA_BAD + QA_SOFT:
        hits = sorted(set(m.group(0)[:160] for m in re.finditer(pat + r'[^"\n]*', s)))
        if hits:
            soft = (pat, what) in QA_SOFT
            print(f'{"!" if soft else "X"} {what}: {len(hits)}')
            for h in hits[:8]: print('    ', h.strip())
            if not soft: bad += len(hits)
    print('QA: чисто' if not bad else f'QA: {bad} проблем — исправить до показа')
    return bad

# ------------------------------------------------------------------ measure (метод независимого проверяющего)
BAR = {'motion_median': (0.15, None), 'still_share': (0.03, 0.12), 'sat_mean': (0.26, 0.30), 'sat_hi_share': (None, 0.005),
       'sat_p90': (0.33, 0.37), 'bright_mean': (0.48, 0.52), 'bright_p10': (0.38, None), 'bright_p90': (0.60, 0.66),
       'shot_median': (1.0, 1.4)}

def measure(path, holds=()):
    F = frames(path).astype(np.float32) / 255.0
    n = len(F)
    Y = F[..., 0] * 0.299 + F[..., 1] * 0.587 + F[..., 2] * 0.114
    ch = np.array([np.mean(np.abs(Y[t] - Y[t - 1]) * 255 > 12) for t in range(1, n)])
    still = ch < 0.02
    runs = []; k = 0
    while k < len(still):
        if still[k]:
            j = k
            while j < len(still) and still[j]: j += 1
            if j - k >= 8: runs.append(((k + 1) / FPS, j - k))
            k = j
        else: k += 1
    bad_runs = [r for r in runs if not any(abs(r[0] - h) < 0.5 for h in holds) or r[1] > 36]
    def hist(f): return np.concatenate([np.histogram(f[..., c], 32, (0, 1))[0] for c in range(3)]).astype(np.float64)
    H = [hist(f) for f in F]; H = [h / h.sum() for h in H]
    cuts = []
    for t in range(1, n):
        if 0.5 * np.abs(H[t] - H[t - 1]).sum() > 0.35 and (not cuts or (t - cuts[-1]) / FPS > 0.2): cuts.append(t)
    shots = np.diff([0] + cuts + [n]) / FPS
    sub = F[::3]; mx = sub.max(-1); mn = sub.min(-1); S = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    smean = S.reshape(len(sub), -1).mean(1); vmean = mx.reshape(len(sub), -1).mean(1)
    r = {'frames': n, 'motion_median': float(np.median(ch)), 'still_share': float(still.mean()), 'static_runs_8plus': runs,
         'unacted_static_runs': bad_runs, 'cuts': len(cuts), 'cuts_per_min': round(len(cuts) / (n / FPS) * 60, 1),
         'shot_median': float(np.median(shots)) if len(shots) else 0, 'sat_mean': float(S.mean()), 'sat_hi_share': float((S > 0.78).mean()),
         'sat_p90': float(np.percentile(smean, 90)), 'bright_mean': float(vmean.mean()), 'bright_p10': float(np.percentile(vmean, 10)),
         'bright_p90': float(np.percentile(vmean, 90))}
    fails = []
    for k_, (lo, hi) in BAR.items():
        v = r[k_]
        if (lo is not None and v < lo) or (hi is not None and v > hi): fails.append(f'{k_} = {v:.3f}, планка {lo}..{hi}')
    if bad_runs: fails.append(f'статичные серии ≥ 8 кадров без сыгранного удержания: {[(round(a, 2), b) for a, b in bad_runs]}')
    if n / FPS >= 20 and not (22 <= r['cuts_per_min'] <= 36): fails.append(f'склеек в минуту {r["cuts_per_min"]}, планка 25–34')
    r['fails'] = fails
    out = os.path.join(ROOT, 'out', 'measure.json'); os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(r, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for k_ in ['motion_median', 'still_share', 'cuts_per_min', 'shot_median', 'sat_mean', 'sat_hi_share', 'sat_p90', 'bright_mean', 'bright_p10', 'bright_p90']:
        print(f'  {k_:14s} {r[k_]:.3f}' + (f'   (планка {BAR[k_][0]}..{BAR[k_][1]})' if k_ in BAR else ''))
    print('  статичные серии:', [(round(a, 2), b) for a, b in runs])
    if n / FPS < 20: print('  (кусок короче 20 с: склейки и доли статики — для справки)')
    print('ПРОШЛО' if not fails else 'НЕ ПРОШЛО:\n  - ' + '\n  - '.join(fails))
    return fails

# ------------------------------------------------------------------ sheets
def sheet(path, every=6, cols=6, t0=None, t1=None):
    from PIL import Image, ImageDraw
    F = frames(path, 320, 180, t0, t1); base = int(round((t0 or 0) * FPS))
    idx = list(range(0, len(F), every)); per = cols * 6
    d = os.path.join(ROOT, 'out', 'sheets'); os.makedirs(d, exist_ok=True)
    name = os.path.splitext(os.path.basename(path))[0]; outs = []
    for p in range(0, len(idx), per):
        chunk = idx[p:p + per]; rows = (len(chunk) + cols - 1) // cols
        im = Image.new('RGB', (cols * 320, rows * 196), (20, 20, 24)); dr = ImageDraw.Draw(im)
        for k, i in enumerate(chunk):
            x, y = (k % cols) * 320, (k // cols) * 196
            im.paste(Image.fromarray(F[i]), (x, y)); f = base + i
            dr.text((x + 4, y + 181), f'{f}  {f / FPS:.2f}s', fill=(230, 230, 230))
        o = os.path.join(d, f'{name}_{p // per + 1:02d}.jpg'); im.save(o, quality=85); outs.append(o); print(o)
    return outs

def phone(path, times):
    d = os.path.join(ROOT, 'out', 'phone'); os.makedirs(d, exist_ok=True)
    for t in times:
        o = os.path.join(d, f'p{float(t):06.2f}.jpg')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(t), '-i', path, '-frames:v', '1', '-vf', 'scale=640:-1', o]); print(o)

def main():
    a = sys.argv[1:]
    if not a: print(__doc__); return
    if a[0] == 'qa': sys.exit(1 if qa(a[1]) else 0)
    if a[0] == 'measure':
        holds = [float(x) for x in (flag('--holds', '') or '').split(',') if x]
        sys.exit(1 if measure(a[1], holds) else 0)
    if a[0] == 'sheet':
        t0 = flag('--from'); t1 = flag('--to')
        sheet(a[1], int(flag('--every', '6')), int(flag('--cols', '6')), float(t0) if t0 else None, float(t1) if t1 else None); return
    if a[0] == 'phone': phone(a[1], a[2:]); return
    print(__doc__)

if __name__ == '__main__':
    main()
