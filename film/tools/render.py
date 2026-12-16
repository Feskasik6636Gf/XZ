#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Рендер. Всегда ОДИН процесс рендера на машине; вкладок (concurrency) 1, максимум 2 — больше даёт белые кадры.

  python tools/render.py stills 12 40 75 [--debug "view:..."]   # отдельные кадры фильма одним рендером -> out/stills/f0012.png ...
  python tools/render.py range 3.2 5.0 [--name sc04]            # кусок фильма (секунды) -> out/sc04.mp4 + проверка лога
  python tools/render.py full [--chunk 20]                      # весь фильм кусками по 20 с (out/parts/, готовые куски не перерендериваются —
                                                                # после сбоя просто запустить снова) -> out/film_video.mp4, затем mux
  python tools/render.py mux                                    # out/film_video.mp4 + audio/mix.wav -> out/film.mp4 + копия для телефона < 30 МБ
                                                                # (ролик длиннее 4 мин — копия частями film_phone_1.mp4, _2 … по ≤ 3 мин)
Флаги: --conc 2 (не больше 2), --frames (числа в range/stills — кадры, а не секунды).
"""
import json, os, re, shutil, subprocess, sys

sys.stdout.reconfigure(encoding='utf-8', line_buffering=True)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'out'); os.makedirs(OUT, exist_ok=True)
NPX = 'npx.cmd' if os.name == 'nt' else 'npx'
FPS = 40

def flag(name, default=None):
    a = sys.argv
    return a[a.index(name) + 1] if name in a and a.index(name) + 1 < len(a) else default

CONC = min(2, int(flag('--conc', '1')))

LOCK = os.path.join(os.path.expanduser('~'), '.whatif_render.lock')   # один рендер на машину, даже из разных папок

def alive(pid):
    if os.name == 'nt':
        r = subprocess.run(['tasklist', '/FI', f'PID eq {pid}', '/NH'], capture_output=True, text=True)
        return str(pid) in r.stdout
    try: os.kill(pid, 0); return True
    except OSError: return False

def lock():
    if os.path.exists(LOCK):
        try: pid = int(open(LOCK).read().split()[0])
        except Exception: pid = 0
        if pid and pid != os.getpid() and alive(pid):
            sys.exit(f'Уже идёт другой рендер (процесс {pid}, {LOCK}). Дождитесь его: два рендера сразу дают белые кадры.')
    open(LOCK, 'w').write(f'{os.getpid()} {ROOT}')

def unlock():
    try:
        if open(LOCK).read().split()[0] == str(os.getpid()): os.remove(LOCK)
    except Exception: pass

def remotion(args, log):
    cmd = [NPX, 'remotion', 'render', 'src/index.ts', *args, '--gl=swangle', f'--concurrency={CONC}', '--timeout=240000', '--log=verbose']
    print('>', ' '.join(cmd))
    with open(log, 'w', encoding='utf-8', errors='replace') as f:
        r = subprocess.run(cmd, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT)
    if r.returncode != 0:
        tail = open(log, encoding='utf-8', errors='replace').read()[-3000:]
        sys.exit(f'Рендер упал (лог {log}):\n{tail}')
    subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'check.py'), 'qa', log])

def dur():
    s = open(os.path.join(ROOT, 'src', 'film', 'film.ts'), encoding='utf-8').read()
    m = re.search(r'export const DUR\s*=\s*([\d.]+)', s)
    if m: return float(m.group(1))
    w = json.load(open(os.path.join(ROOT, 'voice', 'lines_timed.json'), encoding='utf-8'))
    return float(w['dur'])

def main():
    if len(sys.argv) < 2: print(__doc__); return
    c = sys.argv[1]; nums = [x for x in sys.argv[2:] if re.fullmatch(r'[\d.]+', x)]
    asframes = '--frames' in sys.argv
    tof = (lambda x: int(float(x))) if asframes else (lambda x: int(round(float(x) * FPS)))
    if c == 'stills':
        frames = [tof(x) for x in nums]; dbg = flag('--debug')
        items = [dbg] if dbg else frames
        d = os.path.join(OUT, 'stills', '_seq'); shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
        remotion(['Sampler', d, '--sequence', '--image-format=png', '--props=' + json.dumps({'frames': items})], os.path.join(OUT, 'stills.log'))
        pngs = sorted(f for f in os.listdir(d) if f.endswith('.png'))
        for k, f in enumerate(pngs):
            name = ('debug.png' if dbg else f'f{frames[k]:04d}.png')
            shutil.move(os.path.join(d, f), os.path.join(OUT, 'stills', name)); print('  out/stills/' + name)
        shutil.rmtree(d, ignore_errors=True)
    elif c == 'range':
        a, b = tof(nums[0]), tof(nums[1]) - 1; name = flag('--name', f'r{a:04d}_{b:04d}')
        remotion(['Film', os.path.join(OUT, name + '.mp4'), f'--frames={a}-{b}', '--crf=18'], os.path.join(OUT, name + '.log'))
        print('готово: out/' + name + '.mp4')
    elif c == 'full':
        n = int(round(dur() * FPS)); step = int(float(flag('--chunk', '20')) * FPS)
        pd = os.path.join(OUT, 'parts'); os.makedirs(pd, exist_ok=True)
        parts = []
        for a in range(0, n, step):
            b = min(n, a + step) - 1; name = f'p{a:06d}_{b:06d}'; mp4 = os.path.join(pd, name + '.mp4'); done = mp4 + '.done'
            parts.append(mp4)
            if os.path.exists(done) and os.path.exists(mp4): print('  готов кусок', name); continue
            remotion(['Film', mp4, f'--frames={a}-{b}', '--crf=16'], os.path.join(pd, name + '.log'))
            open(done, 'w').write('ok')
        # старые куски от прошлой длины фильма не берём
        lst = os.path.join(pd, 'list.txt')
        open(lst, 'w', encoding='utf-8').write(''.join(f"file '{os.path.basename(x)}'\n" for x in parts))
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', os.path.join(OUT, 'film_video.mp4')], check=True, cwd=pd)
        print('  логи кусков: out/parts/*.log; после правки шотов удалите .done у нужных кусков (или всю папку out/parts)')
        mux()
    elif c == 'mux':
        mux()
    else:
        print(__doc__)

def mux():
    v = os.path.join(OUT, 'film_video.mp4'); a = os.path.join(ROOT, 'audio', 'mix.wav')
    if not os.path.exists(a): sys.exit('нет audio/mix.wav — сначала python tools/mix.py')
    full = os.path.join(OUT, 'film.mp4'); phone = os.path.join(OUT, 'film_phone.mp4')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', v, '-i', a, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', full], check=True)
    d = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', full], capture_output=True, text=True).stdout.strip())
    for f in os.listdir(OUT):
        if f.startswith('film_phone'): os.remove(os.path.join(OUT, f))
    # копия для телефона: каждый файл < 30 МБ; ролик до 4 мин — одним файлом, длиннее — частями по <= 3 мин
    nparts = 1 if d <= 240 else int(-(-d // 180))
    seg = d / nparts; outs = []
    for k in range(nparts):
        out = phone if nparts == 1 else os.path.join(OUT, f'film_phone_{k + 1}.mp4')
        kbps = int((28.0 * 8 * 1000) / seg - 128)
        kbps = max(700, min(kbps, 6000))
        vf = 'scale=1920:1080' if kbps >= 1500 else 'scale=1280:720'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{k * seg:.3f}', '-t', f'{seg:.3f}', '-i', full, '-vf', vf, '-c:v', 'libx264', '-preset', 'slow',
                        '-b:v', f'{kbps}k', '-maxrate', f'{int(kbps * 1.4)}k', '-bufsize', f'{kbps * 2}k', '-pix_fmt', 'yuv420p',
                        '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', out], check=True)
        outs.append(out)
    for p in [full, *outs]: print(f'{p}: {os.path.getsize(p) / 1e6:.1f} МБ')
    if any(os.path.getsize(p) >= 30e6 for p in outs): print('ВНИМАНИЕ: копия для телефона >= 30 МБ — запустите mux ещё раз')

if __name__ == '__main__':
    lock()
    try: main()
    finally: unlock()
