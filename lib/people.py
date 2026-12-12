# people.py - anime-realistic adult humans (coach, judge, sprinters, tall woman, javelin thrower, crowd fans).
# build_person(kind, location, rotation_z, seed, **opts) -> dict(root, rig, parts, ...)
# Builds into the CURRENT scene (no reset, no lights/camera/world). Every object is prefixed "Ppl_<kind><n>_".
# Look: rigid "puppet" segments (thick toonlib inverted-hull outline at every joint like the reference),
#       one shared toon material (T.toon, rim=True, lavender shadow) whose colours come from a face-corner colour
#       attribute + per-object colour slots (custom props ppl_c1..ppl_c8) -> 1 shader for every person.
# Meshes / armature data / props are cached per variant and shared between instances (fast: ~0.05 s per extra person).
import bpy, bmesh, math, time, random, itertools
import numpy as np
from mathutils import Vector, Matrix, Quaternion, Euler
from mathutils.bvhtree import BVHTree
from mathutils import geometry as mgeo
import toonlib as T

VERSION = "p8"
KINDS = ("coach", "judge", "sprinter_blonde", "sprinter_dark", "tall_woman", "javelin", "fan")
SLOTS = ("skin", "hair", "top", "top2", "bottom", "shoes", "hat", "prop")
SLOT = {n: i + 1 for i, n in enumerate(SLOTS)}
INK = "#1b1829"
OL = 0.0055                    # body hull thickness (m) for a 1.78 m person
BONES = ["root", "hips", "spine", "chest", "neck", "head",
         "upper_arm.L", "forearm.L", "hand.L", "upper_arm.R", "forearm.R", "hand.R",
         "thigh.L", "shin.L", "foot.L", "thigh.R", "shin.R", "foot.R"]
I3 = Matrix.Identity(3)


# =============================================================== small helpers
def _c(h):
    r, g, b, _ = T.lin(h)
    return (r, g, b, 0.0)


def _s(name):
    return (0.5, 0.5, 0.5, SLOT[name] * 0.1)


def _spow(v, p):
    return np.sign(v) * np.abs(v) ** (2.0 / p)


def _sstep(e0, e1, x):
    t = np.clip((np.asarray(x, float) - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _ss(e0, e1, x):
    t = min(max((x - e0) / (e1 - e0), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def _nrm(v):
    v = np.asarray(v, float)
    return v / max(np.linalg.norm(v), 1e-12)


def _dense(xc, yc, x, passes=2):
    y = np.interp(x, xc, yc)
    for _ in range(passes):
        y[1:-1] = 0.25 * y[:-2] + 0.5 * y[1:-1] + 0.25 * y[2:]
    return y


_SPH = {}


def _sphere(seg=16, rings=10):
    k = (seg, rings)
    if k in _SPH:
        return _SPH[k]
    V = [(0, 0, 1)]
    for i in range(1, rings):
        th = math.pi * i / rings
        for j in range(seg):
            a = 2 * math.pi * j / seg
            V.append((math.sin(th) * math.cos(a), math.sin(th) * math.sin(a), math.cos(th)))
    V.append((0, 0, -1))
    V = np.array(V)
    F = []
    for j in range(seg):
        F.append([0, 1 + j, 1 + (j + 1) % seg])
    for i in range(rings - 2):
        for j in range(seg):
            a = 1 + i * seg + j
            b = 1 + i * seg + (j + 1) % seg
            c = 1 + (i + 1) * seg + (j + 1) % seg
            d = 1 + (i + 1) * seg + j
            F.append([a, d, c, b])
    bot = len(V) - 1
    last = 1 + (rings - 2) * seg
    for j in range(seg):
        F.append([bot, last + (j + 1) % seg, last + j])
    _SPH[k] = (V, F)
    return V, F


def _ellipsoid(c, r, seg=14, rings=9, R=None):
    D, F = _sphere(seg, rings)
    V = D * np.asarray(r, float)
    if R is not None:
        V = V @ np.array(R).T
    return V + np.asarray(c, float), F


def _loft(C, X, A, B, sides=16, p=2.0, phase=None, cap0="flat", cap1="flat", tv=None, D=None):
    """Rings: C (n,3) centres, X (n,3) first-axis hint, A/B half sizes along X / Y (Y = X x D).
    cap: None (open) | 'flat' | float (round cap length factor).  Returns V, F, ft (t per face), fs (side, -1 caps)."""
    C = np.asarray(C, float)
    n = len(C)
    A = np.full(n, A, float) if np.isscalar(A) else np.asarray(A, float)
    B = np.full(n, B, float) if np.isscalar(B) else np.asarray(B, float)
    if D is None:
        D = np.zeros_like(C)
        D[1:-1] = C[2:] - C[:-2]
        D[0] = C[1] - C[0]
        D[-1] = C[-1] - C[-2]
    D = np.broadcast_to(np.asarray(D, float), C.shape).copy()
    D /= np.maximum(np.linalg.norm(D, axis=1, keepdims=True), 1e-12)
    X = np.broadcast_to(np.asarray(X, float), C.shape).copy()
    X = X - D * (X * D).sum(1, keepdims=True)
    X /= np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-12)
    Y = np.cross(X, D)
    tv = np.linspace(0, 1, n) if tv is None else np.asarray(tv, float)
    Cs, Xs, Ys, As, Bs, Ts = [list(a) for a in (C, X, Y, A, B, tv)]
    m = 3
    tip0 = tip1 = None
    if cap0 is not None and not isinstance(cap0, str):
        r = 0.5 * (A[0] + B[0]) * cap0
        for k in range(1, m + 1):
            th = k * (math.pi / 2) / (m + 1)
            Cs.insert(0, C[0] - D[0] * r * math.sin(th)); Xs.insert(0, X[0]); Ys.insert(0, Y[0])
            As.insert(0, A[0] * math.cos(th)); Bs.insert(0, B[0] * math.cos(th)); Ts.insert(0, -0.01 * k)
        tip0 = C[0] - D[0] * r
    elif cap0 == "flat":
        tip0 = C[0]
    if cap1 is not None and not isinstance(cap1, str):
        r = 0.5 * (A[-1] + B[-1]) * cap1
        for k in range(1, m + 1):
            th = k * (math.pi / 2) / (m + 1)
            Cs.append(C[-1] + D[-1] * r * math.sin(th)); Xs.append(X[-1]); Ys.append(Y[-1])
            As.append(A[-1] * math.cos(th)); Bs.append(B[-1] * math.cos(th)); Ts.append(1 + 0.01 * k)
        tip1 = C[-1] + D[-1] * r
    elif cap1 == "flat":
        tip1 = C[-1]
    Cs, Xs, Ys = np.array(Cs), np.array(Xs), np.array(Ys)
    As, Bs, Ts = np.array(As), np.array(Bs), np.array(Ts)
    R = len(Cs)
    if phase is None:
        phase = -math.pi / sides
    phi = 2 * np.pi * np.arange(sides) / sides + phase
    sx, cy = _spow(np.sin(phi), p), _spow(np.cos(phi), p)
    V = (Cs[:, None, :] + Xs[:, None, :] * (As[:, None, None] * sx[None, :, None])
         + Ys[:, None, :] * (Bs[:, None, None] * cy[None, :, None])).reshape(-1, 3)
    i = np.arange(R - 1)[:, None]
    j = np.arange(sides)[None, :]
    j2 = (j + 1) % sides
    Q = np.stack([i * sides + j, i * sides + j2, (i + 1) * sides + j2, (i + 1) * sides + j], -1).reshape(-1, 4)
    F = Q.tolist()
    ft = list(np.repeat(0.5 * (Ts[:-1] + Ts[1:]), sides))
    fs = list(np.tile(np.arange(sides), R - 1))
    V = list(V)
    if tip0 is not None:
        ti = len(V); V.append(tip0)
        for jj in range(sides):
            F.append([ti, (jj + 1) % sides, jj]); ft.append(Ts[0]); fs.append(-1)
    if tip1 is not None:
        ti = len(V); V.append(tip1)
        b0 = (R - 1) * sides
        for jj in range(sides):
            F.append([ti, b0 + jj, b0 + (jj + 1) % sides]); ft.append(Ts[-1]); fs.append(-1)
    return np.array(V), F, np.array(ft), np.array(fs)


def _catmull(P, n=12):
    P = np.asarray(P, float)
    P2 = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    segs = len(P) - 1
    per = max(2, n // segs)
    for s in range(segs):
        p0, p1, p2, p3 = P2[s], P2[s + 1], P2[s + 2], P2[s + 3]
        for t in np.linspace(0, 1, per, endpoint=(s == segs - 1)):
            t2, t3 = t * t, t * t * t
            out.append(0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    return np.array(out)


# =============================================================== mesh accumulator
class _MB:
    def __init__(self):
        self.V, self.F, self.FC, self.FM, self.VW, self.VO, self.FS = [], [], [], [], [], [], []
        self.n = 0

    def add(self, V, F, col, w, ol=1.0, mat=0, smooth=True):
        V = np.asarray(V, float).reshape(-1, 3)
        b = self.n
        self.V.append(V)
        self.F.extend([[b + i for i in f] for f in F])
        if callable(col):
            raise TypeError
        if isinstance(col, tuple):
            self.FC.extend([col] * len(F))
        else:
            self.FC.extend(col)
        self.FM.extend([mat] * len(F))
        self.FS.extend([smooth] * len(F))
        if isinstance(w, str):
            d = {w: 1.0}
            self.VW.extend([d] * len(V))
        else:
            self.VW.extend(w)
        self.VO.extend([ol] * len(V) if np.isscalar(ol) else list(ol))
        self.n += len(V)

    def mirrored(self, start_v, start_f):
        """append an X-mirrored copy of verts/faces added since (start_v, start_f), .L -> .R weights."""
        V = np.vstack(self.V)[start_v:self.n].copy()
        V[:, 0] *= -1
        F = [[i - start_v for i in reversed(f)] for f in self.F[start_f:]]
        FC, FM, FS = self.FC[start_f:], self.FM[start_f:], self.FS[start_f:]
        VW = [{(k[:-2] + ".R" if k.endswith(".L") else k): v for k, v in d.items()} for d in self.VW[start_v:self.n]]
        VO = self.VO[start_v:self.n]
        b = self.n
        self.V.append(V)
        self.F.extend([[b + i for i in f] for f in F])
        self.FC.extend(FC); self.FM.extend(FM); self.FS.extend(FS)
        self.VW.extend(VW); self.VO.extend(VO)
        self.n += len(V)


def _make_mesh(name, mb, mats):
    V = np.vstack(mb.V).astype(np.float32)
    F = mb.F
    counts = np.fromiter((len(f) for f in F), np.int32, len(F))
    starts = np.zeros(len(F), np.int32)
    starts[1:] = np.cumsum(counts)[:-1]
    idx = np.fromiter(itertools.chain.from_iterable(F), np.int32, int(counts.sum()))
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(V))
    me.vertices.foreach_set("co", V.ravel())
    me.loops.add(len(idx))
    me.polygons.add(len(F))
    me.polygons.foreach_set("loop_start", starts)
    me.polygons.foreach_set("vertices", idx)
    me.update(calc_edges=True)
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", np.array(mb.FM, np.int32))
    me.polygons.foreach_set("use_smooth", np.array(mb.FS, bool))
    at = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    lc = np.repeat(np.array(mb.FC, np.float32), counts, axis=0)
    at.data.foreach_set("color", lc.ravel())
    return me


def _assign_groups(ob, mb):
    groups = {}
    for i, wd in enumerate(mb.VW):
        for b, w in wd.items():
            q = round(w * 20) / 20.0
            if q > 0:
                groups.setdefault(b, {}).setdefault(q, []).append(i)
    for i, o in enumerate(mb.VO):
        q = round(o * 20) / 20.0
        if q > 0:
            groups.setdefault("ppl_ol", {}).setdefault(q, []).append(i)
    for b, d in groups.items():
        g = ob.vertex_groups.get(b) or ob.vertex_groups.new(name=b)
        for q, ids in d.items():
            g.add(ids, q, "REPLACE")


# =============================================================== materials (one shared set)
def _toon_base(nt):
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    col = vc.outputs["Color"]
    for k in range(1, len(SLOTS) + 1):
        at = nt.nodes.new("ShaderNodeAttribute")
        at.attribute_type = "OBJECT"
        at.attribute_name = "ppl_c%d" % k
        cm = nt.nodes.new("ShaderNodeMath")
        cm.operation = "COMPARE"
        nt.links.new(vc.outputs["Alpha"], cm.inputs[0])
        cm.inputs[1].default_value = k * 0.1
        cm.inputs[2].default_value = 0.04
        mx = T.mix_rgba(nt)
        nt.links.new(cm.outputs[0], mx.inputs[0])
        nt.links.new(col, mx.inputs[6])
        nt.links.new(at.outputs["Color"], mx.inputs[7])
        col = mx.outputs[2]
    return col


def _materials():
    toon = bpy.data.materials.get("Ppl_Toon_" + VERSION)
    if toon is None:
        toon = T.toon("Ppl_Toon_" + VERSION, "#c0b8b0", base=_toon_base, rim=True, rim_amt=0.6)
    flat = bpy.data.materials.get("Ppl_Flat_" + VERSION)
    if flat is None:
        flat = bpy.data.materials.new("Ppl_Flat_" + VERSION)
        flat.use_nodes = True
        nt = flat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        em = nt.nodes.new("ShaderNodeEmission")
        nt.links.new(_toon_base(nt), em.inputs[0])
        nt.links.new(em.outputs[0], out.inputs[0])
        flat.diffuse_color = T.lin("#302830")
    ink = bpy.data.materials.get("Ppl_Ink_" + VERSION)
    if ink is None:
        ink = T.outline_mat(INK)
        ink.name = "Ppl_Ink_" + VERSION
    plain = bpy.data.materials.get("Ppl_ToonProp_" + VERSION)
    if plain is None:
        plain = T.toon("Ppl_ToonProp_" + VERSION, "#c0b8b0", base=_toon_base, rim=False)
    return toon, flat, ink, plain


def _outline_mod(ob, th, ink, nmat):
    s = ob.modifiers.new("Outline", "SOLIDIFY")
    s.thickness = th
    s.offset = 1.0
    s.use_flip_normals = True
    s.use_rim = False
    s.use_even_offset = False
    s.use_quality_normals = True
    s.material_offset = nmat
    if ob.vertex_groups.get("ppl_ol") is not None:
        s.vertex_group = "ppl_ol"
        s.thickness_vertex_group = 0.0
    ob["outline_base"] = float(th)
    return s


# =============================================================== kind specs
SKINS = ["#f2d6c4", "#e8c3a6", "#d7a986", "#b97f5c", "#8e5c42", "#6b4331", "#f0cdb5"]
HAIRC = ["#2a2228", "#46302a", "#6e4a30", "#9a5a34", "#d6bf8a", "#1e1a1e", "#7d5c46", "#b8b4b6"]
COATS = [("#cf5048", "#ece6d8"), ("#e3c34e", "#2b3a74"), ("#2f9a8f", "#e3c34e"), ("#3a64c4", "#2a3a78"),
         ("#52a65c", "#2c5a3c"), ("#e6dfcd", "#2f9a8f"), ("#2c3d7a", "#3a64c4"), ("#e0894a", "#5a3a2c"),
         ("#8a6bb8", "#e6dfcd")]
PANTS = ["#34508c", "#2f3b63", "#8b91a8", "#3c3d4a", "#4a5f9a", "#2a2c36"]
SHOES = ["#2a2a32", "#e8e6e0", "#5a4a40", "#3a3f5a", "#e8e6e0"]
UMB = {"yellow": "#e6c84a", "red": "#d4554c", "teal": "#2f9a8f", "blue": "#3a64c4"}

BASE_M = dict(sex="m", H=1.78, head=0.232, hipJ=0.92, neck=0.088, sh=0.19, ch=0.172, wa=0.148, hp=0.165, d=0.108,
              neck_r=0.050, ua=0.29, fa=0.255, hs=1.0, r_ua=(0.046, 0.038), r_fa=(0.040, 0.027),
              r_th=(0.082, 0.052), r_calf=0.056, r_ank=0.033, foot=0.26, bust=0.0, belly=0.0, delt=1.0,
              hw=0.073, hd=0.094, jaw=0.30)
BASE_F = dict(sex="f", H=1.68, head=0.222, hipJ=0.87, neck=0.084, sh=0.163, ch=0.150, wa=0.120, hp=0.170, d=0.098,
              neck_r=0.042, ua=0.27, fa=0.235, hs=0.9, r_ua=(0.039, 0.032), r_fa=(0.034, 0.024),
              r_th=(0.082, 0.050), r_calf=0.050, r_ank=0.029, foot=0.235, bust=0.024, belly=0.0, delt=0.9,
              hw=0.068, hd=0.090, jaw=0.24)


def _body(base, H=None, w=1.0, limb=1.0, legx=1.0, **over):
    b = dict(base)
    H = H or b["H"]
    lk = H / b["H"]
    hk = lk ** 0.45
    b["head"] *= hk
    b["hw"] *= hk
    b["hd"] *= hk
    b["hs"] *= lk ** 0.8
    for k in ("hipJ", "neck", "ua", "fa", "foot"):
        b[k] *= lk
    b["hipJ"] *= legx
    for k in ("sh", "ch", "wa", "hp", "d", "neck_r"):
        b[k] *= w * lk ** 0.5
    for k in ("r_ua", "r_fa", "r_th"):
        b[k] = tuple(v * limb * lk ** 0.5 for v in b[k])
    b["r_calf"] *= limb * lk ** 0.5
    b["r_ank"] *= limb * lk ** 0.5
    b.update(over)
    b["H"] = H
    b["torso"] = H - b["head"] - b["neck"] - b["hipJ"]
    b["k"] = lk
    return b


def _spec(kind, seed, opts):
    rng = random.Random(seed * 7919 + KINDS.index(kind))
    s = dict(kind=kind, seed=seed, props={}, scale=1.0)
    fc = dict(expr=opts.get("expression", "neutral"), glasses=False, mustache=False, iris="#4a3428",
              brow="#3a2a26", lash=False)
    if kind == "coach":
        s["body"] = _body(BASE_M, 1.78)
        s["pal"] = dict(skin="#f1d3bf", hair="#7b5236", top="#2c4a9c", top2="#e7c34a", bottom="#24366f",
                        shoes="#eeeef0", hat="#333333", prop="#33343c")
        s["garment"] = "track"
        s["hair"] = "side_part"
        s["headset"] = opts.get("headset", True)
        if opts.get("tablet", True):
            s["props"]["tablet"] = "L"
        fc["brow"] = "#4a3020"
    elif kind == "judge":
        s["body"] = _body(BASE_M, 1.74, belly=0.022, wa=0.165, hp=0.170, d=0.114, sh=0.184)
        s["pal"] = dict(skin="#efcfb2", hair="#a9a6aa", top="#e9dcb6", top2="#f6f4ee", bottom="#2b3a6c",
                        shoes="#2a2630", hat="#b8423a", prop="#d23a3a")
        s["garment"] = "shirt_tie"
        s["hair"] = "cap"
        fc.update(glasses=opts.get("glasses", True), mustache=opts.get("mustache", True), brow="#7a7478")
        if opts.get("flag", True):
            s["props"]["flag"] = opts.get("flag_hand", "R")
        if opts.get("reel", False):
            s["props"]["reel"] = "L"
            s["tape"] = float(opts.get("tape", 1.4))
    elif kind == "sprinter_blonde":
        s["body"] = _body(BASE_M, 1.80, w=0.93, limb=0.88)
        s["pal"] = dict(skin="#f0d4c0", hair="#e6d39c", top="#eeedf2", top2="#cc2f3c", bottom="#24232c",
                        shoes="#d9b13e", hat="#333333", prop="#888888")
        s["garment"] = "jacket_yoke"
        s["hair"] = "swept"
        fc.update(iris="#5a7a96", brow="#b89a60")
    elif kind == "sprinter_dark":
        s["body"] = _body(BASE_M, 1.86, w=1.0, limb=1.18, sh=0.215, ch=0.198, wa=0.142, hp=0.158, d=0.118,
                          delt=1.55, neck_r=0.060)
        s["pal"] = dict(skin="#6b4330", hair="#2a201c", top="#efede0", top2="#2e8b4e", bottom="#2f7a48",
                        shoes="#eeeeee", hat="#333333", prop="#888888")
        s["garment"] = "singlet"
        s["hair"] = "bald"
        fc.update(iris="#2a1a14", brow="#1e1410", expr=opts.get("expression", "half"))
    elif kind == "tall_woman":
        s["body"] = _body(BASE_F, 2.05, w=0.80, limb=0.74, legx=1.03, bust=0.012)
        s["pal"] = dict(skin="#e3cbbb", hair="#26242c", top="#86cdb6", top2="#efe6cf", bottom="#3b3f4b",
                        shoes="#2c2c34", hat="#333333", prop="#888888")
        s["garment"] = "tank"
        s["hair"] = "ponytail"
        s["sandals"] = True
        fc.update(iris="#2a2024", brow="#26242c", lash=True, expr=opts.get("expression", "half"))
    elif kind == "javelin":
        s["body"] = _body(BASE_M, 1.80, w=0.97)
        s["pal"] = dict(skin="#efcfb0", hair="#6a4a34", top="#f3f1ea", top2="#f6f4ee", bottom="#2b3566",
                        shoes="#2a2630", hat="#b8423a", prop="#c8ccd8")
        s["garment"] = "shirt_tie"
        s["hair"] = "cap"
        if opts.get("javelin", True):
            s["props"]["javelin"] = "R"
    else:  # fan
        sex = opts.get("sex") or rng.choice("mf")
        s["body"] = _body(BASE_M if sex == "m" else BASE_F, None, w=rng.uniform(0.95, 1.08))
        coat = rng.choice(COATS)
        skin = rng.choice(SKINS)
        s["pal"] = dict(skin=skin, hair=rng.choice(HAIRC[:7]), top=coat[0], top2=coat[1], bottom=rng.choice(PANTS),
                        shoes=rng.choice(SHOES), hat=rng.choice(["#8a8f88", "#5a6070", "#c8483e", "#2c3d7a"]),
                        prop="#e6c84a")
        s["garment"] = opts.get("coat") or rng.choice(["raincoat", "raincoat", "jacket", "hoodie"])
        styles = ["short", "side_part", "curly", "cap", "short"] if sex == "m" else ["bob", "long", "ponytail", "curly", "bob"]
        hs = opts.get("hair") or rng.choice(styles)
        if s["garment"] == "raincoat" and rng.random() < 0.3 and "hair" not in opts:
            hs = "hood"
        s["hair"] = hs
        s["scale"] = opts.get("scale", rng.uniform(0.95, 1.05))
        fc.update(lash=(sex == "f"), expr=opts.get("expression", rng.choice(["neutral", "neutral", "smile", "surprised"])))
        if skin in ("#8e5c42", "#6b4331", "#b97f5c"):
            fc.update(iris="#2a1a14", brow="#1e1410")
        um = opts.get("umbrella", None)
        if um:
            s["props"]["umbrella"] = "R"
            s["pal"]["prop"] = UMB.get(um, UMB[rng.choice(list(UMB))]) if isinstance(um, str) else UMB[rng.choice(list(UMB))]
            if isinstance(um, str) and um.startswith("#"):
                s["pal"]["prop"] = um
    if opts.get("umbrella") and kind != "fan":
        s["props"]["umbrella"] = "R"
        um = opts["umbrella"]
        s["pal"]["prop"] = UMB.get(um, "#e6c84a") if isinstance(um, str) else "#e6c84a"
    if "height" in opts:
        s["scale"] = float(opts["height"]) / s["body"]["H"]
    if "hair" in opts and kind != "fan":
        s["hair"] = opts["hair"]
    for k, v in (opts.get("colors") or {}).items():
        s["pal"][k] = v
    s["face"] = fc
    b = s["body"]
    s["mesh_key"] = "%s_%s_%s_%s_%s_%.3f_%.3f_%s_%s" % (kind, b["sex"], s["garment"], s["hair"], fc["expr"], b["H"],
                                                     b["sh"], int(s.get("headset", 0)), int(fc["lash"]))
    s["arm_key"] = "%s_%s_%.3f_%.3f" % (kind, b["sex"], b["H"], b["sh"])
    return s


# =============================================================== skeleton
def _joints(b):
    k = b["k"]
    hz = b["hipJ"]
    zs = hz + b["torso"]
    chin = b["H"] - b["head"]
    J = {}
    J["hc"] = Vector((0, -0.004, chin + b["head"] * 0.5))
    J["zs"] = zs
    J["chin"] = chin
    S = Vector((b["sh"] - b["r_ua"][0] * 0.80 * b["delt"] ** 0.3, 0.012, zs))
    du = Vector((math.sin(math.radians(6)), 0.03, -math.cos(math.radians(6)))).normalized()
    E = S + du * b["ua"]
    df = Vector((math.sin(math.radians(7)), -0.07, -1)).normalized()
    W = E + df * b["fa"]
    HJ = Vector((b["hp"] * 0.55, 0.01, hz))
    az = 0.085 * k
    K = Vector((HJ.x + 0.004, -0.008, az + (hz - az) * 0.5))
    A = Vector((HJ.x + 0.008, 0.022, az))
    TO = Vector((A.x + 0.012, A.y - 0.15 * k, 0.025 * k))
    J.update(S=S, E=E, W=W, HJ=HJ, K=K, A=A, TO=TO, df=df)
    return J


def _bones(b):
    J = _joints(b)
    hz, zs, k = b["hipJ"], J["zs"], b["k"]
    B = {}
    B["root"] = ((0, 0, 0), (0, 0.3 * k, 0), None, False)
    B["hips"] = ((0, 0.008, hz), (0, 0.004, hz + 0.27 * b["torso"]), "root", True)
    B["spine"] = (B["hips"][1], (0, 0.0, hz + 0.6 * b["torso"]), "hips", True)
    B["chest"] = (B["spine"][1], (0, 0.012, zs + 0.05 * k), "spine", True)
    B["neck"] = (B["chest"][1], (0, 0.006, J["chin"] + 0.02 * k), "chest", True)
    B["head"] = (B["neck"][1], (0, 0.0, b["H"]), "neck", True)
    for sd, sx in (("L", 1), ("R", -1)):
        f = lambda v: (v[0] * sx, v[1], v[2])
        B["upper_arm." + sd] = (f(J["S"]), f(J["E"]), "chest", True)
        B["forearm." + sd] = (f(J["E"]), f(J["W"]), "upper_arm." + sd, True)
        B["hand." + sd] = (f(J["W"]), f(J["W"] + J["df"] * 0.095 * b["hs"]), "forearm." + sd, True)
        B["thigh." + sd] = (f(J["HJ"]), f(J["K"]), "hips", True)
        B["shin." + sd] = (f(J["K"]), f(J["A"]), "thigh." + sd, True)
        B["foot." + sd] = (f(J["A"]), f(J["TO"]), "shin." + sd, True)
    return B, J


def _armature(spec, rig_obj):
    name = "Ppl_Arm_%s_%s" % (spec["arm_key"], VERSION)
    arm = bpy.data.armatures.get(name)
    if arm is not None:
        rig_obj.data = arm
        return arm
    arm = rig_obj.data
    arm.name = name
    arm.display_type = "STICK"
    B, _ = _bones(spec["body"])
    vl = bpy.context.view_layer
    prev = vl.objects.active
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    vl.objects.active = rig_obj
    bpy.ops.object.mode_set(mode="EDIT")
    for nm in BONES:
        h, t, par, dfm = B[nm]
        eb = arm.edit_bones.new(nm)
        eb.head, eb.tail = h, t
        eb.align_roll(Vector((0, 0, 1)) if nm.startswith("foot") else Vector((0, -1, 0)))
        if par:
            eb.parent = arm.edit_bones[par]
            eb.use_connect = nm in ("spine", "chest", "neck", "head") or nm.startswith(("forearm", "hand", "shin", "foot"))
        eb.use_deform = dfm
    bpy.ops.object.mode_set(mode="OBJECT")
    vl.objects.active = prev
    return arm


# =============================================================== body geometry
def _limb_tube(mb, p0, p1, r0, r1, bone, colfn, sides=14, prof=None, cap0=0.9, cap1=0.9, xh=(1, 0, 0), extra=(), ol=1.0,
               p=2.0):
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    tv = sorted(set(list(np.linspace(0, 1, 9)) + list(extra)))
    tv = np.array(tv)
    C = p0[None] + (p1 - p0)[None] * tv[:, None]
    R = r0 + (r1 - r0) * tv
    if prof is not None:
        R = R * prof(tv)
    V, F, ft, fs = _loft(C, xh, R, R, sides=sides, cap0=cap0, cap1=cap1, tv=tv, p=p)
    mb.add(V, F, [colfn(t, j) for t, j in zip(ft, fs)], bone, ol=ol)


def _torso(mb, sp, J, regions, default, infl=0.0, bottom_col=None):
    b = sp["body"]
    hz, tz = b["hipJ"], b["torso"]
    hp, wa, ch, sh, d, nr = b["hp"], b["wa"], b["ch"], b["sh"], b["d"], b["neck_r"]
    bust, belly = b["bust"], b["belly"]
    uc = [-0.24, -0.12, 0.02, 0.18, 0.36, 0.55, 0.72, 0.86, 0.95, 1.02, 1.08, 1.14, 1.20]
    ac = [0.60 * hp, 0.95 * hp, hp, 0.5 * (hp + wa), wa + belly * 0.6, 0.5 * (wa + ch) + belly * 0.4, ch, 0.98 * ch + 0.02 * sh,
          sh * 0.93, sh * 0.80, sh * 0.58, nr * 1.30, nr * 1.05]
    bc = [0.72 * d, 0.92 * d, 0.95 * d, 0.9 * d, 0.86 * d + belly, 0.9 * d + belly * 0.7 + bust * 0.5, d + bust, d * 0.98 + bust * 0.3,
          d * 0.86, d * 0.74, d * 0.64, nr * 1.15, nr * 1.0]
    yc = [0.012, 0.012, 0.012, 0.006, -belly * 0.5, -bust * 0.45 - belly * 0.3, -bust, -bust * 0.5, 0.004, 0.012, 0.018, 0.02, 0.02]
    u = np.concatenate([np.linspace(-0.24, 0.9, 24), np.linspace(0.93, 1.20, 9)])
    A = _dense(uc, ac, u)
    Bv = _dense(uc, bc, u)
    Y = _dense(uc, yc, u)
    if infl:
        f = 1 - _sstep(0.98, 1.10, u)
        A = A + infl * f
        Bv = Bv + infl * f
    C = np.stack([np.zeros_like(u), Y, hz + u * tz], 1)
    V, F, ft, fs = _loft(C, (1, 0, 0), A, Bv, sides=40, p=2.25, phase=0.0, cap0=0.6, cap1="flat", D=(0, 0, 1))
    bm = bmesh.new()
    bv = [bm.verts.new(v) for v in V]
    for f in F:
        bm.faces.new([bv[i] for i in f])
    planes = []
    for col, hs in regions:
        for pl in hs:
            key = (tuple(np.round(pl[0], 5)), tuple(np.round(pl[1], 5)))
            if key not in planes:
                planes.append(key)
    for pc, pn in planes:
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-5, plane_co=pc, plane_no=pn)
    bm.verts.index_update()
    Vo = np.array([v.co[:] for v in bm.verts])
    Fo, cols = [], []
    for f in bm.faces:
        c = np.array(f.calc_center_median())
        col = default
        for rc, hs in regions:
            if all(np.dot(c - np.asarray(p0), np.asarray(n0)) >= 0 for p0, n0 in hs):
                col = rc
                break
        Fo.append([v.index for v in f.verts])
        cols.append(col)
    bm.free()
    z = Vo[:, 2]
    wh = 1 - _sstep(hz + 0.18 * tz, hz + 0.36 * tz, z)
    wc = _sstep(hz + 0.48 * tz, hz + 0.70 * tz, z)
    ws = np.clip(1 - wh - wc, 0, 1)
    W = [{"hips": float(a), "spine": float(s_), "chest": float(c_)} for a, s_, c_ in zip(wh, ws, wc)]
    mb.add(Vo, Fo, cols, W, ol=1.0)


# ---- half-space helpers (point, normal); inside if dot(x-p, n) >= 0
FRONT = ((0, 0, 0), (0, -1, 0))
BACK = ((0, 0, 0), (0, 1, 0))


def _hz(z, up=True):
    return ((0, 0, z), (0, 0, 1 if up else -1))


def _hx(x, gt=True):
    return ((x, 0, 0), (1 if gt else -1, 0, 0))


def _hv(z0, k, w=0.0):
    """z >= z0 - w*sqrt(1+k^2) + k|x|  (V opening, grown by w)"""
    zz = z0 - w * math.sqrt(1 + k * k)
    return [((0, 0, zz), tuple(_nrm((-k, 0, 1)))), ((0, 0, zz), tuple(_nrm((k, 0, 1))))]


def _hline(x1, z1, x2, z2, inside, w=0.0):
    t = _nrm((x2 - x1, 0, z2 - z1))
    n = np.array((-t[2], 0, t[0]))
    if np.dot(np.array((inside[0] - x1, 0, inside[1] - z1)), n) < 0:
        n = -n
    p = np.array((x1, 0, z1)) - n * w
    return (tuple(p), tuple(n))


def _garment(mb, sp, J):
    """torso regions + sleeves/legs colouring + extra cloth pieces for the kind's garment."""
    g = sp["garment"]
    b = sp["body"]
    hz, tz, zs, k = b["hipJ"], b["torso"], J["zs"], b["k"]
    sk, top, top2, bot = _s("skin"), _s("top"), _s("top2"), _s("bottom")
    seam = _c("#2a2838")
    regs = []
    infl = 0.0
    sleeve = lambda t, j: top
    fore = lambda t, j: top if t < 0.97 else sk
    thigh = lambda t, j: bot
    shin = lambda t, j: bot
    cap_col = top
    hem = hz + 0.03 * k
    if g == "track":
        infl = 0.010
        zv = zs - 0.20 * k
        regs = [(bot, [_hz(hem, False)]),
                (_c("#efe8d6"), [FRONT] + _hv(zv, 1.5)),
                (top2, [FRONT] + _hv(zv, 1.5, 0.010)),
                (seam, [FRONT, _hx(-0.003), _hx(0.003, False)]),
                (_c("#f2efe6"), [FRONT, _hx(0.07), _hx(0.105, False), _hz(zs - 0.15 * k), _hz(zs - 0.105 * k, False)]),
                (top2, [_hz(hem + 0.012), _hz(hem + 0.022, False)])]
        sleeve = lambda t, j: top2 if j == 4 else top
        fore = lambda t, j: (top if t < 0.92 else _c("#1f2f63")) if j != 4 or t > 0.92 else top2
        thigh = lambda t, j: top2 if j == 4 else bot
        shin = lambda t, j: top2 if j == 4 else bot
    elif g == "shirt_tie":
        infl = 0.008
        tie = _c("#b0303a")
        ztop, ztip = zs + 0.06 * k, hz + 0.10 * k
        regs = [(bot, [_hz(hem, False)]),
                (_c("#2a2630"), [_hz(hem), _hz(hem + 0.03 * k, False)]),
                (tie, [FRONT, _hline(0.010, ztop, 0.022, ztip + 0.03, (0, ztop - 0.1)),
                       _hline(-0.010, ztop, -0.022, ztip + 0.03, (0, ztop - 0.1))] + _hv(ztip, 0.9)),
                (top2, [FRONT] + _hv(zs + 0.005 * k, 1.1)),
                (seam, [FRONT] + _hv(zs + 0.005 * k, 1.1, 0.004))]
        fore = lambda t, j: top if t < 0.88 else (top2 if t < 0.95 else sk)
    elif g == "jacket_yoke":
        infl = 0.010
        zr = zs - 0.17 * k
        regs = [(bot, [_hz(hem - 0.01, False)]),
                (top2, [_hz(hem - 0.01), _hz(hem + 0.02 * k, False)]),
                (_c("#30303a"), [FRONT, _hx(-0.0035), _hx(0.0035, False)]),
                (top2, _hv(zr, 0.45)),
                (_c("#9a2430"), _hv(zr, 0.45, 0.005))]
        sleeve = lambda t, j: top2 if t < 0.40 else top
        fore = lambda t, j: top if t < 0.86 else (top2 if t < 0.97 else sk)
        cap_col = top2
    elif g == "singlet":
        zn = zs - 0.10 * k
        ax1, az1, ax2, az2 = 0.118 * k, zs + 0.03, 0.19 * k, zs - 0.21 * k
        tw = 0.010 * k
        regs = [(bot, [_hz(hz + 0.02 * k, False)]),
                (_c("#e8e6da"), [_hz(hz + 0.02 * k), _hz(hz + 0.05 * k, False)]),
                (sk, [FRONT] + _hv(zn, 1.35)),
                (sk, [BACK] + _hv(zs - 0.03 * k, 1.0)),
                (sk, [_hline(ax1, az1, ax2, az2, (0.4, zs))]),
                (sk, [_hline(-ax1, az1, -ax2, az2, (-0.4, zs))]),
                (top2, [FRONT] + _hv(zn, 1.35, tw)),
                (top2, [BACK] + _hv(zs - 0.03 * k, 1.0, tw)),
                (top2, [_hline(ax1, az1, ax2, az2, (0.4, zs), tw)]),
                (top2, [_hline(-ax1, az1, -ax2, az2, (-0.4, zs), tw)])]
        sleeve = fore = lambda t, j: sk
        cap_col = sk
        thigh = lambda t, j: _c("#f0eee6") if j == 4 else bot
        shin = lambda t, j: _c("#f0eee6") if j == 4 else bot
    elif g == "tank":
        zn = zs - 0.10 * k
        ax1, az1, ax2, az2 = 0.085 * k, zs + 0.04, 0.135 * k, zs - 0.16 * k
        tw = 0.008 * k
        regs = [(bot, [_hz(hz + 0.04 * k, False)]),
                (sk, [FRONT] + _hv(zn, 1.0)),
                (sk, [BACK] + _hv(zs - 0.05 * k, 0.9)),
                (sk, [_hline(ax1, az1, ax2, az2, (0.4, zs))]),
                (sk, [_hline(-ax1, az1, -ax2, az2, (-0.4, zs))]),
                (top2, [FRONT] + _hv(zn, 1.0, tw)),
                (top2, [BACK] + _hv(zs - 0.05 * k, 0.9, tw)),
                (top2, [_hline(ax1, az1, ax2, az2, (0.4, zs), tw)]),
                (top2, [_hline(-ax1, az1, -ax2, az2, (-0.4, zs), tw)])]
        sleeve = fore = lambda t, j: sk
        cap_col = sk
        shin = lambda t, j: bot if t < 0.42 else (_c("#2c2f38") if t < 0.46 else sk)
    elif g == "raincoat":
        infl = 0.016
        zy = zs - 0.15 * k
        regs = [(top2, _hv(zy, 0.40)),
                (seam, _hv(zy, 0.40, 0.004)),
                (seam, [FRONT, _hx(-0.003), _hx(0.003, False), _hz(zy + 0.02, False)])]
        fore = lambda t, j: top if t < 0.86 else (top2 if t < 0.97 else sk)
    elif g == "jacket":
        infl = 0.012
        zy = zs - 0.13 * k
        regs = [(bot, [_hz(hem - 0.02, False)]),
                (top2, [_hz(hem - 0.02), _hz(hem + 0.015 * k, False)]),
                (seam, [FRONT, _hx(-0.003), _hx(0.003, False)]),
                (top2, _hv(zy, 0.25)),
                (seam, _hv(zy, 0.25, 0.004))]
        fore = lambda t, j: top if t < 0.92 else (top2 if t < 0.98 else sk)
    elif g == "hoodie":
        infl = 0.014
        regs = [(bot, [_hz(hem - 0.03, False)]),
                (_c("#2a2838"), [_hz(hem - 0.03), _hz(hem - 0.012, False)]),
                (seam, [FRONT, _hz(hz + 0.05 * k), _hz(hz + 0.20 * k, False), _hx(-0.10 * k), _hx(0.10 * k, False)]
                 + []),
                (_c("#f2f0ea"), [FRONT, _hz(zs - 0.20 * k), _hz(zs - 0.03 * k, False), _hx(0.025 * k), _hx(0.033 * k, False)]),
                (_c("#f2f0ea"), [FRONT, _hz(zs - 0.20 * k), _hz(zs - 0.03 * k, False), _hx(-0.033 * k), _hx(-0.025 * k, False)])]
        # pocket: draw only its outline -> inner region back to top colour
        regs.insert(2, (top, [FRONT, _hz(hz + 0.055 * k), _hz(hz + 0.195 * k, False), _hx(-0.095 * k), _hx(0.095 * k, False)]))
        fore = lambda t, j: top if t < 0.90 else (_c("#2a2838") if t < 0.97 else sk)
    _torso(mb, sp, J, regs, top, infl=infl)
    sp["_cols"] = dict(sleeve=sleeve, fore=fore, thigh=thigh, shin=shin, cap=cap_col, infl=infl)
    # ---- extra cloth pieces
    nr = b["neck_r"]
    if g in ("track", "jacket_yoke", "jacket"):
        zc = zs + 0.075 * k
        c2 = top2 if g == "jacket_yoke" else top
        C = np.array([[0, 0.016, zc - 0.03 * k], [0, 0.016, zc + 0.03 * k]])
        V, F, ft, fs = _loft(C, (1, 0, 0), [nr * 1.32, nr * 1.22], [nr * 1.25, nr * 1.15], sides=24, cap0=None,
                             cap1=None, D=(0, 0, 1))
        mb.add(V, F, [top2 if (g == "track" and t > 0.8) else c2 for t in ft], "chest", ol=0.8)
    if g == "shirt_tie":
        zc = zs + 0.04 * k
        C = np.array([[0, 0.016, zc - 0.03 * k], [0, 0.016, zc + 0.03 * k]])
        V, F, ft, fs = _loft(C, (1, 0, 0), [nr * 1.35, nr * 1.15], [nr * 1.25, nr * 1.1], sides=24, cap0=None,
                             cap1=None, D=(0, 0, 1))
        mb.add(V, F, top2, "chest", ol=0.7)
        # tie knot
        V, F = _ellipsoid((0, -nr * 1.12 - 0.004, zc - 0.005 * k), (0.012 * k, 0.008 * k, 0.014 * k), 10, 6)
        mb.add(V, F, _c("#b0303a"), "chest", ol=0.6)
    if g == "raincoat":
        C = np.array([[0, 0.012, hz + 0.12 * k], [0, 0.012, hz - 0.05 * k], [0, 0.015, hz - 0.33 * k]])
        a0 = b["hp"] + 0.016
        V, F, ft, fs = _loft(C, (1, 0, 0), [a0 * 0.98, a0 * 1.12, a0 * 1.34], [b["d"] * 0.98 + 0.016, b["d"] * 1.18, b["d"] * 1.45],
                             sides=40, p=2.2, phase=0.0, cap0=None, cap1=None, D=(0, 0, 1))
        cols = [top for t, j in zip(ft, fs)]
        mb.add(V, F, cols, "hips", ol=1.0)
        if sp["hair"] != "hood":
            zc = zs + 0.03 * k
            C = np.array([[0, 0.02, zc - 0.03 * k], [0, 0.03, zc + 0.03 * k]])
            V, F, ft, fs = _loft(C, (1, 0, 0), [nr * 1.6, nr * 1.5], [nr * 1.55, nr * 1.5], sides=24, cap0=None, cap1=None,
                                 D=(0, 0, 1))
            mb.add(V, F, top2, "chest", ol=0.9)
    if g == "hoodie":
        V, F = _ellipsoid((0, b["d"] * 0.62 + 0.03 * k, zs + 0.01 * k), (0.11 * k, 0.05 * k, 0.05 * k), 16, 8)
        mb.add(V, F, top, "chest", ol=0.9)


def _arms_legs(mb, sp, J):
    b = sp["body"]
    k = b["k"]
    cols = sp["_cols"]
    infl = cols["infl"]
    sl = 0.006 if cols["sleeve"](0.5, 0) != _s("skin") else 0.0
    v0, f0 = mb.n, len(mb.F)
    S, E, W = J["S"], J["E"], J["W"]
    ru0, ru1 = b["r_ua"]
    rf0, rf1 = b["r_fa"]
    # shoulder cap (deltoid)
    dl = b["delt"]
    rc = ru0 * 0.95 * dl ** 0.6
    V, F = _ellipsoid(S + Vector((0.004 * dl, 0, -0.016)), (rc * 1.0 + sl, rc * 0.95 + sl, rc * 1.12 + sl), 16, 10)
    mb.add(V, F, cols["cap"], "upper_arm.L")
    bic = lambda t: 1 + 0.10 * np.sin(np.pi * np.clip(t, 0, 1)) * dl ** 0.5
    _limb_tube(mb, S + Vector((0, 0, -0.02 * k)), E, ru0 + sl, ru1 + sl * 0.8, "upper_arm.L", cols["sleeve"], prof=bic,
               cap0=0.5, cap1=0.9, extra=(0.38, 0.40, 0.42))
    fp = lambda t: 1 + 0.12 * np.sin(np.pi * np.clip(t / 0.6, 0, 1)) * (t < 0.6)
    _limb_tube(mb, E, W + J["df"] * 0.005, rf0 + sl * 0.9, rf1 + sl * 1.3, "forearm.L", cols["fore"], prof=fp,
               extra=(0.86, 0.88, 0.92, 0.95, 0.97), cap0=0.9, cap1=0.6)
    _hand(mb, sp, J, "L")
    # legs
    HJ, K, A = J["HJ"], J["K"], J["A"]
    r0, r1 = b["r_th"]
    pants = cols["thigh"](0.5, 0) != _s("skin")
    loose = 0.010 if sp["garment"] in ("track", "shirt_tie", "jacket", "raincoat", "hoodie", "singlet") else 0.002
    _limb_tube(mb, HJ + Vector((0, 0, 0.03 * k)), K, r0 + loose, r1 + loose * 1.2, "thigh.L", cols["thigh"],
               prof=lambda t: 1 - 0.06 * t, cap0=0.6, cap1=0.9, sides=16)
    rk, rcalf, ra = r1 * 0.98, b["r_calf"], b["r_ank"]

    def calf(t):
        base = rk + (ra - rk) * t
        bul = (rcalf - rk) * np.sin(np.pi * np.clip(t / 0.75, 0, 1)) * (t < 0.75) + 0.0
        return (base + bul + loose * (1.15 - 0.2 * t)) / (rk + (ra - rk) * t + 1e-9)
    _limb_tube(mb, K, A + Vector((0, 0, 0.01 * k)), rk, ra, "shin.L", cols["shin"], prof=calf, cap0=0.9, cap1=0.7,
               sides=16, extra=(0.42, 0.46))
    _foot(mb, sp, J)
    mb.mirrored(v0, f0)


def _foot(mb, sp, J):
    b = sp["body"]
    k = b["k"]
    A = np.array(J["A"])
    fwd = _nrm((0.06, -1, 0))
    L = b["foot"]
    heel = A + np.array((0, 0.065 * k, 0)) - fwd * 0.0
    s = np.array([0, 0.15, 0.40, 0.70, 0.90, 1.0])
    if sp.get("sandals"):
        C = heel[None] + fwd[None] * (s * L)[:, None]
        C[:, 2] = 0.009 * k
        V, F, ft, fs = _loft(C, (1, 0, 0), np.array([0.034, 0.040, 0.045, 0.046, 0.040, 0.024]) * k, 0.009 * k,
                             sides=12, p=4, cap0=0.4, cap1=0.6, D=fwd)
        mb.add(V, F, _s("shoes"), "foot.L", ol=0.7)
        C = heel[None] + fwd[None] * (s * L * 0.95)[:, None]
        C[:, 2] = np.array([0.045, 0.05, 0.04, 0.03, 0.024, 0.02]) * k
        V, F, ft, fs = _loft(C, (1, 0, 0), np.array([0.026, 0.032, 0.038, 0.040, 0.034, 0.02]) * k,
                             np.array([0.034, 0.038, 0.028, 0.017, 0.012, 0.008]) * k, sides=12, p=2.4, cap0=0.6,
                             cap1=0.7, D=fwd, tv=s)
        mb.add(V, F, [_s("shoes") if 0.5 < t < 0.68 else _s("skin") for t in ft], "foot.L", ol=0.7)
        return
    C = heel[None] + fwd[None] * (s * L)[:, None]
    C[:, 2] = np.array([0.050, 0.052, 0.045, 0.034, 0.028, 0.022]) * k
    Aw = np.array([0.036, 0.042, 0.047, 0.046, 0.038, 0.022]) * k
    Bw = np.array([0.048, 0.050, 0.042, 0.032, 0.026, 0.017]) * k
    V, F, ft, fs = _loft(C, (1, 0, 0), Aw, Bw, sides=16, p=2.8, cap0=0.5, cap1=0.6, D=fwd, tv=s)
    zc = np.array([np.mean(V[f, 2]) for f in F])
    sole = _c("#e8e6e2") if sp["pal"]["shoes"] not in ("#eeeeee", "#eeeef0", "#e8e6e0") else _c("#b8b8c4")
    cols = [sole if (j in (14, 15, 0, 1, 2) or (j < 0 and z < 0.016 * k)) else _s("shoes") for j, z in zip(fs, zc)]
    mb.add(V, F, cols, "foot.L", ol=0.8)


# ---- hand (canonical: wrist at origin, fingers -Z, palm normal -X, thumb on -Y side)
def _hand_canon(curl=0.35, thumb=0.0):
    out = []
    zs = [0.006, -0.02, -0.05, -0.078, -0.094]
    C = np.array([[0.002, 0.0, zs[0]], [0.0, -0.002, zs[1]], [-0.001, -0.002, zs[2]], [-0.002, 0.0, zs[3]],
                  [-0.002, 0.0, zs[4]]])
    V, F, _, _ = _loft(C, (1, 0, 0), [0.012, 0.014, 0.0155, 0.0145, 0.012], [0.026, 0.034, 0.040, 0.042, 0.039],
                       sides=12, p=2.6, cap0=0.4, cap1=0.5, D=(0, 0, -1))
    out.append((V, F))
    yb = [-0.029, -0.0095, 0.0095, 0.028]
    lens = [(0.040, 0.025, 0.021), (0.044, 0.028, 0.023), (0.041, 0.026, 0.022), (0.032, 0.020, 0.018)]
    rad = [0.0088, 0.0092, 0.0086, 0.0075]
    spread = [-0.07, -0.015, 0.035, 0.09]
    for f in range(4):
        P = [np.array((-0.002, yb[f], -0.082))]
        th = 0.0
        for s_, cf in enumerate((0.85, 1.15, 0.85)):
            th += curl * cf
            d = _nrm((-math.sin(th), spread[f] * math.cos(th), -math.cos(th)))
            P.append(P[-1] + d * lens[f][s_])
        Pc = _catmull(P, 10)
        n = len(Pc)
        R = rad[f] * np.linspace(1.0, 0.8, n)
        V, F, _, _ = _loft(Pc, (0, 1, 0), R, R * 0.92, sides=8, cap0=0.5, cap1=0.9)
        out.append((V, F))
    rel = [(-0.45, -0.60, -0.66), (-0.30, -0.42, -0.86), (-0.22, -0.30, -0.93)]
    grp = [(-0.75, -0.45, -0.48), (-0.85, -0.05, -0.52), (-0.65, 0.35, -0.67)]
    P = [np.array((-0.008, -0.022, -0.018))]
    for s_, L in enumerate((0.036, 0.030, 0.026)):
        d = _nrm(np.array(rel[s_]) * (1 - thumb) + np.array(grp[s_]) * thumb)
        P.append(P[-1] + d * L)
    Pc = _catmull(P, 10)
    R = np.linspace(0.0135, 0.0095, len(Pc))
    V, F, _, _ = _loft(Pc, (0, 0, 1) if thumb < 0.5 else (1, 0, 0), R, R * 0.9, sides=8, cap0=0.4, cap1=0.9)
    out.append((V, F))
    return out


HAND_POSES = {"relaxed": (0.36, 0.15), "grip": (1.18, 0.95), "flat": (0.22, 0.35), "point": (0.30, 0.25)}
GRIP_C = np.array((-0.026, -0.004, -0.098))       # grip centre (canonical)


def _hand_matrix(J, hs):
    dH = Vector(J["df"])
    Z = -dH
    X = Vector((1, 0, 0))
    X = (X - Z * X.dot(Z)).normalized()
    Y = Z.cross(X)
    M = Matrix((X, Y, Z)).transposed() @ Matrix.Diagonal((hs, hs, hs))
    M = M.to_4x4()
    M.translation = J["W"]
    return M


def _hand(mb, sp, J, side):
    b = sp["body"]
    hold = {v: k for k, v in sp["props"].items()}
    what = hold.get("L")      # left geometry is built here; the mirror copies it (right pose fixed later)
    hp = "relaxed"
    if what in ("umbrella", "flag", "javelin", "reel"):
        hp = "grip"
    elif what == "tablet":
        hp = "flat"
    M = np.array(_hand_matrix(J, b["hs"]))
    for V, F in _hand_canon(*HAND_POSES[hp]):
        Vr = V @ M[:3, :3].T + M[:3, 3]
        mb.add(Vr, F, _s("skin"), "hand.L", ol=0.55)
    sp["_hand_L"] = hp


# =============================================================== head, hair, face
def _head_fn(D, b):
    hw, hd = b["hw"], b["hd"]
    hh = b["head"] * 0.485
    x, y, z = D[:, 0], D[:, 1], D[:, 2]
    P = D * np.array((hw, hd, hh))
    low = _sstep(0.05, -0.95, z)
    front = np.clip(-y, 0, 1)
    P[:, 0] *= 1 - b["jaw"] * low ** 1.3
    P[:, 1] = np.where(y > 0, P[:, 1] * (1 - 0.42 * low), P[:, 1] * (1 - 0.13 * front * (1 - 0.5 * low)))
    P[:, 2] -= 0.016 * low * front ** 2 * (b["head"] / 0.232)
    P[:, 2] += 0.010 * _sstep(0.2, 1.0, z) * np.clip(y + 0.3, 0, 1)      # rounder back of the skull
    nose = np.exp(-((P[:, 0] / 0.0105) ** 2 + ((P[:, 2] + 0.020) / 0.021) ** 2)) * front ** 4
    P[:, 1] -= 0.017 * nose * (b["head"] / 0.232)
    brow = np.exp(-((P[:, 2] - 0.022) / 0.012) ** 2) * front ** 3 * np.exp(-(P[:, 0] / 0.05) ** 2)
    P[:, 1] -= 0.004 * brow
    return P


def _hairline(az, style):
    a = np.degrees(np.abs(az))
    if style in ("bob", "long", "curly_f"):
        xs, ys = [0, 30, 55, 80, 100, 130, 180], [0.48, 0.40, 0.18, -0.35, -0.6, -0.75, -0.8]
    elif style == "swept":
        xs, ys = [0, 30, 55, 80, 100, 130, 180], [0.40, 0.38, 0.30, 0.22, 0.05, -0.3, -0.42]
    else:
        xs, ys = [0, 30, 55, 80, 100, 130, 180], [0.50, 0.44, 0.30, 0.16, 0.0, -0.30, -0.48]
    return np.interp(a, xs, ys)


def _shell(D, F, P, mask, off, snap=None):
    """keep faces whose verts all satisfy mask; return displaced verts and faces (re-indexed).
    snap=(el_fn(az), b): move boundary verts onto the curve el = el_fn(az) (smooth hairline instead of grid steps)."""
    keep = [f for f in F if all(mask[i] for i in f)]
    used = sorted({i for f in keep for i in f})
    remap = {o: n for n, o in enumerate(used)}
    if snap is not None:
        ec = {}
        for f in keep:
            for a_, b_ in zip(f, f[1:] + f[:1]):
                key = (min(a_, b_), max(a_, b_))
                ec[key] = ec.get(key, 0) + 1
        bnd = sorted({i for e, c in ec.items() if c == 1 for i in e})
        if bnd:
            bnd = np.array(bnd)
            az = np.arctan2(D[bnd, 0], -D[bnd, 1])
            el = np.clip(snap[0](az), -0.98, 0.98)
            r = np.sqrt(1 - el * el)
            Dn = np.stack([r * np.sin(az), -r * np.cos(az), el], 1)
            P = P.copy()
            P[bnd] = _head_fn(Dn, snap[1])
    Nr = P / np.maximum(np.linalg.norm(P, axis=1, keepdims=True), 1e-9)
    Vs = P[used] + Nr[used] * off[used][:, None]
    return Vs, [[remap[i] for i in f] for f in keep]


def _head(mb, sp, J):
    b = sp["body"]
    k = b["k"]
    hc = np.array(J["hc"])
    D, F = _sphere(44, 28)
    P = _head_fn(D, b)
    mb.add(P + hc, F, _s("skin"), "head", ol=0.85)
    # ears
    for sx in (1, -1):
        e = np.array((sx * b["hw"] * 0.97, 0.010, -0.012 * k))
        R = Matrix.Rotation(math.radians(sx * 18), 3, "Z")
        V, F2 = _ellipsoid(e, (0.008 * k, 0.017 * k, 0.027 * k), 10, 6, R)
        mb.add(V + hc, F2, _s("skin"), "head", ol=0.55)
    bvh = BVHTree.FromPolygons([Vector(v) for v in P], F)
    style = sp["hair"]
    az = np.arctan2(D[:, 0], -D[:, 1])
    el = D[:, 2]
    hcol = _s("hair")
    if style not in ("bald", "hood"):
        st = "curly_f" if (style == "curly" and b["sex"] == "f") else style
        hl = _hairline(az, "short" if style == "cap" else st)
        m = el - hl
        if style in ("bob", "long", "curly_f") or (style == "curly" and b["sex"] == "f"):
            hug = np.where(np.abs(az) < math.radians(70), _sstep(-0.02, 0.10, m), 1.0)
            th = 0.016 + 0.02 * _sstep(0.0, -0.75, el) + 0.010 * _sstep(0.4, 1.0, el)
            if style == "curly":
                th = th + 0.012 + 0.008 * np.abs(np.sin(9 * az) * np.sin(9 * el))
        else:
            hug = _sstep(-0.02, 0.12, m)
            top = _sstep(0.25, 1.0, el)
            if style == "swept":
                fr = _sstep(-0.3, 0.9, -D[:, 1])
                th = 0.006 + 0.046 * top * fr + 0.022 * top + 0.010 * np.maximum(0, np.sin(11 * az + 5 * el)) * top
            elif style == "side_part":
                th = 0.010 + 0.016 * top + 0.008 * _sstep(-0.2, 0.8, D[:, 0]) * top + 0.006 * np.maximum(0, np.sin(13 * az)) * top
            elif style == "curly":
                th = 0.022 + 0.010 * top + 0.007 * np.abs(np.sin(10 * az) * np.sin(10 * el))
            elif style == "ponytail":
                th = 0.007 + 0.005 * top
            elif style == "cap":
                th = 0.006 + 0.0 * top
            else:
                th = 0.010 + 0.012 * top
        off = (0.0025 + th * hug) * k ** 0.5
        mask = m > -0.03
        Vh, Fh = _shell(D, F, P, mask, off, snap=(lambda a, st=st, sty=style: _hairline(a, "short" if sty == "cap" else st), b))
        if style == "swept":
            Vh[:, 1] += 0.012 * _sstep(0.0, 0.08, Vh[:, 2])
        mb.add(Vh + hc, Fh, hcol, "head", ol=0.8)
        if style == "ponytail":
            pts = np.array([[0, 0.085, 0.035], [0, 0.112, 0.0], [0, 0.125, -0.08], [0.005, 0.13, -0.18], [0.01, 0.125, -0.28]]) * k
            Pc = _catmull(pts, 14)
            R = np.interp(np.linspace(0, 1, len(Pc)), [0, 0.1, 0.5, 1], [0.016, 0.024, 0.02, 0.006]) * k
            V, F2, _, _ = _loft(Pc + hc, (1, 0, 0), R, R * 0.85, sides=10, cap0=0.6, cap1=0.9)
            mb.add(V, F2, hcol, "head", ol=0.8)
            V, F2 = _ellipsoid(hc + np.array((0, 0.10, 0.012)) * k, (0.016 * k, 0.012 * k, 0.012 * k), 10, 6)
            mb.add(V, F2, _c("#2e8a7a"), "head", ol=0.6)
            for sx in (1, -1):    # strands framing the face (ref 49)
                pts = np.array([[sx * 0.022, -0.085, 0.07], [sx * 0.05, -0.078, 0.03], [sx * 0.066, -0.06, -0.02],
                                [sx * 0.064, -0.05, -0.07]]) * k
                Pc = _catmull(pts, 10)
                R = np.linspace(0.008, 0.003, len(Pc)) * k
                V, F2, _, _ = _loft(Pc + hc, (0, -1, 0), R, R * 0.6, sides=8, cap0=0.5, cap1=0.9)
                mb.add(V, F2, hcol, "head", ol=0.6)
        if style == "long":
            ang = np.radians(np.linspace(-115, 115, 17))
            zz = np.array([-0.02, -0.12, -0.22, -0.30]) * k
            ring_r = np.array([1.06, 1.12, 1.15, 1.16])
            V = []
            for zi, rr in zip(zz, ring_r):
                for a in ang:
                    V.append((math.sin(a) * (b["hw"] + 0.018) * rr, math.cos(a) * (b["hd"] + 0.010) * rr * 0.95 + 0.004, zi))
            V = np.array(V)
            n = len(ang)
            F2 = []
            for i in range(3):
                for j in range(n - 1):
                    F2.append([i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1])
            mb.add(V + hc, F2, hcol, "head", ol=0.8)
    if style == "cap":
        cfn = lambda a: np.interp(np.degrees(np.abs(a)), [0, 60, 100, 180], [0.27, 0.18, 0.06, -0.04])
        m = el - cfn(az)
        off = (0.004 * _sstep(-0.02, 0.06, m) + 0.0055) * k ** 0.5
        Vc, Fc = _shell(D, F, P, m > -0.02, off, snap=(cfn, b))
        mb.add(Vc + hc, Fc, _s("hat"), "head", ol=0.9)
        # band line + button
        V, F2 = _ellipsoid(hc + np.array((0, 0.0, b["head"] * 0.495 + 0.012)), (0.008, 0.008, 0.005), 8, 5)
        mb.add(V, F2, _s("hat"), "head", ol=0.5)
        # brim
        th = np.radians(np.linspace(-70, 70, 13))
        rows = []
        for rr, dz in ((0.98, 0.0), (1.62, -0.010)):
            for t in th:
                rows.append((math.sin(t) * (b["hw"] + 0.014) * (1.0 + 0.1 * (rr - 1)),
                             -math.cos(t) * (b["hd"] * 0.9 + 0.012) * rr + 0.004, 0.030 * k + dz * k))
        rows = np.array(rows)
        n = len(th)
        top_ = rows.copy()
        bot_ = rows.copy(); bot_[:, 2] -= 0.008
        V = np.vstack([top_, bot_])
        F2 = []
        for j in range(n - 1):
            F2.append([j, j + 1, n + j + 1, n + j])                      # top
            F2.append([2 * n + j, 3 * n + j, 3 * n + j + 1, 2 * n + j + 1])  # bottom
        for j in range(n - 1):
            F2.append([n + j, n + j + 1, 3 * n + j + 1, 3 * n + j])          # outer rim
        F2.append([0, 2 * n, 3 * n, n]); F2.append([n - 1, 2 * n - 1, 4 * n - 1, 3 * n - 1])
        brimc = [_s("hat")] * (n - 1) + [_c("#6e2622")] * (n - 1) + [_s("hat")] * (len(F2) - 2 * (n - 1))
        mb.add(V + hc, F2, brimc, "head", ol=0.8)
    if style == "hood":
        m = ~((np.abs(az) < math.radians(52)) & (el > -0.62) & (el < 0.52))
        off = np.full(len(P), 0.026 * k) * np.where(el < -0.6, 1.4, 1.0)
        Vc, Fc = _shell(D, F, P, m & (el > -0.95), off)
        mb.add(Vc + hc, Fc, _s("top"), "head", ol=0.9)
        # fringe under the hood
        hl = _hairline(az, "short")
        mm = (el - hl > -0.02) & (np.abs(az) < math.radians(60))
        Vh, Fh = _shell(D, F, P, mm, np.full(len(P), 0.008 * k))
        mb.add(Vh + hc, Fh, hcol, "head", ol=0.6)
    if sp.get("headset"):
        ang = np.radians(np.linspace(-90, 90, 15))
        Pc = np.array([[math.sin(a) * (b["hw"] + 0.022), 0.012, math.cos(a) * (b["head"] * 0.49 + 0.026) - 0.004]
                       for a in ang])
        V, F2, _, _ = _loft(Pc + hc, (0, 1, 0), 0.006, 0.010, sides=8, cap0="flat", cap1="flat")
        mb.add(V, F2, _c("#3a3a46"), "head", ol=0.6)
        for sx in (1, -1):
            c0 = np.array((sx * (b["hw"] + 0.012), 0.008, -0.010))
            V, F2, _, _ = _loft(np.array([c0, c0 + (sx * 0.018, 0, 0)]) + hc, (0, 1, 0), 0.030, 0.030, sides=14,
                                cap0=0.3, cap1=0.3)
            mb.add(V, F2, _c("#2c2c36"), "head", ol=0.6)
        pts = np.array([[b["hw"] + 0.02, -0.01, -0.02], [b["hw"] + 0.01, -0.06, -0.05], [0.035, -0.095, -0.058]])
        Pc = _catmull(pts, 8)
        V, F2, _, _ = _loft(Pc + hc, (0, 0, 1), 0.0035, 0.0035, sides=6, cap0=0.5, cap1=1.0)
        mb.add(V, F2, _c("#2c2c36"), "head", ol=0.5)
        V, F2 = _ellipsoid(hc + np.array((0.035, -0.097, -0.058)), (0.007, 0.006, 0.006), 8, 5)
        mb.add(V, F2, _c("#2c2c36"), "head", ol=0.5)
    _face(mb, sp, J, bvh, hc)


def _proj(bvh, u, v, off):
    loc, nrm, _, _ = bvh.ray_cast(Vector((u, -0.5, v)), Vector((0, 1, 0)), 1.0)
    if loc is None:
        return None
    n = np.array(nrm)
    if n[1] > 0:
        n = -n
    return np.array(loc) + n * off, n


def _ribbon(bvh, pts, widths, off):
    P, N = [], []
    for u, v in pts:
        r = _proj(bvh, u, v, off)
        if r is None:
            continue
        P.append(r[0]); N.append(r[1])
    P, N = np.array(P), np.array(N)
    n = len(P)
    if n < 2:
        return np.zeros((0, 3)), []
    W = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(widths)), widths)
    Tn = np.zeros_like(P)
    Tn[1:-1] = P[2:] - P[:-2]
    Tn[0] = P[1] - P[0]
    Tn[-1] = P[-1] - P[-2]
    S = np.cross(Tn, N)
    S /= np.maximum(np.linalg.norm(S, axis=1, keepdims=True), 1e-12)
    V = np.empty((2 * n, 3))
    V[0::2] = P + S * W[:, None] / 2
    V[1::2] = P - S * W[:, None] / 2
    F = [[2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2] for i in range(n - 1)]
    return V, F


def _fill(bvh, poly, off):
    loop = [Vector((p[0], p[1], 0)) for p in poly]
    tris = mgeo.tessellate_polygon([loop])
    V = []
    for u, v in poly:
        r = _proj(bvh, u, v, off)
        V.append(r[0] if r is not None else np.array((u, -0.05, v)))
    return np.array(V), [list(t) for t in tris]


def _bez(p0, p1, p2, n=10):
    t = np.linspace(0, 1, n)[:, None]
    p0, p1, p2 = map(np.asarray, (p0, p1, p2))
    return (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t ** 2 * p2


def _circle(c, r, n=16, ry=None):
    ry = r if ry is None else ry
    return [(c[0] + r * math.cos(2 * math.pi * i / n), c[1] + ry * math.sin(2 * math.pi * i / n)) for i in range(n)]


def _clip(subject, clip):
    def inside(p, a, b):
        return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) >= 0

    def inter(p1, p2, a, b):
        x1, y1 = p1; x2, y2 = p2; x3, y3 = a; x4, y4 = b
        den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
        if abs(den) < 1e-12:
            return p2
        t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / den
        return (x1 + t * (x2 - x1), y1 + t * (y2 - y1))
    ar = 0.5 * sum(clip[i][0] * clip[(i + 1) % len(clip)][1] - clip[(i + 1) % len(clip)][0] * clip[i][1] for i in range(len(clip)))
    if ar < 0:
        clip = clip[::-1]
    out = list(subject)
    for i in range(len(clip)):
        a, b = clip[i], clip[(i + 1) % len(clip)]
        inp, out = out, []
        if not inp:
            break
        s = inp[-1]
        for e in inp:
            if inside(e, a, b):
                if not inside(s, a, b):
                    out.append(inter(s, e, a, b))
                out.append(e)
            elif inside(s, a, b):
                out.append(inter(s, e, a, b))
            s = e
    return out


def _face(mb, sp, J, bvh, hc):
    b = sp["body"]
    fc = sp["face"]
    k = b["head"] / 0.232
    expr = fc["expr"]
    inkc = _c("#2a1c22")
    skin_hex = sp["pal"]["skin"]
    lum = sum(int(skin_hex[i:i + 2], 16) for i in (1, 3, 5)) / 765
    linec = _c("#9a6658") if lum > 0.55 else _c("#3a2218")
    if lum < 0.4:
        inkc = _c("#140c0a")
    parts = []

    def rib(pts, w, off=0.0019, col=inkc):
        V, F = _ribbon(bvh, pts, w, off)
        if len(F):
            parts.append((V, F, col))

    def fil(poly, off, col):
        V, F = _fill(bvh, poly, off)
        parts.append((V, F, col))
    ez = -0.004 * k
    ew = 0.0265 * k
    for sx in (1, -1):
        ex = sx * 0.031 * k
        o = (ex + sx * ew / 2, ez + 0.0012 * k)
        i_ = (ex - sx * ew / 2, ez - 0.0004 * k)
        up_h, lo_h = 0.0095 * k, 0.0058 * k
        if expr == "surprised":
            up_h, lo_h = 0.0125 * k, 0.0085 * k
        if expr in ("half", "focused"):
            up_h = 0.0062 * k
        if expr == "smile":
            lo_h = 0.0022 * k
        if expr == "squint":
            pts = [(ex - sx * ew * 0.45, ez + 0.002 * k), (ex + sx * ew * 0.05, ez - 0.0005 * k),
                   (ex + sx * ew * 0.45, ez + 0.003 * k)]
            rib(pts, [0.0026 * k, 0.003 * k, 0.0018 * k])
            pts = [(ex - sx * ew * 0.40, ez - 0.0035 * k), (ex + sx * ew * 0.05, ez - 0.0005 * k)]
            rib(pts, [0.0016 * k, 0.0024 * k])
        else:
            upper = _bez(i_, ((i_[0] + o[0]) / 2 - sx * 0.002 * k, ez + up_h * 1.55), o, 12)
            lower = _bez(o, ((i_[0] + o[0]) / 2 + sx * 0.002 * k, ez - lo_h * 1.4), i_, 10)
            almond = [tuple(p) for p in upper] + [tuple(p) for p in lower[1:-1]]
            fil(almond, 0.0006, _c("#f3efe9"))
            ir = 0.0059 * k if expr != "surprised" else 0.0042 * k
            ic = (ex + sx * 0.0005 * k, ez - 0.0002 * k)
            irp = _clip(_circle(ic, ir, 18), almond)
            if len(irp) >= 3:
                fil(irp, 0.0010, _c(fc["iris"]))
            pp = _clip(_circle(ic, ir * 0.5, 14), almond)
            if len(pp) >= 3:
                fil(pp, 0.0013, _c("#141018"))
            fil(_circle((ic[0] + sx * ir * 0.35, ic[1] + ir * 0.35), ir * 0.24, 8), 0.0016, _c("#ffffff"))
            ext = (o[0] + sx * 0.0022 * k, o[1] + 0.0016 * k)
            up2 = [tuple(p) for p in upper] + [ext]
            lw = 0.0026 * k if not fc["lash"] else 0.0032 * k
            rib(up2, [0.0012 * k, lw, lw, 0.0012 * k])
            if fc["lash"]:
                rib([o, (o[0] + sx * 0.0045 * k, o[1] + 0.0035 * k)], [0.0016 * k, 0.0005 * k])
            lo2 = [tuple(p) for p in lower[:6]]
            rib(lo2, [0.0011 * k, 0.0006 * k], 0.0017, linec)
            if expr in ("half", "focused"):     # heavy lid crease above
                cr = _bez((i_[0], i_[1] + 0.006 * k), (ex, ez + 0.0135 * k), (o[0], o[1] + 0.005 * k), 8)
                rib([tuple(p) for p in cr], [0.0006 * k, 0.0011 * k, 0.0005 * k], 0.0017, linec)
        # brows
        bz = ez + 0.020 * k
        if expr == "surprised":
            bz += 0.006 * k
        if expr in ("squint", "focused"):
            b0, b1, b2 = (ex - sx * 0.014 * k, bz - 0.003 * k), (ex, bz + 0.001 * k), (ex + sx * 0.016 * k, bz + 0.003 * k)
        else:
            b0, b1, b2 = (ex - sx * 0.014 * k, bz), (ex + sx * 0.003 * k, bz + 0.0045 * k), (ex + sx * 0.017 * k, bz + 0.0005 * k)
        bp = _bez(b0, b1, b2, 9)
        rib([tuple(p) for p in bp], [0.0034 * k, 0.0026 * k, 0.0010 * k], 0.0019, _c(fc["brow"]))
    # nose (line on the shadow side + nostril)
    np_ = _bez((0.0045 * k, ez - 0.004 * k), (0.009 * k, ez - 0.022 * k), (0.0055 * k, ez - 0.036 * k), 8)
    rib([tuple(p) for p in np_], [0.0006 * k, 0.0013 * k, 0.0015 * k], 0.0019, linec)
    ns = _bez((-0.0062 * k, ez - 0.039 * k), (0.0, ez - 0.0435 * k), (0.0065 * k, ez - 0.0385 * k), 8)
    rib([tuple(p) for p in ns], [0.0008 * k, 0.0016 * k, 0.0008 * k], 0.0019, linec)
    # mouth
    mz = ez - 0.060 * k
    mouthc = _c("#6a2c30") if lum > 0.4 else _c("#2a1210")
    if expr == "surprised":
        fil(_circle((0.0, mz), 0.0058 * k, 16, 0.0078 * k), 0.0010, _c("#4a1c22"))
        rib([tuple(p) for p in _circle((0.0, mz), 0.0058 * k, 17, 0.0078 * k)] + [(0.0058 * k, mz)], [0.0015 * k], 0.0016,
            mouthc)
    elif expr == "smile":
        mp = _bez((-0.017 * k, mz + 0.004 * k), (0.0, mz - 0.007 * k), (0.017 * k, mz + 0.004 * k), 12)
        fil([tuple(p) for p in mp] + [tuple(p) for p in _bez((0.013 * k, mz + 0.002 * k), (0, mz + 0.0, ), (-0.013 * k, mz + 0.002 * k), 6)[1:-1]],
            0.0010, _c("#5a1e24"))
        rib([tuple(p) for p in mp], [0.0012 * k, 0.0019 * k, 0.0012 * k], 0.0016, mouthc)
    elif expr == "squint":
        pts = [(-0.015 * k, mz - 0.002 * k), (-0.006 * k, mz + 0.0015 * k), (0.004 * k, mz - 0.001 * k), (0.014 * k, mz + 0.001 * k)]
        rib(pts, [0.0012 * k, 0.0020 * k, 0.0012 * k], 0.0016, mouthc)
    else:
        mp = _bez((-0.0155 * k, mz + 0.0006 * k), (0.0, mz - 0.0016 * k), (0.0155 * k, mz + 0.0003 * k), 10)
        rib([tuple(p) for p in mp], [0.0008 * k, 0.0019 * k, 0.0008 * k], 0.0016, mouthc)
        lp = _bez((-0.006 * k, mz - 0.0075 * k), (0.0, mz - 0.0090 * k), (0.006 * k, mz - 0.0075 * k), 6)
        rib([tuple(p) for p in lp], [0.0004 * k, 0.0010 * k, 0.0004 * k], 0.0016, linec)
    if fc["mustache"]:
        poly = [(-0.020 * k, mz + 0.002 * k), (-0.012 * k, mz + 0.012 * k), (-0.003 * k, mz + 0.0145 * k), (0.0, mz + 0.012 * k),
                (0.003 * k, mz + 0.0145 * k), (0.012 * k, mz + 0.012 * k), (0.020 * k, mz + 0.002 * k), (0.010 * k, mz + 0.0065 * k),
                (0.0, mz + 0.0065 * k), (-0.010 * k, mz + 0.0065 * k)]
        fil(poly, 0.0022, _c("#a8a4aa"))
        rib(poly + [poly[0]], [0.0011 * k], 0.0024, _c("#5a5560"))
    if fc["glasses"]:
        for sx in (1, -1):
            ex = sx * 0.031 * k
            x0, x1 = ex - 0.0175 * k, ex + 0.0175 * k
            z0, z1 = ez - 0.0105 * k, ez + 0.0105 * k
            loop = [(x0, z0), (x1, z0), (x1, z1), (x0, z1), (x0, z0)]
            rib(loop, [0.0016 * k], 0.0034, _c("#4a3a3a"))
            rib([(sx * (b["hw"] * 0.93), ez + 0.006 * k), (x1 if sx > 0 else x0, ez + 0.008 * k)], [0.0014 * k], 0.0034, _c("#4a3a3a"))
        rib([(-0.0135 * k, ez + 0.006 * k), (0.0, ez + 0.008 * k), (0.0135 * k, ez + 0.006 * k)], [0.0014 * k], 0.0034, _c("#4a3a3a"))
    for V, F, col in parts:
        mb.add(V + hc, F, col, "head", ol=0.0, mat=1)


def _neck(mb, sp, J):
    b = sp["body"]
    k = b["k"]
    zs = J["zs"]
    hc = J["hc"]
    C = np.array([[0, 0.016, zs - 0.03 * k], [0, 0.012, zs + 0.06 * k], [0, 0.010, hc.z - 0.03 * k]])
    nr = b["neck_r"]
    V, F, ft, fs = _loft(C, (1, 0, 0), [nr * 1.08, nr, nr * 0.95], [nr * 1.0, nr * 0.95, nr * 0.92], sides=16,
                         cap0="flat", cap1="flat")
    mb.add(V, F, _s("skin"), "neck", ol=0.9)


# =============================================================== body mesh (cached)
def _body_mesh(spec, mats):
    name = "Ppl_Mesh_%s_%s" % (spec["mesh_key"], VERSION)
    me = bpy.data.meshes.get(name)
    if me is not None:
        return me, None
    b = spec["body"]
    J = _joints(b)
    mb = _MB()
    _garment(mb, spec, J)
    _arms_legs(mb, spec, J)
    # right hand pose differs from left? -> rebuild right hand verts
    hold = {v: k for k, v in spec["props"].items()}
    wantR = "grip" if hold.get("R") in ("umbrella", "flag", "javelin", "reel") else ("flat" if hold.get("R") == "tablet" else "relaxed")
    if wantR != spec.get("_hand_L"):
        _swap_right_hand(mb, spec, J, wantR)
    _neck(mb, spec, J)
    _head(mb, spec, J)
    me = _make_mesh(name, mb, [mats[0], mats[1], mats[2], mats[2]])
    return me, mb


def _swap_right_hand(mb, sp, J, pose):
    """remove the mirrored right-hand verts (weight hand.R, outline 0.55) and add the requested pose."""
    V = np.vstack(mb.V)
    isR = np.array([("hand.R" in d) for d in mb.VW])
    keepf = [i for i, f in enumerate(mb.F) if not isR[f[0]]]
    remap = -np.ones(len(V), int)
    kv = np.nonzero(~isR)[0]
    remap[kv] = np.arange(len(kv))
    newF = [[int(remap[i]) for i in mb.F[fi]] for fi in keepf]
    mb.V = [V[kv]]
    mb.F = newF
    mb.FC = [mb.FC[i] for i in keepf]
    mb.FM = [mb.FM[i] for i in keepf]
    mb.FS = [mb.FS[i] for i in keepf]
    mb.VW = [mb.VW[i] for i in kv]
    mb.VO = [mb.VO[i] for i in kv]
    mb.n = len(kv)
    M = np.array(_hand_matrix(J, sp["body"]["hs"]))
    sv, sf = mb.n, len(mb.F)
    for Vc, F in _hand_canon(*HAND_POSES[pose]):
        Vr = Vc @ M[:3, :3].T + M[:3, 3]
        mb.add(Vr, F, _s("skin"), "hand.L", ol=0.55)
    # mirror those to the right and drop the temporary left copy
    tmpv, tmpf = mb.n, len(mb.F)
    mb.mirrored(sv, sf)
    Vall = np.vstack(mb.V)
    keep = np.r_[np.arange(sv), np.arange(tmpv, mb.n)]
    remap = -np.ones(len(Vall), int)
    remap[keep] = np.arange(len(keep))
    F2 = mb.F[:sf] + mb.F[tmpf:]
    mb.V = [Vall[keep]]
    mb.F = [[int(remap[i]) for i in f] for f in F2]
    mb.FC = mb.FC[:sf] + mb.FC[tmpf:]
    mb.FM = mb.FM[:sf] + mb.FM[tmpf:]
    mb.FS = mb.FS[:sf] + mb.FS[tmpf:]
    mb.VW = mb.VW[:sv] + mb.VW[tmpv:]
    mb.VO = mb.VO[:sv] + mb.VO[tmpv:]
    mb.n = len(keep)


# =============================================================== props (cached, bone-parented to a hand)
def _box(c, h, R=None, p=8):
    """rounded box: centre c, half sizes h (x,y,z) in local axes R (3x3 cols)."""
    D, F = _sphere(16, 10)
    V = _spow(D, p) * np.array(h)
    if R is not None:
        V = V @ np.array(R).T
    return V + np.asarray(c), F


def _prop_canon(name, sp):
    """geometry in canonical left-hand space (metres); list of (V, F, col, smooth)."""
    hs = sp["body"]["hs"]
    g = GRIP_C * hs
    out = []
    if name == "umbrella":
        ax = np.array((0, -1.0, 0))
        top = g + ax * 0.86
        V, F, _, _ = _loft(np.array([g - ax * 0.07, top]), (1, 0, 0), 0.007, 0.007, sides=8, cap0="flat", cap1="flat")
        out.append((V, F, _c("#3a3a44"), True))
        # J handle
        th = np.radians(np.linspace(0, 180, 9))
        hk = np.array([g - ax * 0.07 + np.array((0.02 - 0.02 * math.cos(t), 0, 0)) - ax * 0.02 * math.sin(t) for t in th])
        V, F, _, _ = _loft(hk, (0, 0, 1), 0.009, 0.009, sides=8, cap0=0.8, cap1=0.8)
        out.append((V, F, _c("#5a3a2c"), True))
        # canopy: 8 gores, slab with thickness
        n, rad, hgt = 8, 0.52, 0.24
        apex = top + ax * 0.0
        rings = []
        for rr in np.linspace(0, 1, 6)[1:]:
            ring = []
            for i in range(n * 4):
                a = 2 * math.pi * i / (n * 4)
                gore = abs(math.cos(n * a / 2))            # 1 at ribs, 0 between
                r = rad * rr * (0.94 + 0.06 * gore)
                droop = -hgt * (rr ** 1.6) - 0.03 * rr ** 3 * (gore - 0.5)
                ring.append((r * math.cos(a), r * math.sin(a), droop))
            rings.append(ring)
        L = np.array(rings).reshape(-1, 3)
        m = n * 4
        Vt = np.vstack([[0, 0, 0], L])                 # local: z up along -ax (canopy axis)
        Vb = Vt.copy(); Vb[:, 2] -= 0.008
        V = np.vstack([Vt, Vb])
        F = []
        nt = len(Vt)
        for j in range(m):
            F.append([0, 1 + j, 1 + (j + 1) % m])
            F.append([nt, nt + 1 + (j + 1) % m, nt + 1 + j])
        for r in range(4):
            for j in range(m):
                a = 1 + r * m + j; b_ = 1 + r * m + (j + 1) % m
                c = 1 + (r + 1) * m + (j + 1) % m; d = 1 + (r + 1) * m + j
                F.append([a, d, c, b_])
                F.append([nt + a, nt + b_, nt + c, nt + d])
        last = 1 + 4 * m
        for j in range(m):
            a = last + j; b_ = last + (j + 1) % m
            F.append([a, nt + a, nt + b_, b_])
        # map local (x,y,z) -> canonical: z along -ax (up in hold pose) ; canopy apex at 'top'
        # canopy axis: local +z (up) -> canonical -Y ; local x -> canonical x ; local y -> canonical z
        Vc = np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1)
        Vc = Vc + top
        cols = [_s("prop")] * len(F)
        out.append((Vc, F, cols, True))
        V, F = _ellipsoid(top + ax * 0.03, (0.006, 0.03, 0.006), 8, 6)
        out.append((V, F, _c("#3a3a44"), True))
    elif name == "flag":
        ax = _nrm((0, -1, -0.75))
        p0, p1 = g - ax * 0.10, g + ax * 0.58
        V, F, _, _ = _loft(np.array([p0, p1]), (1, 0, 0), 0.0075, 0.0075, sides=8, cap0=0.6, cap1=0.6)
        out.append((V, F, _c("#e2d2a8"), True))
        out_dir = np.array((0, 0, -1.0))
        out_dir = _nrm(out_dir - ax * np.dot(out_dir, ax))
        nrm = np.cross(ax, out_dir)
        nu, nv = 9, 6
        Vt = []
        for iv in range(nv):
            for iu in range(nu):
                u = iu / (nu - 1); v = iv / (nv - 1)
                wav = 0.025 * math.sin(u * 5.0 + 0.5) * u
                p = p1 - ax * 0.015 - ax * v * 0.26 + out_dir * (u * 0.36) + nrm * wav
                Vt.append(p)
        Vt = np.array(Vt)
        Vb = Vt - nrm * 0.004
        V = np.vstack([Vt, Vb])
        F = []
        nn = nu * nv
        for iv in range(nv - 1):
            for iu in range(nu - 1):
                a = iv * nu + iu
                F.append([a, a + 1, a + nu + 1, a + nu])
                F.append([nn + a, nn + a + nu, nn + a + nu + 1, nn + a + 1])
        edge = [iu for iu in range(nu)] + [iv * nu + nu - 1 for iv in range(1, nv)] + \
               [(nv - 1) * nu + iu for iu in range(nu - 2, -1, -1)] + [iv * nu for iv in range(nv - 2, 0, -1)]
        for i in range(len(edge)):
            a, b_ = edge[i], edge[(i + 1) % len(edge)]
            F.append([a, nn + a, nn + b_, b_])
        out.append((V, F, _s("prop"), True))
    elif name == "tablet":
        R = np.eye(3)
        c = g + np.array((-0.008, -0.01, -0.07)) * hs
        V, F = _box(c, (0.006, 0.085, 0.12), R, p=10)
        cols = [_c("#a8d4ee") if np.mean(V[f, 0]) < c[0] - 0.0045 else _c("#33343c") for f in F]
        out.append((V, F, cols, False))
    elif name == "reel":
        cx = g + np.array((0.055, 0.0, -0.02)) * hs
        ax = np.array((1.0, 0, 0))
        C = np.array([cx - ax * 0.016, cx + ax * 0.016])
        V, F, ft, fs = _loft(C, (0, 1, 0), 0.072, 0.072, sides=28, cap0="flat", cap1="flat")
        out.append((V, F, _s("prop") if False else _c("#c43a3a"), True))
        # front face decor: white dashed ring + hub (slightly proud)
        for i in range(14):
            a0 = 2 * math.pi * i / 14
            pts = [(math.cos(a0 + t) * 0.05, math.sin(a0 + t) * 0.05) for t in np.linspace(0, 0.26, 4)]
            P = np.array([cx + ax * 0.0175 + np.array((0, p[0], p[1])) for p in pts])
            Vr, Fr, _, _ = _loft(P, (1, 0, 0), 0.0012, 0.004, sides=4, cap0="flat", cap1="flat")
            out.append((Vr, Fr, _c("#f2ece0"), False))
        C = np.array([cx + ax * 0.016, cx + ax * 0.028])
        V, F, _, _ = _loft(C, (0, 1, 0), 0.020, 0.020, sides=16, cap0="flat", cap1="flat")
        out.append((V, F, _c("#e8e8ee"), True))
        V, F, _, _ = _loft(np.array([cx + ax * 0.028, cx + ax * 0.034]), (0, 1, 0), 0.008, 0.008, sides=10, cap0="flat", cap1="flat")
        out.append((V, F, _c("#3a3a44"), True))
        # handle bar through the grip
        V, F, _, _ = _loft(np.array([g + np.array((0, 0.05, 0)), g - np.array((0, 0.05, 0))]), (1, 0, 0), 0.010, 0.010,
                           sides=8, cap0=0.6, cap1=0.6)
        out.append((V, F, _c("#3a3a44"), True))
        V, F, _, _ = _loft(np.array([g, cx - ax * 0.016]), (0, 1, 0), 0.006, 0.006, sides=8, cap0="flat", cap1="flat")
        out.append((V, F, _c("#3a3a44"), True))
        tl = sp.get("tape", 0.0)
        if tl > 0:
            d = np.array((0.0, 0.0, 1.0))
            p0 = cx + np.array((0, 0, 0.066))
            V, F = _box(p0 + d * tl * 0.5, (0.0015, 0.008, tl * 0.5), None, p=6)
            cols = [_c("#f4f1e8")] * len(F)
            out.append((V, F, cols, False))
            V, F = _box(cx + np.array((0.0, 0.0, 0.08)), (0.012, 0.012, 0.012), None, p=4)
            out.append((V, F, _c("#c43a3a"), False))
    elif name == "javelin":
        ax = _nrm((0, -0.62, 1.0))
        P = np.array([g - ax * 1.45, g - ax * 0.06, g + ax * 0.06, g + ax * 1.15])
        tv = np.array([0, 0.5, 0.55, 1.0])
        tvv = np.linspace(0, 1, 24)
        C = g[None] + ax[None] * np.interp(tvv, [0, 1], [-1.45, 1.15])[:, None]
        R = 0.012 * np.clip(np.minimum(tvv / 0.25, (1 - tvv) / 0.30), 0.12, 1.0) ** 0.6
        V, F, ft, fs = _loft(C, (1, 0, 0), R, R, sides=8, cap0=1.0, cap1=1.0, tv=tvv)
        cols = [_c("#3a8a4a") if 0.52 < t < 0.60 else (_c("#2c2c34") if t > 0.985 else _c("#c8ccd8")) for t in ft]
        out.append((V, F, cols, True))
    return out


def _prop_object(name, side, spec, rig, pre, coll, mats):
    key = "Ppl_Prop_%s_%s_%s_%s_%.2f_%s" % (name, side, spec["arm_key"], spec["pal"].get("prop"),
                                            spec.get("tape", 0.0), VERSION)
    me = bpy.data.meshes.get(key)
    bone = rig.data.bones["hand." + side]
    if me is None:
        J = _joints(spec["body"])
        M = np.array(_hand_matrix(J, 1.0))      # canonical -> rig (left, unscaled: prop sizes are metric)
        mb = _MB()
        Mb = (bone.matrix_local @ Matrix.Translation((0, bone.length, 0))).inverted()
        Mb = np.array(Mb)
        for V, F, col, sm in _prop_canon(name, spec):
            Vr = V @ M[:3, :3].T + M[:3, 3]
            if side == "R":
                Vr[:, 0] *= -1
                F = [list(reversed(f)) for f in F]
            Vl = Vr @ Mb[:3, :3].T + Mb[:3, 3]
            mb.add(Vl, F, col, "x", smooth=sm)
        me = _make_mesh(key, mb, [mats[3], mats[1], mats[2], mats[2]])
    ob = bpy.data.objects.new(pre + name.capitalize(), me)
    coll.objects.link(ob)
    ob.parent = rig
    ob.parent_type = "BONE"
    ob.parent_bone = "hand." + side
    ob.matrix_parent_inverse = Matrix.Identity(4)
    ob.matrix_basis = Matrix.Identity(4)
    _outline_mod(ob, 0.0038, mats[2], 2)
    return ob


# =============================================================== public: build
def _next_index(kind):
    n = 1
    while bpy.data.objects.get("Ppl_%s%d_Root" % (kind, n)) is not None:
        n += 1
    return n


def _people_coll():
    c = bpy.data.collections.get("People")
    if c is None:
        c = bpy.data.collections.new("People")
    if c.name not in bpy.context.scene.collection.children:
        try:
            bpy.context.scene.collection.children.link(c)
        except Exception:
            pass
    return c


def _set_colors(ob, pal):
    for i, nm in enumerate(SLOTS):
        h = pal.get(nm, "#888888")
        ob["ppl_c%d" % (i + 1)] = tuple(T.lin(h)[:3])


def build_person(kind, location=(0, 0, 0), rotation_z=0.0, seed=0, **opts):
    """Build one person into the current scene. kind in KINDS. Returns dict:
    root (empty to move/rotate), rig (armature), body (mesh object), parts {name: obj}, kind, name, spec."""
    t0 = time.time()
    if kind not in KINDS:
        raise ValueError("kind must be one of %s" % (KINDS,))
    spec = _spec(kind, seed, opts)
    n = _next_index(kind)
    pre = "Ppl_%s%d_" % (kind, n)
    parent = _people_coll()
    coll = bpy.data.collections.new(pre[:-1])
    parent.children.link(coll)
    mats = _materials()
    root = bpy.data.objects.new(pre + "Root", None)
    root.empty_display_size = 0.4
    coll.objects.link(root)
    arm_new = bpy.data.armatures.new(pre + "ArmTmp")
    rig = bpy.data.objects.new(pre + "Rig", arm_new)
    coll.objects.link(rig)
    arm = _armature(spec, rig)
    if arm is not arm_new and arm_new.users == 0:
        bpy.data.armatures.remove(arm_new)
    rig.parent = root
    rig.show_in_front = False
    me, mb = _body_mesh(spec, mats)
    body = bpy.data.objects.new(pre + "Body", me)
    coll.objects.link(body)
    if mb is not None:
        _assign_groups(body, mb)
    body.parent = rig
    am = body.modifiers.new("Armature", "ARMATURE")
    am.object = rig
    _outline_mod(body, OL * spec["body"]["k"], mats[2], 2)
    _set_colors(body, spec["pal"])
    parts = {"body": body}
    for pname, side in spec["props"].items():
        ob = _prop_object(pname, side, spec, rig, pre, coll, mats)
        _set_colors(ob, spec["pal"])
        parts[pname] = ob
    root.location = location
    root.rotation_euler = (0, 0, rotation_z)
    sc = spec["scale"]
    root.scale = (sc, sc, sc)
    rig["ppl_kind"] = kind
    rig["ppl_holds"] = ",".join("%s:%s" % (k_, v) for k_, v in spec["props"].items())
    bpy.context.view_layer.update()
    person = dict(root=root, rig=rig, body=body, parts=parts, kind=kind, name=pre[:-1], spec=spec,
                  collection=coll, holds=dict(spec["props"]))
    pose(person, "stand")
    person["build_time"] = time.time() - t0
    return person


def set_expression(person, expr):
    """swap the body mesh to a variant with another face: neutral, smile, surprised, squint, half, focused."""
    spec = dict(person["spec"])
    spec["face"] = dict(spec["face"], expr=expr)
    old = spec["mesh_key"]
    spec["mesh_key"] = old.replace("_%s_" % person["spec"]["face"]["expr"], "_%s_" % expr, 1)
    me, mb = _body_mesh(spec, _materials())
    body = person["body"]
    body.data = me
    if mb is not None:
        _assign_groups(body, mb)
    person["spec"] = spec
    return me


# =============================================================== posing
_REST = {}


def _rest(rig):
    arm = rig.data
    r = _REST.get(arm.name)
    if r is None or r.get("_id") != arm.as_pointer():
        r = {"_id": arm.as_pointer()}
        for bn in arm.bones:
            r[bn.name] = dict(head=Vector(bn.head_local), tail=Vector(bn.tail_local),
                              R=bn.matrix_local.to_3x3().normalized(),
                              parent=bn.parent.name if bn.parent else None, length=bn.length)
        _REST[arm.name] = r
    return r


def _fk(R, A, hips_d):
    P, Aw = {}, {}
    for bn in BONES:
        par = R[bn]["parent"]
        if par is None:
            P[bn] = R[bn]["head"].copy()
            Aw[bn] = A.get(bn, I3)
        else:
            Ap = Aw[par]
            Aw[bn] = A.get(bn, Ap)
            P[bn] = P[par] + Ap @ (R[bn]["head"] - R[par]["head"])
        if bn == "hips":
            P[bn] = P[bn] + Vector(hips_d)
    return P, Aw


def _frame(d, h):
    y = Vector(d).normalized()
    h = Vector(h)
    z = h - y * h.dot(y)
    if z.length < 1e-6:
        z = y.orthogonal()
    z.normalize()
    x = y.cross(z)
    return Matrix((x, y, z)).transposed()


def _aim(R, bn, d, h):
    rd = (R[bn]["tail"] - R[bn]["head"]).normalized()
    rh = Vector((0, 0, 1)) if bn.startswith("foot") else Vector((0, -1, 0))
    return _frame(d, h) @ _frame(rd, rh).transposed()


def _two_bone(S, target, L1, L2, pole):
    d = target - S
    dist = min(max(d.length, abs(L1 - L2) + 1e-4), (L1 + L2) * 0.9995)
    n = d.normalized()
    a = math.acos(max(-1, min(1, (L1 * L1 + dist * dist - L2 * L2) / (2 * L1 * dist))))
    q = Vector(pole) - n * Vector(pole).dot(n)
    if q.length < 1e-6:
        q = n.orthogonal()
    q.normalize()
    E = S + n * (L1 * math.cos(a)) + q * (L1 * math.sin(a))
    W = S + n * dist
    return E, W


def _limb_A(R, A, up, lo, S, target, pole, leg=False):
    L1, L2 = R[up]["length"], R[lo]["length"]
    E, W = _two_bone(S, target, L1, L2, pole)
    d1, d2 = (E - S).normalized(), (W - E).normalized()
    nb = d1.cross(d2)
    if nb.length < 1e-4:
        h1 = h2 = Vector(pole) * (-1 if leg else 1)
    else:
        nb.normalize()
        h1, h2 = (d1.cross(nb), d2.cross(nb)) if leg else (nb.cross(d1), nb.cross(d2))
    A[up] = _aim(R, up, d1, h1)
    A[lo] = _aim(R, lo, d2, h2)
    return E, W


def _rx(deg):
    return Matrix.Rotation(math.radians(deg), 3, "X")


def _ry(deg):
    return Matrix.Rotation(math.radians(deg), 3, "Y")


def _rz(deg):
    return Matrix.Rotation(math.radians(deg), 3, "Z")


def _apply(person, A, hips_d=(0, 0, 0), frame=None):
    rig = person["rig"]
    R = _rest(rig)
    Aw = {}
    for bn in BONES:
        par = R[bn]["parent"]
        Ap = Aw.get(par, I3) if par else I3
        Ab = A.get(bn, Ap)
        Aw[bn] = Ab
        Rb = R[bn]["R"]
        q = (Rb.transposed() @ Ap.transposed() @ Ab @ Rb).to_quaternion()
        pb = rig.pose.bones[bn]
        pb.rotation_mode = "QUATERNION"
        q.make_compatible(pb.rotation_quaternion)
        pb.rotation_quaternion = q
        pb.location = (Rb.transposed() @ Vector(hips_d)) if bn == "hips" else Vector((0, 0, 0))
        if frame is not None:
            pb.keyframe_insert("rotation_quaternion", frame=frame, group=bn)
            if bn == "hips":
                pb.keyframe_insert("location", frame=frame, group=bn)
    return Aw


def _relaxed_arm(R, A, sd, sx, chest=I3, bend=14, out=6):
    Au = chest @ _ry(-sx * out) @ _rx(1.5)
    A["upper_arm." + sd] = Au
    A["forearm." + sd] = Au @ _rx(-bend)
    A["hand." + sd] = A["forearm." + sd] @ _rx(-4)


def _hold_A(person, sd, what, chest=I3):
    """absolute A for the arm holding a prop (chest frame)."""
    R = _rest(person["rig"])
    sx = 1 if sd == "L" else -1
    A = {}
    m = lambda v: Vector((v[0] * sx, v[1], v[2]))
    if what == "umbrella":
        A["upper_arm." + sd] = chest @ _aim(R, "upper_arm." + sd, m((0.18, -0.38, -1)), m((0, -1, 0.3)))
        A["forearm." + sd] = chest @ _aim(R, "forearm." + sd, m((-0.22, -1, 0.42)), m((0, 0.3, 1)))
        A["hand." + sd] = chest @ _aim(R, "hand." + sd, m((-0.15, -1, 0.05)), (0, 0, 1))
    elif what == "tablet":
        A["upper_arm." + sd] = chest @ _aim(R, "upper_arm." + sd, m((0.12, -0.12, -1)), m((0, -1, 0)))
        A["forearm." + sd] = chest @ _aim(R, "forearm." + sd, m((-0.45, -1, 0.25)), m((0, 0, 1)))
        A["hand." + sd] = chest @ _aim(R, "hand." + sd, m((-0.35, -1, 0.30)), m((0.9, -0.2, 0.6)))
    elif what == "reel":
        A["upper_arm." + sd] = chest @ _aim(R, "upper_arm." + sd, m((0.30, -0.30, -1)), m((0, -1, 0)))
        A["forearm." + sd] = chest @ _aim(R, "forearm." + sd, m((-0.55, -1, 0.12)), m((0, 0, 1)))
        A["hand." + sd] = chest @ _aim(R, "hand." + sd, m((-0.85, -0.5, 0.05)), (0, 0, 1))
    elif what == "javelin":   # carried at the shoulder, javelin pointing forward
        A["upper_arm." + sd] = chest @ _aim(R, "upper_arm." + sd, m((0.35, 0.15, -1)), m((0, -1, 0)))
        A["forearm." + sd] = chest @ _aim(R, "forearm." + sd, m((0.05, 0.2, 1.0)), m((0, -1, 0)))
        A["hand." + sd] = chest @ _aim(R, "hand." + sd, m((0.0, 0.85, 0.5)), m((0, -0.5, 0.85)))
    else:
        _relaxed_arm(R, A, sd, sx, chest)
    return A


def _holds(person):
    h = person.get("holds")
    if h is None:
        h = {}
        s = person["rig"].get("ppl_holds", "")
        for it in s.split(","):
            if ":" in it:
                k_, v = it.split(":")
                h[k_] = v
    return h


def _gait(person, phase, step, swing=1.0, hold_arms=True):
    R = _rest(person["rig"])
    k = person["spec"]["body"]["k"]
    L1, L2 = R["thigh.L"]["length"], R["shin.L"]["length"]
    Lg = L1 + L2
    az = R["foot.L"]["head"].z
    duty = 0.6
    span = 2 * step * duty
    Rf, Rb = 0.42 * span, 0.58 * span
    drop = Lg - math.sqrt(max(Lg * Lg - Rf * Rf, 1e-6))
    tp = 2 * math.pi * phase
    hz = -drop * (0.35 + 0.65 * (0.5 + 0.5 * math.cos(2 * tp)))
    sway = 0.012 * k * math.sin(tp)
    yaw = -5.0 * math.cos(tp)
    A = {}
    A["hips"] = _rz(yaw)
    A["spine"] = _rz(yaw * 0.3) @ _rx(2)
    A["chest"] = _rz(-yaw * 0.6) @ _rx(3)
    A["neck"] = _rz(-yaw * 0.2) @ _rx(-2)
    A["head"] = I3
    hd = Vector((sway, 0, hz))
    P, Aw = _fk(R, A, hd)
    bd, hl = 0.13 * k, 0.05 * k
    for sd, ph in (("L", phase % 1.0), ("R", (phase + 0.5) % 1.0)):
        if ph < duty:
            u = ph / duty
            y = -Rf + span * u
            pitch = 28.0 * _ss(0.55, 1.0, u)
            lift = 0.0
        else:
            u = (ph - duty) / (1 - duty)
            e = 0.5 - 0.5 * math.cos(math.pi * u)
            y = Rb - span * e
            lift = 0.085 * k * math.sin(math.pi * min(1.0, u * 1.08)) ** 1.3
            pitch = 28.0 + (-14.0 - 28.0) * _ss(0.0, 0.9, u)
        p = math.radians(pitch)
        if p >= 0:
            ay = y - bd * (1 - math.cos(p)) - az * math.sin(p) * 0.3
            azz = bd * math.sin(p) + az * math.cos(p)
        else:
            ay = y
            azz = az * math.cos(p) + hl * math.sin(-p)
        target = Vector((R["foot." + sd]["head"].x, ay, azz + lift))
        _limb_A(R, A, "thigh." + sd, "shin." + sd, P["thigh." + sd], target, Vector((0, -1, 0.15)), leg=True)
        A["foot." + sd] = _rx(pitch)
    holds = _holds(person) if hold_arms else {}
    held = {v: k_ for k_, v in holds.items()}
    sw = 17.0 * swing
    for sd, sx, sg in (("L", 1, 1.0), ("R", -1, -1.0)):
        what = held.get(sd)
        if what in ("umbrella", "tablet", "reel", "javelin"):
            A.update(_hold_A(person, sd, what, Aw["chest"]))
            continue
        a = sg * sw * math.cos(tp)
        Au = Aw["chest"] @ _rx(a) @ _ry(-sx * 5)
        bend = 12 + 22 * max(0.0, -a / max(sw, 1e-6))
        A["upper_arm." + sd] = Au
        A["forearm." + sd] = Au @ _rx(-bend)
        A["hand." + sd] = A["forearm." + sd] @ _rx(-5)
    return A, hd


def _step_len(person, v):
    H = person["spec"]["body"]["H"]
    return min(max(0.36 * H * (max(v, 0.2) / 1.25) ** 0.5, 0.25), 0.55 * H)


POSES = ("stand", "walk_a", "walk_b", "set", "flag_up", "point_flag", "arm_up", "hold_umbrella", "hold_tablet",
         "hold_reel", "throw")


def pose(person, name, frame=None, side=None, **kw):
    """Apply a named pose (see POSES). frame -> also insert keyframes. side='L'/'R' for one-armed poses."""
    R = _rest(person["rig"])
    k = person["spec"]["body"]["k"]
    holds = _holds(person)
    held = {v: k_ for k_, v in holds.items()}
    A = {}
    hd = Vector((0, 0, 0))
    if name in ("stand", "hold_umbrella", "hold_tablet", "hold_reel"):
        A["head"] = I3
        for sd, sx in (("L", 1), ("R", -1)):
            what = held.get(sd)
            if name == "hold_umbrella" and sd == (side or "R"):
                what = "umbrella"
            if name == "hold_tablet" and sd == (side or "L"):
                what = "tablet"
            if name == "hold_reel" and sd == (side or "L"):
                what = "reel"
            if what in ("umbrella", "tablet", "reel"):
                A.update(_hold_A(person, sd, what))
            else:
                _relaxed_arm(R, A, sd, sx)
        A["foot.L"] = _rz(-4)
        A["foot.R"] = _rz(4)
        A["thigh.L"] = _ry(-1.5)
        A["thigh.R"] = _ry(1.5)
        A["shin.L"] = I3
        A["shin.R"] = I3
    elif name in ("walk_a", "walk_b"):
        A, hd = _gait(person, 0.0 if name == "walk_a" else 0.5, _step_len(person, kw.get("speed", 1.3)))
    elif name == "set":
        # sprinter crouch in blocks: hands on the start line (y = -0.35 k), hips high
        tor = _rx(100)
        A["hips"] = _rx(70)
        A["spine"] = _rx(92)
        A["chest"] = tor
        A["neck"] = _rx(110)
        A["head"] = _rx(128)
        HJ = R["thigh.L"]["head"]
        hip_target = Vector((0, 0.22 * k, 0.70 * k))
        P0, _ = _fk(R, A, (0, 0, 0))
        mid = (P0["thigh.L"] + P0["thigh.R"]) * 0.5
        hd = hip_target - mid
        P, Aw = _fk(R, A, hd)
        feet = {"L": Vector((HJ.x, 0.30 * k, 0.10 * k)), "R": Vector((-HJ.x, 0.64 * k, 0.12 * k))}
        for sd in ("L", "R"):
            _limb_A(R, A, "thigh." + sd, "shin." + sd, P["thigh." + sd], feet[sd], Vector((0, -1, -0.6)), leg=True)
            A["foot." + sd] = _rx(38 if sd == "L" else 30)
        for sd, sx in (("L", 1), ("R", -1)):
            S = P["upper_arm." + sd]
            wt = Vector((sx * 0.18 * k, -0.30 * k, 0.10 * k))
            _limb_A(R, A, "upper_arm." + sd, "forearm." + sd, S, wt, Vector((0, 0.3, 0.2)))
            A["hand." + sd] = _aim(R, "hand." + sd, Vector((sx * 0.1, -0.35, -1)), Vector((-sx * 0.8, -0.6, 0)))
    elif name in ("flag_up", "arm_up"):
        sd = side or "R"
        for s2, sx in (("L", 1), ("R", -1)):
            if s2 != sd:
                what = held.get(s2)
                if what in ("umbrella", "tablet", "reel"):
                    A.update(_hold_A(person, s2, what))
                else:
                    _relaxed_arm(R, A, s2, sx)
        sx = 1 if sd == "L" else -1
        m = lambda v: Vector((v[0] * sx, v[1], v[2]))
        A["chest"] = _ry(sx * 3)
        A["upper_arm." + sd] = _aim(R, "upper_arm." + sd, m((0.16, 0.04, 1)), m((0, -1, 0)))
        A["forearm." + sd] = _aim(R, "forearm." + sd, m((0.06, 0.06, 1)), m((0, -1, 0)))
        if name == "flag_up":
            A["hand." + sd] = _aim(R, "hand." + sd, m((0.0, 0.55, 1)), m((0, -1, 0.55)))
        else:
            A["hand." + sd] = _aim(R, "hand." + sd, m((0.04, 0.0, 1)), m((-1, -0.3, 0)))
        A["head"] = _rx(-6)
    elif name == "point_flag":
        sd = side or (held.get("flag") and held["flag"]) or "R"
        sd = holds.get("flag", sd) if side is None else side
        sx = 1 if sd == "L" else -1
        m = lambda v: Vector((v[0] * sx, v[1], v[2]))
        o = "L" if sd == "R" else "R"
        A["upper_arm." + sd] = _aim(R, "upper_arm." + sd, m((1, -0.28, 0.06)), m((0, 0, 1)))
        A["forearm." + sd] = _aim(R, "forearm." + sd, m((1, -0.22, 0.10)), m((0, 0, 1)))
        A["hand." + sd] = _aim(R, "hand." + sd, m((1, -0.2, 0.12)), (0, 0, 1))
        mo = lambda v: Vector((-v[0] * sx, v[1], v[2]))
        A["upper_arm." + o] = _aim(R, "upper_arm." + o, mo((0.30, -0.42, -1)), mo((0, -1, 0)))
        A["forearm." + o] = _aim(R, "forearm." + o, mo((-0.95, -0.45, 0.45)), mo((0, 0, 1)))
        A["hand." + o] = _aim(R, "hand." + o, mo((-0.9, -0.2, 0.55)), mo((0, -1, 0.3)))
        A["chest"] = _rz(sx * -6)
        A["head"] = _rz(sx * 4)
    elif name == "throw":
        A["hips"] = _rz(-14) @ _rx(-4)
        A["spine"] = _rz(-22) @ _rx(-9)
        A["chest"] = _rz(-30) @ _rx(-13)
        A["neck"] = _rz(-12) @ _rx(-6)
        A["head"] = _rz(-4)
        hd = Vector((0, 0.06 * k, -0.07 * k))
        P, Aw = _fk(R, A, hd)
        HJx = R["thigh.L"]["head"].x
        _limb_A(R, A, "thigh.L", "shin.L", P["thigh.L"], Vector((HJx + 0.03, -0.48 * k, 0.09 * k)), Vector((0, -1, 0.2)), leg=True)
        A["foot.L"] = _rz(-10) @ _rx(-8)
        _limb_A(R, A, "thigh.R", "shin.R", P["thigh.R"], Vector((-HJx - 0.02, 0.50 * k, 0.15 * k)), Vector((0, -1, 0.2)), leg=True)
        A["foot.R"] = _rz(25) @ _rx(38)
        A["upper_arm.R"] = _aim(R, "upper_arm.R", Vector((-0.32, 0.92, 0.18)), Vector((0, 0, 1)))
        A["forearm.R"] = _aim(R, "forearm.R", Vector((-0.30, 0.92, 0.24)), Vector((0, 0, 1)))
        A["hand.R"] = _aim(R, "hand.R", Vector((-0.25, 0.92, 0.30)), Vector((0.15, 0.2, 1)))
        A["upper_arm.L"] = _aim(R, "upper_arm.L", Vector((0.22, -1, 0.15)), Vector((0, 0, 1)))
        A["forearm.L"] = _aim(R, "forearm.L", Vector((0.05, -1, 0.42)), Vector((0, 0.3, 1)))
        A["hand.L"] = _aim(R, "hand.L", Vector((0.05, -1, 0.45)), Vector((-1, 0, 0.2)))
    else:
        raise ValueError("unknown pose %r; use one of %s" % (name, POSES))
    _apply(person, A, hd, frame)
    return person


def _fcurves(idb):
    ad = idb.animation_data
    if ad is None or ad.action is None:
        return []
    act = ad.action
    try:
        return list(act.layers[0].strips[0].channelbag(ad.action_slot).fcurves)
    except Exception:
        try:
            return list(act.fcurves)
        except Exception:
            return []


def walk_cycle(person, start_frame, end_frame, speed_m_s=1.3, direction=0.0, fps=None, start_phase=0.0,
               step=None, swing=1.0, every=None):
    """Key a walk (legs with planted feet via IK, arm swing, pelvis bob/sway/yaw) and root travel.
    direction: heading angle (radians, same convention as rotation_z; 0 = facing/walking -Y) or a (x, y) vector.
    The root starts from its current location. Arms holding an umbrella/tablet/reel keep holding it."""
    sc = bpy.context.scene
    fps = fps or sc.render.fps / sc.render.fps_base
    root = person["root"]
    if isinstance(direction, (int, float)):
        rz = float(direction)
    else:
        d = Vector(direction)
        rz = math.atan2(d.x, -d.y)
    fwd = Vector((math.sin(rz), -math.cos(rz), 0))
    loc0 = root.location.copy()
    root.rotation_euler = (0, 0, rz)
    root.keyframe_insert("rotation_euler", frame=start_frame)
    v = speed_m_s
    sl = step or _step_len(person, v) / max(person["spec"]["scale"], 1e-3)
    sl_w = sl * person["spec"]["scale"]            # world step length
    Tc = 2 * sl_w / max(v, 1e-4)
    every = every or max(1, int(round(fps / 24.0)))
    frames = list(range(int(start_frame), int(end_frame) + 1, every))
    if frames[-1] != int(end_frame):
        frames.append(int(end_frame))
    for f in frames:
        t = (f - start_frame) / fps
        ph = (start_phase + t / Tc) % 1.0
        A, hd = _gait(person, ph, sl, swing)
        _apply(person, A, hd, frame=f)
        root.location = loc0 + fwd * v * t
        root.keyframe_insert("location", frame=f)
    for fc in _fcurves(root):
        if fc.data_path == "location":
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
    return frames


def clear_pose(person):
    for pb in person["rig"].pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)
