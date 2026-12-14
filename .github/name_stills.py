import json, os, sys, shutil
p = json.load(open(sys.argv[1])); items = p.get('frames') or p.get('cells') or []
fs = sorted(f for f in os.listdir(sys.argv[2]) if f.endswith('.png'))
for k, f in enumerate(fs):
    it = items[k] if k < len(items) else k
    if isinstance(it, (int, float)): name = f'f{int(it):04d}.png'
    elif isinstance(it, dict): name = f'c{k:02d}_{it.get("id","x")}_{it.get("view","")}.png'
    else: name = f'd{k:02d}.png'
    shutil.move(os.path.join(sys.argv[2], f), os.path.join(sys.argv[3], name)); print(name)
