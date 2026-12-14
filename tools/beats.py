"""Таблица шотов актов 2–16 по распознанной речи.
usage: python tools/beats.py words_full.json  -> src/film/beats.json, src/film/words.json (полные слова), audio/beats_sfx.json
Сегменты = предложения (длинные делятся), шаблон = правило по словам или ротация сцены, мел = словарь по фразам."""
import json, re, sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = json.load(open(sys.argv[1]))
W.sort(key=lambda w: w[0])
START = 59.6; END = 1053.49
# окна с ошибками распознавания: слова выбрасываем, режем ровно по 2 с
BAD = [(236.0, 265.9), (324.7, 325.9), (354.9, 355.0), (416.6, 416.7), (536.6, 543.0), (624.4, 626.0), (835.6, 836.8)]
bad = lambda t: any(a <= t < b for a, b in BAD)
ws = []
for w in W:
    if bad(w[0]): continue
    if ws and (w[0] < ws[-1][0] or (w[2] == ws[-1][2] and w[0] - ws[-1][0] < 0.05)): continue
    ws.append([round(w[0], 2), round(w[1], 2), w[2].strip()])
m1 = [w for w in json.load(open(os.path.join(ROOT, 'src/film/words_m1.json'))) if w[0] < START - 0.05]
json.dump(m1 + [w for w in ws if w[0] >= START - 0.05], open(os.path.join(ROOT, 'src/film/words.json'), 'w'))

# ---- сегменты ----
segs = []  # [t0, t1, text]
cur = []
for w in ws:
    if w[0] < START - 0.05: continue
    if cur and w[0] - cur[-1][1] > 0.6 and len(cur) > 2:
        segs.append(cur); cur = []
    cur.append(w)
    if re.search(r'[.!?]$', w[2]) or (re.search(r',$', w[2]) and w[1] - cur[0][0] > 2.6):
        segs.append(cur); cur = []
if cur: segs.append(cur)
out = []
for s in segs:
    t0, t1 = s[0][0], s[-1][1]
    if t1 - t0 > 3.6 and len(s) > 5:   # длинное — на 2-3 части по самым большим паузам или по середине
        k = max(2, round((t1 - t0) / 2.4)); pieces = [s]
        while len(pieces) < k:
            big = max(pieces, key=lambda p: p[-1][1] - p[0][0])
            if len(big) < 4: break
            gaps = [(big[i + 1][0] - big[i][1] + (0.3 if big[i][2].endswith(',') else 0) - abs(i - len(big) / 2) * 0.02, i) for i in range(1, len(big) - 2)]
            i = max(gaps)[1]; j = pieces.index(big); pieces[j:j + 1] = [big[:i + 1], big[i + 1:]]
        out += pieces
    else: out.append(s)
segs = [[p[0][0], p[-1][1], ' '.join(w[2] for w in p), p] for p in out]
# окна ошибок: ровная нарезка
for a, b in BAD:
    if b <= START: continue
    t = max(a, START)
    while t < b - 0.5: segs.append([t + 0.07, min(b, t + 2.0), '', []]); t += 2.0
segs.sort(key=lambda s: s[0])
# слишком короткие — склеиваем с предыдущим
m = []
for s in segs:
    if m and (s[0] - m[-1][0] < 0.95) and s[2] != '': m[-1][1] = s[1]; m[-1][2] += ' ' + s[2]; m[-1][3] += s[3]
    else: m.append(s)
segs = m

# ---- сцены ----
# (старт, параметры, ротация шаблонов)
SC = [
    (59.5, dict(loc='yard', o='rival', fc='worried', ofc='smug'), ['fw', 'kd', 'oc', 'up', 'fc', 'hp', 'os', 'dg']),
    (95.3, dict(loc='lab', ofc='calm'), ['lw', 'lt', 'fc', 'ltp', 'lw', 'pd']),
    (176.9, dict(loc='lab', lp='break_close'), ['pd', 'lwp']),
    (184.5, dict(loc='arena', o='bot', ofc='calm', fc='determined'), ['fw', 'hp', 'kd', 'up', 'oc', 'dg', 'fc', 'fw']),
    (232.0, dict(loc='arena', o='bot', ofc='calm', lp='sunset_front_warm'), ['fw', 'bl', 'hp', 'dg', 'oc', 'kn', 'fc']),
    (264.0, dict(loc='arena', o='foe', ofc='angry', lp='sunset_front_warm'), ['bl', 'fw', 'dg', 'oc', 'kn', 'fc', 'hp']),
    (289.0, dict(loc='arena', lp='sunset_low_back', fc='worried'), ['al', 'fc', 'tr', 'wk', 'fc', 'al']),
    (307.5, dict(loc='arena', lp='sunset_low_back', fc='worried', ofc='calm'), ['ocbot', 'ocfoe', 'ocrival', 'fc', 'al']),
    (325.9, dict(loc='arena', o='foe', ofc='angry', fc='calm', lp='sunset_side_long'), ['dg', 'kn', 'fc', 'hp', 'os', 'fc']),
    (356.9, dict(loc='arena', o='elena', ofc='determined', fc='determined', lp='sunset_front_warm'), ['oc', 'fw', 'hp', 'bl', 'kd', 'up', 'fc', 'os']),
    (413.6, dict(loc='yard', o='elena', ofc='determined', fc='determined', lp='overcast_leaves'), ['fw', 'bl', 'dg']),
    (421.5, dict(loc='arena', o='elena', ofc='determined', fc='determined', lp='sunset_side_long'), ['kn', 'kd', 'oc', 'fc', 'fw']),
    (432.8, dict(loc='arena', lp='sunset_low_back', fc='worried'), ['al', 'wk', 'fc', 'ch', 'al', 'tr']),
    (449.6, dict(loc='yard', lp='overcast_back', fc='worried'), ['wk', 'al', 'fc']),
    (458.3, dict(loc='arena', lp='sunset_low_back', fc='worried'), ['fc', 'al', 'ch', 'wk']),
    (493.8, dict(loc='arena', lp='sunset_side_long', fc='determined'), ['tr', 'fc', 'tr', 'al', 'ch']),
    (524.3, dict(loc='arena', lp='sunset_low_back', ex=0.62, fc='strain'), ['tr', 'fc', 'tr', 'ch']),
    (543.0, dict(loc='arena', lp='sunset_side_long', fc='calm'), ['ch', 'tr', 'fc', 'tr']),
    (564.3, dict(loc='arena', o='foe', ofc='angry', fc='calm', lp='sunset_front_warm'), ['dg', 'bl', 'kn', 'ocbot', 'fw', 'fc', 'dg', 'kn']),
    (594.3, dict(loc='arena', lp='sunset_low_back', fc='worried'), ['al', 'fc', 'wk', 'fc']),
    (617.7, dict(loc='arena', civ=0, o='clone', ofc='calm', fc='determined', lp='sunset_low_back'), ['ch', 'al', 'oc', 'fw', 'bl', 'dg', 'bl', 'fc', 'oc', 'fw', 'bl']),
    (671.0, dict(loc='arena', civ=0, o='clone', ofc='strain', fc='strain', lp='sunset_rim_closeup'), ['bl', 'fc', 'oc', 'fw']),
    (683.6, dict(loc='arena', civ=0, o='clone', ofc='calm', fc='calm', lp='sunset_rim_closeup'), ['fc', 'os', 'oc', 'fc', 'os']),
    (705.5, dict(loc='arena', civ=0, o='clone', ofc='shocked', fc='angry', lp='sunset_front_warm', slow=1), ['hp', 'kn']),
    (716.9, dict(loc='arena', civ=0, lp='sunset_low_back', fc='calm'), ['al', 'ch']),
    (722.8, dict(loc='arena', lp='sunset_low_back', fc='calm', ofc='calm'), ['ch', 'ocbot', 'ocfoe', 'ocelena', 'ocrival', 'occlone', 'fc']),
    (737.5, dict(loc='lab', lp='break_close', fc='closed'), ['pd']),
    (740.9, dict(loc='arena', o='foe', fc='angry', lp='sunset_side_long'), ['tr', 'hp']),
    (743.8, dict(loc='arena', o='elena', ofc='happy', fc='worried', lp='sunset_low_back'), ['up', 'al']),
    (746.1, dict(loc='arena', lp='sunset_low_back', fc='worried'), ['fc', 'al', 'ch']),
    (755.5, dict(loc='lab', o='open', fc='shocked'), ['pd', 'lwo', 'fc', 'lt', 'lwo', 'fc']),
    (787.4, dict(loc='lab', ofc='shocked', fc='calm'), ['ts', 'ts', 'ts', 'ts']),
    (806.1, dict(loc='lab', ofc='happy', fc='calm'), ['lw', 'lt', 'lw']),
    (817.6, dict(loc='lab', lp='break_close', ex=2.3, fc='worried'), ['fc', 'lw', 'fc']),
    (824.5, dict(loc='lab', fc='worried'), ['ns', 'fc']),
    (835.5, dict(loc='yard', lp='overcast_soft_key'), ['vd', 'vd', 'fc_lab', 'vd']),
    (869.5, dict(loc='lab', ofc='happy', fc='determined'), ['lt', 'fc']),
    (875.5, dict(loc='tourn', o='rival', cheer=0.9, ofc='smug', fc='calm'), ['cr', 'cr', 'cr', 'oc', 'oc', 'fc']),
    (894.1, dict(loc='tourn', o='rival', cheer=0.9, ofc='angry', fc='calm', slow=1), ['fw', 'dg', 'dg', 'bl', 'dg', 'oc', 'fw', 'dg', 'bl', 'os', 'oc']),
    (923.8, dict(loc='tourn', o='rival', cheer=1.0, ofc='strain', fc='calm'), ['cr', 'oc', 'dg', 'fc', 'dg', 'kn', 'cr', 'fw']),
    (944.1, dict(loc='tourn', o='rival', cheer=1.0, ofc='strain', fc='calm', lp='sunset_rim_closeup'), ['fc', 'cr', 'fc', 'oc', 'fc', 'al', 'fc']),
    (972.0, dict(loc='tourn', o='rival', cheer=1.0, fc='worried', lp='sunset_low_back'), ['cr', 'cr', 'fc', 'fc', 'ocelena', 'al']),
    (984.8, dict(loc='yard', o='doc', ofc='calm', fc='calm', lp='overcast_back', cheer=0), ['wk', 'oc', 'os', 'oc', 'fc', 'oc', 'hd', 'hd', 'fc', 'al', 'fc']),
    (1019.3, dict(loc='yard', lp='sunset_fence', fc='calm'), ['wk', 'al', 'fc', 'wk', 'al', 'ch', 'wk', 'al']),
]
# правила по словам (сильнее ротации): (regex, шаблон, доп. параметры)
RULES = [
    (r'\b(lost|knocked you down|collapsed|struck you|it knocked)\b', 'kd', {}),
    (r'\b(got up|stand up after)\b', 'up', {}),
    (r'\b(you defeated|defeat it|you struck|he fell|opponent fell|pushed him off)\b', 'kn', {}),
    (r'\b(dodge|let it pass|stepped between|fist passed|moved your head)\b', 'dg', {'slow': 1}),
    (r'\b(laughed)\b', 'oc', {'ofc': 'laugh'}),
    (r'\b(walked out|entered the arena|walked)\b', 'wk', {}),
    (r'\b(looked at your hands|seventeen-year-old hands)\b', 'hd', {}),
    (r'\b(smiled)\b', 'oc', {'ofc': 'happy'}),
    (r'\b(crowd|thousands of people|millions|cameras were flashing|shouting your name)\b', 'cr', {}),
]
CH = [  # (regex, мел)
    (r'^experience\.?$', 'опыт'), (r'marcus vale', 'Маркус'), (r'four years old', 'с 4 лет'), (r'thousands of fights', '1000 боёв'),
    (r'copy the 20 years', '20 лет'), (r'unbeatable', 'непобедимый'), (r'project eternity', 'проект Вечность'), (r'kronos chamber', 'камера Кронос'),
    (r'one hour outside', '1 час = 10 лет'), (r"wouldn't age", 'не стареет'), (r'accelerated experience', 'ускоренный опыт'), (r'only chance', 'шанс'),
    (r'memory overload', 'перегрузка памяти'), (r'psychological instability', 'нестабильность'), (r'identity distortion', 'искажение'),
    (r'starting with 10 years', '10 лет?'), (r'asked for 1,000', '1000!'), (r'signed the agreement', 'подписано'), (r'^ten, nine', '10... 9...'), (r'^eight, and', '8...'),
    (r'was a machine', 'машина'), (r'after a year', '1 год'), (r'after five years', '5 лет'), (r'became faster', 'быстрее'), (r'become adaptable', 'гибкость'),
    (r'every defeat', 'каждое поражение'), (r'by year 50\b', '50 лет'), (r'at year 100', '100 лет'), (r'name was elena', 'Элена'), (r'by the 100th', '100-й бой'),
    (r'\bfear\.', 'страх'), (r'next 200 years', '200 лет'), (r'part of the simulation', 'симуляция'), (r"wasn't a real person", 'ненастоящая'), (r'700 years', '700 лет'),
    (r'fight in darkness', 'во тьме'), (r'studied anatomy', 'анатомия'), (r'fewest mistakes', 'меньше ошибок'), (r'by year 500', '500 лет'), (r'feints', 'финт'),
    (r'better weapon', 'оружие?'), (r'final phase\. the', 'финальная фаза'), (r'human limit', 'предел'), (r'exactly like you', 'ты?'), (r'truly your equal', 'равный'),
    (r'lowered your guard', 'руки вниз'), (r'one hour remained', '1 час'), (r'subjective time', '1000 лет'), (r'24 hours', '24 часа'), (r'face was still 17', '17'),
    (r'balance\. perfect', 'идеально'), (r'final match was in three hours', '3 часа'), (r'^yes\.?$', 'да'), (r'millions more', 'миллионы'),
    (r'you had won', 'победа'), (r'thousand years of training had finally', '1000 лет'), (r'^no\.', 'нет'), (r'greatest lesson', 'главный урок'), (r'strongest person alive', 'сильнейший'), (r'thinking the same', 'он знает всё'),
]
def scene(t):
    s = SC[0]
    for x in SC:
        if x[0] <= t: s = x
    return s
beats = []; rot = {}
prev_t = START
for i, s in enumerate(segs):
    t0, t1, txt, wl = s
    t = START if i == 0 else round(max(prev_t + 0.6, t0 - 2 / 30), 3)
    sc = scene(t0); key = sc[0]
    b = {'t': t, **sc[1]}
    n = rot.get(key, 0); rot[key] = n + 1
    k = sc[2][n % len(sc[2])]
    low = txt.lower()
    for rx, kk, extra in RULES:
        if re.search(rx, low) and not (kk == 'cr' and b['loc'] != 'tourn') and not (kk in ('kd', 'kn', 'dg', 'up') and not b.get('o')) and b['loc'] not in ('lab',) and not (kk == 'kd' and b['loc'] == 'tourn'):
            k = kk; b.update(extra); break
    # раскрыть составные ключи
    if k.startswith('oc') and len(k) > 2: b['o'] = k[2:]; k = 'oc'
    if k == 'ltp': k = 'lt'; b['o'] = 'prof'
    if k == 'lwp': k = 'lw'; b['o'] = 'pod'
    if k == 'lwo': k = 'lw'; b['o'] = 'open'
    if k == 'fc_lab': k = 'fc'; b = {'t': t, 'loc': 'lab', 'fc': 'determined'}
    if k in ('lt',) and b.get('o') not in ('prof',): b['o'] = 'doc'
    b['k'] = k; b['v'] = i % 7
    for rx, c in CH:
        mm = re.search(rx, low)
        if mm:
            # время появления: начало слова, с которого начинается совпадение
            pos = low[:mm.start()].count(' ')
            b['ch'] = c; b['ca'] = round(wl[min(pos, len(wl) - 1)][0] if wl else t + 0.2, 2); break
    b['_txt'] = txt[:70]; b['_e'] = round(t1, 2)
    beats.append(b); prev_t = t
# конец каждого шота = начало следующего
for i, b in enumerate(beats): b['d'] = round((beats[i + 1]['t'] if i + 1 < len(beats) else END) - b['t'], 2)
json.dump([{k: v for k, v in b.items() if not k.startswith('_')} for b in beats], open(os.path.join(ROOT, 'src/film/beats.json'), 'w'), ensure_ascii=False)
json.dump(beats, open(os.path.join(ROOT, 'audio/beats_full.json'), 'w'), ensure_ascii=False)
import statistics
d = [b['d'] for b in beats]
print(f'шотов {len(beats)}, медиана {statistics.median(d):.2f} с, мин {min(d):.2f}, макс {max(d):.2f}, в минуту {len(beats) / ((END - START) / 60):.1f}')
for b in beats:
    if '-v' in sys.argv: print(f"{b['t']:7.2f} {b['d']:4.1f} {b['loc']:5} {b['k']:3} {b.get('o', ''):6} {b.get('ch', ''):14} | {b['_txt']}")
