#!/usr/bin/env python3
"""Freesound: CC0-звуки по поисковым запросам через публичные страницы поиска (без ключа API) — превью HQ mp3.
Лицензия фильтруется на стороне Freesound (только Creative Commons 0); NonCommercial не берётся никогда.
usage: fs.py list.json out_dir   (list.json: [[name, query, max_seconds], ...])
Пишет out_dir/<name>.mp3 и out_dir/sources_fs.tsv (файл, id, автор, лицензия, ссылка). Не найдено — строка в missing.txt.
"""
import json, os, re, sys, time, urllib.parse, urllib.request, html

UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'}
def get(u, t=40):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t).read()

def search(q, maxd):
    f = 'license:"Creative Commons 0" duration:[0.2 TO %s]' % maxd
    u = 'https://freesound.org/search/?' + urllib.parse.urlencode({'q': q, 'f': f, 's': 'Rating (highest first)'})
    h = get(u).decode('utf-8', 'ignore')
    ids = []
    for m in re.finditer(r'https://cdn\.freesound\.org/previews/(\d+)/(\d+)_(\d+)-(?:lq|hq)\.(?:mp3|ogg)', h):
        key = (m.group(1), m.group(2), m.group(3))
        if key not in ids: ids.append(key)
    res = []
    for folder, sid, uid in ids:
        um = re.search(r'/people/([^/"\s]+)/sounds/%s/' % sid, h)
        res.append((f'https://cdn.freesound.org/previews/{folder}/{sid}_{uid}-hq.mp3', sid, html.unescape(urllib.parse.unquote(um.group(1))) if um else ''))
    print(f'search {q!r}: page {len(h)} chars, {len(res)} results')
    if not res:
        k = h.find('previews'); print('  page head:', re.sub(r'\s+', ' ', h[:600])); print('  near previews:', h[max(0, k - 300):k + 300] if k >= 0 else 'none')
    return res

def main():
    items = json.load(open(sys.argv[1])); od = sys.argv[2]; os.makedirs(od, exist_ok=True)
    src = open(os.path.join(od, 'sources_fs.tsv'), 'a', encoding='utf-8'); miss = open(os.path.join(od, 'missing.txt'), 'a')
    for name, q, maxd in items:
        ok = False
        try:
            res = search(q, maxd)
        except Exception as e:
            print('search failed', name, e); res = []
        for mp3, sid, user in res[:4]:
            try:
                if not user: print('no user for', sid); continue
                page = get(f'https://freesound.org/people/{urllib.parse.quote(user)}/sounds/{sid}/').decode('utf-8', 'ignore')
                if 'NonCommercial' in page or 'Creative Commons 0' not in page and 'publicdomain/zero' not in page:
                    print('skip (license)', name, sid); continue
                data = get(mp3)
                if len(data) < 2000: continue
                open(os.path.join(od, name + '.mp3'), 'wb').write(data)
                src.write(f'{name}.mp3\tfreesound #{sid}\t{user}\tCC0 1.0\thttps://freesound.org/people/{user}/sounds/{sid}/\n'); src.flush()
                print('ok', name, sid, user); ok = True; break
            except Exception as e:
                print('get failed', name, sid, e)
        if not ok: miss.write(name + '\n'); miss.flush(); print('MISSING', name)
        time.sleep(1.0)

if __name__ == '__main__':
    main()
