#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Звуки Mixkit и музыка Kevin MacLeod — скачиваются у вас (раздавать сами файлы лицензии не разрешают).

  python tools/mk.py list whoosh impact          # каталог категорий Mixkit: номер, название, длительность
  python tools/mk.py get 1489=whoosh_air 2150=blow   # скачать звуки в audio/sfx/<имя>.mp3 (+ строка в audio/sfx/sources.tsv)
  python tools/mk.py base                        # стартовый набор (удары, свисты, подъёмы, подложки) — ставит setup.py
  python tools/mk.py music Voltaic Protofunk     # музыка incompetech.com (CC BY 4.0) в audio/music/<имя>.mp3
  python tools/mk.py music --list                # проверенные треки под жанр

Категории Mixkit (часть адреса https://mixkit.co/free-sound-effects/<категория>/): whoosh, impact, hit, swoosh,
transition, cinematic, crowd, laugh, wind, city, ambience, footsteps, sport, basketball, water, glass, wood, metal,
cartoon, magic, boom, explosion, gasp, applause, door, car, nature, birds, rain, school, kitchen, office ...
"""
import os, re, sys, urllib.request, urllib.parse

sys.stdout.reconfigure(encoding='utf-8', line_buffering=True)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SFX = os.path.join(ROOT, 'audio', 'sfx'); MUS = os.path.join(ROOT, 'audio', 'music')
UA = {'User-Agent': 'Mozilla/5.0'}

# стартовый набор: то, на чём собран ролик-пример (номера Mixkit). Остальное ищите под сцену через list.
BASE = {'whoosh_air': 1489, 'whoosh_fast': 1492, 'whoosh_metal': 1485, 'riser_short': 790, 'riser_rev': 784, 'swell': 786,
        'fast_blow': 2655, 'big_impact': 788, 'blow': 2150, 'deep_impact': 1143, 'wood_hit': 2182, 'ball_ground': 2083,
        'gasp_male': 966, 'teens_laugh': 429, 'amb_city': 2932, 'amb_wind': 2658, 'amb_night': 2678}
# музыка incompetech.com (Kevin MacLeod, CC BY 4.0 — в описание ролика: "Music: Kevin MacLeod (incompetech.com), CC BY 4.0")
MUSIC = {'Voltaic': 'напор, электроника — холодное открытие, действие', 'Protofunk': 'лёгкий фанк — объяснение, флешбэк',
         'Funkorama': 'фанк, юмор', 'Rocket_Power': 'спорт, подъём', 'Pump': 'тренировка, рост', 'Getting_it_Done': 'работа, монтаж «день за днём»',
         'Movement_Proposition': 'загадка, напряжение', 'Hitman': 'нуар, интрига', 'Latin_Industries': 'бодрый ритм',
         'Overworld': 'приключение', 'Ether_Vox': 'тайна, космос', 'Blip_Stream': 'лёгкая электроника', 'Funk_Game_Loop': 'игровой фанк',
         'Bossa_Antigua': 'спокойно, финал'}

def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read()

def sfx_get(pairs):
    os.makedirs(SFX, exist_ok=True); src = os.path.join(SFX, 'sources.tsv')
    have = open(src, encoding='utf-8').read() if os.path.exists(src) else ''
    for name, i in pairs:
        out = os.path.join(SFX, name + '.mp3')
        if os.path.exists(out) and os.path.getsize(out) > 1000: print('есть', name); continue
        try: data = get(f'https://assets.mixkit.co/active_storage/sfx/{i}/{i}-preview.mp3')
        except Exception as e: print('НЕ СКАЧАЛОСЬ', name, i, e); continue
        open(out, 'wb').write(data)
        line = f'{name}.mp3\tmixkit.co sfx #{i}\tMixkit Sound Effects Free License\thttps://mixkit.co/free-sound-effects/\n'
        if line not in have: open(src, 'a', encoding='utf-8').write(line)
        print('ok', name, len(data) // 1024, 'KB')

def main():
    a = sys.argv[1:] or ['help']
    if a[0] == 'list':
        for cat in a[1:]:
            try: h = get(f'https://mixkit.co/free-sound-effects/{cat}/').decode('utf-8', 'ignore')
            except Exception as e: print(cat, 'ERR', e); continue
            items = re.findall(r'sfx/(\d+)/\d+-preview\.mp3', h)
            titles = re.findall(r'item-grid-card__title[^>]*>\s*(?:<a[^>]*>)?\s*([^<]+)', h)
            durs = re.findall(r'item-grid-sfx-preview__meta-time[^>]*>\s*([^<]+)', h)
            seen = []
            for i in items:
                if i not in seen: seen.append(i)
            print('==', cat, len(seen))
            for k, i in enumerate(seen[:48]): print(i, titles[k].strip() if k < len(titles) else '?', durs[k].strip() if k < len(durs) else '')
    elif a[0] == 'get':
        sfx_get([(x.split('=')[1], int(x.split('=')[0])) for x in a[1:]])
    elif a[0] == 'base':
        sfx_get(list(BASE.items()))
    elif a[0] == 'music':
        if len(a) == 1 or a[1] == '--list':
            for k, v in MUSIC.items(): print(f'{k:22s} {v}')
            return
        os.makedirs(MUS, exist_ok=True)
        for n in a[1:]:
            out = os.path.join(MUS, n + '.mp3')
            if os.path.exists(out): print('есть', n); continue
            data = None
            for nm in dict.fromkeys([n, n.replace('_', ' ')]):
                try: data = get('https://incompetech.com/music/royalty-free/mp3-royaltyfree/' + urllib.parse.quote(nm) + '.mp3'); break
                except Exception as e: print('НЕ СКАЧАЛОСЬ', nm, e)
            if data is None: continue
            open(out, 'wb').write(data)
            open(os.path.join(MUS, 'sources.tsv'), 'a', encoding='utf-8').write(
                f'{n}.mp3\t{n.replace("_", " ")} — Kevin MacLeod (incompetech.com)\tCC BY 4.0\thttps://incompetech.com/\n')
            print('ok', n, len(data) // 1024, 'KB')
    else:
        print(__doc__)

if __name__ == '__main__':
    main()
