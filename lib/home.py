# home.py - interior sets for the "weakest person" voiceover video (new module, built on toonlib; no other lib changed).
#   import home as HM
#   r = HM.build_bedroom()                  # room + bed + pillow + nightstand + window; hero lies at r["hero_loc"]
#   ph = HM.build_phone(loc, rot)           # phone lying flat, screen up, "7:00" alarm; HM.ring_phone(ph, f0, f1)
#   HM.build_glass(loc, fill=0.5); HM.build_blanket(...); HM.lay_hero(h, r)   # hero on his back, head on pillow
# Layout (m): bed along Y, head end at +Y against the back wall (y=+1.30). Mattress top z=0.55, x -0.80..0.80.
# Nightstand on +X (hero's left), window in the +X wall (x=+2.4). Floor z=0. Walls do not cast shadows.
import math, random
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler, Quaternion
import toonlib as T

MAT_TOP = 0.55
BED_Y0, BED_Y1 = -1.10, 1.05
BED_X = 0.80
WALL_Y = 1.30
WALL_X = 2.40
STAND = Vector((1.18, 0.78, 0.0))
STAND_TOP = 0.60
FEET_Y = -0.62
PROP_DEG = 38.0

_M = {}


def _mat(key, color, **kw):
    if key not in _M or _M[key].name not in bpy.data.materials:
        _M[key] = T.toon("Home_" + key, color, **kw)
    return _M[key]


def _flat(key, color, strength=1.0):
    k = "flat_" + key
    if k not in _M or _M[k].name not in bpy.data.materials:
        _M[k] = T.flat("Home_" + k, color, strength)
    return _M[k]


def _coll(name="Home"):
    c = bpy.data.collections.get(name)
    if not c:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def _link(ob, coll):
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    coll.objects.link(ob)
    return ob


def _box(name, loc, half, mat, coll, outline=0.006, bevel=0.0, shadow=True, subsurf=0):
    ob = T.prim("cube", name, mat, loc=loc, size=half, outline=outline, shadow=shadow, subsurf=subsurf)
    if bevel:
        b = ob.modifiers.new("Bevel", "BEVEL")
        b.width, b.segments = bevel, 3
        ob.modifiers.move(len(ob.modifiers) - 1, 0)
        ob.data.polygons.foreach_set("use_smooth", [True] * len(ob.data.polygons))
    return _link(ob, coll)


def _mesh(name, V, F, mat, coll, outline=0.0, smooth=True, shadow=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in V], [], [tuple(f) for f in F])
    me.update()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return T.finish(ob, name, mat, ob.location.copy(), (0, 0, 0), outline, smooth, 0, None, shadow)


def _grid(nx, ny, fn):
    """height-field grid: fn(i/nx, j/ny) -> (x, y, z)"""
    V, F = [], []
    for j in range(ny + 1):
        for i in range(nx + 1):
            V.append(fn(i / nx, j / ny))
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            F.append((a, a + 1, a + nx + 2, a + nx + 1))
    return V, F


def _plank_base(c1, c2, scale=6.0):
    def base(nt):
        g, sep = T.pos_sep(nt)
        n = T.noise(nt, scale, g.outputs["Position"], 2.0)
        return T.ramp3(nt, n.outputs["Fac"], [(0.35, c1), (0.5, c2), (0.65, c1)])
    return base


def _planks_base(c1, c2, c3, width=0.16):
    def base(nt):
        g, sep = T.pos_sep(nt)
        w = nt.nodes.new("ShaderNodeTexWave")
        w.wave_type, w.bands_direction, w.wave_profile = "BANDS", "X", "SAW"
        w.inputs["Scale"].default_value = 0.314 / width
        w.inputs["Distortion"].default_value = 0.0
        nt.links.new(g.outputs["Position"], w.inputs["Vector"])
        n = T.noise(nt, 3.0, g.outputs["Position"], 1.0)
        mx = T.mix_rgba(nt, "MIX", None)
        nt.links.new(n.outputs["Fac"], mx.inputs[0])
        r1 = T.ramp3(nt, w.outputs["Fac"], [(0.0, c1), (0.93, c2), (0.97, c3)])
        return r1
    return base


def _stripes_base(c1, c2, freq=9.0, axis="X"):
    def base(nt):
        g, sep = T.pos_sep(nt)
        w = nt.nodes.new("ShaderNodeTexWave")
        w.wave_type = "BANDS"
        w.bands_direction = axis
        w.inputs["Scale"].default_value = freq
        w.inputs["Distortion"].default_value = 0.0
        nt.links.new(g.outputs["Position"], w.inputs["Vector"])
        return T.ramp3(nt, w.outputs["Fac"], [(0.48, c1), (0.5, c2), (0.98, c2)])
    return base


# --------------------------------------------------------------------------------------------- room + bed
def build_bedroom(window_sky=("#7fb5ec", "#d9ecfb"), night=False):
    coll = _coll()
    r = {"collection": coll}
    wall = _mat("wall", "#e9d9c4", rim=False, paint=True, paint_amt=0.05)
    wall2 = _mat("wall2", "#d8c7e0", rim=False, paint=True, paint_amt=0.05)
    floor = _mat("floor", "#b07a4e", base=_planks_base("#b98455", "#a77246", "#6e4630"), rim=False, paint=True)
    trim = _mat("trim", "#f4efe6", rim=False)
    wood = _mat("wood", "#8c5a3a", rim=True, rim_amt=0.7)
    wood2 = _mat("wood2", "#a8714a", rim=True, rim_amt=0.7)
    sheet = _mat("sheet", "#eef1fb", rim=True, rim_amt=0.6, threshold=0.45)
    pillow = _mat("pillow", "#f6f3ff", rim=True, rim_amt=0.55, threshold=0.42)
    rug = _mat("rug", "#5d7fc0", base=_stripes_base("#4f6fb0", "#6a8fcf", 7.0), rim=False)
    # floor + walls (no shadows from walls: cartoon interior, the sun lamp comes "through the window")
    r["floor"] = _box("Home_Floor", (0, -1.0, -0.05), (WALL_X + 0.1, 4.5, 0.05), floor, coll, outline=0, shadow=False)
    r["wall_back"] = _box("Home_WallBack", (0, WALL_Y + 0.05, 1.5), (WALL_X + 0.1, 0.05, 1.6), wall, coll, outline=0,
                          shadow=False)
    # +X wall with a window hole (4 boxes around it)
    wx0, wx1, wz0, wz1, wy0, wy1 = 0.95, 2.05, -0.35, 0.85, -0.9, 0.55
    WX = WALL_X + 0.05
    # simpler: real window z range
    z0, z1 = wx0, wx1
    _box("Home_WallR_Lo", (WX, -1.6, z0 / 2), (0.05, 2.95, z0 / 2), wall2, coll, outline=0, shadow=False)
    _box("Home_WallR_Hi", (WX, -1.6, (z1 + 3.1) / 2), (0.05, 2.95, (3.1 - z1) / 2), wall2, coll, outline=0,
         shadow=False)
    _box("Home_WallR_Fr", (WX, (wy0 - 4.55) / 2, (z0 + z1) / 2), (0.05, (wy0 + 4.55) / 2, (z1 - z0) / 2), wall2,
         coll, outline=0, shadow=False)
    _box("Home_WallR_Bk", (WX, (wy1 + WALL_Y + 0.1) / 2, (z0 + z1) / 2), (0.05, (WALL_Y + 0.1 - wy1) / 2,
         (z1 - z0) / 2), wall2, coll, outline=0, shadow=False)
    _box("Home_WallL", (-WALL_X - 0.05, -1.6, 1.5), (0.05, 2.95, 1.6), wall, coll, outline=0, shadow=False)
    # baseboards
    _box("Home_BaseB", (0, WALL_Y - 0.01, 0.06), (WALL_X, 0.015, 0.06), trim, coll, outline=0.004, shadow=False)
    _box("Home_BaseR", (WALL_X - 0.01, -1.6, 0.06), (0.015, 2.9, 0.06), trim, coll, outline=0.004, shadow=False)
    # window frame + sill + cross bars + sky card outside
    fr = 0.045
    for nm, loc, half in (("T", (WX - 0.06, (wy0 + wy1) / 2, z1), (0.06, (wy1 - wy0) / 2 + fr, fr)),
                          ("B", (WX - 0.08, (wy0 + wy1) / 2, z0), (0.09, (wy1 - wy0) / 2 + 0.08, fr)),
                          ("F", (WX - 0.06, wy0, (z0 + z1) / 2), (0.06, fr, (z1 - z0) / 2)),
                          ("K", (WX - 0.06, wy1, (z0 + z1) / 2), (0.06, fr, (z1 - z0) / 2)),
                          ("V", (WX - 0.03, (wy0 + wy1) / 2, (z0 + z1) / 2), (0.03, 0.02, (z1 - z0) / 2)),
                          ("H", (WX - 0.03, (wy0 + wy1) / 2, (z0 + z1) / 2 + 0.05), (0.03, (wy1 - wy0) / 2, 0.02))):
        _box("Home_Win" + nm, loc, half, trim, coll, outline=0.005, shadow=False)
    sky = bpy.data.materials.new("Home_WinSky")
    nt = sky.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = T.lin(window_sky[1])
    ramp.color_ramp.elements[1].color = T.lin(window_sky[0])
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], em.inputs[0])
    em.inputs[1].default_value = 1.0
    nt.links.new(em.outputs[0], out.inputs[0])
    card = T.prim("cube", "Home_WinSkyCard", sky, loc=(WX + 1.5, (wy0 + wy1) / 2, (z0 + z1) / 2),
                  size=(0.01, 3.0, 1.6), shadow=False)
    _link(card, coll)
    # a tree blob + roofs outside the window (flat paint)
    tree = _mat("tree_out", "#6fa860", rim=False, threshold=0.4)
    for i, (y, z, s) in enumerate(((-0.55, 1.25, 0.55), (0.1, 1.05, 0.45), (-0.1, 1.6, 0.5))):
        t = T.prim("sphere", "Home_OutTree%d" % i, tree, loc=(WX + 1.2, y, z), size=(0.2, s, s * 0.85),
                   outline=0.01, shadow=False)
        _link(t, coll)
    r["window"] = dict(x=WX, y0=wy0, y1=wy1, z0=z0, z1=z1)
    # curtains (two wavy panels)
    cur = _mat("curtain", "#e7b25a", rim=False, threshold=0.45)
    for k, (ya, yb) in enumerate(((wy0 - 0.25, wy0 + 0.12), (wy1 - 0.12, wy1 + 0.25))):
        def cfn(u, v, ya=ya, yb=yb):
            y = ya + (yb - ya) * u
            return (WX - 0.14 + 0.035 * math.sin(u * math.pi * 5), y, z0 - 0.15 + (z1 + 0.25 - z0 + 0.15) * v)
        V, F = _grid(24, 6, cfn)
        c = _mesh("Home_Curtain%d" % k, V, F, cur, coll, outline=0.006, shadow=False)
        c.modifiers.new("Solid", "SOLIDIFY").thickness = 0.01
        c.modifiers.move(len(c.modifiers) - 1, 0)
    rod = _box("Home_CurtRod", (WX - 0.14, (wy0 + wy1) / 2, z1 + 0.27), (0.015, (wy1 - wy0) / 2 + 0.35, 0.015),
               wood, coll, outline=0.004, shadow=False)
    # rug
    rg = T.prim("cube", "Home_Rug", rug, loc=(0.9, -1.55, 0.006), size=(0.75, 0.55, 0.006), outline=0.0,
                shadow=False)
    _link(rg, coll)
    # bed frame
    _box("Home_BedBase", (0, (BED_Y0 + BED_Y1) / 2, 0.24), (BED_X + 0.06, (BED_Y1 - BED_Y0) / 2 + 0.04, 0.10), wood,
         coll, outline=0.007, bevel=0.015)
    for sx in (-1, 1):
        for y in (BED_Y0 - 0.02, BED_Y1 + 0.02):
            _box("Home_BedLeg", (sx * (BED_X - 0.0), y, 0.08), (0.04, 0.04, 0.08), wood, coll, outline=0.005)
    _box("Home_Headboard", (0, BED_Y1 + 0.13, 0.72), (BED_X + 0.1, 0.05, 0.50), wood2, coll, outline=0.008,
         bevel=0.03)
    _box("Home_HeadboardCap", (0, BED_Y1 + 0.13, 1.24), (BED_X + 0.14, 0.07, 0.035), wood, coll, outline=0.006,
         bevel=0.012)
    _box("Home_Footboard", (0, BED_Y0 - 0.10, 0.48), (BED_X + 0.08, 0.04, 0.22), wood2, coll, outline=0.007,
         bevel=0.02)
    # mattress (rounded) + fitted sheet
    m = _box("Home_Mattress", (0, (BED_Y0 + BED_Y1) / 2, MAT_TOP - 0.10), (BED_X, (BED_Y1 - BED_Y0) / 2, 0.10),
             sheet, coll, outline=0.006, bevel=0.06)
    r["mattress"] = m
    # pillow: squashed rounded box with a dent
    def pfn(u, v):
        x = (u - 0.5) * 1.15
        y = BED_Y1 - 0.30 + (v - 0.5) * 0.48
        return (x, y, 0)
    pl = T.prim("sphere", "Home_Pillow", pillow, loc=(0, BED_Y1 - 0.30, MAT_TOP + 0.07), size=(0.55, 0.24, 0.09),
                outline=0.007)
    bm = bmesh.new()
    bm.from_mesh(pl.data)
    for v in bm.verts:   # flatter top/bottom, dent where the head lies
        v.co.z = math.copysign(abs(v.co.z) ** 0.7, v.co.z)
        d = math.hypot(v.co.x * 0.55 / 0.35, v.co.y * 0.24 / 0.2)
        if v.co.z > 0 and d < 1.0:
            v.co.z -= 0.45 * (1 - d * d)
    bm.to_mesh(pl.data)
    bm.free()
    _link(pl, coll)
    r["pillow"] = pl
    pl2 = T.prim("sphere", "Home_PillowBack", pillow, loc=(0, BED_Y1 - 0.12, MAT_TOP + 0.30),
                 size=(0.58, 0.11, 0.30), rot=(math.radians(-30), 0, 0), outline=0.007)
    _link(pl2, coll)
    # nightstand + drawer + knob + lamp
    S = STAND
    _box("Home_Stand", (S.x, S.y, STAND_TOP / 2), (0.24, 0.22, STAND_TOP / 2), wood2, coll, outline=0.007, bevel=0.012)
    _box("Home_StandTop", (S.x, S.y, STAND_TOP + 0.015), (0.26, 0.24, 0.015), wood, coll, outline=0.005, bevel=0.006)
    _box("Home_Drawer", (S.x - 0.235, S.y, 0.40), (0.012, 0.19, 0.09), wood, coll, outline=0.004, bevel=0.005)
    kn = T.prim("sphere", "Home_Knob", _mat("brass", "#e4b54c", hi=True), loc=(S.x - 0.255, S.y, 0.40),
                size=(0.018, 0.018, 0.018), outline=0.003)
    _link(kn, coll)
    lampb = _mat("lampbase", "#5b6fb3", rim=True, hi=True)
    shade = _mat("lampshade", "#f6e3b0", rim=False, threshold=0.3)
    b1 = T.prim("cyl", "Home_LampBase", lampb, loc=(S.x + 0.09, S.y + 0.10, STAND_TOP + 0.04), size=(0.06, 0.06, 0.04),
                outline=0.004, subsurf=1)
    b2 = T.limb("Home_LampStem", (S.x + 0.09, S.y + 0.10, STAND_TOP + 0.06), (S.x + 0.09, S.y + 0.10, STAND_TOP + 0.30),
                0.012, lampb, outline=0.003)
    b3 = T.prim("cone", "Home_LampShade", shade, loc=(S.x + 0.09, S.y + 0.10, STAND_TOP + 0.36),
                size=(1, 1, 0.09), r1=0.13, r2=0.08, outline=0.005)
    for o in (b1, b2, b3):
        _link(o, coll)
    # framed picture on the back wall
    fr_m = _mat("frame", "#3b3550", rim=False)
    pic = _mat("pic", "#9ccf9a", base=_stripes_base("#86bde3", "#9ccf9a", 2.0, "Z"), rim=False)
    _box("Home_PicFrame", (-1.25, WALL_Y - 0.02, 1.55), (0.36, 0.02, 0.27), fr_m, coll, outline=0.004, shadow=False)
    _box("Home_Pic", (-1.25, WALL_Y - 0.045, 1.55), (0.31, 0.005, 0.22), pic, coll, outline=0, shadow=False)
    r["hero_loc"] = Vector((0.0, BED_Y1 - 0.30 - 1.42, MAT_TOP + 0.15))
    r["stand_top"] = Vector((S.x, S.y, STAND_TOP + 0.03))
    return r


# --------------------------------------------------------------------------------------------- hero in bed
def lay_hero(h, room, hide_cuffs=True, prop_deg=PROP_DEG):
    """Hero on his back, propped on the pillows (prop_deg up from flat), legs flat on the mattress."""
    import hero as H
    root = h["root"]
    phi = math.radians(-90 + prop_deg)
    head_t = Vector((0.0, BED_Y1 - 0.30, MAT_TOP + 0.43))
    hc = Vector((0, 0, 1.42))
    off = Vector((0, -hc.z * math.sin(phi), hc.z * math.cos(phi)))
    root.location = head_t - off
    root.rotation_euler = (phi, 0, 0)
    if hide_cuffs:
        for key in ("cuffs", "ankle_cuffs"):
            for side in (h.get(key) or {}).values():
                for o in (side if isinstance(side, (list, tuple)) else [side]):
                    o.hide_render = o.hide_viewport = True
    for ob in h["collection"].all_objects:   # under the duvet: no cast shadows from the body
        if ob.type == "MESH" and not ob.name.startswith(("Hero_Head", "Hero_Face")):
            ob.visible_shadow = False
    bpy.context.view_layer.update()
    rig = h["rig"]
    for sd in ("L", "R"):
        sx = 1 if sd == "L" else -1
        H.aim_bone(rig, "thigh." + sd, (sx * 0.06, -1.0, -0.06), 1)
        H.aim_bone(rig, "shin." + sd, (sx * 0.02, -1.0, -0.03), 1)
    bpy.context.view_layer.update()
    return root


def arm_on_sheet(h, side="L", reach=0.0, frame=None):
    """Arm lying beside the body on top of the blanket; reach 0..1 slides the hand out toward the nightstand."""
    import hero as H
    rig = h["rig"]
    sx = 1 if side == "L" else -1
    H.aim_bone(rig, "upper_arm." + side, (sx * (0.55 + 0.35 * reach), -1.0, -0.30), frame)
    H.aim_bone(rig, "forearm." + side, (sx * (0.30 + 0.9 * reach), -1.0 + 0.75 * reach, 0.02), frame)
    H.aim_bone(rig, "hand." + side, (sx * (0.25 + 0.7 * reach), -1.0 + 0.85 * reach, -0.10), frame)
    return rig


def lerp_(a, b, t):
    return a + (b - a) * t


def _height_map(objs, x0, x1, y0, y1, nx, ny, skip_groups=("arm", "hand", "f_", "shoulder")):
    """max z of the evaluated meshes `objs` binned on an nx x ny grid (world), arm/hand vertices skipped."""
    import numpy as np
    Hm = np.full((ny + 1, nx + 1), -1.0)
    dg = bpy.context.evaluated_depsgraph_get()
    for ob in objs:
        skip = set()
        if skip_groups:
            idx = [g.index for g in ob.vertex_groups if any(k == g.name for k in skip_groups)]
            if idx:
                for v in ob.data.vertices:
                    w_skip = sum(g.weight for g in v.groups if g.group in idx)
                    w_all = sum(g.weight for g in v.groups) or 1.0
                    if w_skip / w_all > 0.35:
                        skip.add(v.index)
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        M = ob.matrix_world
        for v in me.vertices:
            if v.index in skip:
                continue
            p = M @ v.co
            i = int(round((p.x - x0) / (x1 - x0) * nx))
            j = int(round((p.y - y0) / (y1 - y0) * ny))
            if 0 <= i <= nx and 0 <= j <= ny and p.z > Hm[j, i]:
                Hm[j, i] = p.z
        ev.to_mesh_clear()
    # dilate + blur so the duvet drapes softly
    for _ in range(3):
        P = np.pad(Hm, 1, mode="edge")
        Hm = np.maximum.reduce([P[1:-1, 1:-1], P[:-2, 1:-1], P[2:, 1:-1], P[1:-1, :-2], P[1:-1, 2:]])
    Hd = Hm.copy()
    for _ in range(20):
        P = np.pad(Hm, 1, mode="edge")
        Hm = (P[1:-1, 1:-1] * 4 + P[:-2, 1:-1] + P[2:, 1:-1] + P[1:-1, :-2] + P[1:-1, 2:]) / 8.0
        Hm = np.maximum(Hm, Hd)
    return Hm


def build_blanket(room, top=0.30, color="#7fa6e0", hero=None, lift=0.035, skip=(), x_max=None):
    """Duvet over the hero up to y=top. Drapes over the body (height map of the posed hero, arms excluded)
    and over the mattress sides."""
    import numpy as np
    coll = room["collection"]
    m = _mat("blanket", color, rim=False, threshold=0.42, paint=True, paint_amt=0.03)
    y0 = BED_Y0 - 0.06
    W = BED_X + 0.07
    NX, NY = 64, 56
    Hm = None
    if hero is not None:
        def flat_objs(x):
            if isinstance(x, dict):
                return [o for v in x.values() for o in flat_objs(v)]
            if isinstance(x, (list, tuple)):
                return [o for v in x for o in flat_objs(v)]
            return [x] if (x is not None and getattr(x, "type", "") == "MESH") else []
        objs = flat_objs([hero["body"], hero["clothes"], hero["shoes"]])
        Hm = _height_map(objs, -W, W, y0, top, NX, NY, skip_groups=tuple(skip))

    def fn(u, v):
        i, j = int(round(u * NX)), int(round(v * NY))
        x = -W + 2 * W * u
        y = y0 + (top - y0) * v
        z = MAT_TOP + 0.02
        if Hm is not None and Hm[j, i] > 0:
            z = max(z, Hm[j, i] + lift)
        if x_max is not None and x > x_max - 0.12:   # turned back on the arm side: rolls down onto the sheet
            k = min(1.0, (x - (x_max - 0.12)) / 0.12)
            z = lerp_(z, MAT_TOP + 0.04, k)
            x = min(x, x_max)
        elif abs(x) > BED_X - 0.05:   # drape over the side
            k = (abs(x) - (BED_X - 0.05)) / 0.12
            z = min(z, MAT_TOP + 0.03) - 0.30 * min(1.0, k) ** 1.5
            x = math.copysign(min(abs(x), BED_X + 0.03), x)
        z += 0.010 * math.sin(u * 37.0 + v * 9.0) * math.sin(v * 21.0)   # soft wrinkles
        return (x, y, z)
    V, F = _grid(NX, NY, fn)
    b = _mesh("Home_Blanket", V, F, m, coll, outline=0.005)
    b.visible_shadow = False
    s = b.modifiers.new("Thick", "SOLIDIFY")
    s.thickness, s.offset = 0.03, -1
    b.modifiers.move(len(b.modifiers) - 1, 0)
    fold = _mat("blanket_fold", "#f2f0fb", rim=False, threshold=0.4)

    def ffn(u, v):
        p = fn(u, 1.0)
        return (p[0], top - 0.12 + 0.13 * v, p[2] + 0.025 + 0.02 * math.sin(v * math.pi))
    V, F = _grid(NX, 4, ffn)
    f = _mesh("Home_BlanketFold", V, F, fold, coll, outline=0.006)
    s = f.modifiers.new("Thick", "SOLIDIFY")
    s.thickness, s.offset = 0.02, -1
    f.modifiers.move(len(f.modifiers) - 1, 0)
    return b


# --------------------------------------------------------------------------------------------- props
def build_phone(loc, rot=(0, 0, 0), name="Home_Phone", time_text="7:00", label="ALARM"):
    coll = _coll()
    root = bpy.data.objects.new(name, None)
    coll.objects.link(root)
    root.location, root.rotation_euler = loc, rot
    body = _mat("phone_body", "#2b2a3d", rim=True, rim_amt=0.65, hi=True)
    T.OUTLINE_EVEN = True
    b = T.prim("cube", name + "_Body", body, loc=(0, 0, 0.0045), size=(0.038, 0.078, 0.0045), outline=0.002,
               subsurf=0, parent=root)
    bev = b.modifiers.new("Bevel", "BEVEL")
    bev.width, bev.segments = 0.006, 4
    b.modifiers.move(len(b.modifiers) - 1, 0)
    T.OUTLINE_EVEN = False
    _link(b, coll)
    # screen: emission with a strength we can pulse
    scr = bpy.data.materials.new(name + "_ScreenMat")
    nt = scr.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs[0].default_value = T.lin("#4a73d8")
    em.inputs[1].default_value = 1.0
    nt.links.new(em.outputs[0], out.inputs[0])
    s = T.prim("cube", name + "_Screen", scr, loc=(0, 0, 0.0093), size=(0.034, 0.072, 0.0004), parent=root,
               shadow=False)
    _link(s, coll)
    white = _flat("phone_txt", "#ffffff", 1.4)
    t1 = T.text(name + "_Time", time_text, white, (0, 0.022, 0.0099), (0, 0, 0), 0.026, parent=root)
    t2 = T.text(name + "_Label", label, white, (0, -0.002, 0.0099), (0, 0, 0), 0.008, parent=root)
    # slide-to-stop pill + bell ring
    pill = _flat("phone_pill", "#e85a5a", 1.2)
    p = T.prim("cube", name + "_Pill", pill, loc=(0, -0.045, 0.0099), size=(0.022, 0.006, 0.0002), parent=root,
               shadow=False)
    ring = T.prim("torus", name + "_Bell", white, loc=(0, -0.020, 0.0099), R=0.007, r=0.0012, parent=root,
                  shadow=False)
    for o in (t1, t2, p, ring):
        _link(o, coll)
    return {"root": root, "screen": scr, "emit": em, "body": b, "base": Vector(loc), "rot": Euler(rot)}


def ring_phone(ph, f0, f1, period=6, amp=0.0035, pulse=True):
    """Vibrate on the nightstand (24-fps frames f0..f1, buzz on/off), screen pulses."""
    root, em = ph["root"], ph["emit"]
    base, rot = ph["base"], ph["rot"]
    for f in range(f0, f1 + 1):
        on = ((f - f0) // period) % 2 == 0
        a = amp if on else 0.0
        root.location = base + Vector((math.sin(f * 2.7) * a, math.cos(f * 3.3) * a, 0))
        root.rotation_euler = Euler((rot.x, rot.y, rot.z + (0.05 * math.sin(f * 2.1) if on else 0.0)))
        root.keyframe_insert("location", frame=f)
        root.keyframe_insert("rotation_euler", frame=f)
        if pulse:
            em.inputs[1].default_value = 1.6 if on else 1.0
            em.inputs[1].keyframe_insert("default_value", frame=f)


def build_glass(loc, fill=0.5, name="Home_Glass"):
    coll = _coll()
    gl = bpy.data.materials.new(name + "_Mat")
    nt = gl.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs[0].default_value = T.lin("#dff0ff")
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs[0].default_value = 0.25
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lw.outputs["Facing"], mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    gl.surface_render_method = "BLENDED"
    H = 0.12
    g = T.prim("cyl", name, gl, loc=(loc[0], loc[1], loc[2] + H / 2), size=(0.035, 0.035, H / 2), outline=0.0025,
               shadow=False, seg=32)
    g.data.polygons.foreach_set("use_smooth", [True] * len(g.data.polygons))
    _link(g, coll)
    water = _mat("water", "#8fc8f0", rim=False, threshold=0.3, hi=True)
    w = T.prim("cyl", name + "_Water", water, loc=(loc[0], loc[1], loc[2] + H * fill / 2 + 0.004),
               size=(0.031, 0.031, H * fill / 2), outline=0.0, shadow=False, seg=32)
    _link(w, coll)
    return g


def build_ceiling_light_none():
    return None


# --------------------------------------------------------------------------------------------- concept props
def _emit(name, color, strength=1.0, alpha=None):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs[0].default_value = T.lin(color)
    em.inputs[1].default_value = strength
    if alpha is None:
        nt.links.new(em.outputs[0], out.inputs[0])
    else:
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mx = nt.nodes.new("ShaderNodeMixShader")
        mx.inputs[0].default_value = alpha
        nt.links.new(tr.outputs[0], mx.inputs[1])
        nt.links.new(em.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], out.inputs[0])
        m.surface_render_method = "BLENDED"
    return m


def build_heart(loc, size=0.12, name="Home_Heart", glow=0.0):
    """Cartoon heart (metaball union -> mesh), red cel with highlight, faces -Y. Returns root empty."""
    coll = _coll()
    root = bpy.data.objects.new(name, None)
    coll.objects.link(root)
    root.location = loc
    mb = bpy.data.metaballs.new(name + "_MB")
    mb.resolution = mb.render_resolution = 0.02
    for x, z, r in ((-0.36, 0.22, 0.62), (0.36, 0.22, 0.62)):
        e = mb.elements.new()
        e.co, e.radius = (x, 0, z), r
        e.stiffness = 2.0
    e = mb.elements.new(type="ELLIPSOID")
    e.co, e.radius = (0, 0, -0.22), 0.75
    e.size_x, e.size_y, e.size_z = 0.62, 0.45, 0.85
    e.stiffness = 2.0
    e.rotation = (1, 0, 0, 0)
    mob = bpy.data.objects.new(name + "_Meta", mb)
    coll.objects.link(mob)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(mob.evaluated_get(dg))
    bpy.data.objects.remove(mob)
    # pull the bottom into a point, flatten front/back
    for v in me.vertices:
        if v.co.z < -0.2:
            k = min(1.0, (-0.2 - v.co.z) / 0.8)
            v.co.x *= 1 - 0.85 * k
            v.co.y *= 1 - 0.6 * k
        v.co.y *= 0.62
    ob = bpy.data.objects.new(name + "_Body", me)
    coll.objects.link(ob)
    red = T.toon(name + "_Mat", "#e2363f", rim=True, rim_amt=0.5, hi=True, hi_amt=0.6, threshold=0.45)
    if glow:
        nt = red.node_tree
        out = [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"][0]
        src = out.inputs[0].links[0].from_socket
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs[0].default_value = T.lin("#ff5a5a")
        em.inputs[1].default_value = glow
        add = nt.nodes.new("ShaderNodeAddShader")
        nt.links.new(src, add.inputs[0])
        nt.links.new(em.outputs[0], add.inputs[1])
        nt.links.new(add.outputs[0], out.inputs[0])
    T.finish(ob, name + "_Body", red, (0, 0, 0), (0, 0, 0), 0.03, True, 1, root)
    ob.scale = (size, size, size)
    ob.modifiers["Outline"].thickness = 0.03
    return root


def beat(root, f0, f1, bpm=66, fps=24, amp=0.14, base=1.0):
    """lub-dub pulse on the root scale, 24-fps frames."""
    per = fps * 60.0 / bpm
    for f in range(f0, f1 + 1):
        t = ((f - f0) % per) / per
        p = math.exp(-((t - 0.05) / 0.05) ** 2) + 0.6 * math.exp(-((t - 0.25) / 0.05) ** 2)
        s = base * (1 + amp * p)
        root.scale = (s, s, s)
        root.keyframe_insert("scale", frame=f)


def build_ecg(start, length=3.0, height=0.35, name="Home_ECG", color="#5dffa0", beats=4):
    """Glowing ECG trace (bevelled curve along +X at `start`), animate with draw_ecg."""
    coll = _coll()
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    sp = cu.splines.new("POLY")
    pts = []
    n = 60 * beats
    for i in range(n + 1):
        t = i / n
        ph = (t * beats) % 1.0
        z = 0.0
        if 0.30 < ph < 0.34: z = -0.15 * height
        elif 0.34 <= ph < 0.38: z = 1.0 * height
        elif 0.38 <= ph < 0.42: z = -0.35 * height
        elif 0.55 < ph < 0.70: z = 0.22 * height * math.sin((ph - 0.55) / 0.15 * math.pi)
        pts.append((start[0] + length * t, start[1], start[2] + z))
    sp.points.add(len(pts) - 1)
    for p, c in zip(sp.points, pts):
        p.co = (c[0], c[1], c[2], 1)
    cu.bevel_depth = 0.012
    cu.bevel_resolution = 2
    ob = bpy.data.objects.new(name, cu)
    coll.objects.link(ob)
    ob.data.materials.append(_emit(name + "_Mat", color, 4.0))
    ob.visible_shadow = False
    return ob


def draw_ecg(ob, f0, f1):
    cu = ob.data
    cu.bevel_factor_start = 0.0
    cu.bevel_factor_end = 0.0
    cu.keyframe_insert("bevel_factor_end", frame=f0)
    cu.bevel_factor_end = 1.0
    cu.keyframe_insert("bevel_factor_end", frame=f1)


def build_dial(loc, rot_z=0.0, scale=1.0, label="STRENGTH", name="Home_Dial"):
    """Giant volume knob on a cream panel, 0..10 scale (local -Y = front). Returns dict(root, knob)."""
    coll = _coll()
    root = bpy.data.objects.new(name, None)
    coll.objects.link(root)
    root.location, root.rotation_euler, root.scale = loc, (0, 0, rot_z), (scale, scale, scale)
    panel = _mat("dial_panel", "#f3e9d2", rim=False, threshold=0.4)
    knobm = _mat("dial_knob", "#3c3a55", rim=True, rim_amt=0.6, hi=True)
    cap = _mat("dial_cap", "#b9bdd6", rim=True, hi=True)
    ink = _flat("dial_ink", "#2a2740")
    redf = _flat("dial_red", "#e2363f")
    grnf = _flat("dial_green", "#3faa55")
    pb = T.prim("cube", name + "_Panel", panel, loc=(0, 0.08, 0), size=(1.35, 0.06, 1.35), outline=0.012, parent=root)
    bev = pb.modifiers.new("Bevel", "BEVEL"); bev.width, bev.segments = 0.12, 4
    pb.modifiers.move(len(pb.modifiers) - 1, 0)
    pb.data.polygons.foreach_set("use_smooth", [True] * len(pb.data.polygons))
    k = bpy.data.objects.new(name + "_Knob", None)
    coll.objects.link(k)
    k.parent = root
    kb = T.prim("cyl", name + "_KnobBody", knobm, loc=(0, -0.12, 0), size=(0.62, 0.62, 0.14), rot=(math.pi / 2, 0, 0),
                outline=0.012, subsurf=0, parent=k, seg=48)
    kc = T.prim("cyl", name + "_KnobCap", cap, loc=(0, -0.27, 0), size=(0.50, 0.50, 0.02), rot=(math.pi / 2, 0, 0),
                outline=0.008, parent=k, seg=48)
    for i in range(24):   # grip ridges
        a = i / 24 * 2 * math.pi
        T.prim("cube", name + "_Ridge", knobm, loc=(0.63 * math.cos(a), -0.12, 0.63 * math.sin(a)),
               size=(0.025, 0.13, 0.04), rot=(0, -a, 0), outline=0.0, parent=k)
    T.prim("cube", name + "_Pointer", redf, loc=(0, -0.295, 0.34), size=(0.03, 0.01, 0.13), parent=k, shadow=False)
    # scale 0..10 over 270 deg (0 at lower-left, 10 at lower-right, clockwise)
    for i in range(11):
        a = math.radians(225 - 27 * i)
        r1, r2 = 0.80, 0.92 if i % 5 else 0.98
        c = (r1 + r2) / 2
        mat = redf if i == 0 else (grnf if i == 10 else ink)
        T.prim("cube", name + "_Tick%d" % i, mat, loc=(c * math.cos(a), 0.015, c * math.sin(a)),
               size=((r2 - r1) / 2, 0.005, 0.018), rot=(0, -a, 0), parent=root, shadow=False)
        t = T.text(name + "_Num%d" % i, str(i), mat, (1.10 * math.cos(a), 0.01, 1.10 * math.sin(a)),
                   (math.pi / 2, 0, 0), 0.16, parent=root)
        _link(t, coll)
    lb = T.text(name + "_Label", label, ink, (0, 0.01, -1.12), (math.pi / 2, 0, 0), 0.20, parent=root)
    _link(lb, coll)
    for o in list(coll.objects):
        pass
    return {"root": root, "knob": k}


def set_dial(d, value, frame=None):
    """value 0..10 -> knob angle (pointer up = 5)."""
    a = math.radians(27 * (value - 5))
    d["knob"].rotation_euler = (0, a, 0)
    if frame is not None:
        d["knob"].keyframe_insert("rotation_euler", frame=frame)


def build_baby(loc, rot_z=0.0, name="Home_Baby"):
    """Swaddled newborn (cel, big round head, sleepy eyes) lying on its back, head toward +Y. Returns dict."""
    coll = _coll()
    root = bpy.data.objects.new(name, None)
    coll.objects.link(root)
    root.location, root.rotation_euler = loc, (0, 0, rot_z)
    skin = _mat("baby_skin", "#f1c6a6", rim=True, rim_amt=0.6, threshold=0.42)
    wrap = _mat("baby_wrap", "#f6e58f", rim=True, rim_amt=0.6, threshold=0.42)
    cap = _mat("baby_cap", "#9fd0ee", rim=True, threshold=0.42)
    ink = _flat("baby_ink", "#2a2740")
    blush = _flat("baby_blush", "#f08f8f")
    head = T.prim("sphere", name + "_Head", skin, loc=(0, 0.14, 0.10), size=(0.085, 0.08, 0.075), outline=0.004,
                  parent=root)
    T.prim("sphere", name + "_Cap", cap, loc=(0, 0.19, 0.12), size=(0.088, 0.06, 0.07), outline=0.004, parent=root)
    T.prim("sphere", name + "_Wrap", wrap, loc=(0, -0.05, 0.075), size=(0.10, 0.17, 0.075), outline=0.005,
           parent=root)
    for sx in (-1, 1):   # closed happy eyes (arcs) + blush
        T.prim("torus", name + "_Eye", ink, loc=(sx * 0.028, 0.125, 0.172), rot=(0, 0, 0), R=0.012, r=0.0025,
               parent=root, shadow=False).scale = (1, 0.5, 1)
        T.prim("sphere", name + "_Blush", blush, loc=(sx * 0.045, 0.105, 0.163), size=(0.012, 0.008, 0.004),
               parent=root, shadow=False)
    T.prim("torus", name + "_Mouth", ink, loc=(0, 0.095, 0.168), R=0.008, r=0.0022, parent=root, shadow=False)
    hand = T.prim("sphere", name + "_Hand", skin, loc=(0.065, -0.03, 0.155), size=(0.024, 0.026, 0.021), outline=0.003,
                  parent=root)
    return {"root": root, "hand": hand, "head": head}


def build_light_patch(corners, name="Home_SunPatch", color="#fff1c4", alpha=0.35):
    """Additive-looking sun patch (window light on bed/floor): 4 world corners. Animate its vertices via shape keys."""
    coll = _coll()
    m = _emit(name + "_Mat", color, 1.0, alpha=alpha)
    ob = _mesh(name, corners, [(0, 1, 2, 3)], m, coll, outline=0.0, smooth=False, shadow=False)
    ob.visible_shadow = False
    return ob
