"""Character generator CLI.

  generate --age old --gender female --body fat --hair gray --hair-style bun --emotion happy
  generate --config my_hero.json
  generate --random [--seed 7] [--age child]
  generate --crowd 12 [--seed 100] [--gender female]

Each character goes to characters/<name>/: config.json, parts.npz, views/*.png, poses/*.png, sheet.jpg
"""
import os, sys, json, argparse, subprocess, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from engine import config as C

PY = os.environ.get("CHAR_PY") or ("/opt/bvenv/bin/python" if os.path.exists("/opt/bvenv/bin/python") else sys.executable)
OUT = os.path.join(ROOT, "characters")


def parse(argv):
    a = argparse.ArgumentParser(description="generate characters in the style of the six drawn characters")
    a.add_argument("--config"); a.add_argument("--name"); a.add_argument("--out", default=OUT)
    a.add_argument("--random", action="store_true"); a.add_argument("--crowd", type=int, default=0)
    a.add_argument("--seed", type=int)
    a.add_argument("--age", choices=C.AGES); a.add_argument("--gender", choices=C.GENDERS)
    a.add_argument("--body", help="comma list: " + ",".join(C.BODIES))
    a.add_argument("--height", type=float); a.add_argument("--muscle", type=float); a.add_argument("--fat", type=float)
    a.add_argument("--shoulders", type=float); a.add_argument("--arm-length", type=float)
    a.add_argument("--leg-length", type=float); a.add_argument("--width", type=float)
    a.add_argument("--skin", help="0..1 (light..dark), light/medium/tan/brown/dark or #hex")
    a.add_argument("--face-shape", choices=C.HEAD_SHAPES); a.add_argument("--face-width", type=float)
    a.add_argument("--nose", choices=C.NOSES); a.add_argument("--eyes", choices=C.EYES)
    a.add_argument("--eye-color"); a.add_argument("--brows", choices=C.BROWS)
    a.add_argument("--beard", choices=C.BEARDS); a.add_argument("--moustache", action="store_true")
    a.add_argument("--freckles", action="store_true"); a.add_argument("--scar", choices=C.SCARS)
    a.add_argument("--wrinkles", choices=("yes", "no"))
    a.add_argument("--hair", help="hair colour: " + ",".join(C.HAIR_COLORS) + " or #hex")
    a.add_argument("--hair-style", choices=C.HAIR_STYLES)
    a.add_argument("--top", choices=C.TOPS); a.add_argument("--bottom", choices=C.BOTTOMS)
    a.add_argument("--shoes", choices=C.SHOES)
    a.add_argument("--top-color"); a.add_argument("--bottom-color"); a.add_argument("--shoes-color")
    a.add_argument("--accent", help="colour of trims, stripes, hat band")
    a.add_argument("--acc", help="accessories, comma list: " + ",".join(C.ACCESSORIES))
    a.add_argument("--emotion", choices=C.EMOTIONS)
    a.add_argument("--views", help="comma list (default: all 10)"); a.add_argument("--poses", help="comma list (default: all 6)")
    a.add_argument("--samples", type=int, default=8); a.add_argument("--step", type=float, default=0.004)
    return a.parse_args(argv)


def from_args(a):
    cfg = {}
    for k in ("name", "age", "gender", "height", "muscle", "fat", "shoulders", "width", "emotion", "seed"):
        v = getattr(a, k)
        if v is not None:
            cfg[k] = v
    if a.arm_length is not None:
        cfg["arm_length"] = a.arm_length
    if a.leg_length is not None:
        cfg["leg_length"] = a.leg_length
    if a.body:
        cfg["body"] = a.body.split(",")
    if a.skin is not None:
        try:
            cfg["skin"] = float(a.skin)
        except ValueError:
            cfg["skin"] = a.skin
    face = {}
    for k, ak in (("shape", "face_shape"), ("width", "face_width"), ("nose", "nose"), ("eyes", "eyes"),
                  ("eye_color", "eye_color"), ("brows", "brows"), ("beard", "beard"), ("scar", "scar")):
        if getattr(a, ak) is not None:
            face[k] = getattr(a, ak)
    if a.moustache:
        face["moustache"] = True
    if a.freckles:
        face["freckles"] = True
    if a.wrinkles:
        face["wrinkles"] = a.wrinkles == "yes"
    if face:
        cfg["face"] = face
    hair = {}
    if a.hair:
        hair["color"] = a.hair
    if a.hair_style:
        hair["style"] = a.hair_style
    if hair:
        cfg["hair"] = hair
    out, cols = {}, {}
    for k in ("top", "bottom", "shoes"):
        if getattr(a, k):
            out[k] = getattr(a, k)
        if getattr(a, k + "_color"):
            cols[k] = getattr(a, k + "_color")
    if a.accent:
        cols["accent"] = a.accent
    if cols:
        out["colors"] = cols
    if out:
        cfg["outfit"] = out
    if a.acc is not None:
        cfg["accessories"] = [x for x in a.acc.split(",") if x]
    return cfg


def sensible(cfg):
    """defaults that follow from other choices (only where the config says nothing)"""
    c = json.loads(json.dumps(cfg))
    fem = c.get("gender") == "female"
    hair = c.setdefault("hair", {})
    if "style" not in hair:
        hair["style"] = "ponytail" if fem else "short"
    if "color" not in hair and c.get("age") == "old":
        hair["color"] = "gray"
    return c


def make(cfg, out_root=OUT, views=None, poses=None, samples=8, step=0.004, log=print):
    cfg = sensible(cfg)
    name = cfg.get("name") or "character"
    cdir = os.path.join(out_root, name)
    os.makedirs(cdir, exist_ok=True)
    full = C.full(cfg)
    json.dump(full, open(os.path.join(cdir, "config.json"), "w"), indent=2, ensure_ascii=False)
    t = time.time()
    r = subprocess.run([PY, "-I", os.path.join(HERE, "body.py"), os.path.join(cdir, "config.json"), cdir, str(step)],
                       capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr[-2000:])
    cmd = [PY, "-I", os.path.join(HERE, "render.py"), cdir, f"--samples={samples}"]
    if views is not None:
        cmd.append("--views=" + ",".join(views))
    if poses is not None:
        cmd.append("--poses=" + ",".join(poses))
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr[-3000:])
    log(f"{name}: done in {time.time() - t:.0f}s -> {cdir}")
    return cdir


def main(argv=None):
    a = parse(argv if argv is not None else sys.argv[1:])
    views = a.views.split(",") if a.views else None
    poses = a.poses.split(",") if a.poses is not None else None
    if poses == [""]:
        poses = []
    pinned = from_args(a)
    if a.config:
        pinned = C.merge(json.load(open(a.config)), pinned)
    if a.crowd:
        base = a.seed if a.seed is not None else int(time.time()) % 100000
        dirs = []
        for i in range(a.crowd):
            fx = {k: v for k, v in pinned.items() if k != "name"}
            cfg = C.random_config(base + i, **fx)
            cfg["name"] = f"{pinned.get('name', 'crowd')}_{base + i}"
            dirs.append(make(cfg, a.out, views, poses, a.samples, a.step))
        from engine.lineup import lineup
        lineup([os.path.join(d, "views", "front.png") for d in dirs],
               os.path.join(a.out, f"{pinned.get('name', 'crowd')}_{base}_lineup.png"))
        return
    if a.random:
        seed = a.seed if a.seed is not None else int(time.time()) % 100000
        fx = {k: v for k, v in pinned.items() if k != "name"}
        cfg = C.random_config(seed, **fx)
        cfg["name"] = pinned.get("name", f"random_{seed}")
    else:
        cfg = pinned
    make(cfg, a.out, views, poses, a.samples, a.step)


if __name__ == "__main__":
    main()
