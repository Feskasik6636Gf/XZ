"""audio/events.json для всего фильма: первая минута как была (audio/events_m1.json) + звуки по битам актов 2-16.
usage: python tools/events_full.py   (читает audio/beats_full.json, src/film/words.json)"""
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = lambda *p: os.path.join(ROOT, *p)
M1 = json.load(open(A('audio/events_m1.json')))
B = json.load(open(A('audio/beats_full.json')))
W = json.load(open(A('src/film/words.json')))
DUR = 1054.6
# паузы речи (для «hit»): [конец слова + 0.03, начало следующего - 0.28]
P = [(W[i][1] + 0.03, W[i + 1][0] - 0.28) for i in range(len(W) - 1) if W[i + 1][0] - W[i][1] > 0.34]
BAD = [(236.0, 266.0), (324.7, 325.9), (536.6, 543.0), (624.4, 626.0), (835.6, 836.8)]
inpause = lambda t: any(a <= t <= b for a, b in P) and not any(a - 0.3 <= t <= b for a, b in BAD)
sfx = [e for e in M1['sfx'] if e['t'] < 59.5]
def add(t, name, cls='soft', **kw):
    if t >= DUR - 0.3: return
    if cls == 'hit' and not inpause(t): cls = 'mid'
    sfx.append({'t': round(t, 3), 'name': name, 'cls': cls, **kw})
prev = None
for i, b in enumerate(B):
    t, d, k, loc = b['t'], b['d'], b['k'], b['loc']; slow = b.get('slow', 0); v = b.get('v', 0)
    if prev and prev != loc:
        add(t - 0.12, 'warp' if (prev == 'lab' and loc == 'arena') or (prev == 'arena' and loc == 'lab') else 'whoosh_air', 'mid')
    prev = loc
    if k == 'fw':
        per = 0.6 / (0.4 if slow else 1)
        x = 0.1
        while x < d - 0.2: add(t + x, 'air_whistle', 'soft', maxd=0.5); add(t + x + 0.25, 'box_punch' if (int(x / per) + v) % 2 else 'body_punch', 'soft', maxd=0.5); x += per
    elif k == 'hp':
        h = 0.9 if slow else 0.35; add(t + h - 0.15, 'whoosh_fast', 'soft', maxd=0.5); add(t + h, 'punch_strong', 'hit', maxd=0.7)
    elif k == 'dg':
        add(t + (0.6 if slow else 0.25), 'whoosh_air' if slow else 'air_hit', 'soft', maxd=0.8)
    elif k == 'kd':
        add(t + 0.3, 'box_punch', 'hit', maxd=0.6); add(t + 0.85, 'deep_impact', 'soft', maxd=0.8)
    elif k == 'up':
        add(t + 0.25, 'breath', 'soft', maxd=1.2)
    elif k == 'kn':
        h = 0.7 if slow else 0.3; add(t + h - 0.12, 'whoosh_fast', 'soft', maxd=0.4); add(t + h, 'big_impact' if v % 2 else 'punch_strong', 'hit', maxd=0.9); add(t + h + 0.55, 'deep_impact', 'soft', maxd=0.8)
    elif k == 'tr':
        per = 1.2 if slow else 0.55; x = 0.15
        while x < d - 0.2: add(t + x, 'air_hit', 'soft', maxd=0.4); x += per
    elif k == 'bl':
        add(t + 0.25, 'glove_punch', 'hit', maxd=0.6); add(t + 0.1, 'whoosh_fast', 'soft', maxd=0.4)
    elif k == 'ns':
        add(t + 0.5, 'whoosh_fast', 'mid', maxd=0.5); add(t + 0.55, 'heart_single', 'soft')
    elif k == 'vd' and (i == 0 or B[i - 1]['k'] != 'vd'):
        add(t + 0.05, 'glitch', 'soft', maxd=1.0)
    elif k == 'vd':
        add(t + 0.25, 'box_punch', 'soft', maxd=0.4)
    elif k == 'cr':
        add(t + 0.1, 'crowd_win' if v % 2 else 'crowd_chant', 'soft', maxd=2.5)
    elif k == 'pd' and v % 2 == 0:
        add(t + 0.2, 'time_machine', 'soft', maxd=1.5)
    if b.get('ch') and len(b['ch']) <= 8:
        add(b.get('ca', t) - 0.05, 'whoosh_air', 'soft', maxd=0.5)
# сюжетные точки
for tt, nm, cls in [(180.1, 'beep', 'soft'), (180.85, 'beep', 'soft'), (181.6, 'beep', 'soft'), (183.4, 'machine_start', 'mid'), (184.2, 'riser_short', 'mid'),
                    (234.4, 'glitch', 'soft'), (390.2, 'heart_fast', 'soft'), (433.0, 'swell', 'soft'), (460.3, 'glitch', 'soft'), (489.0, 'riser_rev', 'soft'),
                    (528.8, 'breath', 'soft'), (530.5, 'heart_slow', 'soft'), (618.2, 'text_glitch', 'mid'), (629.6, 'heart_single', 'soft'),
                    (697.7, 'heart_single', 'soft'), (716.3, 'warp', 'mid'), (719.4, 'text_glitch', 'mid'), (750.0, 'text_glitch', 'mid'), (755.6, 'heart_single', 'mid'),
                    (757.0, 'door_slide', 'mid'), (769.7, 'heart_single', 'soft'), (875.6, 'crowd_chant', 'mid'), (894.2, 'bell', 'mid'), (895.3, 'bell', 'soft'),
                    (923.9, 'crowd_win', 'mid'), (941.5, 'bell', 'mid'), (942.8, 'crowd_win', 'mid'), (972.1, 'crowd_win', 'soft'), (973.7, 'camera_flash', 'soft'),
                    (982.2, 'swell', 'soft'), (1018.8, 'heart_single', 'mid')]:
    add(tt, nm, cls)
sfx.sort(key=lambda e: e['t'])
MUS = [(95.35, 176.9, 'Ether_Vox'), (184.5, 289.0, 'Voltaic'), (289.0, 356.9, 'Movement_Proposition'), (356.9, 432.8, 'Overworld'), (432.8, 493.8, 'Ether_Vox'),
       (493.8, 564.3, 'Getting_it_Done'), (564.3, 617.7, 'Hitman'), (617.7, 719.4, 'Voltaic'), (719.4, 755.5, 'Ether_Vox'), (755.5, 835.5, 'Movement_Proposition'),
       (835.5, 875.5, 'Pump'), (875.5, 944.1, 'Rocket_Power'), (944.1, 984.8, 'Ether_Vox'), (984.8, DUR, 'Bossa_Antigua')]
music = []
for m in M1['music']:
    m = dict(m)
    if m['file'].endswith('Pump.mp3'): m['to'] = 95.35; m['fade_out'] = 1.2
    music.append(m)
for a, b, n in MUS: music.append({'file': f'audio/music/{n}.mp3', 'from': a, 'to': b, 'fade_in': 0.8, 'fade_out': 1.2 if b < DUR else 3.0})
amb = [x for x in M1['amb'] if x[0] < 59.5]
last = amb[-1][1]
AMAP = {'lab': 'lab', 'arena': 'wind', 'yard': 'city', 'tourn': 'crowd'}
for b in B:
    a = AMAP[b['loc']]
    if a != last: amb.append([b['t'], a]); last = a
src = dict(M1['amb_src']); src['crowd'] = ['crowd_talk', 5000, 4.0]; src['lab'] = ['hum', 3000, 0.0]
ev = {**M1, 'dur': DUR, 'voice': {'file': 'voice/narr.wav'}, 'music': music, 'sfx': sfx, 'amb': amb, 'amb_src': src}
json.dump(ev, open(A('audio/events.json'), 'w'), ensure_ascii=False, indent=0)
print('sfx', len(sfx), 'hit', sum(e['cls'] == 'hit' for e in sfx), 'music', len(music), 'amb', len(amb))
open(A('audio/music.txt'), 'w').write(' '.join(sorted({os.path.basename(m['file'])[:-4] for m in music})))
EXTRA = {462: 'crowd_win', 363: 'crowd_chant', 364: 'crowd_talk', 432: 'camera_flash', 586: 'bell', 490: 'heart_single', 494: 'heart_slow', 493: 'heart_fast',
         221: 'beep', 2689: 'machine_start', 2693: 'time_machine', 2687: 'warp', 200: 'door_slide', 2685: 'glitch', 2950: 'text_glitch', 2232: 'breath',
         2155: 'punch_strong', 2153: 'body_punch', 2164: 'box_punch', 2053: 'glove_punch', 2142: 'air_hit', 2048: 'air_whistle', 2745: 'hum'}
open(A('audio/sfx_extra.txt'), 'w').write(' '.join(f'{i}={n}' for i, n in EXTRA.items()))
