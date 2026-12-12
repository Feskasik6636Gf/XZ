"""Character config: defaults, presets, random characters and the numeric parameters
that the generator (body.py) and the rig (rig.py) read.

A config is plain JSON. Everything has a default, so {"age": "old"} is a valid config.
"""
import copy
import colorsys
import random

AGES = ("child", "teen", "adult", "old")
GENDERS = ("male", "female")
BODIES = ("normal", "muscular", "thin", "fat", "tall", "short", "broad", "longarms")
HEAD_SHAPES = ("oval", "round", "square", "long")
NOSES = ("straight", "small", "long", "bulb", "hook", "wide")
EYES = ("normal", "big", "narrow")
BROWS = ("normal", "thin", "thick")
BEARDS = ("none", "stubble", "short", "full", "goatee")
SCARS = ("none", "cheek", "brow")
HAIR_STYLES = ("bald", "buzz", "short", "quiff", "curly", "ponytail", "bun", "long", "bob")
TOPS = ("tank", "tshirt", "longsleeve", "jacket", "uniform", "dress", "none")
BOTTOMS = ("pants", "shorts", "capri", "skirt")
SHOES = ("sneakers", "boots", "slides", "none")
ACCESSORIES = ("belt", "bracelets", "glasses", "cap", "beanie")
EMOTIONS = ("neutral", "happy", "angry", "scared", "calm", "surprised", "crying", "sad", "laughing")

# named colours in the same palette family as the six drawn characters
HAIR_COLORS = {
    "black": "#1f1d25", "dark": "#3a2a26", "brown": "#6b4129", "chestnut": "#8a4a2a",
    "red": "#9c3a2e", "ginger": "#c0602f", "blond": "#efd497", "ash": "#c9b88e",
    "gray": "#aaa8cc", "white": "#f1ece6",
}
CLOTH_COLORS = {
    "red": "#e4252d", "blue": "#294e94", "navy": "#2e3757", "teal": "#5db59c", "green": "#2f7d47",
    "olive": "#6b6f3a", "yellow": "#f3c23a", "orange": "#e0782f", "purple": "#7c3a72", "pink": "#e58aa5",
    "white": "#f3eee6", "cream": "#e6d4aa", "gray": "#646b82", "black": "#26252d", "brown": "#6a4c34",
    "khaki": "#a89a6a", "denim": "#2e3d6e", "wine": "#8c3552",
}
EYE_COLORS = {"brown": "#3a2a22", "dark": "#1b120e", "blue": "#5f8aa8", "gray": "#5f707a",
              "green": "#4f7a4a", "hazel": "#7a5a2e", "light": "#a3b9c6"}
# skin scale 0 = lightest .. 1 = darkest (taken from the six characters)
SKIN_SCALE = ["#f6e6dc", "#f0d6c0", "#f3c59c", "#e1a985", "#d99b68", "#b87a4c", "#8a5634", "#5e3622"]

DEFAULT = {
    "name": "character",
    "age": "adult",            # child | teen | adult | old
    "gender": "male",          # male | female
    "body": ["normal"],        # any of BODIES
    "height": None,            # metres; None = from age and gender
    "muscle": None, "fat": None,   # 0..1 sliders, override "body"
    "shoulders": 1.0, "arm_length": 1.0, "leg_length": 1.0, "width": 1.0,
    "skin": 0.3,               # 0..1 on the scale, or "#hex"
    "face": {"shape": "oval", "width": 1.0, "nose": "straight", "eyes": "normal", "eye_color": "brown",
             "brows": "normal", "beard": "none", "moustache": False, "freckles": False, "scar": "none",
             "wrinkles": None},
    "hair": {"style": "short", "color": "brown"},
    "outfit": {"top": "tshirt", "bottom": "pants", "shoes": "sneakers",
               "colors": {"top": "teal", "bottom": "black", "shoes": "white", "accent": "white"}},
    "accessories": [],
    "emotion": "neutral",
    "seed": 0,
}


def merge(a, b):
    out = copy.deepcopy(a)
    for k, v in (b or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = merge(out[k], v)
        elif v is not None or k not in out:
            out[k] = copy.deepcopy(v)
    return out


def full(cfg):
    c = merge(DEFAULT, cfg)
    if isinstance(c["body"], str):
        c["body"] = [x for x in c["body"].replace(",", " ").split() if x]
    if isinstance(c["accessories"], str):
        c["accessories"] = [x for x in c["accessories"].replace(",", " ").split() if x]
    return c


# ------------------------------------------------------------------ colours
def hx(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def tohex(c):
    return "#" + "".join(f"{int(round(max(0, min(1, x)) * 255)):02x}" for x in c)


def mixc(a, b, t):
    a, b = hx(a), hx(b)
    return tohex([x + (y - x) * t for x, y in zip(a, b)])


def shadow_of(h):
    """the drawn characters' shadow colour: darker, a little cooler and more saturated"""
    r, g, b = hx(h)
    lum = 0.3 * r + 0.59 * g + 0.11 * b
    k = 0.60 + 0.20 * lum
    s = (r * k * 1.02, g * k * 0.93, b * k * 0.99)
    cool = hx("#5a4a7a")
    return tohex([x * 0.92 + c * 0.08 * k for x, c in zip(s, cool)])


def line_of(h):
    """darker line colour drawn inside a colour area (hair strands, seams)"""
    r, g, b = hx(h)
    hh, l, s = colorsys.rgb_to_hls(r, g, b)
    l = l * 0.62 if l > 0.25 else min(1, l + 0.12)
    return tohex(colorsys.hls_to_rgb(hh, l, s))


def pair(h):
    return (h, shadow_of(h))


def named(table, v, fallback):
    if isinstance(v, str) and v.startswith("#"):
        return v
    return table.get(v, table.get(fallback, fallback))


def skin_hex(v):
    if isinstance(v, str):
        if v.startswith("#"):
            return v
        v = {"light": 0.1, "fair": 0.2, "medium": 0.45, "tan": 0.6, "brown": 0.75, "dark": 0.9}.get(v, 0.3)
    v = max(0.0, min(1.0, float(v))) * (len(SKIN_SCALE) - 1)
    i = min(int(v), len(SKIN_SCALE) - 2)
    return mixc(SKIN_SCALE[i], SKIN_SCALE[i + 1], v - i)


# ------------------------------------------------------------------ numeric parameters
def params(cfg):
    """turn a config into the numbers the generator uses"""
    c = full(cfg)
    age, fem = c["age"], 1.0 if c["gender"] == "female" else 0.0
    body = set(c["body"])
    mus = 0.85 if "muscular" in body else 0.15 * (1 - fem)
    fat = 0.9 if "fat" in body else 0.0
    thin = 0.85 if "thin" in body else 0.0
    if age == "old" and "thin" not in body and "muscular" not in body:
        fat = max(fat, 0.25)
    if age == "child":
        mus *= 0.3
    if c["muscle"] is not None:
        mus = float(c["muscle"])
    if c["fat"] is not None:
        fat = float(c["fat"])
    H = {"child": 1.14, "teen": 1.62, "adult": 1.80, "old": 1.70}[age]
    if fem:
        H -= {"child": 0.0, "teen": 0.05, "adult": 0.10, "old": 0.10}[age]
    if "tall" in body:
        H *= 1.09
    if "short" in body:
        H *= 0.90
    if c["height"]:
        H = float(c["height"])
    hs = {"child": 1.03, "teen": 0.98, "adult": 1.0, "old": 0.99}[age] * (1 - 0.06 * fem)
    # width/depth of the body relative to the canonical adult
    wf = {"child": 0.74, "teen": 0.88, "adult": 1.0, "old": 0.98}[age] * float(c["width"])
    df = {"child": 0.80, "teen": 0.90, "adult": 1.0, "old": 1.0}[age]
    sh = float(c["shoulders"]) * (1.14 if "broad" in body else 1.0) * (1 - 0.13 * fem) * (1 + 0.06 * mus)
    arm = float(c["arm_length"]) * (1.14 if "longarms" in body else 1.0) * {"child": 0.90, "teen": 0.97}.get(age, 1.0)
    leg = float(c["leg_length"]) * {"child": 0.84, "teen": 0.98, "adult": 1.0, "old": 0.97}[age]
    f = c["face"]
    beard = f["beard"] if not (age == "child" or (fem and f["beard"] == "none")) else "none"
    hair_col = named(HAIR_COLORS, c["hair"]["color"], "brown")
    skin = skin_hex(c["skin"])
    wrinkles = f["wrinkles"] if f["wrinkles"] is not None else (age == "old")
    cols = c["outfit"]["colors"]
    return dict(
        cfg=c, age=age, fem=fem, mus=mus, fat=fat, thin=thin, H=H, hs=hs, wf=wf, df=df, sh=sh, arm=arm, leg=leg,
        child=1.0 if age == "child" else 0.0, old=1.0 if age == "old" else 0.0,
        shape=f["shape"], face_w=float(f["width"]), nose=f["nose"], eyes=f["eyes"], brows=f["brows"],
        beard=beard, moustache=bool(f["moustache"]) and age != "child", freckles=bool(f["freckles"]),
        scar=f["scar"], wrinkles=bool(wrinkles),
        hair=c["hair"]["style"], hair_col=hair_col, skin=skin,
        eye_col=named(EYE_COLORS, f["eye_color"], "brown"),
        top=c["outfit"]["top"], bottom=c["outfit"]["bottom"], shoes=c["outfit"]["shoes"],
        c_top=named(CLOTH_COLORS, cols.get("top", "teal"), "teal"),
        c_bottom=named(CLOTH_COLORS, cols.get("bottom", "black"), "black"),
        c_shoes=named(CLOTH_COLORS, cols.get("shoes", "white"), "white"),
        c_accent=named(CLOTH_COLORS, cols.get("accent", "white"), "white"),
        acc=set(c["accessories"]), emotion=c["emotion"],
    )


# ------------------------------------------------------------------ random characters
def random_config(seed=None, **fixed):
    """a random but sensible character; keyword args pin any top-level field"""
    r = random.Random(seed)
    age = fixed.get("age") or r.choices(AGES, (2, 2, 5, 2))[0]
    gender = fixed.get("gender") or r.choice(GENDERS)
    fem = gender == "female"
    body = fixed.get("body") or [r.choices(["normal", "muscular", "thin", "fat"], (5, 2, 2, 2))[0]]
    if isinstance(body, str):
        body = [body]
    body = list(body)
    if age == "child" and "muscular" in body:
        body = ["normal"]
    if r.random() < 0.2:
        body.append(r.choice(["tall", "short", "broad", "longarms"]))
    if age == "old":
        hcol = r.choice(["gray", "white", "gray", "ash"])
    else:
        hcol = r.choice(list(HAIR_COLORS)[:8])
    if fem:
        style = r.choice(["ponytail", "bun", "long", "bob", "curly", "short"])
    else:
        style = r.choice(["short", "quiff", "buzz", "curly", "short", "bald" if age in ("adult", "old") else "buzz"])
    beard = "none"
    if not fem and age in ("adult", "old"):
        beard = r.choices(BEARDS, (5, 2, 2, 2, 1))[0]
    if fem:
        top = r.choice(["tank", "tshirt", "longsleeve", "jacket", "dress", "uniform"])
    else:
        top = r.choice(["tank", "tshirt", "longsleeve", "jacket", "uniform"])
    bottom = "skirt" if (fem and top != "dress" and r.random() < 0.3) else r.choice(["pants", "pants", "shorts", "capri"])
    if top == "uniform":
        bottom = "pants"
    cnames = list(CLOTH_COLORS)
    ctop = r.choice(cnames)
    cbot = r.choice([x for x in ("black", "denim", "navy", "gray", "khaki", "brown", "olive", "cream") if x != ctop])
    acc = [a for a in ACCESSORIES if r.random() < 0.18]
    if "cap" in acc and "beanie" in acc:
        acc.remove("beanie")
    cfg = {
        "name": fixed.get("name", f"random_{seed}"),
        "age": age, "gender": gender, "body": body,
        "skin": round(r.random(), 2),
        "face": {"shape": r.choice(HEAD_SHAPES), "width": round(r.uniform(0.94, 1.08), 2),
                 "nose": r.choice(NOSES), "eyes": r.choice(EYES), "eye_color": r.choice(list(EYE_COLORS)),
                 "brows": r.choice(BROWS), "beard": beard,
                 "moustache": (not fem and age in ("adult", "old") and r.random() < 0.2),
                 "freckles": r.random() < 0.2, "scar": r.choices(SCARS, (8, 1, 1))[0]},
        "hair": {"style": style, "color": hcol},
        "outfit": {"top": top, "bottom": bottom, "shoes": r.choice(["sneakers", "sneakers", "boots", "slides"]),
                   "colors": {"top": ctop, "bottom": cbot, "shoes": r.choice(["white", "black", "brown", "yellow", "navy"]),
                              "accent": r.choice(["white", "red", "yellow", "teal", "black"])}},
        "accessories": acc,
        "emotion": r.choice(EMOTIONS),
        "seed": seed or 0,
    }
    return merge(cfg, {k: v for k, v in fixed.items() if k not in ("age", "gender", "body")})
