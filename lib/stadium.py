# stadium.py - painterly 3D sports stadium environment ("Training Day" cartoon).
# API:  build_stadium(detail=1.0, scoreboard=(-5.0, 3.5, 25.0, 1.0)) -> dict of named parts
#       set_scoreboard(text)
# Builds into the current scene (collection "Env_Stadium"). No lights / camera / world / compositor.
# All objects + materials are prefixed "Env_".
import bpy, bmesh, math, os, random
import numpy as np
from mathutils import Vector, Matrix
import toonlib as T

lin = T.lin
HORIZON = "#b9ddf6"

# ---------------------------------------------------------------- layout constants (meters)
CY = -19.0            # center y of the track oval (field center)
R_IN, R_OUT = 25.0, 28.0   # track inner / outer radius -> track spans y 6..9 on the back straight
X_L, X_R = -40.0, 30.0     # oval straight ends (left / right curve centers)
A_X0 = -60.0               # path param a = 0 at x = A_X0 on the back straight
A_ST = X_R - A_X0          # a where the right arc starts (90)
ARC_SPAN = math.radians(120.0)
A_END = A_ST + R_OUT * ARC_SPAN
AISLE_HW = 0.4             # aisle half width
STAND_A0 = 42.0            # stands start at x = -18 (left/back stays open for the building)

# stand cross-section (offset o beyond the track outer edge, height z)
WALL_O, WALL_H = 1.6, 1.3
ROW_D = 0.40
LOW_N, LOW_Z0, LOW_RISE = 18, 0.80, 0.20
UP_N, UP_RISE = 17, 0.225
PERSON_W = 0.27            # crowd spacing per person (cartoon-scaled, tiny dense crowd)
CROWD_K = PERSON_W / 0.38  # geometry scale of the drawn figures (drawn at 0.38 m / 42.7 px)
CARD_H = 1.14 * CROWD_K    # crowd card height (texture band 128 px)
TILE = 96 * PERSON_W       # crowd texture tile length

_COLL = {}
_STATE = {}


# ================================================================ small node helpers
def _node(nt, kind, **inputs):
    n = nt.nodes.new(kind)
    for k, v in inputs.items():
        n.inputs[k].default_value = v
    return n


def _link(nt, a, b):
    nt.links.new(a, b)


def _mr(nt, val, f0, f1, t0=0.0, t1=1.0, smooth=False):
    n = nt.nodes.new("ShaderNodeMapRange")
    n.clamp = True
    if smooth:
        n.interpolation_type = "SMOOTHSTEP"
    if isinstance(val, (int, float)):
        n.inputs[0].default_value = val
    else:
        nt.links.new(val, n.inputs[0])
    n.inputs[1].default_value, n.inputs[2].default_value = f0, f1
    n.inputs[3].default_value, n.inputs[4].default_value = t0, t1
    return n.outputs[0]


def _m(nt, op, a, b=None):
    return T.math_node(nt, op, a, b).outputs[0]


def _mix(nt, fac, a, b, blend="MIX"):
    n = T.mix_rgba(nt, blend)
    for sock, v in ((n.inputs[0], fac), (n.inputs[6], a), (n.inputs[7], b)):
        if isinstance(v, str):
            sock.default_value = lin(v)
        elif isinstance(v, (int, float)):
            sock.default_value = v
        elif isinstance(v, tuple):
            sock.default_value = v
        else:
            nt.links.new(v, sock)
    return n.outputs[2]


def _scale_col(nt, col, f):
    n = nt.nodes.new("ShaderNodeVectorMath")
    n.operation = "SCALE"
    nt.links.new(col, n.inputs[0])
    if isinstance(f, (int, float)):
        n.inputs["Scale"].default_value = f
    else:
        nt.links.new(f, n.inputs["Scale"])
    return n.outputs[0]


def _noise(nt, scale, vec=None, detail=3.0, rough=0.5):
    n = T.noise(nt, scale, vec, detail)
    n.inputs["Roughness"].default_value = rough
    return n.outputs[0]


def _uv(nt, name="UVMap"):
    n = nt.nodes.new("ShaderNodeUVMap")
    n.uv_map = name
    s = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(n.outputs[0], s.inputs[0])
    return s.outputs[0], s.outputs[1]


def _band(nt, d, half, aa=0.012):
    """1 inside |d| < half (antialiased)."""
    ad = _m(nt, "ABSOLUTE", d)
    return _mr(nt, ad, half + aa, max(half - aa, 0.0), 0.0, 1.0)


def _rect(nt, x, y, x0, x1, y0, y1, aa=0.01):
    a = _mr(nt, x, x0 - aa, x0 + aa)
    b = _mr(nt, x, x1 + aa, x1 - aa)
    c = _mr(nt, y, y0 - aa, y0 + aa)
    d = _mr(nt, y, y1 + aa, y1 - aa)
    return _m(nt, "MULTIPLY", _m(nt, "MULTIPLY", a, b), _m(nt, "MULTIPLY", c, d))


def _circle(nt, x, y, cx, cy, r, aa=0.01):
    dx = _m(nt, "SUBTRACT", x, cx)
    dy = _m(nt, "SUBTRACT", y, cy)
    d = _m(nt, "SQRT", _m(nt, "ADD", _m(nt, "MULTIPLY", dx, dx), _m(nt, "MULTIPLY", dy, dy)))
    return _mr(nt, d, r + aa, r - aa)


def _mood_col(nt, prop, default_hex):
    """v2: colour from scene[prop] (linear RGB set by sets2.setup_mood) with a hex fallback when unset."""
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_type = "VIEW_LAYER"
    at.attribute_name = prop
    ln = nt.nodes.new("ShaderNodeVectorMath")
    ln.operation = "LENGTH"
    nt.links.new(at.outputs["Vector"], ln.inputs[0])
    has = _m(nt, "GREATER_THAN", ln.outputs["Value"], 1e-4)
    return _mix(nt, has, default_hex, at.outputs["Vector"])


def _mood_val(nt, prop):
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_type = "VIEW_LAYER"
    at.attribute_name = prop
    return at.outputs["Fac"]


# ================================================================ painterly environment material
def env_mat(name, base, fill="#888888", shade="#c3bfe6", thr=0.42, soft=0.07, haze=(18.0, 170.0, 0.55),
            lift=0.0, lit=True, normal_up=False, emit=1.0, paint=0.12, backface=False):
    """Soft cel (one soft step, lavender multiply) + painted noise + camera-distance haze to the horizon color.
    base: hex string or callable(nt) -> color socket or (color, alpha) tuple."""
    m = bpy.data.materials.new("Env_" + name)
    nt = T._nodes(m)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    alpha = None
    if callable(base):
        r = base(nt)
        if isinstance(r, tuple):
            col, alpha = r
        else:
            col = r
    else:
        rgb = nt.nodes.new("ShaderNodeRGB")
        rgb.outputs[0].default_value = lin(base)
        col = rgb.outputs[0]
        fill = base
    if paint:
        g = nt.nodes.new("ShaderNodeNewGeometry")
        pn = _noise(nt, 0.9, g.outputs["Position"], 4.0, 0.6)
        pr = T.ramp3(nt, pn, [(0.3, "#6a6a78"), (0.5, "#808080"), (0.7, "#9a9a8a")])
        col = _mix(nt, paint, col, pr, "OVERLAY")
    if lit:
        diff = nt.nodes.new("ShaderNodeBsdfDiffuse")
        if normal_up:
            up = _node(nt, "ShaderNodeCombineXYZ", Z=1.0)
            _link(nt, up.outputs[0], diff.inputs["Normal"])
        s2r = nt.nodes.new("ShaderNodeShaderToRGB")
        _link(nt, diff.outputs[0], s2r.inputs[0])
        rp = nt.nodes.new("ShaderNodeValToRGB")
        rp.color_ramp.elements[0].position = max(thr - soft, 0.0)
        rp.color_ramp.elements[1].position = thr + soft
        _link(nt, s2r.outputs[0], rp.inputs[0])
        shaded = _mix(nt, 1.0, col, shade, "MULTIPLY")
        litf = rp.outputs[0]
        # v2 (moods): scene["env_flat"] flattens the cel step (overcast); 0 / unset = unchanged
        fl = _mood_val(nt, "env_flat")
        litf = _m(nt, "ADD", litf, _m(nt, "MULTIPLY", fl, _m(nt, "SUBTRACT", 0.75, litf)))
        col = _mix(nt, litf, shaded, col)
    if haze:
        cam = nt.nodes.new("ShaderNodeCameraData")
        hf = _mr(nt, cam.outputs["View Distance"], haze[0], haze[1], 0.0, haze[2], smooth=False)
        if lift:
            hf = _m(nt, "MINIMUM", _m(nt, "ADD", hf, lift), 0.9)
        col = _mix(nt, hf, col, _mood_col(nt, "env_horizon", HORIZON))
    elif lift:
        col = _mix(nt, lift, col, _mood_col(nt, "env_horizon", HORIZON))
    col = _mix(nt, 1.0, col, _mood_col(nt, "env_tint", "#ffffff"), "MULTIPLY")   # v2: mood tint (identity unset)
    em = nt.nodes.new("ShaderNodeEmission")
    _link(nt, col, em.inputs[0])
    em.inputs[1].default_value = emit
    if alpha is not None:
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        ms = nt.nodes.new("ShaderNodeMixShader")
        _link(nt, alpha, ms.inputs[0])
        _link(nt, tr.outputs[0], ms.inputs[1])
        _link(nt, em.outputs[0], ms.inputs[2])
        _link(nt, ms.outputs[0], out.inputs["Surface"])
        try:
            m.surface_render_method = "DITHERED"
        except Exception:
            pass
    else:
        _link(nt, em.outputs[0], out.inputs["Surface"])
    if backface:
        m.use_backface_culling = True
    m.diffuse_color = lin(fill)
    m["fill"] = fill
    return m


def thin_ink(fill, k=0.45):
    """thin coloured background line material (no black)."""
    h = fill.lstrip("#")
    r, g, b = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    c = "#%02x%02x%02x" % (int(r * k + 0x24 * (1 - k) * 0.6), int(g * k + 0x2a * (1 - k) * 0.6), int(b * k + 0x5a * (1 - k) * 0.6))
    m = env_mat("Ink_" + fill.lstrip("#"), c, lit=False, paint=0.0, backface=True)
    return m


def add_outline(ob, mat, thickness):
    sol = ob.modifiers.new("Outline", "SOLIDIFY")
    sol.thickness = thickness
    sol.offset = 1.0
    sol.use_flip_normals = True
    sol.use_rim = False
    sol.material_offset = len(ob.data.materials)
    ob.data.materials.append(mat)


# ================================================================ object helpers
def _coll():
    c = _COLL.get("c")
    if c is None or c.name not in bpy.data.collections:
        c = bpy.data.collections.new("Env_Stadium")
        T.scene().collection.children.link(c)
        _COLL["c"] = c
    return c


def _link_obj(ob):
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    _coll().objects.link(ob)
    return ob


class MB:
    """quad/ngon mesh builder with UVs and material indices (flat, unshared verts)."""

    def __init__(self):
        self.v, self.f, self.uv, self.mi = [], [], [], []

    def poly(self, pts, uvs, mat=0):
        i = len(self.v)
        self.v.extend(tuple(p) for p in pts)
        self.f.append(tuple(range(i, i + len(pts))))
        self.uv.extend(uvs)
        self.mi.append(mat)

    def box(self, c, hs, mat=0, rotz=0.0):
        cx, cy, cz = c
        sx, sy, sz = hs
        cs, sn = math.cos(rotz), math.sin(rotz)

        def P(x, y, z):
            return (cx + x * cs - y * sn, cy + x * sn + y * cs, cz + z)
        V = [P(x, y, z) for x in (-sx, sx) for y in (-sy, sy) for z in (-sz, sz)]
        for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
            self.poly([V[k] for k in q], [(0, 0), (1, 0), (1, 1), (0, 1)], mat)

    def cyl(self, p0, p1, r, seg=8, mat=0):
        p0, p1 = Vector(p0), Vector(p1)
        ax = (p1 - p0).normalized()
        t = ax.orthogonal().normalized()
        b = ax.cross(t)
        for k in range(seg):
            a0, a1 = 2 * math.pi * k / seg, 2 * math.pi * (k + 1) / seg
            d0 = (t * math.cos(a0) + b * math.sin(a0)) * r
            d1 = (t * math.cos(a1) + b * math.sin(a1)) * r
            self.poly([p0 + d0, p0 + d1, p1 + d1, p1 + d0], [(k / seg, 0), ((k + 1) / seg, 0), ((k + 1) / seg, 1), (k / seg, 1)], mat)

    def build(self, name, mats, shadow=True):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        uvl = me.uv_layers.new(name="UVMap")
        uvl.data.foreach_set("uv", [c for uv in self.uv for c in uv])
        me.polygons.foreach_set("material_index", self.mi)
        for m in mats:
            me.materials.append(m)
        me.update()
        ob = bpy.data.objects.new(name, me)
        _link_obj(ob)
        ob.visible_shadow = shadow
        return ob


# ================================================================ path along back straight + right curve
def path(a, o):
    """(x, y) of path parameter a at offset o beyond the track outer edge, plus the outward normal."""
    if a <= A_ST:
        return (A_X0 + a, CY + R_OUT + o), (0.0, 1.0)
    th = math.pi / 2 - (a - A_ST) / R_OUT
    r = R_OUT + o
    return (X_R + r * math.cos(th), CY + r * math.sin(th)), (math.cos(th), math.sin(th))


def u_real(a, o):
    return a if a <= A_ST else A_ST + (a - A_ST) * (R_OUT + o) / R_OUT


def samples(a0, a1, step=1.0, extra=()):
    s = set(np.round(np.arange(a0, a1, step), 4).tolist())
    s.add(round(a1, 4))
    s.update(round(e, 4) for e in extra if a0 < e < a1)
    return sorted(s)


def strip(mb, S, o0, z0, o1, z1, mat_fn, vmode="z"):
    """quad strip along the path between profile points (o0,z0)->(o1,z1)."""
    om = 0.5 * (o0 + o1)
    for a, b in zip(S[:-1], S[1:]):
        (xa0, ya0), _ = path(a, o0)
        (xb0, yb0), _ = path(b, o0)
        (xa1, ya1), _ = path(a, o1)
        (xb1, yb1), _ = path(b, o1)
        ua, ub = u_real(a, om), u_real(b, om)
        if vmode == "z":
            va, vb = z0, z1
        else:
            va, vb = o0, o1
        mb.poly([(xa0, ya0, z0), (xb0, yb0, z0), (xb1, yb1, z1), (xa1, ya1, z1)],
                [(ua, va), (ub, va), (ub, vb), (ua, vb)], mat_fn(0.5 * (a + b)))


# ================================================================ crowd atlas (numpy)
def _hx(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], np.float32) / 255.0


def crowd_atlas():
    im = bpy.data.images.get("Env_CrowdAtlas")
    if im is not None:
        return im
    W, H, NV = 4096, 128, 8
    PPM = (W / 96.0) / 0.38
    rng = np.random.default_rng(23)
    img = np.zeros((H * NV, W, 4), np.float32)
    img[..., :3] = _hx("#2d4fae") * 0.8
    shirts = [("#f4f2ec", 9), ("#e3e9f5", 4), ("#e2483d", 8), ("#d8343a", 4), ("#2f6fd6", 6), ("#5aa0e8", 5),
              ("#f4c430", 6), ("#f7dc6f", 3), ("#3fae5a", 5), ("#7cc850", 3), ("#f08a2c", 4), ("#f48fb1", 4),
              ("#20b2a0", 3), ("#8a5cc7", 2), ("#2b3a6b", 3), ("#c0392b", 2), ("#ffffff", 3)]
    sh_cols = [_hx(c) for c, w in shirts]
    sh_w = np.array([w for c, w in shirts], np.float64)
    sh_w /= sh_w.sum()
    skins = [_hx(c) for c in ("#f6d7b8", "#eebf98", "#d69a6c", "#a8714a", "#f3cfae", "#7a4e33")]
    sk_w = np.array([4, 4, 3, 2, 3, 1], np.float64)
    sk_w /= sk_w.sum()
    hairs = [_hx(c) for c in ("#2b1d14", "#4a2e1a", "#1a1a22", "#7a4a22", "#d9b25c", "#a0522d")]
    lav = np.array([0.80, 0.78, 0.94], np.float32)
    navy = _hx("#1e2350")

    def ink(c):
        return c * 0.5 + navy * 0.5

    def blob(band, cx, cy, rx, ry, col, ang=0.0, clip_top=None, clip_bot=None, shade=0.0, rect=False):
        y_lo, y_hi = band
        R = max(rx, ry) + 2.0
        y0, y1 = int(max(math.floor(cy - R), y_lo)), int(min(math.ceil(cy + R), y_hi))
        if y0 >= y1:
            return
        for off in (-W, 0, W):
            x0, x1 = int(max(math.floor(cx + off - R), 0)), int(min(math.ceil(cx + off + R), W))
            if x0 >= x1:
                continue
            X = np.arange(x0, x1, dtype=np.float32)[None, :] + 0.5 - (cx + off)
            Y = np.arange(y0, y1, dtype=np.float32)[:, None] + 0.5 - cy
            if ang:
                c, s = math.cos(ang), math.sin(ang)
                Xr, Yr = X * c + Y * s, -X * s + Y * c
            else:
                Xr, Yr = X, Y
            if rect:
                a = np.clip(np.minimum(rx - np.abs(Xr), ry - np.abs(Yr)) + 0.5, 0, 1)
            else:
                d = np.sqrt((Xr / rx) ** 2 + (Yr / ry) ** 2)
                a = np.clip((1.0 - d) * min(rx, ry) + 0.5, 0, 1)
            if clip_top is not None:  # keep only y < clip_top (above)
                a = a * np.clip(clip_top - (Y + cy) + 0.5, 0, 1)
            if clip_bot is not None:
                a = a * np.clip((Y + cy) - clip_bot + 0.5, 0, 1)
            a = a[..., None]
            cc = np.broadcast_to(col, (y1 - y0, x1 - x0, 3))
            if shade:
                f = np.clip(Xr / rx, 0, 1)[..., None] * shade
                cc = cc * (1 - f + f * lav)
                f2 = np.clip(-Xr / rx - 0.35, 0, 1)[..., None] * shade * 0.6  # warm sunny left side
                cc = cc * (1 - f2) + np.minimum(cc * 1.18 + 0.04, 1.0) * f2
            dst = img[y0:y1, x0:x1]
            dst[..., :3] = dst[..., :3] * (1 - a) + cc * a
            dst[..., 3:4] = dst[..., 3:4] * (1 - a) + a

    def person(band, cx, bottom):
        s = rng.uniform(0.88, 1.12)
        stand = rng.random() < 0.12
        head_y = bottom - (0.50 + (0.13 if stand else 0.0) + rng.uniform(-0.04, 0.04)) * PPM * s
        r = 0.08 * PPM * s
        shirt = sh_cols[rng.choice(len(sh_cols), p=sh_w)] * rng.uniform(0.9, 1.04)
        skin = skins[rng.choice(len(skins), p=sk_w)]
        hair = hairs[rng.integers(len(hairs))]
        sh_y = head_y + r * 1.05
        rx = 0.185 * PPM * s
        o = 1.1
        # arms up (cheering)
        if rng.random() < 0.26:
            sides = [-1, 1] if rng.random() < 0.45 else [rng.choice([-1, 1])]
            for sd in sides:
                ang = math.radians(rng.uniform(8, 38)) * sd
                L = 0.17 * PPM * s
                px, py = cx + sd * rx * 0.72, sh_y + 3
                ex, ey = px + math.sin(ang) * L * 2, py - math.cos(ang) * L * 2
                mx_, my_ = 0.5 * (px + ex), 0.5 * (py + ey)
                aw = 0.034 * PPM * s
                blob(band, mx_, my_, aw + o, L + o, ink(skin), ang=-ang)
                blob(band, mx_, my_, aw, L, skin, ang=-ang)
                blob(band, px + (ex - px) * 0.25, py + (ey - py) * 0.25, aw * 1.25, L * 0.4, shirt, ang=-ang)
                hand = 0.036 * PPM * s
                if rng.random() < 0.12:  # small flag / scarf
                    fc = sh_cols[rng.choice(len(sh_cols), p=sh_w)]
                    blob(band, ex + sd * 5, ey - 3, 6 * s, 4 * s, fc, rect=True)
                blob(band, ex, ey, hand + o, hand + o, ink(skin))
                blob(band, ex, ey, hand, hand, skin)
        # torso: tall ellipse whose top is the shoulder line (extends below the card)
        ty = sh_y + 0.55 * PPM
        blob(band, cx, ty, rx + o, 0.55 * PPM + o, ink(shirt))
        blob(band, cx, ty, rx, 0.55 * PPM, shirt, shade=0.55)
        if rng.random() < 0.18:  # stripe / scarf detail
            blob(band, cx, sh_y + 0.07 * PPM, rx * 0.8, 0.025 * PPM, sh_cols[rng.integers(len(sh_cols))], rect=True)
        # head
        blob(band, cx, head_y, r + o, r * 1.06 + o, ink(skin))
        blob(band, cx, head_y, r, r * 1.06, skin, shade=0.5)
        u = rng.random()
        if u < 0.16:  # cap
            cc = sh_cols[rng.choice(len(sh_cols), p=sh_w)]
            blob(band, cx, head_y - r * 0.15, r * 1.06, r * 0.98, cc, clip_top=head_y - r * 0.25)
            blob(band, cx + rng.choice([-1, 1]) * r * 0.5, head_y - r * 0.3, r * 0.75, r * 0.18, cc * 0.85)
        elif u < 0.93:  # hair
            blob(band, cx, head_y - r * 0.12, r * 1.05, r * 0.98, hair, clip_top=head_y - r * (0.05 + 0.3 * rng.random()))

    for k in range(NV):
        band = (k * H, (k + 1) * H)
        bottom = (k + 1) * H
        sp = W / 96.0
        xs = [(i + rng.uniform(-0.2, 0.2)) * sp for i in range(96)]
        rng.shuffle(xs)
        for cx in xs:
            if rng.random() < 0.035:  # empty seat
                continue
            person(band, cx, bottom)
    img = img[::-1].copy()
    im = bpy.data.images.new("Env_CrowdAtlas", W, H * NV, alpha=True)
    im.alpha_mode = "STRAIGHT"
    im.pixels.foreach_set(img.ravel())
    try:
        im.pack()
    except Exception:
        pass
    return im


# ================================================================ material bases
def _grass_base(nt):
    g, sep = T.pos_sep(nt)
    P = g.outputs["Position"]
    x, y = sep.outputs[0], sep.outputs[1]
    cam = nt.nodes.new("ShaderNodeCameraData")
    dist = cam.outputs["View Distance"]
    # large-scale value variation
    n1 = _noise(nt, 0.035, P, 2.0)
    col = T.ramp3(nt, n1, [(0.32, "#45a131"), (0.5, "#5cb83e"), (0.7, "#79ca4c")])
    n2 = _noise(nt, 0.07, P, 2.0)
    col = _mix(nt, _mr(nt, n2, 0.56, 0.74, 0.0, 0.4, True), col, "#98d862")
    # mowing stripes (4 m), soft edged
    s = _m(nt, "SINE", _m(nt, "MULTIPLY", x, math.pi / 4.0))
    col = _scale_col(nt, col, _mr(nt, s, -0.25, 0.25, 0.94, 1.06, True))
    # painted dabs
    n3 = _noise(nt, 0.5, P, 4.0, 0.55)
    col = _mix(nt, 0.34, col, T.ramp3(nt, n3, [(0.3, "#3c922c"), (0.5, "#808080"), (0.7, "#a2da68")]), "OVERLAY")
    # big soft painted strokes (read at mid/far distance like the reference backgrounds)
    mpb = nt.nodes.new("ShaderNodeMapping")
    mpb.inputs["Scale"].default_value = (2.2, 0.45, 1.0)
    _link(nt, P, mpb.inputs[0])
    nb = _noise(nt, 1.0, mpb.outputs[0], 3.0, 0.55)
    col = _mix(nt, _mr(nt, dist, 3.0, 90.0, 0.42, 0.2),
               col, T.ramp3(nt, nb, [(0.32, "#3f9530"), (0.5, "#808080"), (0.68, "#a6dc6c")]), "OVERLAY")
    # dark/light value blotches
    nbl = _noise(nt, 0.18, P, 2.0)
    col = _scale_col(nt, col, _mr(nt, nbl, 0.35, 0.65, 0.9, 1.08, True))
    # brush strokes stretched along y (fade with distance)
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (7.0, 1.1, 1.0)
    _link(nt, P, mp.inputs[0])
    n4 = _noise(nt, 1.4, mp.outputs[0], 3.0, 0.5)
    col = _mix(nt, _mr(nt, dist, 6.0, 45.0, 0.6, 0.05),
               col, T.ramp3(nt, n4, [(0.33, "#4a9e35"), (0.5, "#808080"), (0.67, "#a8de70")]), "OVERLAY")
    # fine hatch near camera
    mp2 = nt.nodes.new("ShaderNodeMapping")
    mp2.inputs["Scale"].default_value = (45.0, 8.0, 1.0)
    _link(nt, P, mp2.inputs[0])
    n5 = _noise(nt, 1.0, mp2.outputs[0], 2.0)
    col = _mix(nt, _mr(nt, dist, 1.5, 9.0, 0.5, 0.0),
               col, T.ramp3(nt, n5, [(0.3, "#3f9a30"), (0.5, "#808080"), (0.7, "#b8e680")]), "OVERLAY")
    # clover / weed patches
    pn = nt.nodes.new("ShaderNodeTexNoise")
    pn.inputs["Scale"].default_value = 1.3
    _link(nt, P, pn.inputs[0])
    pv = nt.nodes.new("ShaderNodeVectorMath")
    pv.operation = "MULTIPLY_ADD"
    _link(nt, pn.outputs["Color"], pv.inputs[0])
    pv.inputs[1].default_value = (0.35, 0.35, 0.35)
    _link(nt, P, pv.inputs[2])
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 0.55
    _link(nt, pv.outputs[0], vor.inputs[0])
    col = _mix(nt, _mr(nt, vor.outputs["Distance"], 0.2, 0.1, 0.0, 0.5, True), col, "#4a9c37")
    # field lines
    clx = _node(nt, "ShaderNodeClamp", Min=X_L, Max=X_R)
    _link(nt, x, clx.inputs[0])
    dx = _m(nt, "SUBTRACT", x, clx.outputs[0])
    dy = _m(nt, "SUBTRACT", y, CY)
    d = _m(nt, "SQRT", _m(nt, "ADD", _m(nt, "MULTIPLY", dx, dx), _m(nt, "MULTIPLY", dy, dy)))
    inside = _mr(nt, d, 24.3, 24.2)
    lw = 0.05
    m_oval = _band(nt, _m(nt, "SUBTRACT", d, 24.15), lw)
    m_x1 = _m(nt, "MULTIPLY", _band(nt, _m(nt, "SUBTRACT", x, 3.6), lw), inside)
    m_x2 = _m(nt, "MULTIPLY", _band(nt, _m(nt, "ADD", x, 10.0), lw), inside)
    cdx = _m(nt, "SUBTRACT", x, -3.0)
    cdy = _m(nt, "SUBTRACT", y, -14.0)
    dc = _m(nt, "SQRT", _m(nt, "ADD", _m(nt, "MULTIPLY", cdx, cdx), _m(nt, "MULTIPLY", cdy, cdy)))
    m_c = _m(nt, "MULTIPLY", _band(nt, _m(nt, "SUBTRACT", dc, 9.15), lw), inside)
    lm = _m(nt, "MAXIMUM", _m(nt, "MAXIMUM", m_oval, m_x1), _m(nt, "MAXIMUM", m_x2, m_c))
    br = _mr(nt, _noise(nt, 2.5, P, 3.0), 0.3, 0.5, 0.55, 0.95)
    col = _mix(nt, _m(nt, "MULTIPLY", lm, br), col, "#f3efe2")
    return col


def _blade_base(nt):
    u, v = _uv(nt)
    col = _grass_base(nt)  # same painted ground colour under the blade -> no visible "carpet" edge
    col = _scale_col(nt, col, _mr(nt, v, 0.0, 1.0, 0.82, 1.14))
    col = _mix(nt, _mr(nt, v, 0.5, 1.0, 0.0, 0.18), col, "#b2dc70")
    oi = nt.nodes.new("ShaderNodeObjectInfo")
    rnd = oi.outputs["Random"]
    col = _mix(nt, _mr(nt, rnd, 0.6, 1.0, 0.0, 0.15), col, "#b4dc6a")
    col = _mix(nt, _mr(nt, rnd, 0.25, 0.0, 0.0, 0.25), col, "#3a8a3a")
    return col


def _clover_base(nt):
    oi = nt.nodes.new("ShaderNodeObjectInfo")
    return T.ramp3(nt, oi.outputs["Random"], [(0.0, "#2f8a2c"), (0.6, "#43a034"), (1.0, "#6cbf45")])


def _track_base(nt):
    g, sep = T.pos_sep(nt)
    u, v = _uv(nt)
    n = _noise(nt, 1.6, g.outputs["Position"], 5.0, 0.6)
    col = T.ramp3(nt, n, [(0.35, "#ab3e2a"), (0.65, "#c34f34")])
    lane = 0.75
    f = _m(nt, "FRACT", _m(nt, "DIVIDE", v, lane))
    wear = _m(nt, "SUBTRACT", 1.0, _m(nt, "MULTIPLY", _m(nt, "ABSOLUTE", _m(nt, "SUBTRACT", f, 0.5)), 2.0))
    col = _scale_col(nt, col, _mr(nt, wear, 0.3, 1.0, 0.97, 1.05))
    fl = _m(nt, "SUBTRACT", _m(nt, "FRACT", _m(nt, "ADD", _m(nt, "DIVIDE", v, lane), 0.5)), 0.5)
    lm = _band(nt, _m(nt, "MULTIPLY", fl, lane), 0.028, 0.01)
    br = _mr(nt, _noise(nt, 3.0, g.outputs["Position"], 3.0), 0.3, 0.5, 0.6, 0.95)
    return _mix(nt, _m(nt, "MULTIPLY", lm, br), col, "#f1ece0")


def _crowd_base(nt):
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = crowd_atlas()
    tex.interpolation = "Linear"
    uvn = nt.nodes.new("ShaderNodeUVMap")
    uvn.uv_map = "UVMap"
    _link(nt, uvn.outputs[0], tex.inputs[0])
    col = _mix(nt, 0.15, tex.outputs["Color"], "#e4ecf8")
    return col, tex.outputs["Alpha"]


def _boards_base(nt):
    u, v = _uv(nt)
    seg = _m(nt, "FLOOR", _m(nt, "DIVIDE", u, 6.0))
    typ = _m(nt, "FLOOR", _m(nt, "MULTIPLY", _m(nt, "FRACT", _m(nt, "MULTIPLY", seg, 0.5)), 2.0))
    lx = _m(nt, "MULTIPLY", _m(nt, "FRACT", _m(nt, "DIVIDE", u, 6.0)), 6.0)
    circ = _circle(nt, lx, v, 0.9, 0.45, 0.27)
    hole = _circle(nt, lx, v, 0.9, 0.45, 0.13)
    ring = _m(nt, "MULTIPLY", circ, _m(nt, "SUBTRACT", 1.0, _m(nt, "MULTIPLY", hole, 0.0)))
    chev = _rect(nt, lx, v, 0.78, 1.02, 0.3, 0.6)
    ring = _m(nt, "MAXIMUM", _m(nt, "MULTIPLY", ring, _m(nt, "SUBTRACT", 1.0, hole)), _m(nt, "MULTIPLY", chev, hole))
    bar1 = _rect(nt, lx, v, 1.5, 5.2, 0.42, 0.58)
    bar2 = _rect(nt, lx, v, 1.5, 3.9, 0.22, 0.32)
    shape = _m(nt, "MAXIMUM", ring, _m(nt, "MAXIMUM", bar1, bar2))
    blue, white = "#2448b5", "#f2f4fb"
    bg = _mix(nt, typ, blue, white)
    fg = _mix(nt, typ, white, blue)
    col = _mix(nt, shape, bg, fg)
    top = _mr(nt, v, 0.79, 0.8)
    col = _mix(nt, top, col, "#f0bf2c")
    seam = _mr(nt, _m(nt, "FRACT", _m(nt, "DIVIDE", u, 6.0)), 0.006, 0.0)
    return _mix(nt, seam, col, "#1a2a6a")


def _wall_base(nt):
    u, v = _uv(nt)
    lx = _m(nt, "MULTIPLY", _m(nt, "FRACT", _m(nt, "DIVIDE", u, 9.0)), 9.0)
    box = _rect(nt, lx, v, 1.2, 4.2, 0.35, 1.05, 0.015)
    bar = _rect(nt, lx, v, 1.6, 3.8, 0.6, 0.8, 0.015)
    col = _mix(nt, box, "#26398a", "#e9e6dc")
    col = _mix(nt, bar, col, "#2f55b8")
    return col


def _parapet_base(nt):
    u, v = _uv(nt)
    z0 = LOW_Z0 + LOW_RISE * (LOW_N - 1) + 0.49 + 0.4 + UP_RISE * (UP_N - 1)
    h = _m(nt, "DIVIDE", _m(nt, "SUBTRACT", v, z0), 1.7)
    fr = _m(nt, "FRACT", _m(nt, "DIVIDE", u, 3.0))
    px = _m(nt, "SUBTRACT", fr, 0.5)
    panel = _rect(nt, px, h, -0.36, 0.36, 0.12, 0.62, 0.01)
    ex = _m(nt, "DIVIDE", px, 0.36)
    ey = _m(nt, "DIVIDE", _m(nt, "SUBTRACT", h, 0.62), 0.22)
    arch = _mr(nt, _m(nt, "ADD", _m(nt, "MULTIPLY", ex, ex), _m(nt, "MULTIPLY", ey, ey)), 1.05, 0.95)
    arch = _m(nt, "MULTIPLY", arch, _mr(nt, h, 0.61, 0.63))
    m = _m(nt, "MAXIMUM", panel, arch)
    col = _mix(nt, m, "#ece8de", "#cfd3e6")
    stripe = _band(nt, _m(nt, "SUBTRACT", h, 0.93), 0.035, 0.01)
    return _mix(nt, stripe, col, "#2f55b8")


def _banner_base(nt):
    u, v = _uv(nt)
    c = _circle(nt, u, v, 0.5, 0.78, 0.26, 0.012)
    ci = _circle(nt, u, v, 0.5, 0.78, 0.17, 0.012)
    ring = _m(nt, "MULTIPLY", c, _m(nt, "SUBTRACT", 1.0, ci))
    dia = _rect(nt, _m(nt, "ADD", _m(nt, "ABSOLUTE", _m(nt, "SUBTRACT", u, 0.5)),
                       _m(nt, "MULTIPLY", _m(nt, "ABSOLUTE", _m(nt, "SUBTRACT", v, 0.78)), 1.0)), v, -1, 0.11, 0.0, 1.0, 0.01)
    bars = _m(nt, "MAXIMUM", _rect(nt, u, v, 0.18, 0.82, 0.38, 0.43, 0.01), _rect(nt, u, v, 0.28, 0.72, 0.30, 0.33, 0.01))
    shape = _m(nt, "MAXIMUM", _m(nt, "MAXIMUM", ring, dia), bars)
    col = _mix(nt, shape, "#22398f", "#eef0f6")
    edge = _m(nt, "MAXIMUM", _mr(nt, v, 0.06, 0.05), _mr(nt, v, 0.94, 0.95))
    return _mix(nt, edge, col, "#f0bf2c")


def _hang_base(nt):
    u, v = _uv(nt)
    c = _rect(nt, u, v, 0.3, 0.7, 0.45, 0.72, 0.01)
    b = _rect(nt, u, v, 0.0, 1.0, 0.86, 0.92, 0.01)
    b2 = _rect(nt, u, v, 0.2, 0.8, 0.18, 0.26, 0.01)
    return _mix(nt, _m(nt, "MAXIMUM", c, _m(nt, "MAXIMUM", b, b2)), "#2a4bb0", "#f2f0e8")


def _score_base(nt):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sp = nt.nodes.new("ShaderNodeSeparateXYZ")
    _link(nt, tc.outputs["Object"], sp.inputs[0])
    x, z = sp.outputs[0], sp.outputs[2]
    cell = _band(nt, _m(nt, "SUBTRACT", _m(nt, "FRACT", _m(nt, "DIVIDE", x, 0.36)), 0.5), 0.47, 0.004)
    seam = _band(nt, z, 0.008, 0.003)
    top = _mr(nt, z, -0.02, 0.02)
    col = _mix(nt, top, "#18204a", "#212b5e")
    col = _mix(nt, _m(nt, "SUBTRACT", 1.0, cell), col, "#0f1536")
    return _mix(nt, seam, col, "#0c1130")


# ================================================================ materials
def _mats():
    M = {}
    M["grass"] = env_mat("Grass", _grass_base, "#5cb83e", shade="#8f9fd8", thr=0.4, soft=0.03,
                         haze=(25.0, 220.0, 0.5), paint=0.0)
    M["blade"] = env_mat("Blade", _blade_base, "#5cb83e", shade="#8f9fd8", thr=0.4, soft=0.03,
                         haze=(25.0, 220.0, 0.5), normal_up=True, paint=0.0)
    M["clover"] = env_mat("Clover", _clover_base, "#43a034", shade="#8f9fd8", normal_up=True, paint=0.0)
    M["flower"] = env_mat("CloverFlower", "#f4f1e4", shade="#b9b8e0", normal_up=True, paint=0.0)
    M["track"] = env_mat("Track", _track_base, "#b8452f", shade="#a49ad8", thr=0.4, soft=0.03, paint=0.08)
    M["curb"] = env_mat("Curb", "#ebe7dc", shade="#c0bce4")
    M["seat"] = env_mat("Seats", "#2d4fae", shade="#b9b4e4", lift=0.04)
    M["step"] = env_mat("Steps", "#d8d5d0", shade="#c4c0e4", lift=0.04)
    M["wall"] = env_mat("StandWall", _wall_base, "#26398a", shade="#c8c4ea", lift=0.04)
    M["wallup"] = env_mat("UpperWall", "#2a3f95", shade="#c8c4ea", lift=0.06)
    M["cap"] = env_mat("WallCap", "#f0ede4", shade="#cbc7e8", lift=0.04)
    M["parapet"] = env_mat("Parapet", _parapet_base, "#ece8de", shade="#d2cfee", lift=0.06)
    M["concrete"] = env_mat("Concrete", "#e2ddd2", shade="#c4c0e4", lift=0.05)
    M["crowd"] = env_mat("Crowd", _crowd_base, "#9aa0c0", lit=False, haze=(14.0, 170.0, 0.6), lift=0.12, paint=0.0)
    M["boards"] = env_mat("Boards", _boards_base, "#2448b5", shade="#cfcbef", paint=0.05)
    M["rail"] = env_mat("Rail", "#f4f2ec", shade="#c9c6ea", lift=0.03, paint=0.0)
    M["pole"] = env_mat("Pole", "#eef0f4", shade="#c4c3e6", paint=0.0)
    M["banner"] = env_mat("Banner", _banner_base, "#22398f", shade="#cfcbef", lift=0.03, paint=0.06)
    M["hang"] = env_mat("HangBanner", _hang_base, "#2a4bb0", shade="#cfcbef", lift=0.05, paint=0.06)
    for k, c in enumerate(("#3f8f5a", "#e8c040", "#3557c8", "#eef0f6", "#d9473d", "#7fbf4a")):
        M["flag%d" % k] = env_mat("Flag%d" % k, c, shade="#c9c5ec", lift=0.06, paint=0.05)
    M["score"] = env_mat("ScorePanel", _score_base, "#1b2350", shade="#b9b4e4", paint=0.04, haze=None)
    M["sframe"] = env_mat("ScoreFrame", "#2c4fb8", shade="#aaa4dc", paint=0.05, haze=None)
    M["strim"] = env_mat("ScoreTrim", "#d9a93a", shade="#b8a8d8", paint=0.0, haze=None)
    M["sleg"] = env_mat("ScoreLegs", "#283270", shade="#aaa4dc", paint=0.0, haze=None)
    M["stext"] = env_mat("ScoreText", "#f6ecd0", lit=False, paint=0.0, haze=None, emit=1.05)
    return M


# ================================================================ builders
def _ground(M):
    mb = MB()
    s = 220.0
    mb.poly([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [(0, 0), (1, 0), (1, 1), (0, 1)])
    return mb.build("Env_Ground", [M["grass"]])


def _oval_pts(r, n_arc=72):
    """closed oval polyline (back straight -> right arc -> front straight -> left arc)."""
    pts = []
    for x in np.linspace(X_L, X_R, 36, endpoint=False):
        pts.append((x, CY + r))
    for t in np.linspace(math.pi / 2, -math.pi / 2, n_arc, endpoint=False):
        pts.append((X_R + r * math.cos(t), CY + r * math.sin(t)))
    for x in np.linspace(X_R, X_L, 36, endpoint=False):
        pts.append((x, CY - r))
    for t in np.linspace(-math.pi / 2, -3 * math.pi / 2, n_arc, endpoint=False):
        pts.append((X_L + r * math.cos(t), CY + r * math.sin(t)))
    pts.append(pts[0])
    return pts


def _ring(mb, r0, r1, z0, z1, mat, vscale=1.0):
    A, B = _oval_pts(r0), _oval_pts(r1)
    L = 0.0
    for i in range(len(A) - 1):
        seg = math.dist(A[i], A[i + 1])
        mb.poly([(A[i][0], A[i][1], z0), (A[i + 1][0], A[i + 1][1], z0),
                 (B[i + 1][0], B[i + 1][1], z1), (B[i][0], B[i][1], z1)],
                [(L, 0), (L + seg, 0), (L + seg, (r1 - r0) * vscale), (L, (r1 - r0) * vscale)], mat)
        L += seg


def _track(M):
    mb = MB()
    _ring(mb, R_IN, R_OUT, 0.012, 0.012, 0)
    tr = mb.build("Env_Track", [M["track"]], shadow=False)
    mb = MB()
    _ring(mb, R_IN - 0.14, R_IN, 0.06, 0.06, 0)
    _ring(mb, R_IN - 0.14, R_IN - 0.14, 0.0, 0.06, 0)
    _ring(mb, R_OUT, R_OUT + 0.1, 0.03, 0.03, 0)
    cb = mb.build("Env_Curb", [M["curb"]], shadow=True)
    return tr, cb


def _profile():
    """list of (o0, z0, o1, z1, kind, tier, vmode); kinds index the stand material list."""
    P = []
    P.append((WALL_O, 0.0, WALL_O, WALL_H, "wall", 0, "z"))
    P.append((WALL_O, WALL_H, WALL_O + 0.25, WALL_H, "cap", 0, "o"))
    o = WALL_O + 0.25
    P.append((o, WALL_H, o, LOW_Z0, "seat", 0, "z"))
    rows = []
    z = LOW_Z0
    for i in range(LOW_N):
        if i:
            P.append((o, z - LOW_RISE, o, z, "seat", 1, "z"))
        P.append((o, z, o + ROW_D, z, "seat", 1, "o"))
        rows.append((o, z, 1))
        o += ROW_D
        z += LOW_RISE
    z -= LOW_RISE
    zc = z + 0.49
    P.append((o, z, o, zc, "seat", 1, "z"))
    P.append((o, zc, o + 1.2, zc, "concrete", 0, "o"))
    rail_o = o + 0.1
    o += 1.2
    zw = zc + 0.85
    P.append((o, zc, o, zw, "wallup", 0, "z"))
    upwall = (o, zc, zw)
    P.append((o, zw, o + 0.25, zw, "cap", 0, "o"))
    o += 0.25
    z = zw - 0.45
    P.append((o, zw, o, z, "seat", 0, "z"))
    for j in range(UP_N):
        if j:
            P.append((o, z - UP_RISE, o, z, "seat", 2, "z"))
        P.append((o, z, o + ROW_D, z, "seat", 2, "o"))
        rows.append((o, z, 2))
        o += ROW_D
        z += UP_RISE
    z -= UP_RISE
    ztop = z + 1.7
    P.append((o, z, o, ztop, "parapet", 0, "z"))
    P.append((o, ztop, o + 0.35, ztop, "cap", 0, "o"))
    P.append((o + 0.35, ztop, o + 0.35, 0.0, "concrete", 0, "z"))
    info = dict(rows=rows, rail=(rail_o, zc), upwall=upwall, back=o + 0.35, top=ztop, para_o=o)
    return P, info


def _aisles(tier):
    a0 = STAND_A0 + (6.0 if tier == 1 else 0.0)
    return [a for a in np.arange(a0, A_END - 2, 12.0) if a > STAND_A0 + 3]


def _in_aisle(a, tier, half=None):
    half = AISLE_HW if half is None else half
    if tier == 0:
        return False
    for c in _aisles(tier):
        if abs(a - c) < half:
            return True
    return False


def _stands(M):
    P, info = _profile()
    extra = []
    for t in (1, 2):
        for c in _aisles(t):
            extra += [c - AISLE_HW, c + AISLE_HW]
    S = samples(STAND_A0, A_END, 1.0, extra)
    kinds = ["seat", "step", "wall", "cap", "concrete", "wallup", "parapet"]
    mats = [M[k] for k in kinds]
    mb = MB()
    for (o0, z0, o1, z1, kind, tier, vm) in P:
        ki = kinds.index(kind)

        def mf(a, ki=ki, tier=tier):
            return 1 if (ki == 0 and _in_aisle(a, tier)) else ki
        strip(mb, S, o0, z0, o1, z1, mf, vm)
    # end caps (profile polygons)
    poly = [(WALL_O, 0.0)]
    for (o0, z0, o1, z1, kind, tier, vm) in P:
        poly.append((o1, z1))
    for a, flip in ((STAND_A0, False), (A_END, True)):
        pts = []
        for (o, z) in poly:
            (x, y), _ = path(a, o)
            pts.append((x, y, z))
        if flip:
            pts = pts[::-1]
        mb.poly(pts, [(p[0] * 0.1, p[2] * 0.1) for p in pts], kinds.index("concrete"))
    ob = mb.build("Env_Stands", mats, shadow=False)
    return ob, info


def _crowd(M, info):
    rng = random.Random(5)
    mb = MB()
    NV = 8
    for (o, z, tier) in info["rows"]:
        oc = o + ROW_D * 0.4
        zb = z - 0.03
        var = rng.randrange(NV)
        v0 = (1024 - (var + 1) * 128 + 0.5) / 1024.0
        v1 = (1024 - var * 128 - 0.5) / 1024.0
        off = rng.random()
        extra = []
        for c in _aisles(tier):
            extra += [c - AISLE_HW, c + AISLE_HW]
        S = samples(STAND_A0 + 0.3, A_END - 0.3, 1.5, extra)
        for a, b in zip(S[:-1], S[1:]):
            if _in_aisle(0.5 * (a + b), tier):
                continue
            (xa, ya), _ = path(a, oc)
            (xb, yb), _ = path(b, oc)
            ua, ub = u_real(a, oc) / TILE + off, u_real(b, oc) / TILE + off
            mb.poly([(xa, ya, zb), (xb, yb, zb), (xb, yb, zb + CARD_H), (xa, ya, zb + CARD_H)],
                    [(ua, v0), (ub, v0), (ub, v1), (ua, v1)])
    return mb.build("Env_Crowd", [M["crowd"]], shadow=False)


def _rails(M, info):
    """aisle handrails + concourse railing as one curve object."""
    cu = bpy.data.curves.new("Env_Rails", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 0.028
    cu.bevel_resolution = 1
    rows = info["rows"]
    for tier in (1, 2):
        tr = [r for r in rows if r[2] == tier]
        for c in _aisles(tier):
            pts = []
            for (o, z, _t) in tr:
                (x, y), _ = path(c, o + 0.05)
                pts.append((x, y, z + 0.85))
            (x, y), _ = path(c, tr[-1][0] + ROW_D - 0.05)
            pts.append((x, y, tr[-1][1] + 0.85))
            sp = cu.splines.new("POLY")
            sp.points.add(len(pts) - 1)
            for p, q in zip(sp.points, pts):
                p.co = (q[0], q[1], q[2], 1.0)
    ro, zc = info["rail"]
    for h in (0.55, 1.05):
        S = samples(STAND_A0, A_END, 2.0)
        sp = cu.splines.new("POLY")
        sp.points.add(len(S) - 1)
        for p, a in zip(sp.points, S):
            (x, y), _ = path(a, ro)
            p.co = (x, y, zc + h, 1.0)
    ob = bpy.data.objects.new("Env_Rails", cu)
    cu.materials.append(M["rail"])
    _link_obj(ob)
    ob.visible_shadow = False
    # posts
    mb = MB()
    for a in np.arange(STAND_A0 + 0.2, A_END, 3.0):
        (x, y), _ = path(a, ro)
        mb.cyl((x, y, zc), (x, y, zc + 1.05), 0.03, 6)
    posts = mb.build("Env_RailPosts", [M["rail"]], shadow=False)
    return ob, posts


def _boards(M):
    mb = MB()
    o0, o1, h = 0.9, 0.98, 0.9
    S = samples(10.0, A_END, 2.0)
    strip(mb, S, o0, 0.0, o0, h, lambda a: 0, "z")
    strip(mb, S, o0, h, o1, h, lambda a: 1, "o")
    strip(mb, S, o1, h, o1, 0.0, lambda a: 1, "z")
    ob = mb.build("Env_Boards", [M["boards"], M["concrete"]], shadow=True)
    add_outline(ob, thin_ink("#2448b5"), 0.012)
    # low walls on the open left side (no stands)
    mb = MB()
    S = samples(0.0, STAND_A0, 2.0)
    strip(mb, S, WALL_O, 0.0, WALL_O, 1.05, lambda a: 0, "z")
    strip(mb, S, WALL_O, 1.05, WALL_O + 0.3, 1.05, lambda a: 1, "o")
    low = mb.build("Env_LowWalls", [M["concrete"], M["cap"]], shadow=True)
    return ob, low


def _banners(M, info):
    mb = MB()
    poles = MB()
    for a in np.arange(STAND_A0 + 3.0, A_END - 2, 12.0):
        (x, y), (nx, ny) = path(a, 1.3)
        tx, ty = ny, -nx
        w, z0, z1 = 0.36, 0.75, 3.7
        poles.cyl((x - tx * (w + 0.05), y - ty * (w + 0.05), 0), (x - tx * (w + 0.05), y - ty * (w + 0.05), z1 + 0.25), 0.035, 6)
        poles.cyl((x + tx * (w + 0.05), y + ty * (w + 0.05), 0), (x + tx * (w + 0.05), y + ty * (w + 0.05), z1 + 0.25), 0.035, 6)
        poles.cyl((x - tx * (w + 0.05), y - ty * (w + 0.05), z1 + 0.1), (x + tx * (w + 0.05), y + ty * (w + 0.05), z1 + 0.1), 0.025, 6)
        # banner faces the field (-normal); u left->right as seen from the field
        mb.poly([(x - tx * w, y - ty * w, z0), (x + tx * w, y + ty * w, z0), (x + tx * w, y + ty * w, z1), (x - tx * w, y - ty * w, z1)],
                [(1, 0), (0, 0), (0, 1), (1, 1)])
    ban = mb.build("Env_Banners", [M["banner"]], shadow=True)
    pl = poles.build("Env_BannerPoles", [M["pole"]], shadow=True)
    # hanging banners on the upper-tier front wall
    o, zc, zw = info["upwall"]
    mb = MB()
    for k, a in enumerate(np.arange(STAND_A0 + 2.0, A_END - 2, 6.0)):
        (x, y), (nx, ny) = path(a, o - 0.03)
        tx, ty = ny, -nx
        w = 0.42
        mat = k % 2
        mb.poly([(x - tx * w, y - ty * w, zc + 0.12), (x + tx * w, y + ty * w, zc + 0.12),
                 (x + tx * w, y + ty * w, zw - 0.1), (x - tx * w, y - ty * w, zw - 0.1)],
                [(1, 0), (0, 0), (0, 1), (1, 1)], 0)
    hang = mb.build("Env_HangBanners", [M["hang"]], shadow=False)
    return ban, pl, hang


def _flag_mesh(name, w=1.15, h=0.65, nx=12, ny=6):
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    V = [[bm.verts.new((w * i / nx, 0.0, h * j / ny)) for j in range(ny + 1)] for i in range(nx + 1)]
    for i in range(nx):
        for j in range(ny):
            f = bm.faces.new((V[i][j], V[i + 1][j], V[i + 1][j + 1], V[i][j + 1]))
            for l in f.loops:
                l[uvl].uv = (l.vert.co.x / w, l.vert.co.z / h)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def _flags(M, info):
    poles = MB()
    flags = []
    o = info["back"] - 0.17
    ztop = info["top"]
    for k, a in enumerate(np.arange(STAND_A0 + 2.0, A_END - 1, 7.5)):
        (x, y), (nx, ny) = path(a, o)
        poles.cyl((x, y, ztop), (x, y, ztop + 3.0), 0.045, 6)
        me = _flag_mesh("Env_Flag%d" % k)
        ob = bpy.data.objects.new("Env_Flag%d" % k, me)
        me.materials.append(M["flag%d" % (k % 6)])
        _link_obj(ob)
        ob.location = (x, y, ztop + 2.25)
        ob.rotation_euler = (0, 0, math.atan2(ny, nx) - math.pi / 2 + 0.35)
        wv = ob.modifiers.new("Wave", "WAVE")
        wv.use_y = False
        wv.use_normal = True
        wv.height, wv.width, wv.speed, wv.narrowness = 0.07, 0.55, 0.08, 1.2
        wv.start_position_x = 0.0
        wv.time_offset = -k * 5.0
        ob.visible_shadow = False
        flags.append(ob)
    pl = poles.build("Env_FlagPoles", [M["pole"]], shadow=False)
    return flags, pl


def _scoreboard(M, place):
    x, y, rot, sc = place
    root = bpy.data.objects.new("Env_Scoreboard", None)
    _link_obj(root)
    root.location = (x, y, 0.0)
    root.rotation_euler = (0, 0, math.radians(rot))
    root.scale = (sc, sc, sc)
    W, H, Z = 2.9, 0.95, 2.05
    # panel (object-space grid in the material -> local origin at panel center)
    mb = MB()
    mb.box((0, 0, 0), (W / 2, 0.06, H / 2), 0)
    panel = mb.build("Env_ScorePanel", [M["score"]], shadow=True)
    panel.parent = root
    panel.location = (0, 0, Z)
    add_outline(panel, T.ink_for(M["sframe"]), 0.012)
    mb = MB()
    b = 0.09
    mb.box((0, -0.01, Z + H / 2 + b / 2), (W / 2 + b, 0.08, b / 2), 0)
    mb.box((0, -0.01, Z - H / 2 - b / 2), (W / 2 + b, 0.08, b / 2), 0)
    mb.box((-W / 2 - b / 2, -0.01, Z), (b / 2, 0.08, H / 2), 0)
    mb.box((W / 2 + b / 2, -0.01, Z), (b / 2, 0.08, H / 2), 0)
    t = 0.022
    mb.box((0, -0.075, Z + H / 2 - t), (W / 2, 0.01, t / 2), 1)
    mb.box((0, -0.075, Z - H / 2 + t), (W / 2, 0.01, t / 2), 1)
    mb.box((-W / 2 + t, -0.075, Z), (t / 2, 0.01, H / 2), 1)
    mb.box((W / 2 - t, -0.075, Z), (t / 2, 0.01, H / 2), 1)
    frame = mb.build("Env_ScoreFrame", [M["sframe"], M["strim"]], shadow=True)
    frame.parent = root
    add_outline(frame, T.ink_for(M["sframe"]), 0.012)
    mb = MB()
    zl = Z - H / 2 - b
    for sx in (-1, 1):
        top = (sx * (W / 2 - 0.35), 0.0, zl + 0.05)
        for sy in (-1, 1):
            mb.cyl(top, (sx * (W / 2 - 0.05), sy * 0.55, 0.0), 0.045, 8)
            mb.box((sx * (W / 2 - 0.05), sy * 0.55, 0.04), (0.09, 0.07, 0.04), 0)
        mb.cyl((sx * (W / 2 - 0.25), -0.38, 0.45), (sx * (W / 2 - 0.25), 0.38, 0.45), 0.025, 6)
    legs = mb.build("Env_ScoreLegs", [M["sleg"]], shadow=True)
    legs.parent = root
    add_outline(legs, T.ink_for(M["sleg"]), 0.01)
    cu = bpy.data.curves.new("Env_ScoreText", "FONT")
    for fp in ("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",):
        if os.path.exists(fp):
            try:
                cu.font = bpy.data.fonts.load(fp, check_existing=True)
                break
            except Exception:
                pass
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    cu.size = 0.62
    cu.extrude = 0.004
    cu.space_character = 1.15
    txt = bpy.data.objects.new("Env_ScoreText", cu)
    cu.materials.append(M["stext"])
    _link_obj(txt)
    txt.parent = root
    txt.location = (0, -0.075, Z - 0.02)
    txt.rotation_euler = (math.radians(90), 0, 0)
    txt.visible_shadow = False
    _STATE["score"] = dict(text=txt, width=W - 0.25, height=H - 0.2)
    return root, panel, frame, legs, txt


def set_scoreboard(text):
    """Set the scoreboard text (auto-fits the panel). Works on a fresh scene build or a loaded .blend."""
    st = _STATE.get("score")
    txt = st["text"] if st and st["text"].name in bpy.data.objects else bpy.data.objects.get("Env_ScoreText")
    if txt is None:
        raise RuntimeError("build_stadium() first")
    W = st["width"] if st else 2.65
    Hh = st["height"] if st else 0.75
    cu = txt.data
    cu.body = str(text)
    cu.size = 0.62
    bpy.context.view_layer.update()
    dx, dz = max(txt.dimensions.x, 1e-3), max(txt.dimensions.y, 1e-3)
    f = min(1.0, W / dx, Hh / dz)
    cu.size = 0.62 * f
    return txt


# ---------------------------------------------------------------- grass / clover (geometry nodes)
def _blade_obj(M):
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    Hh = 0.16
    lv = [(0.0, 0.012), (0.3, 0.0105), (0.6, 0.0075), (0.85, 0.004), (1.0, 0.0)]
    rows = []
    for h, w in lv:
        y = 0.07 * h * h
        if w > 0:
            rows.append([bm.verts.new((-w, y, h * Hh)), bm.verts.new((w, y, h * Hh))])
        else:
            rows.append([bm.verts.new((0, y, h * Hh))])
    for a, b in zip(rows[:-1], rows[1:]):
        f = bm.faces.new(a + b[::-1]) if len(b) == 2 else bm.faces.new(a + b)
        for l in f.loops:
            l[uvl].uv = (0.5 + l.vert.co.x * 20, l.vert.co.z / Hh)
    me = bpy.data.meshes.new("Env_GrassBlade")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M["blade"])
    ob = bpy.data.objects.new("Env_GrassBlade", me)
    _link_obj(ob)
    ob.location = (0, 0, -60)
    ob.hide_render = ob.hide_viewport = True
    return ob


def _clover_obj(M):
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    for k in range(3):
        a = 2 * math.pi * k / 3 + 0.3
        c = Vector((math.cos(a) * 0.013, math.sin(a) * 0.013, 0.006))
        ring = [bm.verts.new(c + Vector((math.cos(t) * 0.011, math.sin(t) * 0.011, 0.0)))
                for t in np.linspace(0, 2 * math.pi, 9, endpoint=False)]
        bm.faces.new(ring)
    me = bpy.data.meshes.new("Env_Clover")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M["clover"])
    ob = bpy.data.objects.new("Env_Clover", me)
    _link_obj(ob)
    ob.location = (0, 0, -60)
    ob.hide_render = ob.hide_viewport = True
    # tiny white clover flower
    bm = bmesh.new()
    ring = [bm.verts.new((math.cos(t) * 0.009, math.sin(t) * 0.009, 0.035)) for t in np.linspace(0, 2 * math.pi, 8, endpoint=False)]
    bm.faces.new(ring)
    me2 = bpy.data.meshes.new("Env_CloverFlower")
    bm.to_mesh(me2)
    bm.free()
    me2.materials.append(M["flower"])
    fl = bpy.data.objects.new("Env_CloverFlower", me2)
    _link_obj(fl)
    fl.location = (0, 0, -60)
    fl.hide_render = fl.hide_viewport = True
    return ob, fl


def _scatter(name, inst, mat, bounds, density, center, r0, r1, seed=0, tilt=0.3, smin=0.6, smax=1.45,
             zmin=0.6, zmax=1.5, patchy=0.0, ymax=5.85, res=64):
    xmin, xmax, ymin, ymax_b = bounds
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=res, y_segments=res, size=0.5)
    bm.to_mesh(me)
    bm.free()
    me.transform(Matrix.Diagonal(((xmax - xmin), (ymax_b - ymin), 1.0, 1.0)))
    me.transform(Matrix.Translation((0.5 * (xmin + xmax), 0.5 * (ymin + ymax_b), 0.002)))
    me.materials.append(mat)
    area = bpy.data.objects.new(name, me)
    _link_obj(area)
    ng = bpy.data.node_groups.new(name + "_GN", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    pos = N.new("GeometryNodeInputPosition")
    dist = N.new("ShaderNodeVectorMath")
    dist.operation = "DISTANCE"
    dist.inputs[1].default_value = center
    L.new(pos.outputs[0], dist.inputs[0])
    mr = N.new("ShaderNodeMapRange")
    mr.clamp = True
    L.new(dist.outputs["Value"], mr.inputs[0])
    mr.inputs[1].default_value, mr.inputs[2].default_value = r0, r1
    mr.inputs[3].default_value, mr.inputs[4].default_value = 1.0, 0.0
    pw = N.new("ShaderNodeMath")
    pw.operation = "POWER"
    L.new(mr.outputs[0], pw.inputs[0])
    pw.inputs[1].default_value = 3.0
    dens = N.new("ShaderNodeMath")
    dens.operation = "MULTIPLY"
    L.new(pw.outputs[0], dens.inputs[0])
    dens.inputs[1].default_value = density
    sepn = N.new("ShaderNodeSeparateXYZ")
    L.new(pos.outputs[0], sepn.inputs[0])
    yl = N.new("ShaderNodeMath")
    yl.operation = "LESS_THAN"
    L.new(sepn.outputs[1], yl.inputs[0])
    yl.inputs[1].default_value = ymax
    d2 = N.new("ShaderNodeMath")
    d2.operation = "MULTIPLY"
    L.new(dens.outputs[0], d2.inputs[0])
    L.new(yl.outputs[0], d2.inputs[1])
    dsock = d2.outputs[0]
    if patchy:
        nz = N.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 1.2
        nz.inputs["Detail"].default_value = 2.0
        L.new(pos.outputs[0], nz.inputs["Vector"])
        pm = N.new("ShaderNodeMapRange")
        pm.clamp = True
        L.new(nz.outputs[0], pm.inputs[0])
        pm.inputs[1].default_value, pm.inputs[2].default_value = 0.5 + patchy * 0.1, 0.62 + patchy * 0.1
        d3 = N.new("ShaderNodeMath")
        d3.operation = "MULTIPLY"
        L.new(dsock, d3.inputs[0])
        L.new(pm.outputs[0], d3.inputs[1])
        dsock = d3.outputs[0]
    dp = N.new("GeometryNodeDistributePointsOnFaces")
    dp.inputs["Seed"].default_value = seed
    L.new(gi.outputs[0], dp.inputs["Mesh"])
    L.new(dsock, dp.inputs["Density"])
    oi = N.new("GeometryNodeObjectInfo")
    oi.inputs["Object"].default_value = inst
    oi.inputs["As Instance"].default_value = True
    io = N.new("GeometryNodeInstanceOnPoints")
    rr = N.new("FunctionNodeRandomValue")
    rr.data_type = "FLOAT_VECTOR"
    rr.inputs["Min"].default_value = (-tilt, -tilt, 0.0)
    rr.inputs["Max"].default_value = (tilt, tilt, 6.283)
    rr.inputs["Seed"].default_value = seed + 1
    e2r = N.new("FunctionNodeEulerToRotation")
    L.new(rr.outputs[0], e2r.inputs[0])
    rs = N.new("FunctionNodeRandomValue")
    rs.data_type = "FLOAT"
    rs.inputs["Min"].default_value, rs.inputs["Max"].default_value = smin, smax
    rs.inputs["Seed"].default_value = seed + 2
    rz = N.new("FunctionNodeRandomValue")
    rz.data_type = "FLOAT"
    rz.inputs["Min"].default_value, rz.inputs["Max"].default_value = zmin, zmax
    rz.inputs["Seed"].default_value = seed + 3
    zs = N.new("ShaderNodeMath")
    zs.operation = "MULTIPLY"
    L.new(rs.outputs[0], zs.inputs[0])
    L.new(rz.outputs[0], zs.inputs[1])
    cmb = N.new("ShaderNodeCombineXYZ")
    L.new(rs.outputs[0], cmb.inputs[0])
    L.new(rs.outputs[0], cmb.inputs[1])
    L.new(zs.outputs[0], cmb.inputs[2])
    L.new(dp.outputs["Points"], io.inputs["Points"])
    L.new(oi.outputs["Geometry"], io.inputs["Instance"])
    L.new(e2r.outputs[0], io.inputs["Rotation"])
    L.new(cmb.outputs[0], io.inputs["Scale"])
    L.new(io.outputs[0], go.inputs[0])
    mod = area.modifiers.new("Scatter", "NODES")
    mod.node_group = ng
    area.visible_shadow = False
    return area


# ================================================================ v2: pictograms, sparse umbrella crowd, chairs, pillars
PICTO = {"run": 0, "javelin": 1, "reach": 2, "lift": 3, "deadlift": 4, "squat": 5, "trophy": 6, "stopwatch": 7,
         "laurel": 8, "jump": 9, "flex": 10, "hammer": 11}


def _sdf_painter(n):
    Y, X = np.mgrid[0:n, 0:n].astype(np.float32)
    X = (X + 0.5) / n
    Y = (Y + 0.5) / n
    d = np.full((n, n), 9.0, np.float32)

    def cap(a, b, r):
        pax, pay = X - a[0], Y - a[1]
        bax, bay = b[0] - a[0], b[1] - a[1]
        h = np.clip((pax * bax + pay * bay) / max(bax * bax + bay * bay, 1e-9), 0, 1)
        return np.hypot(pax - bax * h, pay - bay * h) - r

    def circ(c, r):
        return np.hypot(X - c[0], Y - c[1]) - r

    def box(x0, x1, y0, y1, rr=0.0):
        cx, cy, hx, hy = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 - rr, (y1 - y0) / 2 - rr
        qx, qy = np.abs(X - cx) - hx, np.abs(Y - cy) - hy
        return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - rr

    def poly(pts):
        P = np.array(pts, np.float32)
        dd = (X - P[0, 0]) ** 2 + (Y - P[0, 1]) ** 2
        s = np.ones_like(X)
        j = len(P) - 1
        for i in range(len(P)):
            ex, ey = P[j, 0] - P[i, 0], P[j, 1] - P[i, 1]
            wx, wy = X - P[i, 0], Y - P[i, 1]
            h = np.clip((wx * ex + wy * ey) / (ex * ex + ey * ey), 0, 1)
            bx, by = wx - ex * h, wy - ey * h
            dd = np.minimum(dd, bx * bx + by * by)
            c1 = Y >= P[i, 1]
            c2 = Y < P[j, 1]
            c3 = ex * wy > ey * wx
            flip = (c1 & c2 & c3) | (~c1 & ~c2 & ~c3)
            s = np.where(flip, -s, s)
            j = i
        return s * np.sqrt(dd)

    return X, Y, cap, circ, box, poly


def _pictogram(name, n=256):
    X, Y, cap, circ, box, poly = _sdf_painter(n)
    D = []

    def line(pts, r):
        for a, b in zip(pts[:-1], pts[1:]):
            D.append(cap(a, b, r))
    if name == "run":
        D.append(circ((0.61, 0.16), 0.085))
        line([(0.56, 0.30), (0.45, 0.55)], 0.068)
        line([(0.56, 0.33), (0.69, 0.45), (0.81, 0.35)], 0.043)
        line([(0.53, 0.33), (0.40, 0.42), (0.29, 0.36)], 0.043)
        line([(0.45, 0.56), (0.63, 0.66), (0.60, 0.89)], 0.052)
        line([(0.44, 0.56), (0.33, 0.72), (0.15, 0.73)], 0.052)
    elif name == "javelin":
        D.append(cap((0.06, 0.66), (0.95, 0.10), 0.017))
        D.append(circ((0.45, 0.21), 0.08))
        line([(0.45, 0.33), (0.50, 0.56)], 0.064)
        line([(0.46, 0.35), (0.60, 0.30), (0.70, 0.29)], 0.04)
        line([(0.45, 0.36), (0.33, 0.33), (0.22, 0.26)], 0.04)
        line([(0.50, 0.57), (0.64, 0.72), (0.73, 0.90)], 0.05)
        line([(0.49, 0.57), (0.38, 0.74), (0.28, 0.90)], 0.05)
    elif name == "reach":
        line([(0.22, 0.08), (0.22, 0.93)], 0.026)
        line([(0.78, 0.08), (0.78, 0.93)], 0.026)
        line([(0.18, 0.11), (0.82, 0.11)], 0.028)
        line([(0.42, 0.13), (0.45, 0.33)], 0.036)
        line([(0.58, 0.13), (0.55, 0.33)], 0.036)
        D.append(circ((0.5, 0.29), 0.072))
        line([(0.5, 0.40), (0.5, 0.63)], 0.068)
        line([(0.49, 0.63), (0.45, 0.89)], 0.046)
        line([(0.51, 0.63), (0.56, 0.89)], 0.046)
    elif name in ("lift", "deadlift", "squat"):
        bz = {"lift": 0.13, "deadlift": 0.72, "squat": 0.33}[name]
        line([(0.09, bz), (0.91, bz)], 0.022)
        for sx in (-1, 1):
            D.append(box(0.5 + sx * 0.39 - 0.035, 0.5 + sx * 0.39 + 0.035, bz - 0.11, bz + 0.11, 0.015))
            D.append(box(0.5 + sx * 0.32 - 0.025, 0.5 + sx * 0.32 + 0.025, bz - 0.075, bz + 0.075, 0.01))
        if name == "lift":
            for sx in (-1, 1):
                line([(0.5 + sx * 0.08, 0.39), (0.5 + sx * 0.17, 0.27), (0.5 + sx * 0.2, bz)], 0.04)
                line([(0.5 + sx * 0.03, 0.62), (0.5 + sx * 0.14, 0.76), (0.5 + sx * 0.18, 0.92)], 0.052)
            D.append(circ((0.5, 0.29), 0.075))
            line([(0.5, 0.40), (0.5, 0.62)], 0.078)
        elif name == "squat":
            D.append(circ((0.5, 0.21), 0.075))
            line([(0.5, 0.34), (0.5, 0.55)], 0.076)
            for sx in (-1, 1):
                line([(0.5 + sx * 0.08, 0.37), (0.5 + sx * 0.17, bz)], 0.04)
                line([(0.5 + sx * 0.03, 0.56), (0.5 + sx * 0.2, 0.66), (0.5 + sx * 0.16, 0.91)], 0.052)
        else:
            D.append(circ((0.63, 0.27), 0.075))
            line([(0.57, 0.38), (0.42, 0.55)], 0.066)
            line([(0.56, 0.40), (0.53, bz)], 0.04)
            line([(0.42, 0.56), (0.48, 0.74), (0.41, 0.92)], 0.047)
            line([(0.43, 0.56), (0.35, 0.74), (0.29, 0.92)], 0.047)
    elif name == "trophy":
        D.append(poly([(0.27, 0.13), (0.73, 0.13), (0.70, 0.36), (0.60, 0.49), (0.40, 0.49), (0.30, 0.36)]))
        for sx in (-1, 1):
            ring = np.abs(circ((0.5 + sx * 0.235, 0.27), 0.085)) - 0.024
            ring = np.maximum(ring, (0.5 - X) * sx * -1 + (0.5 + sx * 0.235 - 0.5) * sx * -1 * 0 - 0.0)
            D.append(np.maximum(np.abs(circ((0.5 + sx * 0.235, 0.27), 0.085)) - 0.024,
                                -(X - 0.5) * sx + 0.18))
        line([(0.5, 0.48), (0.5, 0.68)], 0.035)
        D.append(box(0.36, 0.64, 0.66, 0.77, 0.01))
        D.append(box(0.30, 0.70, 0.77, 0.86, 0.01))
    elif name == "stopwatch":
        D.append(np.abs(circ((0.5, 0.57), 0.29)) - 0.05)
        D.append(box(0.43, 0.57, 0.1, 0.19, 0.015))
        line([(0.5, 0.19), (0.5, 0.27)], 0.032)
        line([(0.5, 0.57), (0.6, 0.42)], 0.03)
        D.append(circ((0.5, 0.57), 0.04))
        line([(0.73, 0.30), (0.79, 0.24)], 0.03)
    elif name == "laurel":
        for sx in (-1, 1):
            for k in range(7):
                a = math.radians(115 + k * 20)
                cx, cy = 0.5 + sx * math.cos(a) * -0.3, 0.52 + math.sin(a) * -0.3
                ta = a + math.pi / 2
                dx, dy = math.cos(ta) * 0.06 * -sx, math.sin(ta) * -0.06
                ox, oy = sx * math.cos(a) * -0.07, math.sin(a) * -0.07
                D.append(cap((cx - dx * 0.5 + ox * 0.3, cy - dy * 0.5 + oy * 0.3),
                             (cx + dx * 0.5 + ox, cy + dy * 0.5 + oy), 0.028))
            D.append(np.maximum(np.abs(circ((0.5, 0.52), 0.3)) - 0.018, -(X - 0.5) * sx - 0.02))
        D.append(np.maximum(np.abs(circ((0.5, 0.52), 0.3)) - 0.018, Y - 0.6))
    elif name == "jump":
        line([(0.08, 0.66), (0.92, 0.66)], 0.022)
        D.append(circ((0.28, 0.48), 0.07))
        line([(0.35, 0.45), (0.50, 0.36), (0.64, 0.42)], 0.064)
        line([(0.64, 0.43), (0.78, 0.52), (0.90, 0.47)], 0.046)
        line([(0.35, 0.48), (0.25, 0.62)], 0.036)
    elif name == "flex":
        D.append(circ((0.5, 0.2), 0.08))
        line([(0.5, 0.32), (0.5, 0.6)], 0.09)
        for sx in (-1, 1):
            line([(0.5 + sx * 0.08, 0.34), (0.5 + sx * 0.26, 0.37), (0.5 + sx * 0.27, 0.18)], 0.048)
            line([(0.5 + sx * 0.04, 0.6), (0.5 + sx * 0.12, 0.92)], 0.055)
    elif name == "hammer":
        D.append(circ((0.42, 0.22), 0.08))
        line([(0.42, 0.34), (0.46, 0.58)], 0.066)
        line([(0.44, 0.36), (0.62, 0.30), (0.74, 0.22)], 0.04)
        line([(0.74, 0.22), (0.86, 0.12)], 0.012)
        D.append(circ((0.88, 0.1), 0.05))
        line([(0.46, 0.59), (0.58, 0.74), (0.62, 0.92)], 0.05)
        line([(0.45, 0.59), (0.34, 0.76), (0.28, 0.92)], 0.05)
    d = np.minimum.reduce(D) if D else np.full((n, n), 9.0, np.float32)
    return np.clip(0.5 - d * n, 0.0, 1.0)


def pictogram_atlas():
    """v2: 4x4 atlas (1024 px) of white athlete pictograms on transparent (see PICTO for the slots)."""
    im = bpy.data.images.get("Env_PictoAtlas")
    if im is not None:
        return im
    n = 256
    img = np.zeros((4 * n, 4 * n, 4), np.float32)
    img[..., :3] = 1.0
    for name, k in PICTO.items():
        r, c = k // 4, k % 4
        img[r * n:(r + 1) * n, c * n:(c + 1) * n, 3] = _pictogram(name, n)
    img = img[::-1].copy()
    im = bpy.data.images.new("Env_PictoAtlas", 4 * n, 4 * n, alpha=True)
    im.alpha_mode = "STRAIGHT"
    im.pixels.foreach_set(img.ravel())
    try:
        im.pack()
    except Exception:
        pass
    return im


def picto_uv(nt, slot_sock, lu, lv):
    """atlas UV of local (lu, lv in 0..1, v up) inside pictogram slot (socket or int)."""
    if isinstance(slot_sock, (int, float)):
        r, c = int(slot_sock) // 4, int(slot_sock) % 4
        ux = _m(nt, "DIVIDE", _m(nt, "ADD", lu, float(c)), 4.0)
        vy = _m(nt, "DIVIDE", _m(nt, "ADD", lv, float(3 - r)), 4.0)
    else:
        r = _m(nt, "FLOOR", _m(nt, "DIVIDE", slot_sock, 4.0))
        c = _m(nt, "SUBTRACT", slot_sock, _m(nt, "MULTIPLY", r, 4.0))
        ux = _m(nt, "DIVIDE", _m(nt, "ADD", lu, c), 4.0)
        vy = _m(nt, "DIVIDE", _m(nt, "ADD", lv, _m(nt, "SUBTRACT", 3.0, r)), 4.0)
    cv = _node(nt, "ShaderNodeCombineXYZ")
    _link(nt, ux, cv.inputs[0])
    _link(nt, vy, cv.inputs[1])
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = pictogram_atlas()
    tex.interpolation = "Linear"
    tex.extension = "CLIP"
    _link(nt, cv.outputs[0], tex.inputs[0])
    return tex.outputs["Alpha"]


RAIN_COATS = [("#2a9d8f", 6), ("#3fae6a", 5), ("#e9c46a", 3), ("#264b7a", 4), ("#f2f0ea", 3), ("#d8473a", 2),
              ("#5fb8d6", 3), ("#7cc850", 2), ("#2f6fd6", 3)]
UMBRELLAS = [("#f2cf3c", 10), ("#e4603c", 4), ("#f0b52e", 2), ("#2fa59a", 1), ("#f4f2ec", 1)]
SPARSE_OCC = [0.0, 0.035, 0.07, 0.11, 0.17, 0.25, 0.36, 0.5]


def crowd_atlas_sparse(seed=41):
    """v2: 8 card variants (same layout as crowd_atlas) with increasing occupancy SPARSE_OCC; people sit in small
    groups, many in raincoats, ~half of the groups under umbrellas (yellow / orange-red), refs 26/29."""
    im = bpy.data.images.get("Env_CrowdAtlasSparse")
    if im is not None:
        return im
    W, H, NV = 4096, 128, 8
    PPM = (W / 96.0) / 0.38
    rng = np.random.default_rng(seed)
    img = np.zeros((H * NV, W, 4), np.float32)
    img[..., :3] = _hx("#2d4fae") * 0.8

    def pick(lst):
        w = np.array([c[1] for c in lst], np.float64)
        return _hx(lst[rng.choice(len(lst), p=w / w.sum())][0])
    skins = [_hx(c) for c in ("#f6d7b8", "#eebf98", "#d69a6c", "#a8714a", "#f3cfae", "#7a4e33")]
    hairs = [_hx(c) for c in ("#2b1d14", "#4a2e1a", "#1a1a22", "#7a4a22", "#d9b25c")]
    lav = np.array([0.80, 0.78, 0.94], np.float32)
    navy = _hx("#1e2350")

    def ink(c):
        return c * 0.5 + navy * 0.5

    def blob(band, cx, cy, rx, ry, col, ang=0.0, clip_top=None, clip_bot=None, shade=0.0, rect=False):
        y_lo, y_hi = band
        R = max(rx, ry) + 2.0
        y0, y1 = int(max(math.floor(cy - R), y_lo)), int(min(math.ceil(cy + R), y_hi))
        if y0 >= y1:
            return
        for off in (-W, 0, W):
            x0, x1 = int(max(math.floor(cx + off - R), 0)), int(min(math.ceil(cx + off + R), W))
            if x0 >= x1:
                continue
            X = np.arange(x0, x1, dtype=np.float32)[None, :] + 0.5 - (cx + off)
            Y = np.arange(y0, y1, dtype=np.float32)[:, None] + 0.5 - cy
            if ang:
                c, s = math.cos(ang), math.sin(ang)
                Xr, Yr = X * c + Y * s, -X * s + Y * c
            else:
                Xr, Yr = X, Y
            if rect:
                a = np.clip(np.minimum(rx - np.abs(Xr), ry - np.abs(Yr)) + 0.5, 0, 1)
            else:
                d = np.sqrt((Xr / rx) ** 2 + (Yr / ry) ** 2)
                a = np.clip((1.0 - d) * min(rx, ry) + 0.5, 0, 1)
            if clip_top is not None:
                a = a * np.clip(clip_top - (Y + cy) + 0.5, 0, 1)
            if clip_bot is not None:
                a = a * np.clip((Y + cy) - clip_bot + 0.5, 0, 1)
            a = a[..., None]
            cc = np.broadcast_to(col, (y1 - y0, x1 - x0, 3))
            if shade:
                f = np.clip(Xr / rx, 0, 1)[..., None] * shade
                cc = cc * (1 - f + f * lav)
            dst = img[y0:y1, x0:x1]
            dst[..., :3] = dst[..., :3] * (1 - a) + cc * a
            dst[..., 3:4] = dst[..., 3:4] * (1 - a) + a

    def person(band, cx, bottom, umb):
        s = rng.uniform(0.9, 1.1)
        stand = rng.random() < 0.18
        head_y = bottom - (0.50 + (0.13 if stand else 0.0) + rng.uniform(-0.03, 0.03)) * PPM * s
        r = 0.08 * PPM * s
        coat = pick(RAIN_COATS) * rng.uniform(0.92, 1.04)
        skin = skins[rng.integers(len(skins))]
        sh_y = head_y + r * 1.05
        rx = 0.19 * PPM * s
        o = 1.1
        if umb is not None:   # umbrella canopy above the head (drawn before the person: the handle hides behind)
            ux = cx + rng.uniform(-0.06, 0.06) * PPM
            cy = head_y - 0.13 * PPM * s
            urx, ury = 0.43 * PPM * s, 0.27 * PPM * s
            blob(band, ux, sh_y + 0.1 * PPM, 0.012 * PPM + 0.6, (sh_y + 0.1 * PPM - cy) / 2 + 2, _hx("#3a3a48"),
                 rect=True)
            blob(band, ux, cy, urx + o, ury + o, ink(umb), clip_top=cy + 1.5)
            blob(band, ux, cy, urx, ury, umb, clip_top=cy, shade=0.45)
            for k in range(4):   # scalloped darker underside
                sx = ux - urx + (k + 0.5) * urx / 2
                blob(band, sx, cy, urx / 4, ury * 0.18, umb * 0.72, clip_bot=cy)
            blob(band, ux, cy - ury - 1.5, 2.0, 2.5, _hx("#3a3a48"))
        ty = sh_y + 0.55 * PPM
        blob(band, cx, ty, rx + o, 0.55 * PPM + o, ink(coat))
        blob(band, cx, ty, rx, 0.55 * PPM, coat, shade=0.55)
        hood = rng.random() < 0.3
        blob(band, cx, head_y, r + o, r * 1.06 + o, ink(skin))
        blob(band, cx, head_y, r, r * 1.06, skin, shade=0.5)
        if hood:
            blob(band, cx, head_y - r * 0.1, r * 1.22, r * 1.15, coat * 0.92, clip_top=head_y - r * 0.35)
        elif rng.random() < 0.9:
            blob(band, cx, head_y - r * 0.12, r * 1.05, r * 0.98, hairs[rng.integers(len(hairs))],
                 clip_top=head_y - r * (0.05 + 0.3 * rng.random()))

    for k in range(NV):
        band = (k * H, (k + 1) * H)
        bottom = (k + 1) * H
        sp = W / 96.0
        occ = SPARSE_OCC[k]
        i = 0
        while i < 96:
            if rng.random() < occ / 2.8:
                n = int(rng.integers(2, 6))
                umb_group = rng.random() < 0.55
                ucol = pick(UMBRELLAS)
                j = 0
                while j < n and i + j < 96:
                    if rng.random() < 0.85:
                        u = None
                        if umb_group and (j % 2 == 0):
                            u = ucol if rng.random() < 0.75 else pick(UMBRELLAS)
                        person(band, (i + j + rng.uniform(-0.15, 0.15)) * sp, bottom, u)
                    j += 1
                i += n + 1
            else:
                i += 1
    img = img[::-1].copy()
    im = bpy.data.images.new("Env_CrowdAtlasSparse", W, H * NV, alpha=True)
    im.alpha_mode = "STRAIGHT"
    im.pixels.foreach_set(img.ravel())
    try:
        im.pack()
    except Exception:
        pass
    return im


def _crowd_sparse_base(nt):
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = crowd_atlas_sparse()
    tex.interpolation = "Linear"
    uvn = nt.nodes.new("ShaderNodeUVMap")
    uvn.uv_map = "UVMap"
    _link(nt, uvn.outputs[0], tex.inputs[0])
    col = _mix(nt, 0.1, tex.outputs["Color"], "#e4ecf8")
    return col, tex.outputs["Alpha"]


def _crowd_rows(M, info, mat, density_fn, seed=5, name="Env_Crowd", depth=0.4, NV=8, step=1.5):
    """crowd cards per seat row; density_fn(row_index, tier) -> variant index (or None to skip the row)."""
    rng = random.Random(seed)
    mb = MB()
    for ri, (o, z, tier) in enumerate(info["rows"]):
        var = density_fn(ri, tier, rng)
        if var is None:
            continue
        oc = o + ROW_D * depth
        zb = z - 0.03
        v0 = (1024 - (var + 1) * 128 + 0.5) / 1024.0
        v1 = (1024 - var * 128 - 0.5) / 1024.0
        off = rng.random()
        extra = []
        for c in _aisles(tier):
            extra += [c - AISLE_HW, c + AISLE_HW]
        S = samples(STAND_A0 + 0.3, A_END - 0.3, step, extra)
        for a, b in zip(S[:-1], S[1:]):
            if _in_aisle(0.5 * (a + b), tier):
                continue
            (xa, ya), _ = path(a, oc)
            (xb, yb), _ = path(b, oc)
            ua, ub = u_real(a, oc) / TILE + off, u_real(b, oc) / TILE + off
            mb.poly([(xa, ya, zb), (xb, yb, zb), (xb, yb, zb + CARD_H), (xa, ya, zb + CARD_H)],
                    [(ua, v0), (ub, v0), (ub, v1), (ua, v1)])
    if not mb.f:
        return None
    return mb.build(name, [mat], shadow=False)


CHAIR_W = 0.5


def _chair_base(nt):
    u, v = _uv(nt)
    row = _m(nt, "FLOOR", v)
    lv = _m(nt, "FRACT", v)
    cid = _m(nt, "FLOOR", u)
    fx = _m(nt, "FRACT", u)
    dx = _m(nt, "DIVIDE", _m(nt, "ABSOLUTE", _m(nt, "SUBTRACT", fx, 0.5)), 0.41)
    dy = _m(nt, "DIVIDE", _m(nt, "MAXIMUM", _m(nt, "SUBTRACT", lv, 0.45), 0.0), 0.47)
    se = _m(nt, "ADD", _m(nt, "POWER", dx, 4.0), _m(nt, "POWER", dy, 4.0))
    inner = _m(nt, "MULTIPLY", _mr(nt, se, 1.0, 0.9), _mr(nt, lv, 0.02, 0.05))
    dxo = _m(nt, "DIVIDE", _m(nt, "ABSOLUTE", _m(nt, "SUBTRACT", fx, 0.5)), 0.47)
    dyo = _m(nt, "DIVIDE", _m(nt, "MAXIMUM", _m(nt, "SUBTRACT", lv, 0.45), 0.0), 0.53)
    seo = _m(nt, "ADD", _m(nt, "POWER", dxo, 4.0), _m(nt, "POWER", dyo, 4.0))
    outer = _mr(nt, seo, 1.0, 0.9)
    # white seat pattern: diagonal bands + some random section blocks (ref 29)
    band = _m(nt, "FRACT", _m(nt, "DIVIDE", _m(nt, "ADD", _m(nt, "MULTIPLY", cid, 0.5), row), 23.0))
    white = _mr(nt, band, 0.17, 0.16)
    wn = nt.nodes.new("ShaderNodeTexWhiteNoise")
    wn.noise_dimensions = "2D"
    cv = _node(nt, "ShaderNodeCombineXYZ")
    _link(nt, _m(nt, "FLOOR", _m(nt, "DIVIDE", cid, 9.0)), cv.inputs[0])
    _link(nt, _m(nt, "FLOOR", _m(nt, "DIVIDE", row, 3.0)), cv.inputs[1])
    _link(nt, cv.outputs[0], wn.inputs["Vector"])
    white = _m(nt, "MAXIMUM", white, _mr(nt, wn.outputs["Value"], 0.9, 0.91))
    base = _mix(nt, white, "#3358b9", "#e9e6de")
    hi = _mix(nt, white, "#6189dc", "#ffffff")
    lo = _mix(nt, white, "#24438f", "#c3c2d4")
    col = _mix(nt, _mr(nt, lv, 0.62, 0.7), base, hi)
    col = _mix(nt, _mr(nt, lv, 0.3, 0.12), col, lo)
    col = _mix(nt, _mr(nt, fx, 0.14, 0.1), col, hi)
    col = _mix(nt, _m(nt, "SUBTRACT", 1.0, inner), "#1c2a63", col)
    return col, outer


def _chairs(M, info, seat_h=0.44):
    mb = MB()
    for ri, (o, z, tier) in enumerate(info["rows"]):
        oc = o + ROW_D * 0.8
        extra = []
        for c in _aisles(tier):
            extra += [c - AISLE_HW, c + AISLE_HW]
        S = samples(STAND_A0 + 0.2, A_END - 0.2, 1.5, extra)
        for a, b in zip(S[:-1], S[1:]):
            if _in_aisle(0.5 * (a + b), tier):
                continue
            (xa, ya), _ = path(a, oc)
            (xb, yb), _ = path(b, oc)
            ua, ub = u_real(a, oc) / CHAIR_W, u_real(b, oc) / CHAIR_W
            mb.poly([(xa, ya, z), (xb, yb, z), (xb, yb, z + seat_h), (xa, ya, z + seat_h)],
                    [(ua, ri), (ub, ri), (ub, ri + 1), (ua, ri + 1)])
    return mb.build("Env_Chairs", [M["chairs"]], shadow=False)


PILLAR_STYLES = [  # (background, pictogram, band)
    ("#f2f0ea", "#2a4bb0", "#2a4bb0"), ("#27449f", "#f4f2ec", "#f4f2ec"), ("#e9b934", "#3a2f1c", "#3a2f1c"),
    ("#3f8f5a", "#f4f2ec", "#f4f2ec")]


def _pillar_base_fn(style):
    bgc, fgc, bdc = PILLAR_STYLES[style]

    def base(nt):
        u, v = _uv(nt)
        slot = _m(nt, "FLOOR", u)
        lu = _m(nt, "FRACT", u)
        lv = _m(nt, "DIVIDE", _m(nt, "SUBTRACT", v, 0.6), 0.3)
        lu2 = _m(nt, "ADD", _m(nt, "MULTIPLY", _m(nt, "SUBTRACT", lu, 0.5), 1.25), 0.5)
        inside = _m(nt, "MULTIPLY", _mr(nt, lv, -0.01, 0.01), _mr(nt, lv, 1.01, 0.99))
        ic = _m(nt, "MULTIPLY", picto_uv(nt, slot, lu2, lv), inside)
        col = _mix(nt, ic, bgc, fgc)
        b1 = _rect(nt, lu, v, 0.1, 0.9, 0.42, 0.47, 0.004)
        b2 = _rect(nt, lu, v, 0.1, 0.9, 0.36, 0.38, 0.004)
        col = _mix(nt, _m(nt, "MAXIMUM", b1, b2), col, bdc)
        hem = _m(nt, "MAXIMUM", _mr(nt, v, 0.035, 0.03), _mr(nt, v, 0.965, 0.97))
        return _mix(nt, hem, col, _mix(nt, 0.35, bgc, "#1c2050"))
    return base


def _pillars(M, info, styles=None, icons=("javelin", "run", "reach", "lift", "jump", "hammer"), height=(1.5, 6.6),
             width=1.25, o=1.22):
    """tall banner pillars at the lower-tier aisles: twin poles, crossbar, a long banner with a pictogram."""
    styles = styles if styles is not None else [0, 1, 2, 3]
    mbs = [MB() for _ in PILLAR_STYLES]
    poles = MB()
    z0, z1 = height
    for k, a in enumerate(_aisles(1)):
        (x, y), (nx, ny) = path(a, o)
        tx, ty = ny, -nx
        w = width / 2
        for s in (-1, 1):
            px, py = x + s * tx * (w + 0.06), y + s * ty * (w + 0.06)
            poles.cyl((px, py, 0.0), (px, py, z1 + 0.5), 0.045, 8)
        poles.cyl((x - tx * (w + 0.12), y - ty * (w + 0.12), z1 + 0.12), (x + tx * (w + 0.12), y + ty * (w + 0.12), z1 + 0.12), 0.035, 6)
        st = styles[k % len(styles)]
        slot = PICTO[icons[k % len(icons)]]
        mbs[st].poly([(x - tx * w, y - ty * w, z0), (x + tx * w, y + ty * w, z0),
                      (x + tx * w, y + ty * w, z1), (x - tx * w, y - ty * w, z1)],
                     [(slot + 1, 0), (slot, 0), (slot, 1), (slot + 1, 1)])
    out = []
    for st, mb in enumerate(mbs):
        if mb.f:
            ob = mb.build("Env_Pillar%d" % st, [M["pillar%d" % st]], shadow=True)
            add_outline(ob, thin_ink(PILLAR_STYLES[st][0], 0.35), 0.015)
            out.append(ob)
    pl = poles.build("Env_PillarPoles", [M["pole"]], shadow=True)
    add_outline(pl, thin_ink("#eef0f4", 0.35), 0.012)
    return out, pl


def _crowd_carpet_base(nt):
    """packed crowd seen from above: per-person cells of shirt colours with skin/hair head dots (seat surfaces)."""
    g, sep = T.pos_sep(nt)
    P = g.outputs["Position"]
    v1 = nt.nodes.new("ShaderNodeTexVoronoi")
    v1.inputs["Scale"].default_value = 3.7
    _link(nt, P, v1.inputs["Vector"])
    sc = nt.nodes.new("ShaderNodeSeparateColor")
    _link(nt, v1.outputs["Color"], sc.inputs[0])
    r = nt.nodes.new("ShaderNodeValToRGB")
    cr = r.color_ramp
    cr.interpolation = "CONSTANT"
    cols = ["#f4f2ec", "#e2483d", "#2f6fd6", "#f4c430", "#3fae5a", "#f08a2c", "#5aa0e8", "#f48fb1", "#20b2a0",
            "#2b3a6b", "#ffffff", "#d8343a"]
    while len(cr.elements) < len(cols):
        cr.elements.new(0.5)
    for k, el in enumerate(cr.elements):
        el.position = k / len(cols)
        el.color = lin(cols[k])
    _link(nt, sc.outputs[0], r.inputs[0])
    col = r.outputs[0]
    col = _mix(nt, _mr(nt, v1.outputs["Distance"], 0.25, 0.42), col, "#3a3f6a")
    v2 = nt.nodes.new("ShaderNodeTexVoronoi")
    v2.inputs["Scale"].default_value = 3.7
    off = nt.nodes.new("ShaderNodeVectorMath")
    off.operation = "ADD"
    _link(nt, P, off.inputs[0])
    off.inputs[1].default_value = (0.05, 0.09, 0.0)
    _link(nt, off.outputs[0], v2.inputs["Vector"])
    s2 = nt.nodes.new("ShaderNodeSeparateColor")
    _link(nt, v2.outputs["Color"], s2.inputs[0])
    head = _mr(nt, v2.outputs["Distance"], 0.2, 0.16)
    hc = T.ramp3(nt, s2.outputs[1], [(0.0, "#2b1d14"), (0.45, "#4a2e1a"), (0.55, "#eebf98"), (1.0, "#d69a6c")])
    return _mix(nt, head, col, hc)


# ================================================================ main entry
VARIANTS = {
    "sunny": dict(),
    "overcast": dict(crowd="sparse", chairs=True, pillars=True, aisle_width=1.5, crowd_density=1.5),
    "aerial": dict(crowd_fill=True, crowd_carpet=True),
}


def build_stadium(detail=1.0, scoreboard=(-5.0, 3.5, 25.0, 1.0), grass_center=(0.0, -1.0, 0.0),
                  grass_radius=(2.0, 9.0), variant=None, crowd=None, chairs=None, pillars=None, aisle_width=None,
                  crowd_density=None, crowd_fill=None, seed=5, crowd_carpet=None):
    """Build the stadium into the current scene. detail scales 3D grass/clover density.
    scoreboard=(x, y, rot_z_deg, scale) or None.  Returns dict of named parts.
    v2 (all optional, defaults = old behaviour):
      variant: None/'sunny' | 'overcast' (empty blue chairs, sparse umbrella crowd, tall banner pillars, wide white
               stairs; refs 26/29) | 'aerial' (denser crowd for high wides; ref 10). Explicit kwargs override it.
      crowd: 'dense' (default) | 'sparse' | None/'none';  crowd_density: 0..1 scales the sparse crowd (front rows
      fill first);  chairs: draw individual seat backs;  pillars: tall banner pillars at the aisles;
      aisle_width: stair aisle width in m (default 0.8);  crowd_fill: second card set per row (no gaps from above)."""
    global AISLE_HW
    cfg = dict(VARIANTS.get(variant or "sunny", {}))
    for k, v in (("crowd", crowd), ("chairs", chairs), ("pillars", pillars), ("aisle_width", aisle_width),
                 ("crowd_density", crowd_density), ("crowd_fill", crowd_fill), ("crowd_carpet", crowd_carpet)):
        if v is not None:
            cfg[k] = v
    old_hw = AISLE_HW
    if cfg.get("aisle_width"):
        AISLE_HW = float(cfg["aisle_width"]) / 2.0
    _STATE.clear()
    M = _mats()
    if cfg.get("crowd_carpet"):   # seat surfaces painted as a packed crowd seen from above (aerial wides)
        M["seat"] = env_mat("SeatsCrowd", _crowd_carpet_base, "#9a7f80", shade="#c4c0e4", lift=0.06, paint=0.0)
    parts = {"materials": M, "collection": _coll()}
    parts["ground"] = _ground(M)
    parts["track"], parts["curb"] = _track(M)
    parts["stands"], info = _stands(M)
    cmode = cfg.get("crowd", "dense")
    if cmode == "dense":
        parts["crowd"] = _crowd(M, info)
        if cfg.get("crowd_fill"):
            parts["crowd_fill"] = _crowd_rows(M, info, M["crowd"], lambda ri, t, r: r.randrange(8), seed=seed + 7,
                                              name="Env_CrowdFill", depth=0.05)
    elif cmode == "sparse":
        M["crowd_sparse"] = env_mat("CrowdSparse", _crowd_sparse_base, "#9aa0c0", lit=False,
                                    haze=(14.0, 170.0, 0.6), lift=0.08, paint=0.0)
        dens = float(cfg.get("crowd_density", 1.0))
        nlow = sum(1 for r in info["rows"] if r[2] == 1)

        def dfn(ri, tier, rng):
            k = ri if tier == 1 else ri - nlow + 3
            p = dens * max(0.0, 1.0 - k / (9.0 if tier == 1 else 7.0)) * rng.uniform(0.6, 1.25)
            var = int(round(p * 7))
            return min(max(var, 0), 7) if var > 0 else None
        parts["crowd"] = _crowd_rows(M, info, M["crowd_sparse"], dfn, seed=seed, name="Env_Crowd")
    else:
        parts["crowd"] = None
    if cfg.get("chairs"):
        M["chairs"] = env_mat("Chairs", _chair_base, "#3358b9", shade="#b9b4e4", lift=0.04, paint=0.04)
        parts["chairs"] = _chairs(M, info)
    parts["rails"], parts["rail_posts"] = _rails(M, info)
    parts["boards"], parts["low_walls"] = _boards(M)
    parts["banners"], parts["banner_poles"], parts["hang_banners"] = _banners(M, info)
    parts["flags"], parts["flag_poles"] = _flags(M, info)
    if cfg.get("pillars"):
        for st in range(len(PILLAR_STYLES)):
            M["pillar%d" % st] = env_mat("Pillar%d" % st, _pillar_base_fn(st), PILLAR_STYLES[st][0],
                                         shade="#cfcbef", lift=0.03, paint=0.05)
        parts["pillars"], parts["pillar_poles"] = _pillars(M, info)
    AISLE_HW = old_hw
    if scoreboard:
        sb = _scoreboard(M, scoreboard)
        parts["scoreboard"], parts["scoreboard_text"] = sb[0], sb[4]
        set_scoreboard("DAY 1")
    if detail > 0:
        blade = _blade_obj(M)
        clover, flower = _clover_obj(M)
        cx, cy = grass_center[0], grass_center[1]
        r0, r1 = grass_radius
        b = (cx - r1, cx + r1, cy - r1, min(cy + r1, 5.9))
        parts["grass"] = _scatter("Env_Grass", blade, M["blade"], b, 900.0 * detail, grass_center, r0, r1,
                                  seed=3, res=72)
        parts["clover"] = _scatter("Env_CloverPatch", clover, M["clover"], b, 160.0 * detail, grass_center,
                                   r0, r1 * 0.8, seed=11, tilt=0.15, smin=0.7, smax=1.5, zmin=1.0, zmax=1.0, patchy=1.0)
        parts["flowers"] = _scatter("Env_Flowers", flower, M["flower"], b, 6.0 * detail, grass_center,
                                    r0, r1 * 0.7, seed=17, tilt=0.1, smin=0.7, smax=1.3, zmin=0.6, zmax=1.4, patchy=1.0)
    parts["info"] = info
    return parts

