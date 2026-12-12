# props.py - gym props for the Training Day cartoon (owned by the RIVAL + PROPS agent).
# build_barbell / build_cuff / build_dumbbell / build_kettlebell -> root empty (Prop_*). Rigid props:
# every part is parented to the root empty; animate the root. No scene reset, no lights/camera/world.
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix
import toonlib as T
import rival_geo as G

OL = 0.0042
_M = {}


def _coll():
    c = bpy.data.collections.get("Props")
    if c is None:
        c = G.new_coll("Props")
    return c


# ---------------------------------------------------------------- materials
def _plate_base(color, chip="#7b7f99", rust="#93503c", rings=(), ring_col="#1c1b2b", axis=0):
    def base(nt):
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Object"], sep.inputs[0])
        col = nt.nodes.new("ShaderNodeRGB")
        col.outputs[0].default_value = T.lin(color)
        cur = col.outputs[0]
        # painted chips (big soft noise, hard threshold)
        n1 = T.noise(nt, 9.0, tc.outputs["Object"], detail=4.0)
        r1 = nt.nodes.new("ShaderNodeValToRGB")
        r1.color_ramp.interpolation = "CONSTANT"
        r1.color_ramp.elements[0].color = (0, 0, 0, 1)
        r1.color_ramp.elements[1].position = 0.70
        r1.color_ramp.elements[1].color = (1, 1, 1, 1)
        nt.links.new(n1.outputs["Fac"], r1.inputs[0])
        m1 = T.mix_rgba(nt)
        nt.links.new(r1.outputs[0], m1.inputs[0])
        nt.links.new(cur, m1.inputs[6])
        m1.inputs[7].default_value = T.lin(chip)
        cur = m1.outputs[2]
        # rust specks
        n2 = T.noise(nt, 60.0, tc.outputs["Object"], detail=2.0)
        r2 = nt.nodes.new("ShaderNodeValToRGB")
        r2.color_ramp.interpolation = "CONSTANT"
        r2.color_ramp.elements[0].color = (0, 0, 0, 1)
        r2.color_ramp.elements[1].position = 0.74
        r2.color_ramp.elements[1].color = (1, 1, 1, 1)
        nt.links.new(n2.outputs["Fac"], r2.inputs[0])
        m2 = T.mix_rgba(nt)
        nt.links.new(r2.outputs[0], m2.inputs[0])
        nt.links.new(cur, m2.inputs[6])
        m2.inputs[7].default_value = T.lin(rust)
        cur = m2.outputs[2]
        if rings:
            # concentric ink rings around the local X axis (radius = |yz|)
            a, b = ("Y", "Z") if axis == 0 else ("X", "Y")
            ya = T.math_node(nt, "MULTIPLY", sep.outputs[a], sep.outputs[a])
            zb = T.math_node(nt, "MULTIPLY", sep.outputs[b], sep.outputs[b])
            rr = T.math_node(nt, "SQRT", T.math_node(nt, "ADD", ya.outputs[0], zb.outputs[0]).outputs[0])
            acc = None
            for rad, w in rings:
                d = T.math_node(nt, "ABSOLUTE", T.math_node(nt, "SUBTRACT", rr.outputs[0], rad).outputs[0])
                lt = T.math_node(nt, "LESS_THAN", d.outputs[0], w)
                acc = lt if acc is None else T.math_node(nt, "MAXIMUM", acc.outputs[0], lt.outputs[0])
            m3 = T.mix_rgba(nt)
            nt.links.new(acc.outputs[0], m3.inputs[0])
            nt.links.new(cur, m3.inputs[6])
            m3.inputs[7].default_value = T.lin(ring_col)
            cur = m3.outputs[2]
        return cur
    return base


# ---------------------------------------------------------------- numpy-painted textures (sRGB pixels, packed)
def _hexrgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])


def _vnoise(n, cells, rng):
    g = rng.random((cells + 1, cells + 1))
    t = np.linspace(0, cells, n, endpoint=False)
    i = t.astype(int)
    f = t - i
    f = f * f * (3 - 2 * f)
    a = g[i][:, i] * (1 - f)[None, :] + g[i][:, i + 1] * f[None, :]
    b = g[i + 1][:, i] * (1 - f)[None, :] + g[i + 1][:, i + 1] * f[None, :]
    return a * (1 - f)[:, None] + b * f[:, None]


def _to_image(name, rgb):
    h, w = rgb.shape[:2]
    old = bpy.data.images.get(name)
    if old is not None:
        bpy.data.images.remove(old)
    img = bpy.data.images.new(name, w, h, alpha=False)
    px = np.ones((h, w, 4), dtype=np.float32)
    px[:, :, :3] = np.clip(rgb, 0, 1)
    img.pixels.foreach_set(px.ravel())
    img.update()
    try:
        img.pack()
    except Exception:
        pass
    return img


def _stroke(img, p0, p1, col, width=1, alpha=1.0):
    n = img.shape[0]
    L = int(max(abs(p1[0] - p0[0]), abs(p1[1] - p0[1]))) + 2
    t = np.linspace(0, 1, L)
    xs = (p0[0] + (p1[0] - p0[0]) * t).astype(int)
    ys = (p0[1] + (p1[1] - p0[1]) * t).astype(int)
    for dx in range(-(width // 2), width - width // 2):
        for dy in range(-(width // 2), width - width // 2):
            xi, yi = np.clip(xs + dx, 0, n - 1), np.clip(ys + dy, 0, n - 1)
            img[yi, xi] = img[yi, xi] * (1 - alpha) + col * alpha


def _plate_image(R=0.225, n=1024, seed=7):
    """charcoal painted iron: mottling, machined rings, chips, scratches, rust specks, ink dots (ref 01)."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:n, 0:n]
    u = (xx + 0.5) / n * 2 - 1
    v = (yy + 0.5) / n * 2 - 1
    r = np.hypot(u, v)
    ang = np.arctan2(v, u)
    base = _hexrgb("#3b3d53")
    img = np.ones((n, n, 3)) * base
    mot = _vnoise(n, 12, rng) * 0.6 + _vnoise(n, 40, rng) * 0.4
    img *= (0.90 + 0.18 * mot)[:, :, None]
    # faint machined arcs (lighter) on the recessed face
    for _ in range(26):
        rr = rng.uniform(0.38, 0.72)
        a0 = rng.uniform(-np.pi, np.pi)
        span = rng.uniform(0.3, 1.4)
        da = (ang - a0 + np.pi) % (2 * np.pi) - np.pi
        m = (np.abs(r - rr) < 0.0028) & (np.abs(da) < span / 2)
        img[m] = img[m] * 0.6 + _hexrgb("#6a6e8a") * 0.4
    # ink rings (hub edge, inner rim, outer rim)
    for rr, w in ((0.072 / R, 0.006), (0.168 / R, 0.006), (0.186 / R, 0.007), (0.30 / 0.225 * 0.2, 0.003)):
        img[np.abs(r - rr) < w] = _hexrgb("#1b1a2a")
    # chipped paint (lighter blotches), more of them toward the rim
    chip = _vnoise(n, 26, rng) * 0.65 + _vnoise(n, 70, rng) * 0.35
    thr = 0.775 - 0.06 * np.clip((r - 0.55) / 0.45, 0, 1)
    cm = (chip > thr) & (r < 0.99)
    img[cm] = _hexrgb("#666a85") * 0.8 + img[cm] * 0.2
    edge = (chip > thr - 0.012) & (chip <= thr) & (r < 0.99)
    img[edge] = _hexrgb("#24233a")
    # scratches: short light strokes, mostly tangential
    for _ in range(70):
        rr = rng.uniform(0.35, 0.95)
        a = rng.uniform(-np.pi, np.pi)
        c = np.array([np.cos(a), np.sin(a)]) * rr
        tdir = np.array([-np.sin(a), np.cos(a)]) * rng.choice([1, -1])
        tdir = tdir + rng.normal(0, 0.35, 2)
        tdir /= np.linalg.norm(tdir)
        L = rng.uniform(0.03, 0.12)
        p0 = (c + 1) / 2 * n
        p1 = (c + tdir * L + 1) / 2 * n
        _stroke(img, p0, p1, _hexrgb("#a7abc4"), width=2 if rng.random() < 0.3 else 1, alpha=0.85)
    # rust specks (small clusters)
    for _ in range(40):
        c = rng.uniform(-0.95, 0.95, 2)
        if np.hypot(*c) > 0.97 or np.hypot(*c) < 0.33:
            continue
        for _k in range(rng.integers(3, 12)):
            p = c + rng.normal(0, 0.018, 2)
            rad = rng.uniform(0.003, 0.009)
            m = (u - p[0]) ** 2 + (v - p[1]) ** 2 < rad * rad
            img[m] = _hexrgb("#9b4e34") if rng.random() < 0.8 else _hexrgb("#c36a3e")
    # tiny dark pits
    for _ in range(140):
        p = rng.uniform(-0.95, 0.95, 2)
        rad = rng.uniform(0.003, 0.006)
        m = (u - p[0]) ** 2 + (v - p[1]) ** 2 < rad * rad
        img[m] = _hexrgb("#1c1b2b")
    return _to_image("Prop_PlatePaint", img)


def _bar_image(n=1024, h=128, seed=3):
    """brushed steel: streaks along the bar (u), a few dark scuffs"""
    rng = np.random.default_rng(seed)
    base = _hexrgb("#c6c9d8")
    rows = 1.0 + 0.07 * (rng.random(h) - 0.5) + 0.05 * np.sin(np.linspace(0, 9, h))
    img = np.ones((h, n, 3)) * base * rows[:, None, None]
    st = _vnoise(n, 60, rng)[:h] * 0.06
    img *= (0.97 + st)[:, :, None]
    for _ in range(30):
        y = rng.integers(0, h)
        x0 = rng.integers(0, n - 60)
        img[y, x0:x0 + rng.integers(20, 120)] *= 0.78
    return _to_image("Prop_BarBrushed", img)


def _img_base(img, mode, R=0.225, length=1.4, top_streak=False):
    def base(nt):
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Object"], sep.inputs[0])
        comb = nt.nodes.new("ShaderNodeCombineXYZ")
        if mode == "plate":
            uu = T.math_node(nt, "MULTIPLY_ADD", sep.outputs["Y"], 0.5 / R)
            uu.inputs[2].default_value = 0.5
            vv = T.math_node(nt, "MULTIPLY_ADD", sep.outputs["Z"], 0.5 / R)
            vv.inputs[2].default_value = 0.5
        else:
            uu = T.math_node(nt, "MULTIPLY_ADD", sep.outputs["X"], 1.0 / length)
            uu.inputs[2].default_value = 0.5
            at = nt.nodes.new("ShaderNodeMath")
            at.operation = "ARCTAN2"
            nt.links.new(sep.outputs["Z"], at.inputs[0])
            nt.links.new(sep.outputs["Y"], at.inputs[1])
            vv = T.math_node(nt, "MULTIPLY_ADD", at.outputs[0], 0.5 / math.pi)
            vv.inputs[2].default_value = 0.5
        nt.links.new(uu.outputs[0], comb.inputs[0])
        nt.links.new(vv.outputs[0], comb.inputs[1])
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        tex.interpolation = "Linear"
        tex.extension = "EXTEND"
        nt.links.new(comb.outputs[0], tex.inputs["Vector"])
        cur = tex.outputs["Color"]
        if top_streak:
            # hard white highlight streak along the top of the bar
            g = nt.nodes.new("ShaderNodeNewGeometry")
            sp = nt.nodes.new("ShaderNodeSeparateXYZ")
            nt.links.new(g.outputs["Normal"], sp.inputs[0])
            dz = T.math_node(nt, "GREATER_THAN", sp.outputs["Z"], 0.86)
            m = T.mix_rgba(nt)
            nt.links.new(dz.outputs[0], m.inputs[0])
            nt.links.new(cur, m.inputs[6])
            m.inputs[7].default_value = (1, 1, 1, 1)
            cur = m.outputs[2]
        return cur
    return base

def _knurl_base(nt):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    ang = nt.nodes.new("ShaderNodeMath")
    ang.operation = "ARCTAN2"
    nt.links.new(sep.outputs["Z"], ang.inputs[0])
    nt.links.new(sep.outputs["Y"], ang.inputs[1])
    a = T.math_node(nt, "MULTIPLY", ang.outputs[0], 0.06 / math.pi * 6)
    x = T.math_node(nt, "MULTIPLY", sep.outputs["X"], 1.0)
    acc = None
    for sgn in (1, -1):
        s = T.math_node(nt, "ADD", x.outputs[0], T.math_node(nt, "MULTIPLY", a.outputs[0], float(sgn)).outputs[0])
        f = T.math_node(nt, "FRACT", T.math_node(nt, "MULTIPLY", s.outputs[0], 110.0).outputs[0])
        lt = T.math_node(nt, "LESS_THAN", f.outputs[0], 0.22)
        acc = lt if acc is None else T.math_node(nt, "MAXIMUM", acc.outputs[0], lt.outputs[0])
    m = T.mix_rgba(nt)
    nt.links.new(acc.outputs[0], m.inputs[0])
    m.inputs[6].default_value = T.lin("#aeb1c3")
    m.inputs[7].default_value = T.lin("#6d6f86")
    g = nt.nodes.new("ShaderNodeNewGeometry")
    sp = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(g.outputs["Normal"], sp.inputs[0])
    dz = T.math_node(nt, "GREATER_THAN", sp.outputs["Z"], 0.86)
    m2 = T.mix_rgba(nt)
    nt.links.new(dz.outputs[0], m2.inputs[0])
    nt.links.new(m.outputs[2], m2.inputs[6])
    m2.inputs[7].default_value = (1, 1, 1, 1)
    return m2.outputs[2]


def _stitch_base(color, stitch="#9a98ad", z_edges=(0.021,), width=0.0016, n=46):
    def base(nt):
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Object"], sep.inputs[0])
        ang = nt.nodes.new("ShaderNodeMath")
        ang.operation = "ARCTAN2"
        nt.links.new(sep.outputs["Y"], ang.inputs[0])
        nt.links.new(sep.outputs["X"], ang.inputs[1])
        f = T.math_node(nt, "FRACT", T.math_node(nt, "MULTIPLY", ang.outputs[0], n / (2 * math.pi)).outputs[0])
        dash = T.math_node(nt, "LESS_THAN", f.outputs[0], 0.55)
        az = T.math_node(nt, "ABSOLUTE", sep.outputs["Z"])
        acc = None
        for ze in z_edges:
            d = T.math_node(nt, "ABSOLUTE", T.math_node(nt, "SUBTRACT", az.outputs[0], ze).outputs[0])
            lt = T.math_node(nt, "LESS_THAN", d.outputs[0], width)
            acc = lt if acc is None else T.math_node(nt, "MAXIMUM", acc.outputs[0], lt.outputs[0])
        st = T.math_node(nt, "MULTIPLY", acc.outputs[0], dash.outputs[0])
        m = T.mix_rgba(nt)
        nt.links.new(st.outputs[0], m.inputs[0])
        m.inputs[6].default_value = T.lin(color)
        m.inputs[7].default_value = T.lin(stitch)
        return m.outputs[2]
    return base


def _mats():
    if _M and all(m.name in bpy.data.materials for m in _M.values()):
        return _M
    _M.clear()
    sh = T.lin("#aaa4dc")
    _M["plate"] = T.toon("Prop_PlateIron", "#3b3d53", shade=T.lin("#a39ed2"), rim=True, hi=True,
                         base=_img_base(_plate_image(), "plate"))
    _M["plate"]["fill"] = "#3d405a"
    _M["plate_rim"] = T.toon("Prop_PlateRim", "#ece4bd", shade=T.lin("#b0a6d6"), rim=True, hi=True)
    _M["plate_edge"] = T.toon("Prop_PlateEdge", "#4a4d68", shade=T.lin("#a39ed2"), rim=True, hi=True,
                              base=_plate_base("#4a4d68"))
    _M["plate_edge"]["fill"] = "#4a4d68"
    _M["steel"] = T.toon("Prop_Steel", "#c6c9d8", shade=T.lin("#a6a3cf"), rim=True,
                         base=_img_base(_bar_image(), "bar", length=1.4, top_streak=True))
    _M["steel"]["fill"] = "#c6c9d8"
    _M["knurl"] = T.toon("Prop_Knurl", "#aeb1c3", base=_knurl_base, shade=T.lin("#a6a3cf"), rim=True)
    _M["knurl"]["fill"] = "#aeb1c3"
    _M["collar"] = T.toon("Prop_Collar", "#9fa3b8", shade=T.lin("#a29fcf"), rim=True, hi=True)
    _M["red"] = T.toon("Prop_ClampRed", "#d6402f", shade=sh, rim=True, hi=True)
    _M["strap"] = T.toon("Prop_CuffStrap", "#2a2b39", shade=T.lin("#a49fd3"), rim=True,
                         base=_stitch_base("#2a2b39", z_edges=(0.0225,)))
    _M["strap"]["fill"] = "#2a2b39"
    _M["block"] = T.toon("Prop_CuffBlock", "#3a3d50", shade=T.lin("#a49fd3"), rim=True, hi=True,
                         base=_plate_base("#3a3d50", chip="#55596f", rust="#a0523a"))
    _M["block"]["fill"] = "#3a3d50"
    _M["label"] = T.toon("Prop_CuffLabel", "#d2d4de", shade=T.lin("#a9a5d2"), rim=True, hi=True)
    _M["orange"] = T.toon("Prop_Orange", "#f08a24", shade=sh, rim=True, hi=True)
    _M["metal"] = T.toon("Prop_Buckle", "#c3c6d4", shade=T.lin("#a29fcf"), rim=True, hi=True)
    _M["rubber"] = T.toon("Prop_Rubber", "#2d2f3f", shade=T.lin("#a49fd3"), rim=True, hi=True,
                          base=_plate_base("#2d2f3f", chip="#3f4257", rust="#3f4257"))
    _M["rubber"]["fill"] = "#2d2f3f"
    _M["iron"] = T.toon("Prop_KettleIron", "#34374b", shade=T.lin("#a49fd3"), rim=True, hi=True,
                        base=_plate_base("#34374b", chip="#4b4f66", rust="#8f4c3a"))
    _M["iron"]["fill"] = "#34374b"
    return _M


def _obj(name, V, F, mats, parent, coll, outline=OL, smooth=True, mat_idx=None, subsurf=0):
    ob = G.mesh_obj(name, V, F, coll, mats=mats, smooth=smooth, mat_idx=mat_idx)
    if subsurf:
        s = ob.modifiers.new("Subsurf", "SUBSURF")
        s.levels = s.render_levels = subsurf
    if outline:
        G.outline(ob, outline)
    ob.parent = parent
    return ob


def _fix_normals(V, F):
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in V]
    for f in F:
        try:
            bm.faces.new([vs[i] for i in f])
        except ValueError:
            pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    V2 = np.array([v.co[:] for v in bm.verts])
    bm.verts.index_update()
    F2 = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return V2, F2


def _lathe_obj(name, profile, mats_idx_fn, mats, parent, coll, seg=64, axis="X", outline=OL, offset=0.0):
    V, F = G.lathe(profile, seg=seg, axis=axis)
    m = len(profile)
    mi = []
    for k in range(seg):
        for i in range(m):
            mi.append(mats_idx_fn(i))
    if axis == "X":
        V[:, 0] += offset
    V2, F2 = _fix_normals(V, F)
    # material index by profile position (recomputed from geometry)
    mi2 = []
    for f in F2:
        c = V2[f].mean(0)
        mi2.append(mats_idx_fn(c))
    return _obj(name, V2, F2, mats, parent, coll, outline=outline, mat_idx=mi2)


def _root(name, location, rotation, coll):
    r = bpy.data.objects.new(name, None)
    r.empty_display_size = 0.3
    coll.objects.link(r)
    r.location = location
    r.rotation_euler = rotation
    return r


# ---------------------------------------------------------------- barbell
def _plate_profile(w, R=0.225, hole=0.026):
    h = w / 2
    return [(-h, hole), (-h, 0.068), (-h + 0.008, 0.078), (-h + 0.008, 0.170), (-h + 0.002, 0.182),
            (-h + 0.002, R - 0.010), (-h + 0.009, R), (h - 0.009, R), (h - 0.002, R - 0.010),
            (h - 0.002, 0.182), (h - 0.008, 0.170), (h - 0.008, 0.078), (h, 0.068), (h, hole)]


def build_barbell(location=(0, 0, 1.0), rotation=(0, 0, 0), plates=4, name="Prop_Barbell", plate_radius=0.225):
    """Olympic-style cartoon barbell; bar along local X, centred at the root. Grip zone |x| 0.1..0.5,
    bar radius 0.018. Returns the root empty."""
    coll = _coll()
    M = _mats()
    root = _root(name, location, rotation, coll)
    # bar shaft with knurled grip bands
    seg = 32
    prof = [(-0.70, 0.0), (-0.70, 0.018), (0.70, 0.018), (0.70, 0.0)]
    V, F = G.lathe([(a, r) for a, r in prof], seg=seg, axis="X", closed_profile=False)
    # densify along x for knurl material split
    xs = [-0.70, -0.50, -0.12, -0.04, 0.04, 0.12, 0.50, 0.70]
    prof = [(-0.70, 0.0)] + [(x, 0.018) for x in xs] + [(0.70, 0.0)]
    V, F = G.lathe(prof, seg=seg, axis="X", closed_profile=False)
    V, F = _fix_normals(V, F)
    mi = []
    for f in F:
        c = V[f].mean(0)
        ax = abs(c[0])
        mi.append(1 if (0.12 < ax < 0.50 or ax < 0.04) else 0)
    _obj(name + "_Bar", V, F, [M["steel"], M["knurl"]], root, coll, outline=0.0028, mat_idx=mi)
    for s in (1, -1):
        sd = "L" if s > 0 else "R"
        # inner collar + sleeve
        cp = [(0.0, 0.018), (0.0, 0.040), (0.006, 0.046), (0.034, 0.046), (0.040, 0.040), (0.040, 0.027),
              (0.44, 0.027), (0.44, 0.0)]
        cp = [(s * (0.66 + a), r) for a, r in cp]
        if s < 0:
            cp = cp[::-1]
        V, F = G.lathe(cp, seg=40, axis="X", closed_profile=False)
        V, F = _fix_normals(V, F)
        _obj(name + "_Sleeve." + sd, V, F, [M["steel"]], root, coll, outline=0.003)
        # plates
        x = 0.704
        for i in range(plates):
            w = 0.054 if plate_radius > 0.2 else 0.04
            prof = _plate_profile(w, R=plate_radius)
            V, F = G.lathe(prof, seg=72, axis="X")
            V[:, 0] += s * (x + w / 2)
            V, F = _fix_normals(V, F)
            mi = []
            for f in F:
                c = V[f].mean(0)
                r = math.hypot(c[1], c[2])
                lx = abs(c[0] - s * (x + w / 2))
                if r > plate_radius - 0.004 and lx < w / 2 - 0.006:
                    mi.append(2)           # cylinder edge
                elif r > plate_radius - 0.013:
                    mi.append(1)           # bevelled cream rim
                else:
                    mi.append(0)
            p = _obj("%s_Plate.%s%d" % (name, sd, i), V, F, [M["plate"], M["plate_rim"], M["plate_edge"]], root, coll,
                     outline=0.0065, mat_idx=mi, smooth=False)
            # smooth only the curved faces: keep flat face shading crisp
            x += w + 0.002
        # outer spring clamp collar with red lever
        cp = [(0.0, 0.027), (0.0, 0.043), (0.004, 0.047), (0.030, 0.047), (0.034, 0.043), (0.034, 0.027)]
        cp = [(s * (x + 0.002 + a), r) for a, r in cp]
        if s < 0:
            cp = cp[::-1]
        V, F = G.lathe(cp, seg=40, axis="X")
        V, F = _fix_normals(V, F)
        _obj(name + "_Clamp." + sd, V, F, [M["collar"]], root, coll, outline=0.003)
        lv, lf = G.tube(np.array([(s * (x + 0.019), 0.0, 0.047), (s * (x + 0.019), -0.02, 0.075), (s * (x + 0.019), -0.05, 0.085)]), 0.007, sides=8)
        _obj(name + "_Lever." + sd, lv, lf, [M["red"]], root, coll, outline=0.002)
    return root


# ---------------------------------------------------------------- wrist / ankle cuff
def build_cuff(label="500 KG", location=(0, 0, 0), rotation=(0, 0, 0), inner_radius=0.0475, name="Prop_Cuff"):
    """Chunky weight cuff. Limb axis = local Z, inner radius 0.0475 (wrist ~0.09-0.095 m).
    The label block faces local -Y. Returns the root empty."""
    coll = _coll()
    M = _mats()
    root = _root(name, location, rotation, coll)
    R0 = inner_radius
    th, wz = 0.011, 0.050
    # strap ring (rounded rectangle profile revolved around Z)
    prof = [(-wz / 2, R0), (-wz / 2 - 0.002, R0 + 0.004), (-wz / 2, R0 + th), (wz / 2, R0 + th),
            (wz / 2 + 0.002, R0 + 0.004), (wz / 2, R0)]
    V, F = G.lathe(prof, seg=64, axis="Z")
    V, F = _fix_normals(V, F)
    _obj(name + "_Strap", V, F, [M["strap"]], root, coll, outline=0.0022)
    # orange accent band (one edge)
    prof = [(wz / 2 - 0.009, R0 + th - 0.001), (wz / 2 - 0.009, R0 + th + 0.0022), (wz / 2 - 0.002, R0 + th + 0.0022),
            (wz / 2 - 0.002, R0 + th - 0.001)]
    V, F = G.lathe(prof, seg=64, axis="Z")
    V, F = _fix_normals(V, F)
    _obj(name + "_Band", V, F, [M["orange"]], root, coll, outline=0.0012)
    # curved metal block hugging the strap, facing -Y
    Rb = R0 + th

    def bend(P):
        # P: (n,3) with x tangential, y radial outward (0 = strap surface), z along limb -> wrap around the cuff
        phi = P[:, 0] / Rb
        rad = Rb + P[:, 1]
        return np.stack([rad * np.sin(phi), -rad * np.cos(phi), P[:, 2]], 1)
    bv, bf = G.superellipsoid((0.037, 0.0185, 0.047), p=3.4, seg=48, rings=24)
    bv[:, 1] = np.maximum(bv[:, 1], -0.004) + 0.006
    bv[:, 1] = np.where(bv[:, 1] > 0, bv[:, 1], bv[:, 1])
    V = bend(bv)
    _obj(name + "_Block", V, bf, [M["block"]], root, coll, outline=0.0026)
    # raised label letters on the block
    cu = bpy.data.curves.new(name + "_LabelCurve", "FONT")
    cu.body = label
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    cu.size = 0.021
    cu.extrude = 0.0
    try:
        cu.font = bpy.data.fonts.load("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", check_existing=True)
    except Exception:
        pass
    tob = bpy.data.objects.new(name + "_LabelTmp", cu)
    coll.objects.link(tob)
    dg = bpy.context.evaluated_depsgraph_get()
    tme = bpy.data.meshes.new_from_object(tob.evaluated_get(dg))
    bpy.data.objects.remove(tob, do_unlink=True)
    bpy.data.curves.remove(cu)
    bm = bmesh.new()
    bm.from_mesh(tme)
    bpy.data.meshes.remove(tme)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    res = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
    top = [e for e in res["geom"] if isinstance(e, bmesh.types.BMVert)]
    for v in top:
        v.co.z += 0.0028
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    TV = np.array([v.co[:] for v in bm.verts])
    TF = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    TV[:, 0] -= 0.5 * (TV[:, 0].max() + TV[:, 0].min())
    TV[:, 1] -= 0.5 * (TV[:, 1].max() + TV[:, 1].min())
    w = TV[:, 0].max() - TV[:, 0].min()
    sc = min(1.0, 0.082 / max(w, 1e-6))
    P = np.stack([-TV[:, 1] * sc, 0.0245 + TV[:, 2], TV[:, 0] * sc], 1)   # text reads along the limb (local Z)
    V = bend(P)
    _obj(name + "_Label", V, TF, [M["label"]], root, coll, outline=0.0009, smooth=False)
    # buckle on the +X side: rectangular loop + strap tail
    a0 = math.radians(80)
    c = np.array((math.sin(a0) * (Rb + 0.004), -math.cos(a0) * (Rb + 0.004), 0.0))
    tng = np.array((math.cos(a0), math.sin(a0), 0.0))
    up = np.array((0, 0, 1.0))
    loop = []
    for k in range(40):
        t = 2 * math.pi * k / 40
        cx, cz = math.cos(t), math.sin(t)
        px = math.copysign(abs(cx) ** 0.4, cx) * 0.010
        pz = math.copysign(abs(cz) ** 0.4, cz) * 0.030
        loop.append(c + tng * px + up * pz)
    lv, lf = G.tube(np.array(loop), 0.0028, sides=8, closed=True)
    tv, tf = G.tube(np.array([c - up * 0.026, c + up * 0.026]), 0.0022, sides=6)
    V = np.vstack([lv, tv])
    F = lf + [[i + len(lv) for i in f] for f in tf]
    _obj(name + "_Buckle", V, F, [M["metal"]], root, coll, outline=0.0012)
    # strap tail flap
    tail = []
    for k in range(9):
        a = a0 + math.radians(6 + 5 * k)
        tail.append((math.sin(a) * (Rb + 0.003), -math.cos(a) * (Rb + 0.003)))
    TVv, TFf = [], []
    for i, (x, y) in enumerate(tail):
        for z in (-0.019, 0.019):
            TVv.append((x, y, z))
    for i in range(len(tail) - 1):
        TFf.append([2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1])
    fl = _obj(name + "_Tail", np.array(TVv), TFf, [M["strap"]], root, coll, outline=0.0)
    s = fl.modifiers.new("Thick", "SOLIDIFY")
    s.thickness = 0.004
    fl.modifiers.move(fl.modifiers.find("Thick"), 0)
    G.outline(fl, 0.0015)
    return root


# ---------------------------------------------------------------- dumbbell
def build_dumbbell(location=(0, 0, 0.07), rotation=(0, 0, 0), name="Prop_Dumbbell", head_radius=0.07):
    """hex dumbbell along local X (length ~0.38 m)."""
    coll = _coll()
    M = _mats()
    root = _root(name, location, rotation, coll)
    prof = [(-0.10, 0.0), (-0.10, 0.016), (-0.07, 0.016), (-0.07, 0.016), (0.07, 0.016), (0.10, 0.016), (0.10, 0.0)]
    xs = [-0.10, -0.06, 0.06, 0.10]
    prof = [(-0.10, 0.0)] + [(x, 0.016) for x in xs] + [(0.10, 0.0)]
    V, F = G.lathe(prof, seg=24, axis="X", closed_profile=False)
    V, F = _fix_normals(V, F)
    mi = [1 if abs(V[f].mean(0)[0]) < 0.06 else 0 for f in F]
    _obj(name + "_Handle", V, F, [M["steel"], M["knurl"]], root, coll, outline=0.0022, mat_idx=mi)
    for s in (1, -1):
        hr = head_radius
        prof = [(0.0, 0.0), (0.0, hr * 0.92), (0.006, hr), (0.094, hr), (0.10, hr * 0.92), (0.10, 0.0)]
        prof = [(s * (0.07 + a), r) for a, r in prof]
        V, F = G.lathe(prof, seg=6, axis="X", closed_profile=False)
        V, F = _fix_normals(V, F)
        _obj(name + "_Head." + ("L" if s > 0 else "R"), V, F, [M["rubber"]], root, coll, outline=0.003, smooth=False)
        # chrome end cap
        prof = [(0.0, 0.0), (0.0, 0.03), (0.006, 0.03), (0.006, 0.0)]
        prof = [(s * (0.17 + a), r) for a, r in prof]
        V, F = G.lathe(prof, seg=24, axis="X", closed_profile=False)
        V, F = _fix_normals(V, F)
        _obj(name + "_Cap." + ("L" if s > 0 else "R"), V, F, [M["steel"]], root, coll, outline=0.0015)
    return root


# ---------------------------------------------------------------- kettlebell
def build_kettlebell(location=(0, 0, 0), rotation=(0, 0, 0), name="Prop_Kettlebell", label="32"):
    coll = _coll()
    M = _mats()
    root = _root(name, location, rotation, coll)
    R = 0.11
    D, F = G.uvsphere(48, 24)
    V = D * R
    V[:, 2] *= 0.95
    V[:, 2] = np.maximum(V[:, 2], -0.088)
    V[:, 2] += 0.088
    _obj(name + "_Body", V, F, [M["iron"]], root, coll, outline=0.0035)
    # handle arch
    path = np.array([(math.sin(a) * 0.07, 0.0, 0.205 + math.cos(a) * 0.066)
                     for a in np.linspace(-math.radians(118), math.radians(118), 32)])
    hv, hf = G.tube(path, 0.0175, sides=12)
    _obj(name + "_Handle", hv, hf, [M["iron"]], root, coll, outline=0.003)
    # orange weight band ring
    prof = [(0.080, 0.0), (0.080, 0.0)]
    bv, bf = G.tube(np.array([(math.cos(a) * 0.1095, math.sin(a) * 0.1095, 0.09) for a in np.linspace(0, 2 * math.pi, 64, endpoint=False)]),
                    0.006, sides=8, closed=True)
    _obj(name + "_Band", bv, bf, [M["orange"]], root, coll, outline=0.0012)
    return root
