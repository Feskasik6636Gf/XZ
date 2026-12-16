#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Пакет для независимого проверяющего (references/REVIEW.md): всё, что ему нужно, в одной новой папке review/rN/.

  python tools/review.py pack out/film.mp4 [--from 120 --to 300]   # -> review/rN/: листы, кадры каждые 0,5 с, замеры, звук, текст
                                                                  # (--from/--to — только кусок, для длинного ролика по актам)
  python tools/review.py last                    # путь к последнему пакету и его вердикту (review/rN/verdict.md)

Проверяющий получает ТОЛЬКО эту папку и планку (QUALITY.md) — без истории правок и без ваших объяснений.
"""
import glob, json, os, shutil, subprocess, sys

sys.stdout.reconfigure(encoding='utf-8', line_buffering=True)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REV = os.path.join(ROOT, 'review')

def run(*a): return subprocess.run([sys.executable, os.path.join(ROOT, 'tools', a[0]), *a[1:]], cwd=ROOT, capture_output=True, text=True, encoding='utf-8')

def pack(video):
    os.makedirs(REV, exist_ok=True)
    n = 1 + max([int(os.path.basename(p)[1:]) for p in glob.glob(os.path.join(REV, 'r*')) if os.path.basename(p)[1:].isdigit()] or [0])
    d = os.path.join(REV, f'r{n}'); os.makedirs(os.path.join(d, 'frames'))
    a = sys.argv
    if '--from' in a or '--to' in a:
        t0 = float(a[a.index('--from') + 1]) if '--from' in a else 0.0
        t1 = float(a[a.index('--to') + 1]) if '--to' in a else 1e9
        cut = os.path.join(d, 'piece.mp4')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(t0), '-t', str(t1 - t0), '-i', video, '-c:v', 'libx264', '-crf', '18', '-c:a', 'aac', cut], check=True)
        open(os.path.join(d, 'piece.txt'), 'w', encoding='utf-8').write(f'кусок ролика {t0}–{t1} с; секунды в именах кадров — от начала куска (+{t0})\n')
        video = cut
    # кадры каждые 0,5 с в 960 px — смотреть лица, руки, подписи
    subprocess.run(['ffmpeg', '-v', 'error', '-i', video, '-vf', 'fps=2,scale=960:-1', '-q:v', '3', os.path.join(d, 'frames', 'f%04d.jpg')])
    for i, p in enumerate(sorted(glob.glob(os.path.join(d, 'frames', 'f*.jpg')))):
        os.rename(p, os.path.join(d, 'frames', f't{i * 0.5:06.2f}.jpg'))
    # листы каждые 3 кадра (движение, склейки, удары) — во временную папку и сюда
    r = run('check.py', 'sheet', video, '--every', '3', '--cols', '6')
    for line in r.stdout.splitlines():
        if line.strip().endswith('.jpg') and os.path.exists(line.strip()): shutil.move(line.strip(), os.path.join(d, os.path.basename(line.strip())))
    m = run('check.py', 'measure', video); open(os.path.join(d, 'measure.txt'), 'w', encoding='utf-8').write(m.stdout)
    for src in ('audio/mix_report.json', 'voice/lines.json', 'script.md'):
        p = os.path.join(ROOT, src)
        if os.path.exists(p): shutil.copy2(p, os.path.join(d, os.path.basename(src)))
    bar = os.path.join(ROOT, 'tools', 'bar')
    if os.path.isdir(bar): shutil.copytree(bar, os.path.join(d, 'bar'))
    small = os.path.join(d, 'film_small.mp4')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', video, '-vf', 'scale=960:-1', '-c:v', 'libx264', '-crf', '28', '-c:a', 'aac', '-b:a', '96k', small])
    print('Пакет:', d)
    print('Дальше: новый агент-проверяющий с промптом из references/REVIEW.md, папка пакета =', d)
    return d

def last():
    ps = sorted(glob.glob(os.path.join(REV, 'r*')), key=lambda p: int(os.path.basename(p)[1:]) if os.path.basename(p)[1:].isdigit() else 0)
    if not ps: print('пакетов нет'); return
    v = os.path.join(ps[-1], 'verdict.md'); print(ps[-1]); print(open(v, encoding='utf-8').read() if os.path.exists(v) else '(вердикта ещё нет)')

if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['pack'] and len(a) > 1: pack(a[1])
    elif a[:1] == ['last']: last()
    else: print(__doc__)
