#!/usr/bin/env python3
"""Mixkit fallback for sounds that Freesound CC0 didn't give: picks the first item of a category whose title has the keyword."""
import os, re, subprocess, sys
MAP = {'amb_river': ('nature', 'river'), 'amb_shop': ('ambience', 'store'), 'amb_crowd': ('crowd', 'crowd'), 'gulls': ('birds', 'gull'),
 'stampede': ('footsteps', 'run'), 'whoosh': ('whoosh', 'whoosh'), 'iv_rattle': ('metal', 'rattl'), 'stumble': ('footsteps', 'fall'),
 'ka_ching': ('cash', 'cash'), 'rewind': ('transition', 'rewind'), 'door_bell': ('bell', 'shop'), 'money_slap': ('hit', 'slap'),
 'box_thud': ('wood', 'drop'), 'whistle': ('sport', 'whistle'), 'stamp': ('hit', 'stamp'), 'pigeons': ('birds', 'wing'),
 'sparkle': ('magic', 'sparkle'), 'glass_chime': ('glass', 'chime'), 'shimmer': ('magic', 'shimmer'), 'shutter': ('camera', 'shutter'),
 'dog_bark': ('dog', 'bark'), 'ribbon_tear': ('paper', 'tear'), 'gasp': ('gasp', 'gasp'), 'slurp': ('eating', 'crunch')}
missing = [l.split('\t')[0].strip() for l in open(sys.argv[1]) if l.strip()] if os.path.exists(sys.argv[1]) else []
for name in missing:
    if name not in MAP: print('no map', name); continue
    cat, kw = MAP[name]
    out = subprocess.run([sys.executable, 'tools/mk.py', 'list', cat], capture_output=True, text=True).stdout.splitlines()[1:]
    rows = [r.split(' ', 1) for r in out if r[:1].isdigit()]
    pick = next((r[0] for r in rows if kw in r[1].lower()), rows[0][0] if rows else None)
    print(name, cat, kw, '->', pick, next((r[1] for r in rows if r[0] == pick), ''))
    if pick: subprocess.run([sys.executable, 'tools/mk.py', 'get', f'{pick}={name}'])
