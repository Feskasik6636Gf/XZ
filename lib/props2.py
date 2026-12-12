# props2.py - extra props for SHOTLIST2 (owned by the PROPS + FX agent). Extends props.py; never resets the scene,
# never adds camera / lights / world. Every builder returns a root EMPTY named Prop_* (rigid: animate the root),
# parts are parented to it. All meshes face -Y (toward the default camera side) unless stated.
#   import props2 as P2
#   P2.build_phone_in_hand()  P2.build_clipboard()  P2.build_pencil()  P2.build_bent_bars()  P2.build_cuff_open()
#   P2.build_debris()  P2.build_javelin()  P2.build_umbrella()  P2.build_tape_reel()  P2.build_smoke_puff()
#   P2.build_overlay_plane(seq_dir)   # map an fx2d PNG sequence onto a plane (e.g. chalk drawing on the wall)
import os, math
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix
import toonlib as T
import rival_geo as G
import props as P

LIB = os.path.dirname(os.path.abspath(__file__))
WD = os.path.dirname(LIB)
ASSETS = os.path.join(WD, "assets")
_M = {}


# ------------------------------------------------------------------ helpers
def _coll():
    return P._coll()


def _root(name, location=(0, 0, 0), rotation=(0, 0, 0)):
    return P._root(name, location, rotation, _coll())


def _obj(name, V, F, mats, parent, outline=0.003, smooth=True, mat_idx=None, subsurf=0):
    return P._obj(name, np.asarray(V, float), F, mats, parent, _coll(), outline=outline, smooth=smooth,
                  mat_idx=mat_idx, subsurf=subsurf)


def _sup(axes, p=3.0, seg=32, rings=16, center=(0, 0, 0)):
    V, F = G.superellipsoid(axes, p=p, seg=seg, rings=rings)
    return V + np.asarray(center, float), F


def _tube(path, r, sides=12, closed=False):
    return G.tube(np.asarray(path, float), r, sides=sides, closed=closed)


def _merge(parts):
    V, F, off = [], [], 0
    for v, f in parts:
        V.append(np.asarray(v, float))
        F += [[i + off for i in face] for face in f]
        off += len(v)
    return np.vstack(V), F


def _img_base(path, fallback="#f2f0ea"):
    img = None
    if path and os.path.exists(path):
        img = bpy.data.images.load(path, check_existing=True)

    def base(nt):
        if img is None:
            c = nt.nodes.new("ShaderNodeRGB")
            c.outputs[0].default_value = T.lin(fallback)
            return c.outputs[0]
        tc = nt.nodes.new("ShaderNodeTexCoord")
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        tex.extension = "EXTEND"
        nt.links.new(tc.outputs["UV"], tex.inputs["Vector"])
        return tex.outputs["Color"]
    return base


def _emissive_image(name, path, strength=1.0, fallback="#60b050"):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs[1].default_value = strength
    if path and os.path.exists(path):
        tc = nt.nodes.new("ShaderNodeTexCoord")
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(path, check_existing=True)
        tex.extension = "EXTEND"
        nt.links.new(tc.outputs["UV"], tex.inputs["Vector"])
        nt.links.new(tex.outputs["Color"], em.inputs[0])
    else:
        em.inputs[0].default_value = T.lin(fallback)
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return m


def _glass(name, color="#dfe6ff", rim="#ffffff", alpha=0.18):
    """translucent glassy material: faint body, bright fresnel rim (shockwave ring)"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs[0].default_value = 0.35
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (alpha, alpha, alpha, 1)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (0.95, 0.95, 0.95, 1)
    nt.links.new(lw.outputs["Facing"], ramp.inputs[0])
    col = T.mix_rgba(nt)
    nt.links.new(lw.outputs["Facing"], col.inputs[0])
    col.inputs[6].default_value = T.lin(color)
    col.inputs[7].default_value = T.lin(rim)
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(col.outputs[2], em.inputs[0])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(ramp.outputs[0], mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(em.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
        try:
            setattr(m, attr, val)
        except Exception:
            pass
    m.use_backface_culling = False
    m["glass"] = True
    return m


def _chrome_base(nt):
    """polished chrome inside the cuff: hard bands of sky blue / white / dark steel by view-space normal"""
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    vt = nt.nodes.new("ShaderNodeVectorTransform")
    vt.vector_type, vt.convert_from, vt.convert_to = "NORMAL", "WORLD", "CAMERA"
    nt.links.new(geo.outputs["Normal"], vt.inputs[0])
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(vt.outputs[0], sep.inputs[0])
    f = T.math_node(nt, "MULTIPLY_ADD", sep.outputs[1], 0.5)
    f.inputs[2].default_value = 0.5
    r = nt.nodes.new("ShaderNodeValToRGB")
    cr = r.color_ramp
    cr.interpolation = "CONSTANT"
    stops = [(0.0, "#2c3550"), (0.30, "#5a77b0"), (0.48, "#9fc3ef"), (0.60, "#f4f8ff"), (0.70, "#b9d3f2"),
             (0.86, "#6f8fc6")]
    while len(cr.elements) < len(stops):
        cr.elements.new(0.5)
    for el, (p_, c) in zip(cr.elements, stops):
        el.position, el.color = p_, T.lin(c)
    nt.links.new(f.outputs[0], r.inputs[0])
    return r.outputs[0]


def _mats():
    if _M and all(m.name in bpy.data.materials for m in _M.values()):
        return _M
    _M.clear()
    sh = T.lin("#b4abd8")
    t = lambda n, c, **k: T.toon("Prop2_" + n, c, shade=k.pop("shade", sh), rim=k.pop("rim", True), **k)
    _M["phone"] = t("PhoneBody", "#26252f", hi=True, shade=T.lin("#a49fd3"))
    _M["phone_edge"] = t("PhoneEdge", "#4a4b5c", hi=True)
    _M["screen"] = _emissive_image("Prop2_PhoneScreen", os.path.join(ASSETS, "phone_screen.png"))
    _M["skin_tan"] = t("SkinTan", "#e8c49a", shade=T.lin("#c9b0c4"))
    _M["skin_dark"] = t("SkinDark", "#9a6545", shade=T.lin("#c2a6ba"))
    _M["sleeve_grey"] = t("SleeveGrey", "#9a9ba8")
    _M["sleeve_green"] = t("SleeveGreen", "#3f8f5a")
    _M["board"] = t("ClipBoard", "#a8714a", rim=False)
    _M["paper"] = t("Paper", "#f2f0ea", base=_img_base(os.path.join(ASSETS, "clipboard_paper.png")),
                    shade=T.lin("#cfcbe6"), rim=False)
    _M["paper"]["fill"] = "#d8d4cc"
    _M["clip"] = t("ClipMetal", "#c4c9d8", hi=True)
    _M["ink"] = T.flat("Prop2_Ink", "#2a2836")
    _M["pencil_cream"] = t("PencilCream", "#efe4c8")
    _M["pencil_yellow"] = t("PencilYellow", "#eab544", hi=True)
    _M["wood"] = t("PencilWood", "#e9cf9e")
    _M["graphite"] = t("Graphite", "#4a4858", hi=True)
    _M["tipsilver"] = t("TipSilver", "#c9c6d6", hi=True)
    _M["eraser"] = t("Eraser", "#ec9fb0")
    _M["ferrule"] = t("Ferrule", "#b9bdcc", hi=True)
    _M["steel"] = t("BarSteel", "#a9adbd", hi=True, hi_amt=0.5, shade=T.lin("#9d99c9"))
    _M["tube_in"] = T.flat("Prop2_TubeInside", "#3a3b4c")
    pm = P._mats()
    _M["iron"] = t("CuffIron", "#5b5c66", hi=True, shade=T.lin("#b0a8d4"),
                   base=P._plate_base("#5b5c66", chip="#6e707c", rust="#9a5338"))
    _M["iron"]["fill"] = "#55565f"
    _M["chrome"] = t("Chrome", "#b9d3f2", base=_chrome_base, rim=False)
    _M["chrome"]["fill"] = "#7d9ac8"
    _M["frag"] = pm["plate_edge"]
    _M["clod"] = t("Clod", "#6b4a35")
    _M["grass"] = t("Grass", "#5cb83e", shade=T.lin("#b8c0e8"))
    _M["puff"] = t("Puff", "#f7f2e6", shade=T.lin("#dcd2e8"), threshold=0.42)
    _M["glass"] = _glass("Prop2_ShockGlass")
    _M["jav"] = t("Javelin", "#9da1b4", hi=True)
    _M["jav_dark"] = t("JavelinDark", "#34333f", hi=True)
    _M["jav_grip"] = t("JavelinGrip", "#2f8f5a")
    _M["reel_red"] = t("ReelRed", "#c83b3a", hi=True)
    _M["cream"] = t("Cream", "#f3e3c0")
    _M["white"] = t("White", "#f1f0f4", hi=True)
    _M["tape"] = t("Tape", "#f4f2ec")
    _M["dark"] = t("DarkKnob", "#2e2d3a", hi=True)
    _M["greymetal"] = t("GreyMetal", "#b9bccb", hi=True)
    for c, hx in (("yellow", "#f2c531"), ("red", "#d9443a"), ("teal", "#2aa59a")):
        _M["umb_" + c] = t("Umbrella_" + c, hx, hi=True)
    _M["umb_shaft"] = t("UmbShaft", "#3a3946", hi=True)
    return _M


def _even(on=True):
    prev = T.OUTLINE_EVEN
    T.OUTLINE_EVEN = on
    return prev


# ------------------------------------------------------------------ 1. phone held up in a fist (shot 23 / ref 39.3-40.2 s)
def build_phone_in_hand(location=(0, 0, 1.2), rotation=(0, 0, 0), name="Prop_PhoneHand", screen_image=None,
                        skin="tan", sleeve="grey", with_hand=True, landscape=True):
    """Black rounded phone, screen faces -Y, landscape (0.16 x 0.076 m); fist grips the bottom edge from the front
    and the forearm goes down/back toward the camera. screen_image: any PNG (e.g. a render of the hero) shown on
    the emissive screen; default assets/phone_screen.png (camera UI by fx2d.phone_screen)."""
    M = _mats()
    root = _root(name, location, rotation)
    w, h = (0.16, 0.076) if landscape else (0.076, 0.16)
    V, F = _sup((w / 2, 0.0055, h / 2), p=6.0, seg=48, rings=24)
    _obj(name + "_Body", V, F, [M["phone"]], root, outline=0.0018)
    scr_mat = M["screen"] if screen_image is None else _emissive_image(name + "_ScreenMat", screen_image)
    bpy.ops.mesh.primitive_plane_add(size=1)
    s = bpy.context.active_object
    s.data.transform(Matrix.Diagonal((w - 0.012, h - 0.012, 1, 1)))
    s.data.transform(Matrix.Rotation(math.radians(90), 4, "X"))
    s.name = name + "_Screen"
    s.data.materials.append(scr_mat)
    s.location = (0, -0.0058, 0)
    s.parent = root
    for c in s.users_collection:
        c.objects.unlink(s)
    _coll().objects.link(s)
    if with_hand:
        sk = M["skin_tan"] if skin == "tan" else M["skin_dark"]
        sl = M["sleeve_grey"] if sleeve == "grey" else M["sleeve_green"]
        zb = -h / 2
        V, F = _sup((0.036, 0.03, 0.038), p=2.6, center=(0.0, 0.016, zb - 0.026))
        _obj(name + "_Fist", V, F, [sk], root, outline=0.0022)
        for k in range(4):   # finger rolls wrapping the front of the phone's bottom edge
            x = -0.03 + k * 0.02
            V, F = _sup((0.0095, 0.012, 0.016), p=2.4, center=(x, -0.012, zb + 0.004 - 0.003 * abs(k - 1.5)))
            _obj("%s_Finger%d" % (name, k), V, F, [sk], root, outline=0.0016)
        V, F = _tube([(0.045, 0.0, zb - 0.02), (0.05, -0.012, zb + 0.004), (0.04, -0.016, zb + 0.022)], 0.009)
        _obj(name + "_Thumb", V, F, [sk], root, outline=0.0016)
        V, F = G.tube(np.array([(0, 0.02, zb - 0.06), (0.004, 0.06, zb - 0.16), (0.01, 0.12, zb - 0.29)]),
                      np.array([0.030, 0.032, 0.036]), sides=20)
        _obj(name + "_Forearm", V, F, [sk], root, outline=0.0022)
        V, F = G.tube(np.array([(0.004, 0.065, zb - 0.17), (0.01, 0.13, zb - 0.32), (0.02, 0.2, zb - 0.45)]),
                      np.array([0.040, 0.044, 0.048]), sides=20)
        _obj(name + "_Sleeve", V, F, [sl], root, outline=0.0026)
    return root


# ------------------------------------------------------------------ 2. clipboard + pencils (shots 17-19, 28)
def build_clipboard(location=(0, 0, 1.0), rotation=(0, 0, 0), name="Prop_Clipboard", circle_progress=1.0):
    """Brown clipboard (0.24 x 0.33 m, faces -Y) with the tally sheet (assets/clipboard_paper.png), metal clip and
    an animatable pencil circle in the box: keyframe `<name>_Circle`.data.bevel_factor_end (0 -> 1 draws it)."""
    M = _mats()
    root = _root(name, location, rotation)
    prev = _even(True)
    V, F = _sup((0.12, 0.004, 0.165), p=8.0, seg=48, rings=12)
    _obj(name + "_Board", V, F, [M["board"]], root, outline=0.0025)
    bpy.ops.mesh.primitive_plane_add(size=1)
    pa = bpy.context.active_object
    pa.data.transform(Matrix.Diagonal((0.212, 0.27, 1, 1)))
    pa.data.transform(Matrix.Rotation(math.radians(90), 4, "X"))
    pa.name = name + "_Paper"
    pa.data.materials.append(M["paper"])
    pa.location = (0, -0.0045, -0.012)
    pa.parent = root
    for c in pa.users_collection:
        c.objects.unlink(pa)
    _coll().objects.link(pa)
    G.outline(pa, 0.0012)
    V, F = _sup((0.05, 0.007, 0.014), p=4.0, center=(0, -0.006, 0.148))
    _obj(name + "_Clip", V, F, [M["clip"]], root, outline=0.0018)
    V, F = _sup((0.03, 0.004, 0.006), p=4.0, center=(0, -0.012, 0.150))
    _obj(name + "_ClipHi", V, F, [M["white"]], root, outline=0.0)
    _even(prev)
    # pencil circle inside the box (paper uv 0.664, 0.736)
    cu = bpy.data.curves.new(name + "_Circle", "CURVE")
    cu.dimensions = "3D"
    sp = cu.splines.new("POLY")
    n = 72
    sp.points.add(n - 1)
    cx, cz, r = 0.0347, -0.012 - 0.0637, 0.022
    for k in range(n):
        a = math.pi / 2 + 2 * math.pi * k / (n - 1) * 0.97
        sp.points[k].co = (cx + r * math.cos(a), -0.0052, cz + r * math.sin(a) * 1.05, 1)
    cu.bevel_depth = 0.0012
    cu.bevel_resolution = 2
    try:
        cu.bevel_factor_mapping_end = "SPLINE"
    except Exception:
        pass
    cu.bevel_factor_end = circle_progress
    cu.materials.append(M["ink"])
    co = bpy.data.objects.new(name + "_Circle", cu)
    _coll().objects.link(co)
    co.parent = root
    return root


def build_pencil(location=(0, 0, 1.0), rotation=(0, 0, 0), name="Prop_Pencil", style="cream", length=0.17):
    """Hex pencil along local +X (tip at +X). style 'cream' = cream body + silver tip (shots 17-19),
    'yellow' = yellow body, pink eraser, silver ferrule (shot 28)."""
    M = _mats()
    root = _root(name, location, rotation)
    r = 0.0045
    body = M["pencil_cream"] if style == "cream" else M["pencil_yellow"]
    Lb = length * 0.78
    x0 = -length / 2
    prev = _even(True)
    V, F = G.lathe([(x0, 0), (x0, r), (x0 + Lb, r), (x0 + Lb, 0)], seg=6, axis="X", closed_profile=False)
    V, F = P._fix_normals(V, F)
    _obj(name + "_Body", V, F, [body], root, outline=0.0011, smooth=False)
    _even(prev)
    xt = x0 + Lb
    tipm = M["tipsilver"] if style == "cream" else M["wood"]
    V, F = G.lathe([(xt, r), (xt + length * 0.17, r * 0.22), (xt + length * 0.17, 0), (xt, 0)], seg=24, axis="X")
    V, F = P._fix_normals(V, F)
    _obj(name + "_Tip", V, F, [tipm], root, outline=0.0010)
    V, F = G.lathe([(xt + length * 0.16, r * 0.26), (x0 + length, 0.0), (xt + length * 0.16, 0)], seg=16, axis="X")
    V, F = P._fix_normals(V, F)
    _obj(name + "_Point", V, F, [M["graphite"]], root, outline=0.0006)
    if style == "yellow":
        V, F = G.lathe([(x0 - 0.014, 0), (x0 - 0.014, r * 1.05), (x0 + 0.002, r * 1.05), (x0 + 0.002, 0)], seg=24, axis="X")
        V, F = P._fix_normals(V, F)
        _obj(name + "_Ferrule", V, F, [M["ferrule"]], root, outline=0.0009)
        V, F = G.lathe([(x0 - 0.026, 0), (x0 - 0.026, r * 0.9), (x0 - 0.0135, r), (x0 - 0.0135, 0)], seg=24, axis="X")
        V, F = P._fix_normals(V, F)
        _obj(name + "_Eraser", V, F, [M["eraser"]], root, outline=0.0009)
    return root


# ------------------------------------------------------------------ 3. two bent steel bars (shot 05)
def build_bent_bars(location=(0, 0, 0.9), rotation=(0, 0, 0), name="Prop_BentBars", spread=0.42, length=1.15,
                    radius=0.024):
    """Two hollow steel tubes held upright (local Z), x = -/+spread/2, kinked near the top and bending outward
    (left bar to -X, right bar to +X) like the strongman's bars in shot 05. Origin = middle of the grip height."""
    M = _mats()
    root = _root(name, location, rotation)
    L = length
    for sgn, sd in ((-1, "L"), (1, "R")):
        x = sgn * spread / 2
        ctrl = [(x, 0, -0.45 * L), (x + sgn * 0.005, 0, 0.0), (x + sgn * 0.01, 0, 0.22 * L),
                (x + sgn * 0.045, 0, 0.33 * L), (x + sgn * 0.11, -0.01, 0.43 * L), (x + sgn * 0.13, -0.02, 0.55 * L)]
        if sd == "R":   # the right bar has a softer S-wobble
            ctrl = [(x, 0, -0.45 * L), (x - 0.01, 0, -0.1 * L), (x + 0.0, 0, 0.18 * L), (x + 0.04, 0, 0.32 * L),
                    (x + 0.07, -0.01, 0.45 * L), (x + 0.075, -0.015, 0.55 * L)]
        path = G.catmull(np.array(ctrl), n=80)
        V, F = G.tube(path, radius, sides=24, caps=False)
        _obj("%s_Bar.%s" % (name, sd), V, F, [M["steel"]], root, outline=0.0032)
        for end, nxt in ((path[0], path[1]), (path[-1], path[-2])):   # dark open tube ends
            d = Vector(end - nxt).normalized()
            V, F = _sup((radius * 0.8, radius * 0.8, 0.001), p=2.0, seg=24, rings=6)
            V = np.array([tuple(d.to_track_quat("Z", "Y") @ Vector(v)) for v in V]) + end
            _obj("%s_Hole.%s" % (name, sd), V, F, [M["tube_in"]], root, outline=0.0)
        # crease ring at the kink
        k = int(len(path) * 0.55)
        V, F = G.tube(path[k - 1:k + 2], radius * 1.06, sides=24, caps=False)
        _obj("%s_Crease.%s" % (name, sd), V, F, [M["tube_in"]], root, outline=0.0)
    return root


# ------------------------------------------------------------------ 4. cuff OPEN and bent (shots 08-09)
def _sweep_rect(path, a, b, center_fn, p=0.25, n=16):
    """sweep a rounded rectangle (half sizes a: radial, b: along Y) along a path in the XZ plane.
    returns V, F, inner(bool per face) - inner = the face looking at center_fn(i)."""
    P_ = np.asarray(path, float)
    m = len(P_)
    V, F, inner = [], [], []
    ang = np.linspace(0, 2 * np.pi, n, endpoint=False) + np.pi / n
    cs, sn = np.cos(ang), np.sin(ang)
    ex = np.sign(cs) * np.abs(cs) ** p
    ey = np.sign(sn) * np.abs(sn) ** p
    for i in range(m):
        c = np.asarray(center_fn(i), float)
        Nv = c - P_[i]
        Nv[1] = 0
        Nv /= max(np.linalg.norm(Nv), 1e-9)
        Y = np.array([0, 1.0, 0])
        for k in range(n):
            V.append(P_[i] + Nv * a * ex[k] + Y * b * ey[k])
    for i in range(m - 1):
        for k in range(n):
            k2 = (k + 1) % n
            F.append([i * n + k, i * n + k2, (i + 1) * n + k2, (i + 1) * n + k])
            inner.append(abs(cs[k]) > 0.6 and cs[k] > 0 or abs(cs[k2]) > 0.6 and cs[k2] > 0 and cs[k] > 0)
    c0, c1 = len(V), len(V) + 1
    V += [P_[0], P_[-1]]
    for k in range(n):
        k2 = (k + 1) % n
        F.append([c0, k2, k])
        F.append([c1, (m - 1) * n + k, (m - 1) * n + k2])
        inner += [False, False]
    return np.array(V), F, inner


def build_cuff_open(location=(0, 0, 1.0), rotation=(0, 0, 0), name="Prop_CuffOpen", scale=1.0):
    """The 1000 LB cuff torn open and bent into two C-shaped halves (both opening to +X) joined by a hinge, with
    the latch block + pin + handle on the lower end (shot 09). Dark rusty iron outside, polished chrome inside.
    Lies in the XZ plane facing -Y; the top end (+Z) is where the fist holds it. ~0.30 m tall at scale 1."""
    M = _mats()
    root = _root(name, location, rotation)
    root.scale = (scale, scale, scale)
    a, b = 0.017, 0.046
    c1, R1 = np.array([0.0, 0, 0.085]), 0.062
    c2, R2 = np.array([0.03, 0, -0.045]), 0.075
    A1 = np.radians(np.linspace(62, 292, 60))
    A2 = np.radians(np.linspace(118, 322, 60))
    p1 = np.stack([c1[0] + R1 * np.cos(A1), np.zeros(60), c1[2] + R1 * np.sin(A1)], 1)
    p2 = np.stack([c2[0] + R2 * np.cos(A2), np.zeros(60), c2[2] + R2 * np.sin(A2)], 1)
    for nm, pth, c in (("Upper", p1, c1), ("Lower", p2, c2)):
        V, F, inn = _sweep_rect(pth, a, b, lambda i, c=c: c)
        _obj("%s_%s" % (name, nm), V, F, [M["iron"], M["chrome"]], root, outline=0.0026,
             mat_idx=[1 if x else 0 for x in inn])
    prev = _even(True)
    # hinge between upper end and lower start
    h0, h1 = p1[-1], p2[0]
    hc = (h0 + h1) / 2
    V, F = _sup((0.022, 0.034, 0.014), p=6.0, center=hc + np.array([0.004, 0, 0]))
    _obj(name + "_HingeBlock", V, F, [M["iron"]], root, outline=0.0022, smooth=False)
    for k in range(3):
        y = -0.022 + k * 0.022
        V, F = G.lathe([(y - 0.009, 0), (y - 0.009, 0.0085), (y + 0.009, 0.0085), (y + 0.009, 0)], seg=20, axis="Y")
        V = V + hc + np.array([0.016, 0, 0])
        V, F = P._fix_normals(V, F)
        _obj("%s_Knuckle%d" % (name, k), V, F, [M["iron"]], root, outline=0.0016)
    # latch block on the lower end + pin + handle
    e = p2[-1]
    V, F = _sup((0.03, 0.036, 0.02), p=6.0, center=e + np.array([0.022, 0, -0.004]))
    _obj(name + "_Latch", V, F, [M["iron"]], root, outline=0.0022, smooth=False)
    V, F = G.lathe([(-0.042, 0), (-0.042, 0.006), (0.042, 0.006), (0.042, 0)], seg=16, axis="Y")
    V, F = P._fix_normals(V + e + np.array([0.05, 0, -0.012]), F)
    _obj(name + "_Pin", V, F, [M["greymetal"]], root, outline=0.0014)
    V, F = _sup((0.011, 0.008, 0.045), p=5.0, center=e + np.array([0.06, -0.047, -0.05]))
    V = (V - (e + np.array([0.06, -0.047, -0.05]))) @ np.array(Matrix.Rotation(math.radians(35), 3, "Y")).T + \
        (e + np.array([0.06, -0.047, -0.05]))
    _obj(name + "_Handle", V, F, [M["greymetal"]], root, outline=0.0016, smooth=False)
    _even(prev)
    return root


# ------------------------------------------------------------------ 5. smash debris (shot 04)
def _shard(rng, size):
    V, F = G.superellipsoid((1, 1, 1), p=2.0, seg=6, rings=4)
    V = V * size * rng.uniform(0.45, 1.3, (len(V), 1)) * np.array([1.0, rng.uniform(0.25, 0.45), rng.uniform(0.6, 1.1)])
    return V, F


def build_debris(location=(0, 0, 0), name="Prop_Debris", n_frag=14, n_clod=10, n_puff=5, ring=True, seed=4,
                 spread=1.2):
    """Smash kit: dark iron plate fragments, grass clods (brown lumps with blades), dust puffs (cream cauliflower
    clouds) and a glassy shockwave ring (Prop_Debris_Ring, faces -Y, radius 1 m: scale it up over ~10 frames
    and fade by scaling the thickness). Each piece is its own object under the root (dict returned).
    animate_debris(d, f0) adds simple ballistic keyframes flying away from the root."""
    M = _mats()
    rng = np.random.default_rng(seed)
    root = _root(name, location)
    d = {"root": root, "frags": [], "clods": [], "puffs": [], "ring": None}
    for i in range(n_frag):
        V, F = _shard(rng, rng.uniform(0.03, 0.09))
        o = _obj("%s_Frag%02d" % (name, i), V, F, [M["frag"]], root, outline=0.0025, smooth=False)
        o.location = tuple(rng.normal(0, spread * 0.25, 3))
        o.rotation_euler = tuple(rng.uniform(0, 6.28, 3))
        d["frags"].append(o)
    for i in range(n_clod):
        s = rng.uniform(0.03, 0.07)
        V, F = _sup((s, s * 0.8, s * 0.7), p=2.0, seg=12, rings=8)
        V = V * rng.uniform(0.8, 1.2, (len(V), 1))
        o = _obj("%s_Clod%02d" % (name, i), V, F, [M["clod"]], root, outline=0.002)
        o.location = tuple(rng.normal(0, spread * 0.25, 3))
        for k in range(5):
            a = rng.uniform(0, 6.28)
            base = np.array([math.cos(a) * s * 0.5, math.sin(a) * s * 0.4, s * 0.4])
            tip = base + np.array([rng.normal(0, 0.02), rng.normal(0, 0.02), rng.uniform(0.05, 0.1)])
            V, F = G.tube(np.array([base, (base + tip) / 2, tip]), np.array([0.006, 0.004, 0.0008]), sides=5)
            b = _obj("%s_Clod%02d_Blade%d" % (name, i, k), V, F, [M["grass"]], o, outline=0.0008)
        d["clods"].append(o)
    for i in range(n_puff):
        p = build_smoke_puff(location=(0, 0, 0), name="%s_Puff%02d" % (name, i), size=rng.uniform(0.25, 0.5),
                             seed=seed + i)
        p.parent = root
        p.location = (rng.uniform(-spread, spread), rng.uniform(0.5, 2.0), rng.uniform(0.0, 0.2))
        d["puffs"].append(p)
    if ring:
        bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.06, major_segments=96, minor_segments=16)
        o = bpy.context.active_object
        o.data.transform(Matrix.Diagonal((1, 1, 0.35, 1)))
        o.data.transform(Matrix.Rotation(math.radians(90), 4, "X"))
        o.name = name + "_Ring"
        o.data.materials.append(M["glass"])
        for c in o.users_collection:
            c.objects.unlink(o)
        _coll().objects.link(o)
        o.parent = root
        bpy.ops.mesh.primitive_circle_add(vertices=96, radius=0.97, fill_type="TRIFAN")
        dsk = bpy.context.active_object
        dsk.data.transform(Matrix.Rotation(math.radians(90), 4, "X"))
        dsk.name = name + "_RingDisc"
        dsk.data.materials.append(M["glass"])
        for c in dsk.users_collection:
            c.objects.unlink(dsk)
        _coll().objects.link(dsk)
        dsk.parent = o
        o.visible_shadow = dsk.visible_shadow = False
        d["ring"] = o
    return d


def animate_debris(d, f0=1, frames=40, fps=60, speed=4.0, gravity=9.8, seed=5, ring_frames=12, ring_radius=1.6):
    """ballistic keyframes (every 2nd frame, linear) for frags/clods; ring scales 0.05 -> ring_radius."""
    rng = np.random.default_rng(seed)
    for o in d["frags"] + d["clods"]:
        p0 = Vector(o.location)
        v = Vector((rng.normal(0, 1), -abs(rng.normal(0.6, 0.5)), abs(rng.normal(0.8, 0.4)))).normalized() * \
            speed * rng.uniform(0.6, 1.3)
        w = Vector(rng.normal(0, 8, 3))
        r0 = Vector(o.rotation_euler)
        for f in range(0, frames + 1, 2):
            t = f / fps
            o.location = p0 + v * t + Vector((0, 0, -0.5 * gravity * t * t))
            o.rotation_euler = tuple(r0 + w * t)
            o.keyframe_insert("location", frame=f0 + f)
            o.keyframe_insert("rotation_euler", frame=f0 + f)
    r = d.get("ring")
    if r is not None:
        for f, s in ((0, 0.05), (ring_frames, ring_radius), (ring_frames + 8, ring_radius * 1.15)):
            r.scale = (s, s, s)
            r.keyframe_insert("scale", frame=f0 + f)
        r.hide_render = False
        r.keyframe_insert("hide_render", frame=f0 + ring_frames + 8)
        r.hide_render = True
        r.keyframe_insert("hide_render", frame=f0 + ring_frames + 9)
        r.hide_render = False


# ------------------------------------------------------------------ 6. javelin (shots 44-45)
def build_javelin(location=(0, 0, 1.5), rotation=(0, 0, 0), name="Prop_Javelin", length=2.6):
    """thin silver javelin along local X, metal tip at +X, green cord grip at the centre of mass."""
    M = _mats()
    root = _root(name, location, rotation)
    L = length
    prof = [(-L / 2, 0), (-L / 2 + 0.05, 0.004), (-0.3, 0.0125), (0.25, 0.0135), (L / 2 - 0.3, 0.008), (L / 2 - 0.29, 0)]
    V, F = G.lathe(prof, seg=16, axis="X", closed_profile=False)
    V, F = P._fix_normals(V, F)
    _obj(name + "_Shaft", V, F, [M["jav"]], root, outline=0.0022)
    V, F = G.lathe([(L / 2 - 0.3, 0), (L / 2 - 0.3, 0.0085), (L / 2, 0)], seg=16, axis="X")
    V, F = P._fix_normals(V, F)
    _obj(name + "_Tip", V, F, [M["jav_dark"]], root, outline=0.0018)
    V, F = G.lathe([(0.08, 0), (0.08, 0.0165), (0.26, 0.0165), (0.26, 0)], seg=16, axis="X")
    V, F = P._fix_normals(V, F)
    _obj(name + "_Grip", V, F, [M["jav_grip"]], root, outline=0.002)
    return root


# ------------------------------------------------------------------ 7. umbrellas (shots 29, 30, 34, 48)
def build_umbrella(location=(0, 0, 0), rotation=(0, 0, 0), name="Prop_Umbrella", color="yellow", open=True,
                   radius=0.55, ribs=8):
    """yellow / red / teal umbrella. open: scalloped 8-panel dome, origin at the handle bottom, shaft along +Z
    (0.85 m). closed: furled cone with a strap. Hand position: handle (z ~0.05) or shaft (z ~0.4)."""
    M = _mats()
    root = _root(name, location, rotation)
    mat = M["umb_" + color]
    H = 0.85
    V, F = G.tube(np.array([(0, 0, 0.12), (0, 0, H + 0.08)]), 0.008, sides=8)
    _obj(name + "_Shaft", V, F, [M["umb_shaft"]], root, outline=0.0012)
    hook = [(0, 0, 0.13), (0, 0, 0.05)] + [(0.035 - 0.035 * math.cos(a), 0, 0.05 - 0.035 * math.sin(a))
                                           for a in np.linspace(0.3, math.pi, 8)]
    V, F = G.tube(G.catmull(np.array(hook), n=24), 0.011, sides=10)
    _obj(name + "_Handle", V, F, [M["umb_shaft"]], root, outline=0.0016)
    if open:
        nr, na = 10, ribs * 8
        V, F = [], []
        for i in range(nr + 1):
            u = i / nr
            for j in range(na):
                a = 2 * math.pi * j / na
                ph = (j % 8) / 8.0
                scal = 1.0 - 0.10 * u ** 3 * math.sin(math.pi * ph) ** 0.8   # scalloped edge between ribs
                r = radius * u * scal
                z = H + 0.03 - 0.30 * radius * u ** 2 + 0.03 * u ** 3 * math.sin(math.pi * ph)
                V.append((r * math.cos(a), r * math.sin(a), z))
        for i in range(nr):
            for j in range(na):
                j2 = (j + 1) % na
                F.append([i * na + j, (i + 1) * na + j, (i + 1) * na + j2, i * na + j2])
        _obj(name + "_Canopy", np.array(V), F, [mat], root, outline=0.004)
        for j in range(ribs):   # seams
            a = 2 * math.pi * j / ribs
            pts = [((radius * u + 0.002) * math.cos(a), (radius * u + 0.002) * math.sin(a),
                    H + 0.034 - 0.30 * radius * u ** 2) for u in np.linspace(0.05, 1.0, 10)]
            V2, F2 = G.tube(np.array(pts), 0.0035, sides=6)
            _obj("%s_Rib%d" % (name, j), V2, F2, [M["umb_shaft"]], root, outline=0.0)
        V, F = G.tube(np.array([(0, 0, H + 0.03), (0, 0, H + 0.11)]), 0.007, sides=8)
        _obj(name + "_Tip", V, F, [M["umb_shaft"]], root, outline=0.001)
    else:
        prof = []
        V, F = [], []
        na, nz = 16, 12
        for i in range(nz + 1):
            u = i / nz
            z = 0.2 + u * (H - 0.12)
            rr = 0.045 * math.sin(math.pi * min(1.0, u * 1.15)) ** 0.7 + 0.008
            for j in range(na):
                a = 2 * math.pi * j / na + u * 1.2
                fold = 1.0 - 0.35 * (j % 2)
                V.append((rr * fold * math.cos(a), rr * fold * math.sin(a), z))
        for i in range(nz):
            for j in range(na):
                j2 = (j + 1) % na
                F.append([i * na + j, i * na + j2, (i + 1) * na + j2, (i + 1) * na + j])
        _obj(name + "_Furled", np.array(V), F, [mat], root, outline=0.0025, smooth=False)
        V, F = G.lathe([(0.42, 0), (0.42, 0.05), (0.46, 0.05), (0.46, 0)], seg=16, axis="Z")
        V, F = P._fix_normals(V, F)
        _obj(name + "_Strap", V, F, [mat], root, outline=0.0015)
    return root


# ------------------------------------------------------------------ 8. red tape-measure reel (shot 46)
def build_tape_reel(location=(0, 0, 1.0), rotation=(0, 0, 0), name="Prop_TapeReel", tape_length=6.0):
    """Red open reel (R 0.09 m, face toward -Y) with a dashed cream ring, cream centre ring, white crank arm and
    dark knob, grey outlet block with a red tab; white tape runs along local +X for tape_length m."""
    M = _mats()
    root = _root(name, location, rotation)
    R = 0.09
    V, F = G.lathe([(-0.016, 0), (-0.016, R - 0.004), (-0.012, R), (0.012, R), (0.016, R - 0.004), (0.016, 0)],
                   seg=64, axis="Y")
    V, F = P._fix_normals(V, F)
    _obj(name + "_Disc", V, F, [M["reel_red"]], root, outline=0.0028)
    for k in range(18):   # dashed cream ring
        a = 2 * math.pi * k / 18
        V, F = _sup((0.008, 0.0015, 0.0035), p=4.0, center=(0, 0, 0))
        rot = np.array(Matrix.Rotation(-a + math.pi / 2, 3, "Y"))
        V = V @ rot.T + np.array([0.064 * math.cos(a), -0.0165, 0.064 * math.sin(a)])
        _obj("%s_Dash%02d" % (name, k), V, F, [M["cream"]], root, outline=0.0)
    V, F = G.lathe([(-0.003, 0.022), (-0.003, 0.036), (0.003, 0.036), (0.003, 0.022)], seg=48, axis="Y")
    V, F = P._fix_normals(V + np.array([0, -0.016, 0]), F)
    _obj(name + "_HubRing", V, F, [M["cream"]], root, outline=0.0012)
    V, F = _sup((0.02, 0.006, 0.02), p=2.0, center=(0, -0.019, 0))
    _obj(name + "_Hub", V, F, [M["reel_red"]], root, outline=0.0012)
    prev = _even(True)
    V, F = _sup((0.055, 0.005, 0.008), p=5.0, center=(0.05, -0.026, 0))
    _obj(name + "_Crank", V, F, [M["white"]], root, outline=0.0015, smooth=False)
    V, F = _sup((0.012, 0.012, 0.012), p=2.0, center=(0.105, -0.03, 0))
    _obj(name + "_Knob", V, F, [M["dark"]], root, outline=0.0015)
    V, F = _sup((0.022, 0.016, 0.016), p=6.0, center=(R + 0.035, 0, 0))
    _obj(name + "_Outlet", V, F, [M["greymetal"]], root, outline=0.0016, smooth=False)
    V, F = _sup((0.02, 0.014, 0.012), p=6.0, center=(R + 0.075, 0, 0))
    _obj(name + "_Tab", V, F, [M["reel_red"]], root, outline=0.0014, smooth=False)
    V, F = _sup((tape_length / 2, 0.006, 0.0008), p=8.0, seg=16, rings=8, center=(R + 0.09 + tape_length / 2, 0, 0))
    _obj(name + "_Tape", V, F, [M["tape"]], root, outline=0.0012, smooth=False)
    _even(prev)
    return root


# ------------------------------------------------------------------ 9. smoke puff (false start, shot 38) / dust puff
def build_smoke_puff(location=(0, 0, 2.0), rotation=(0, 0, 0), name="Prop_SmokePuff", size=0.35, seed=2, lobes=11):
    """cream cauliflower cloud made of overlapping toon spheres; the overlapping hulls give the inner curl lines
    of the reference. animate_puff(root, f0) pops it in (0 -> 1.1 -> 1 in 6 frames) and drifts it up."""
    M = _mats()
    rng = np.random.default_rng(seed)
    root = _root(name, location, rotation)
    D, F = G.uvsphere(24, 12)
    for k in range(lobes):
        if k == 0:
            c, r = np.zeros(3), 0.5
        else:
            a = rng.uniform(0, 6.28)
            el = rng.uniform(-0.5, 0.9)
            c = np.array([math.cos(a) * math.cos(el), -abs(math.sin(a)) * 0.6 * math.cos(el), math.sin(el)]) * 0.42
            r = rng.uniform(0.26, 0.38)
        _obj("%s_Lobe%02d" % (name, k), D * r * size + c * size, F, [M["puff"]], root, outline=0.0035 * size / 0.35)
    return root


def animate_puff(root, f0=1, rise=0.25, frames=40):
    for f, s in ((0, 0.05), (4, 1.12), (8, 1.0), (frames, 1.08)):
        root.scale = (s, s, s)
        root.keyframe_insert("scale", frame=f0 + f)
    z0 = root.location.z
    for f, dz in ((0, 0.0), (frames, rise)):
        root.location.z = z0 + dz
        root.keyframe_insert("location", index=2, frame=f0 + f)


# ------------------------------------------------------------------ 10. fx2d sequence on a 3D plane
def build_overlay_plane(seq_dir, location=(0, 0, 0), rotation=(math.pi / 2, 0, 0), width=4.0, name="Prop_FXPlane",
                        crop=None, frame_start=1, strength=1.0):
    """Emissive, alpha-blended plane playing an fx2d PNG sequence (1920x1080 frames) as an image sequence.
    crop=(x0, y0, x1, y1) in px picks the drawing region (e.g. chalk: (1050, 60, 1900, 820)) so the plane only
    covers it; width = plane width in m. Default rotation stands the plane up facing -Y (stick it on the wall)."""
    files = sorted(f for f in os.listdir(seq_dir) if f.endswith(".png"))
    img = bpy.data.images.load(os.path.join(seq_dir, files[0]), check_existing=False)
    img.source = "SEQUENCE"
    x0, y0, x1, y1 = crop or (0, 0, 1920, 1080)
    h = width * (y1 - y0) / (x1 - x0)
    bpy.ops.mesh.primitive_plane_add(size=1)
    o = bpy.context.active_object
    o.name = name
    o.data.transform(Matrix.Diagonal((width, h, 1, 1)))
    uv = o.data.uv_layers.active.data
    for loop in o.data.loops:
        u, v = uv[loop.index].uv
        uv[loop.index].uv = ((x0 + u * (x1 - x0)) / 1920.0, 1 - (y0 + (1 - v) * (y1 - y0)) / 1080.0)
    for c in o.users_collection:
        c.objects.unlink(o)
    _coll().objects.link(o)
    o.location, o.rotation_euler = location, rotation
    m = bpy.data.materials.new(name + "_Mat")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.image_user.frame_duration = len(files)
    tex.image_user.frame_start = frame_start
    tex.image_user.use_auto_refresh = True
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs[1].default_value = strength
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(tex.outputs["Color"], em.inputs[0])
    nt.links.new(tex.outputs["Alpha"], mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(em.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
        try:
            setattr(m, attr, val)
        except Exception:
            pass
    o.data.materials.append(m)
    o.visible_shadow = False
    return o
