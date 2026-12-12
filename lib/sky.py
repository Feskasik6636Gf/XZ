# sky.py - SKY + FAR BACKGROUND for the "Training Day" cartoon (Blender 5.2, EEVEE).
# build_sky(detail=1.0) -> dict   builds sky dome, sun, clouds, brick campus building, trees, hills, mountains.
# setup_world_sky()               optional: replaces the World shader with a matching gradient.
# All far materials are emission-only "painted" shaders (fake light FAKE_L from upper-left-front,
# soft toon steps, painterly noise, aerial haze toward the horizon colour by camera distance).
# Nothing here adds lights / cameras / compositor or resets the scene. Objects are prefixed Sky_.
import bpy, bmesh, math, random
from mathutils import Vector, Matrix, Euler, noise as mnoise
import toonlib as T

HORIZON = "#b9ddf6"
SKY_TOP, SKY_MID = "#3d74d6", "#5d9be4"
FAKE_L = Vector((-0.55, -0.45, 0.70)).normalized()   # painted key light for far objects (upper-left-front)
CLOUD_L = Vector((-0.50, -0.20, 0.84)).normalized()
HAZE_D = 170.0                                        # haze distance constant (m)
DOME_R = 800.0
SUN_DIST = 700.0
SKY_STOPS = [(0.0, "#d4ebfa"), (0.035, "#b9ddf6"), (0.16, "#8cbdee"), (0.36, "#5d9be4"),
             (0.70, "#3d74d6"), (1.0, "#3466c6")]

# ======================================================================= node helpers
def _nodes(m):
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    nt.nodes.clear()
    return nt

def _newmat(name):
    m = bpy.data.materials.new(name)
    return m, _nodes(m)

def _L(nt, a, b):
    nt.links.new(a, b)

def _set(nt, sock, v):
    if v is None:
        return
    if isinstance(v, str):
        sock.default_value = T.lin(v)
    elif isinstance(v, (int, float)):
        sock.default_value = v
    elif isinstance(v, (tuple, list, Vector)):
        sock.default_value = v
    else:
        _L(nt, v, sock)

def _rgb(nt, hexcol):
    n = nt.nodes.new("ShaderNodeRGB")
    n.outputs[0].default_value = T.lin(hexcol)
    return n.outputs[0]

def _m(nt, op, a=None, b=None, clamp=False):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    n.use_clamp = clamp
    _set(nt, n.inputs[0], a)
    _set(nt, n.inputs[1], b)
    return n.outputs[0]

def _v(nt, op, a=None, b=None, scale=None):
    n = nt.nodes.new("ShaderNodeVectorMath")
    n.operation = op
    _set(nt, n.inputs[0], a)
    _set(nt, n.inputs[1], b)
    if scale is not None:
        _set(nt, n.inputs["Scale"], scale)
    return n.outputs["Value"] if op in ("DOT_PRODUCT", "LENGTH", "DISTANCE") else n.outputs["Vector"]

def _mr(nt, val, a, b, c=0.0, d=1.0, smooth=True):
    n = nt.nodes.new("ShaderNodeMapRange")
    if smooth:
        n.interpolation_type = "SMOOTHSTEP"
    _set(nt, n.inputs[0], val)
    n.inputs[1].default_value, n.inputs[2].default_value = a, b
    n.inputs[3].default_value, n.inputs[4].default_value = c, d
    return n.outputs[0]

def _mix(nt, fac, a, b, blend="MIX"):
    n = T.mix_rgba(nt, blend)
    _set(nt, n.inputs[0], fac)
    _set(nt, n.inputs[6], a)
    _set(nt, n.inputs[7], b)
    return n.outputs[2]

def _sep(nt, vec):
    s = nt.nodes.new("ShaderNodeSeparateXYZ")
    _L(nt, vec, s.inputs[0])
    return s.outputs

def _comb(nt, x, y, z):
    c = nt.nodes.new("ShaderNodeCombineXYZ")
    for i, v in enumerate((x, y, z)):
        _set(nt, c.inputs[i], v)
    return c.outputs[0]

def _noise(nt, vec, scale, detail=4.0, rough=0.55, distort=0.0):
    n = nt.nodes.new("ShaderNodeTexNoise")
    if vec is not None:
        _L(nt, vec, n.inputs["Vector"])
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    n.inputs["Distortion"].default_value = distort
    return n.outputs["Fac"]

def _ramp(nt, fac, stops, interp="LINEAR"):
    r = nt.nodes.new("ShaderNodeValToRGB")
    cr = r.color_ramp
    cr.interpolation = interp
    cr.elements[0].position = stops[0][0]
    cr.elements[1].position = stops[-1][0]
    for p, _ in stops[1:-1]:
        cr.elements.new(p)
    for el, (_, c) in zip(sorted(cr.elements, key=lambda e: e.position), stops):
        el.color = T.lin(c)
    _set(nt, r.inputs[0], fac)
    return r.outputs[0]

def _mood_col(nt, prop, default):
    """v2 (moods): colour read from scene[prop] (linear RGB, set by setup_mood / sets2.setup_mood) via a View-Layer
    attribute; falls back to `default` (hex) when the property is unset -> old renders stay identical."""
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_type = "VIEW_LAYER"
    at.attribute_name = prop
    has = _m(nt, "GREATER_THAN", _v(nt, "LENGTH", at.outputs["Vector"]), 1e-4)
    return _mix(nt, has, default, at.outputs["Vector"])

def _mood_val(nt, prop):
    """float scene[prop] (0 when unset)."""
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_type = "VIEW_LAYER"
    at.attribute_name = prop
    return at.outputs["Fac"]

def _haze(nt, col, hmax, D=HAZE_D, hcol=None):
    if hmax <= 0:
        return col
    if hcol is None:   # v2: mood horizon colour (scene["env_horizon"]), default HORIZON
        hcol = _mood_col(nt, "env_horizon", HORIZON)
    cam = nt.nodes.new("ShaderNodeCameraData")
    e = _m(nt, "DIVIDE", cam.outputs["View Distance"], -D)
    f = _m(nt, "SUBTRACT", 1.0, _m(nt, "EXPONENT", e))
    return _mix(nt, _m(nt, "MULTIPLY", f, hmax), col, hcol)

def _out(nt, col, strength=1.0, alpha=None):
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    _set(nt, em.inputs[0], col)
    em.inputs[1].default_value = strength
    if alpha is None:
        _L(nt, em.outputs[0], out.inputs["Surface"])
    else:
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mx = nt.nodes.new("ShaderNodeMixShader")
        _set(nt, mx.inputs[0], alpha)
        _L(nt, tr.outputs[0], mx.inputs[1])
        _L(nt, em.outputs[0], mx.inputs[2])
        _L(nt, mx.outputs[0], out.inputs["Surface"])

def _blended(m):
    for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
        try:
            setattr(m, attr, val)
        except Exception:
            pass
    m.use_backface_culling = True

# ======================================================================= painted far-object material
def paint(name, lit, shade=None, hi=None, thr=0.0, soft=0.05, hi_thr=0.6, wobble=0.08, wob_scale=0.25,
          tex=0.05, tex_scale=0.12, haze=0.5, L=FAKE_L, blob=0.0, leaf=0.0, leaf_scale=1.0,
          ao_z=0.0, coords="object", objrand=0.0, base=None, haze_d=HAZE_D):
    """Emission 'painted' material: soft toon step(s) from a fake light, painterly value noise, haze.
    lit/shade/hi: hex colours. shade=None -> lit * lavender tint. base(nt, co)-> colour socket overrides lit."""
    m, nt = _newmat(name)
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    co = tc.outputs["Object"] if coords == "object" else geo.outputs["Position"]
    lit_s = base(nt, co) if base else _rgb(nt, lit)
    if shade is None:
        shade_s = _mix(nt, 1.0, lit_s, "#b9b2e0", "MULTIPLY")
    else:
        shade_s = _rgb(nt, shade)
    N = geo.outputs["Normal"]
    if blob:
        d = _v(nt, "NORMALIZE", tc.outputs["Object"])
        N = _v(nt, "NORMALIZE", _v(nt, "ADD", N, _v(nt, "SCALE", d, scale=blob)))
    lam = _v(nt, "DOT_PRODUCT", N, tuple(L))
    if wobble:
        w = _noise(nt, co, wob_scale, 3.0, 0.6, 0.4)
        lam = _m(nt, "ADD", lam, _m(nt, "MULTIPLY", _m(nt, "SUBTRACT", w, 0.5), wobble * 2))
    if leaf:
        vo = nt.nodes.new("ShaderNodeTexVoronoi")
        _L(nt, co, vo.inputs["Vector"])
        vo.inputs["Scale"].default_value = leaf_scale
        lam = _m(nt, "ADD", lam, _m(nt, "MULTIPLY", _m(nt, "SUBTRACT", 0.38, vo.outputs["Distance"]), leaf))
    t = _mr(nt, lam, thr - soft, thr + soft)
    t = _m(nt, "ADD", t, _m(nt, "MULTIPLY", _mood_val(nt, "env_flat"), _m(nt, "SUBTRACT", 0.72, t)))  # v2: overcast flattening
    col = _mix(nt, t, shade_s, lit_s)
    if hi:
        col = _mix(nt, _mr(nt, lam, hi_thr - soft, hi_thr + soft), col, hi)
    if objrand:
        oi = nt.nodes.new("ShaderNodeObjectInfo")
        r = oi.outputs["Random"]
        col = _mix(nt, 1.0, col, _m(nt, "ADD", 1.0 - objrand * 0.5, _m(nt, "MULTIPLY", r, objrand)), "MULTIPLY")
        col = _mix(nt, _m(nt, "MULTIPLY", r, 0.18), col, "#9fbf3a")   # some trees a bit more yellow
    if tex:
        n = _noise(nt, co, tex_scale, 5.0, 0.6, 0.3)
        col = _mix(nt, 1.0, col, _m(nt, "ADD", 1.0 - tex, _m(nt, "MULTIPLY", n, tex * 2)), "MULTIPLY")
    if ao_z:
        z = _sep(nt, geo.outputs["Position"])[2]
        col = _mix(nt, 1.0, col, _mr(nt, z, 0.0, ao_z, 0.80, 1.0), "MULTIPLY")
    col = _haze(nt, col, haze, haze_d)
    col = _mix(nt, 1.0, col, _mood_col(nt, "env_tint", "#ffffff"), "MULTIPLY")   # v2: mood tint (identity unset)
    _out(nt, col)
    m.diffuse_color = T.lin(lit) if lit else (0.5, 0.5, 0.5, 1)
    return m

def ink(name, hexcol, haze=0.5):
    m, nt = _newmat(name)
    _out(nt, _mix(nt, 1.0, _haze(nt, _rgb(nt, hexcol), haze), _mood_col(nt, "env_tint", "#ffffff"), "MULTIPLY"))
    m.use_backface_culling = True
    try:
        m.use_backface_culling_shadow = True
    except Exception:
        pass
    return m

def _ink_hex(fill, k=0.45):
    h = fill.lstrip("#")
    r, g, b = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    nv = (0x22, 0x20, 0x3a)
    return "#%02x%02x%02x" % tuple(int(c * k + n * 0.35) for c, n in zip((r, g, b), nv))

# ======================================================================= mesh builder
class MB:
    """Accumulates primitives into one bmesh with per-face material indices."""
    def __init__(self):
        self.bm = bmesh.new()

    def _tag(self, verts, mat, smooth=False):
        fs = set()
        for v in verts:
            fs.update(v.link_faces)
        for f in fs:
            f.material_index = mat
            f.smooth = smooth
        return list(fs)

    def box(self, x0, x1, y0, y1, z0, z1, mat):
        M = Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)) @ \
            Matrix.Diagonal((abs(x1 - x0), abs(y1 - y0), abs(z1 - z0), 1.0))
        r = bmesh.ops.create_cube(self.bm, size=1.0, matrix=M)
        return self._tag(r["verts"], mat)

    def obox(self, c, s, rot, mat):
        M = Matrix.Translation(c) @ rot.to_matrix().to_4x4() @ Matrix.Diagonal((s[0], s[1], s[2], 1.0))
        r = bmesh.ops.create_cube(self.bm, size=1.0, matrix=M)
        return self._tag(r["verts"], mat)

    def cyl(self, c, r, h, mat, seg=16, r2=None, axis="Z", smooth=True, rotz=0.0):
        M = Matrix.Translation(c)
        if axis == "Y":
            M = M @ Matrix.Rotation(math.pi / 2, 4, "X")
        elif axis == "X":
            M = M @ Matrix.Rotation(math.pi / 2, 4, "Y")
        M = M @ Matrix.Rotation(rotz, 4, "Z")
        res = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r,
                                    radius2=r if r2 is None else r2, depth=h, matrix=M)
        return self._tag(res["verts"], mat, smooth)

    def ico(self, c, r, mat, sub=2, squash=(1, 1, 1), smooth=True):
        M = Matrix.Translation(c) @ Matrix.Diagonal((r * squash[0], r * squash[1], r * squash[2], 1.0))
        res = bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=1.0, matrix=M)
        self._tag(res["verts"], mat, smooth)
        return res["verts"]

    def poly(self, pts, faces, mat, smooth=False, recalc=True):
        vs = [self.bm.verts.new(p) for p in pts]
        fs = []
        for f in faces:
            try:
                fs.append(self.bm.faces.new([vs[i] for i in f]))
            except ValueError:
                pass
        for f in fs:
            f.material_index = mat
            f.smooth = smooth
        if recalc:
            bmesh.ops.recalc_face_normals(self.bm, faces=fs)
        return vs

    def to_object(self, name, mats, coll, parent=None, outline=0.0, inks=None, subsurf=0):
        me = bpy.data.meshes.new(name)
        self.bm.normal_update()
        self.bm.to_mesh(me)
        self.bm.free()
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        for m in mats:
            me.materials.append(m)
        if subsurf:
            ss = ob.modifiers.new("Subsurf", "SUBSURF")
            ss.levels = ss.render_levels = subsurf
        if outline and inks:
            s = ob.modifiers.new("Outline", "SOLIDIFY")
            s.thickness = outline
            s.offset = 1.0
            s.use_flip_normals = True
            s.use_rim = False
            s.material_offset = len(mats)
            for m in inks:
                me.materials.append(m)
        if parent:
            ob.parent = parent
        ob.visible_shadow = False
        return ob

def _coll(name, parent):
    c = bpy.data.collections.new(name)
    parent.children.link(c)
    return c

def _empty(name, coll, loc=(0, 0, 0), parent=None):
    e = bpy.data.objects.new(name, None)
    coll.objects.link(e)
    e.location = loc
    if parent:
        e.parent = parent
    return e

def _font():
    for p in ("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",):
        try:
            return bpy.data.fonts.load(p, check_existing=True)
        except Exception:
            pass
    return None

def _text(name, body, mat, loc, size, coll, parent, rot=(math.pi / 2, 0, 0), spacing=1.0):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    cu.size = size
    cu.space_character = spacing
    f = _font()
    if f:
        cu.font = f
    cu.materials.append(mat)
    ob = bpy.data.objects.new(name, cu)
    coll.objects.link(ob)
    ob.parent = parent
    ob.location, ob.rotation_euler = loc, rot
    ob.visible_shadow = False
    return ob

# ======================================================================= building
def _brick_base(nt, co):
    x, y, z = _sep(nt, co)
    vec = _comb(nt, _m(nt, "ADD", x, y), z, 0.0)
    b = nt.nodes.new("ShaderNodeTexBrick")
    _L(nt, vec, b.inputs["Vector"])
    b.inputs["Color1"].default_value = T.lin("#ab4a3c")
    b.inputs["Color2"].default_value = T.lin("#9e4035")
    b.inputs["Mortar"].default_value = T.lin("#b86a5c")
    b.inputs["Scale"].default_value = 1.0
    b.inputs["Mortar Size"].default_value = 0.014
    b.inputs["Mortar Smooth"].default_value = 0.4
    b.inputs["Brick Width"].default_value = 0.55
    b.inputs["Row Height"].default_value = 0.19
    blot = _noise(nt, co, 0.35, 3.0, 0.5, 0.6)
    tone = _ramp(nt, blot, [(0.3, "#9c3f34"), (0.5, "#a8473a"), (0.72, "#b6584a")])
    return _mix(nt, 0.55, b.outputs["Color"], tone)

def _glass_base(nt, co):
    x, y, z = _sep(nt, co)
    zl = _m(nt, "FRACT", _m(nt, "DIVIDE", _m(nt, "SUBTRACT", z, 0.6), 3.2))
    grad = _ramp(nt, zl, [(0.25, "#9fbede"), (0.55, "#7d9fc8"), (0.75, "#56739f")])
    s = _m(nt, "FRACT", _m(nt, "ADD", _m(nt, "MULTIPLY", _m(nt, "ADD", x, y), 0.42), _m(nt, "MULTIPLY", z, 0.75)))
    b1 = _m(nt, "LESS_THAN", s, 0.10)
    b2 = _m(nt, "MULTIPLY", _m(nt, "GREATER_THAN", s, 0.15), _m(nt, "LESS_THAN", s, 0.19))
    band = _m(nt, "MAXIMUM", b1, b2)
    return _mix(nt, _m(nt, "MULTIPLY", band, 0.75), grad, "#e4f0fa")

def _slate_base(nt, co):
    w = nt.nodes.new("ShaderNodeTexWave")
    w.wave_type = "BANDS"
    w.bands_direction = "Z"
    _L(nt, co, w.inputs["Vector"])
    w.inputs["Scale"].default_value = 1.6
    w.inputs["Distortion"].default_value = 0.6
    t = _mr(nt, w.outputs["Fac"], 0.0, 1.0, 0.0, 1.0, False)
    return _ramp(nt, t, [(0.0, "#555a6c"), (0.6, "#60657a"), (1.0, "#6a7085")])

def _building_mats(H):
    spec = [
        ("Brick", dict(lit=None, base=_brick_base, tex=0.04, ao_z=2.0), "#a8473a"),
        ("Trim", dict(lit="#f2eee6", shade="#c4bfdc", tex=0.03), "#f2eee6"),
        ("Roof", dict(lit=None, base=_slate_base, shade="#4a4c64", tex=0.05), "#5d6273"),
        ("Glass", dict(lit=None, base=_glass_base, tex=0.0, wobble=0.0, thr=-0.3), "#6d8fb5"),
        ("Stone", dict(lit="#ddd3bd", shade="#b0a7c4", tex=0.05, ao_z=1.0), "#ddd3bd"),
        ("Door", dict(lit="#2f5a4a", shade="#253f45", tex=0.03), "#2f5a4a"),
        ("Copper", dict(lit="#6fb39b", shade="#4b8584", hi="#9ad3bb", hi_thr=0.7, tex=0.06), "#6fb39b"),
        ("Board", dict(lit="#1f3f86", shade="#1c2f66", tex=0.04, wobble=0.0, thr=-0.3), "#1f3f86"),
        ("Gold", dict(lit="#e8b83e", shade="#b9873c", hi="#ffe08a", hi_thr=0.65, tex=0.03), "#e8b83e"),
        ("Dark", dict(lit="#2a3152", shade="#232842", tex=0.0, wobble=0.0), "#2a3152"),
        ("BrickShade", dict(lit="#7e3a3c", shade="#6c3238", tex=0.05, wobble=0.0), "#7e3a3c"),
    ]
    mats, inks = [], []
    for nm, kw, fill in spec:
        kw.setdefault("haze", H)
        lit = kw.pop("lit")
        mats.append(paint("Sky_Bld_" + nm, lit if lit else fill, **kw) if lit else
                    paint("Sky_Bld_" + nm, fill, **kw))
        inks.append(ink("Sky_Bld_Ink_" + nm, _ink_hex(fill), H))
    return mats, inks

BRICK, TRIM, ROOF, GLASS, STONE, DOOR, COPPER, BOARD, GOLD, DARK, BSHADE = range(11)

def _fbox(mb, face, wall, u0, u1, z0, z1, d0, d1, mat):
    """box in a facade frame: u along wall, d = outward distance from the wall plane."""
    if face == "F":
        return mb.box(u0, u1, wall - d1, wall - d0, z0, z1, mat)
    if face == "R":
        return mb.box(wall + d0, wall + d1, u0, u1, z0, z1, mat)
    return mb.box(wall - d1, wall - d0, u0, u1, z0, z1, mat)

def _window(mb, face, wall, uc, zb, w, h, mullions=True):
    t = 0.10
    u0, u1 = uc - w / 2, uc + w / 2
    _fbox(mb, face, wall, u0, u1, zb, zb + h, 0.0, 0.02, GLASS)
    _fbox(mb, face, wall, u0 - t, u0, zb - t, zb + h + t, 0.0, 0.09, TRIM)
    _fbox(mb, face, wall, u1, u1 + t, zb - t, zb + h + t, 0.0, 0.09, TRIM)
    _fbox(mb, face, wall, u0, u1, zb + h, zb + h + t, 0.0, 0.09, TRIM)
    _fbox(mb, face, wall, u0, u1, zb - t, zb, 0.0, 0.09, TRIM)
    if mullions:
        _fbox(mb, face, wall, uc - 0.025, uc + 0.025, zb, zb + h, 0.0, 0.05, TRIM)
        for k in (1, 2):
            zz = zb + h * k / 3
            _fbox(mb, face, wall, u0, u1, zz - 0.022, zz + 0.022, 0.0, 0.05, TRIM)
    _fbox(mb, face, wall, u0 - t - 0.09, u1 + t + 0.09, zb - t - 0.11, zb - t, 0.0, 0.16, TRIM)       # sill
    _fbox(mb, face, wall, u0 - t - 0.12, u1 + t + 0.12, zb + h + t, zb + h + t + 0.2, 0.0, 0.11, TRIM)  # lintel
    _fbox(mb, face, wall, uc - 0.13, uc + 0.13, zb + h + t - 0.05, zb + h + t + 0.3, 0.0, 0.14, STONE)  # keystone

def build_building(coll, H=0.35, loc=(-15.0, 35.5, 0.0)):
    """Original Georgian red-brick 'TRAINING CENTER': 3 floors, centre pavilion with pediment + portico,
    end pavilions with quoins, hipped slate roof, dormers, chimneys, clock tower with octagonal spire."""
    root = _empty("Sky_Building", coll, loc)
    mats, inks = _building_mats(H)
    mb = MB()
    FB = [0.6, 3.8, 7.0]          # floor bases
    CORN = 10.2
    blocks = [(-14, 14, 0, 10), (-4, 4, -1.2, 0.6), (-14, -11, -0.5, 0.6), (11, 14, -0.5, 0.6)]
    for (x0, x1, y0, y1) in blocks:
        mb.box(x0, x1, y0, y1, 0, CORN, BRICK)
        e = 0.07
        mb.box(x0 - e, x1 + e, y0 - e, y1 + e, 0, 0.6, STONE)                         # plinth
        for zc in (3.8, 7.0):
            mb.box(x0 - 0.05, x1 + 0.05, y0 - 0.05, y1 + 0.05, zc - 0.09, zc + 0.09, TRIM)  # string course
        mb.box(x0 - 0.012, x1 + 0.012, y0 - 0.012, y1 + 0.012, CORN - 0.55, CORN - 0.15, BSHADE)  # eave shadow
        mb.box(x0 - 0.12, x1 + 0.12, y0 - 0.12, y1 + 0.12, CORN - 0.18, CORN + 0.05, TRIM)
        mb.box(x0 - 0.28, x1 + 0.28, y0 - 0.28, y1 + 0.28, CORN + 0.05, CORN + 0.5, TRIM)  # cornice
    # quoins on pavilion corners
    corners = [(-4, -1.2, 1, 1), (4, -1.2, -1, 1), (-14, -0.5, 1, 1), (14, -0.5, -1, 1),
               (-11, -0.5, -1, 1), (11, -0.5, 1, 1)]
    for (cx, cy, sx, sy) in corners:
        z, k = 0.6, 0
        while z < CORN - 0.6:
            a, b = (0.5, 0.3) if k % 2 == 0 else (0.3, 0.5)
            xa, xb = sorted((cx - sx * 0.045, cx + sx * a))
            mb.box(xa, xb, cy - 0.045, cy + b, z + 0.03, z + 0.42, TRIM)
            z += 0.48
            k += 1
    # side quoins at the main block's front side corners (x=+-14, y=0.6..)
    # ---- windows, front
    wing_u = [-10.05, -8.35, -6.65, -4.95]
    for f, zb in enumerate(FB):
        wb = zb + 0.75
        h = 1.75 if f < 2 else 1.45
        for s in (-1, 1):
            _window(mb, "F", -0.5, s * 12.5, wb, 1.05, h)
            for u in wing_u:
                _window(mb, "F", 0.0, s * -u, wb, 0.95, h)
        if f == 0:
            for s in (-1, 1):
                _window(mb, "F", -1.2, s * 3.2, wb, 0.95, h)
        elif f == 2:
            for u in (-2.4, 0.0, 2.4):
                _window(mb, "F", -1.2, u, wb, 0.95, h)
        # side windows (both sides)
        for yy in (2.4, 5.0, 7.6):
            _window(mb, "R", 14.0, yy, wb, 0.95, h)
            _window(mb, "L", -14.0, yy, wb, 0.95, h)
    # ---- entrance door + portico + steps
    _fbox(mb, "F", -1.2, -1.05, 1.05, 0.6, 3.25, 0.0, 0.08, TRIM)
    _fbox(mb, "F", -1.2, -0.85, 0.85, 0.6, 2.75, 0.08, 0.1, DOOR)
    _fbox(mb, "F", -1.2, -0.85, 0.85, 2.82, 3.15, 0.08, 0.1, GLASS)
    _fbox(mb, "F", -1.2, -0.03, 0.03, 0.6, 2.75, 0.08, 0.12, DARK)
    mb.box(-2.6, 2.6, -3.7, -1.2, 0, 0.9, STONE)
    mb.box(-2.9, 2.9, -4.05, -1.2, 0, 0.6, STONE)
    mb.box(-3.2, 3.2, -4.4, -1.2, 0, 0.3, STONE)
    for u in (-2.0, -0.72, 0.72, 2.0):
        mb.cyl((u, -3.25, 2.3), 0.19, 2.8, TRIM, seg=14, r2=0.16)
        mb.box(u - 0.27, u + 0.27, -3.52, -2.98, 0.9, 1.08, TRIM)
        mb.box(u - 0.27, u + 0.27, -3.52, -2.98, 3.62, 3.8, TRIM)
    mb.box(-2.5, 2.5, -3.62, -1.2, 3.8, 4.05, TRIM)
    mb.box(-2.6, 2.6, -3.72, -1.2, 4.05, 4.2, TRIM)
    # ---- banner board "TRAINING CENTER"
    bz0, bz1, bu = 4.35, 6.85, 3.55
    _fbox(mb, "F", -1.2, -bu, bu, bz0, bz1, 0.04, 0.24, BOARD)
    for (a0, a1, c0, c1) in ((-bu - 0.14, bu + 0.14, bz1, bz1 + 0.14), (-bu - 0.14, bu + 0.14, bz0 - 0.14, bz0),
                             (-bu - 0.14, -bu, bz0, bz1), (bu, bu + 0.14, bz0, bz1)):
        _fbox(mb, "F", -1.2, a0, a1, c0, c1, 0.04, 0.3, GOLD)
    for u in (-bu - 0.07, bu + 0.07):                                             # little gold finials
        _fbox(mb, "F", -1.2, u - 0.12, u + 0.12, bz1 + 0.14, bz1 + 0.38, 0.1, 0.28, GOLD)
    # ---- pediment over centre pavilion
    pz0, pz1, pw = CORN + 0.5, CORN + 2.7, 4.3
    yf = -1.48
    mb.poly([(-pw, yf, pz0), (pw, yf, pz0), (0, yf, pz1), (-pw, 3.5, pz0), (pw, 3.5, pz0), (0, 3.5, pz1)],
            [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)], TRIM)
    ang = math.atan2(pz1 - pz0, pw)
    ln = math.hypot(pw, pz1 - pz0) + 0.45
    for s in (-1, 1):
        mb.obox((s * pw / 2, yf - 0.05, (pz0 + pz1) / 2 + 0.12), (ln, 0.5, 0.26), Euler((0, s * ang, 0)), TRIM)
    mb.cyl((0, yf - 0.02, pz0 + 0.85), 0.62, 0.06, GOLD, seg=28, axis="Y", smooth=False)
    mb.cyl((0, yf - 0.06, pz0 + 0.85), 0.5, 0.06, BOARD, seg=28, axis="Y", smooth=False)
    star = []
    for i in range(10):
        a = math.pi / 2 + i * math.pi / 5
        rr = 0.38 if i % 2 == 0 else 0.16
        star.append((math.cos(a) * rr, math.sin(a) * rr))
    pts = [(sx, yf - 0.12, pz0 + 0.85 + sz) for sx, sz in star] + [(sx, yf - 0.07, pz0 + 0.85 + sz) for sx, sz in star]
    mb.poly(pts, [tuple(range(10)), tuple(range(19, 9, -1))] + [(i, (i + 1) % 10, 10 + (i + 1) % 10, 10 + i)
                                                              for i in range(10)], GOLD)
    # gable roof behind the pediment
    mb.poly([(-pw - 0.1, yf + 0.15, pz0 + 0.02), (0, yf + 0.15, pz1 + 0.02), (0, 4.5, pz1 + 0.02),
             (-pw - 0.1, 4.5, pz0 + 0.02), (pw + 0.1, yf + 0.15, pz0 + 0.02), (pw + 0.1, 4.5, pz0 + 0.02)],
            [(0, 1, 2, 3), (1, 4, 5, 2), (0, 3, 5, 4)], ROOF)
    # ---- hipped main roof
    ez, rz = CORN + 0.5, CORN + 3.4
    mb.poly([(-14.3, -0.45, ez), (14.3, -0.45, ez), (14.3, 10.3, ez), (-14.3, 10.3, ez),
             (-9.0, 4.92, rz), (9.0, 4.92, rz)],
            [(0, 1, 5, 4), (1, 2, 5), (2, 3, 4, 5), (3, 0, 4), (3, 2, 1, 0)], ROOF)
    # roof ridge cap
    mb.box(-9.05, 9.05, 4.82, 5.02, rz - 0.05, rz + 0.08, TRIM)
    def roof_z(y):
        return ez + (y + 0.45) / 5.37 * (rz - ez)
    # dormers
    for xc in (-9.4, -6.6, 6.6, 9.4):
        yd = 1.1
        zb = roof_z(yd) - 0.35
        mb.box(xc - 0.62, xc + 0.62, yd, yd + 2.2, zb, zb + 1.35, TRIM)
        _fbox(mb, "F", yd, xc - 0.38, xc + 0.38, zb + 0.25, zb + 1.1, 0.0, 0.02, GLASS)
        _fbox(mb, "F", yd, xc - 0.02, xc + 0.02, zb + 0.25, zb + 1.1, 0.0, 0.04, TRIM)
        gz0, gz1 = zb + 1.35, zb + 1.95
        mb.poly([(xc - 0.8, yd - 0.12, gz0), (xc + 0.8, yd - 0.12, gz0), (xc, yd - 0.12, gz1),
                 (xc - 0.8, yd + 2.2, gz0), (xc + 0.8, yd + 2.2, gz0), (xc, yd + 2.2, gz1)],
                [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)], ROOF)
        mb.poly([(xc - 0.64, yd - 0.13, gz0 + 0.02), (xc + 0.64, yd - 0.13, gz0 + 0.02), (xc, yd - 0.13, gz1 - 0.1),
                 (xc - 0.64, yd - 0.05, gz0 + 0.02), (xc + 0.64, yd - 0.05, gz0 + 0.02), (xc, yd - 0.05, gz1 - 0.1)],
                [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)], TRIM)
    # chimneys
    for xc, yc in ((-12.0, 4.9), (12.0, 4.9), (-6.0, 7.2), (6.0, 7.2)):
        mb.box(xc - 0.48, xc + 0.48, yc - 0.32, yc + 0.32, ez + 0.6, rz + 1.5, BRICK)
        mb.box(xc - 0.58, xc + 0.58, yc - 0.42, yc + 0.42, rz + 1.5, rz + 1.72, TRIM)
        for dx in (-0.22, 0.22):
            mb.cyl((xc + dx, yc, rz + 1.92), 0.12, 0.4, BSHADE, seg=10)
    # ---- clock tower with belfry + octagonal spire
    ty0, ty1 = 3.7, 7.3
    tz0, tz1 = rz - 1.6, rz + 1.6
    mb.box(-1.8, 1.8, ty0, ty1, tz0, tz1, BRICK)
    mb.box(-1.95, 1.95, ty0 - 0.15, ty1 + 0.15, tz1, tz1 + 0.32, TRIM)
    cz = tz1 - 1.05
    mb.cyl((0, ty0 - 0.03, cz), 0.95, 0.06, GOLD, seg=32, axis="Y", smooth=False)
    mb.cyl((0, ty0 - 0.08, cz), 0.82, 0.06, TRIM, seg=32, axis="Y", smooth=False)
    for i in range(12):
        a = i * math.pi / 6
        mb.box(math.sin(a) * 0.7 - 0.03, math.sin(a) * 0.7 + 0.03, ty0 - 0.13, ty0 - 0.1,
               cz + math.cos(a) * 0.7 - 0.05, cz + math.cos(a) * 0.7 + 0.05, DARK)
    mb.obox((0.18, ty0 - 0.14, cz + 0.1), (0.07, 0.03, 0.48), Euler((0, math.radians(60), 0)), DARK)
    mb.obox((-0.12, ty0 - 0.16, cz + 0.3), (0.05, 0.03, 0.66), Euler((0, math.radians(-20), 0)), DARK)
    bz0, bz1 = tz1 + 0.32, tz1 + 2.5
    mb.box(-1.25, 1.25, 4.25, 6.75, bz0, bz1, DARK)
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box(sx * 1.5 - 0.27, sx * 1.5 + 0.27, 5.5 + sy * 1.5 - 0.27, 5.5 + sy * 1.5 + 0.27, bz0, bz1, TRIM)
    mb.box(-1.55, 1.55, 3.95, 7.05, bz1 - 0.55, bz1, TRIM)
    mb.box(-1.55, 1.55, 3.95, 7.05, bz0, bz0 + 0.35, TRIM)
    for u in (-0.62, 0.0, 0.62):                                                # balusters
        mb.box(u - 0.08, u + 0.08, 3.9, 4.05, bz0 + 0.35, bz0 + 0.9, TRIM)
    mb.box(-1.8, 1.8, 3.7, 7.3, bz1, bz1 + 0.3, TRIM)
    sz0 = bz1 + 0.3
    mb.cyl((0, 5.5, sz0 + 1.25), 1.6, 2.5, COPPER, seg=8, r2=0.32, smooth=False, rotz=math.pi / 8)
    mb.cyl((0, 5.5, sz0 + 2.75), 0.32, 0.5, TRIM, seg=8, smooth=False, rotz=math.pi / 8)
    mb.cyl((0, 5.5, sz0 + 3.2), 0.42, 0.4, COPPER, seg=8, r2=0.05, smooth=False, rotz=math.pi / 8)
    mb.ico((0, 5.5, sz0 + 3.5), 0.14, GOLD, sub=1)
    mb.cyl((0, 5.5, sz0 + 4.3), 0.04, 1.6, GOLD, seg=6)
    fz = sz0 + 4.55                                                              # navy pennant flag
    mb.poly([(0.04, 5.5, fz + 0.5), (0.04, 5.5, fz - 0.05), (1.25, 5.42, fz + 0.18),
             (0.04, 5.56, fz + 0.5), (0.04, 5.56, fz - 0.05), (1.25, 5.48, fz + 0.18)],
            [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)], BOARD)
    ob = mb.to_object("Sky_Building_Mesh", mats, coll, parent=root, outline=0.035, inks=inks)
    # text
    tmat = paint("Sky_Bld_Text", "#fff3c8", shade="#fff3c8", wobble=0.0, tex=0.0, haze=H)
    _text("Sky_Building_Text1", "TRAINING", tmat, (0, -1.2 - 0.26, 6.05), 1.02, coll, root, spacing=1.05)
    _text("Sky_Building_Text2", "CENTER", tmat, (0, -1.2 - 0.26, 5.0), 1.02, coll, root, spacing=1.15)
    # hedges in front of the wings
    hm = paint("Sky_Hedge", "#4f9a3e", shade="#2f6b39", hi="#79bf55", hi_thr=0.55, haze=H, leaf=0.25,
               leaf_scale=2.2, tex=0.06, ao_z=1.0)
    hb = MB()
    rnd = random.Random(7)
    for s in (-1, 1):
        x = 4.6
        while x < 13.6:
            r = rnd.uniform(0.55, 0.8)
            vs = hb.ico((s * x, -1.0 - 0.5 * (11.2 < x), r * 0.75), r, 0, sub=2, squash=(1.0, 0.8, 0.9))
            x += r * 1.15
    hobj = hb.to_object("Sky_Building_Hedges", [hm], coll, parent=root, outline=0.03,
                        inks=[ink("Sky_Hedge_Ink", _ink_hex("#2f6b39"), H)])
    return root

# ======================================================================= trees
_TREE_MATS = {}

def _tree_mats(key, haze):
    if key not in _TREE_MATS:
        leaf_sc = 1.6 if key == "near" else 0.9
        lm = paint("Sky_TreeLeaf_" + key, "#4f9a3e", shade="#2f6b39", hi="#7cc35a", thr=0.08, hi_thr=0.62,
                   soft=0.045, blob=0.6, leaf=0.32, leaf_scale=leaf_sc, wobble=0.07, wob_scale=0.4,
                   tex=0.06, tex_scale=0.5, haze=haze, objrand=0.14)
        tm = paint("Sky_TreeTrunk_" + key, "#6b4a35", shade="#4b3530", tex=0.08, tex_scale=1.5, haze=haze)
        li = ink("Sky_TreeInk_" + key, "#24432e", haze)
        ti = ink("Sky_TrunkInk_" + key, "#3a2a26", haze)
        _TREE_MATS[key] = ([lm, tm], [li, ti])
    return _TREE_MATS[key]

def _tree(name, x, y, h, seed, coll, key="near", haze=0.45, lod=1.0, gz=0.0, outline=0.035, shape=None):
    rnd = random.Random(seed)
    mb = MB()
    cz = h * 0.6
    R = h * rnd.uniform(0.33, 0.4)
    sub = 2 if lod >= 0.8 else 1
    # trunk + branches (mesh origin = canopy centre)
    tr = h * 0.032
    mb.cyl((0, 0, -cz * 0.5 - 1.5), tr * 1.3, cz + 3.0, 1, seg=10, r2=tr * 0.7)
    for i in range(3 if lod >= 0.8 else 1):
        a = rnd.uniform(0, 2 * math.pi)
        p1 = Vector((0, 0, -cz * rnd.uniform(0.35, 0.5)))
        p2 = Vector((math.cos(a) * R * 0.55, math.sin(a) * R * 0.35, -R * rnd.uniform(0.05, 0.3)))
        v = p2 - p1
        rot = Vector((0, 0, 1)).rotation_difference(v.normalized())
        M = Matrix.Translation((p1 + p2) / 2) @ rot.to_matrix().to_4x4()
        res = bmesh.ops.create_cone(mb.bm, cap_ends=True, cap_tris=False, segments=8, radius1=tr * 0.75,
                                    radius2=tr * 0.3, depth=v.length, matrix=M)
        mb._tag(res["verts"], 1, True)
    # clumpy leaf masses
    n = max(4, int((6 + 7 * lod) * rnd.uniform(0.85, 1.15)))
    sq = rnd.uniform(0.78, 0.92)
    wide = rnd.uniform(1.0, 1.25) if shape is None else shape
    clumps = [(Vector((0, 0, 0.05 * R)), R * 0.72)]
    for i in range(n):
        th = rnd.uniform(0, 2 * math.pi)
        ph = rnd.uniform(math.radians(15), math.radians(105))
        d = Vector((math.sin(ph) * math.cos(th) * wide, math.sin(ph) * math.sin(th) * 0.8, math.cos(ph) * sq))
        clumps.append((d * R * rnd.uniform(0.5, 0.72), R * rnd.uniform(0.36, 0.52)))
    # small leaf tufts on the canopy surface -> bumpy, leafy silhouette
    tufts = []
    if lod >= 0.8:
        for i in range(int(22 * lod)):
            c, r = clumps[rnd.randint(1, len(clumps) - 1)]
            dd = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), abs(rnd.gauss(0, 1)) * 0.6 + rnd.uniform(-0.4, 0.3)))
            dd.normalize()
            tufts.append((c + dd * r * 0.88, r * rnd.uniform(0.24, 0.34)))
    for c, r in clumps + tufts:
        vs = mb.ico(c, r, 0, sub=sub if r > R * 0.3 else 1, squash=(1, 1, 0.9))
        off = Vector((seed * 1.37, seed * 0.71, 0.0))
        for v in vs:
            nrm = (v.co - c).normalized()
            k = mnoise.noise(v.co * (2.2 / R) + off)
            v.co += nrm * k * r * 0.16
    mats, inks = _tree_mats(key, haze)
    ob = mb.to_object(name, mats, coll, outline=outline, inks=inks, subsurf=1 if lod >= 0.8 else 0)
    ob.location = (x, y, gz + cz)
    return ob

def _hill_z(hills, x, y):
    z = 0.0
    for (cx, cy, cz, sx, sy, sz) in hills:
        q = 1 - ((x - cx) / sx) ** 2 - ((y - cy) / sy) ** 2
        if q > 0:
            z = max(z, cz + sz * math.sqrt(q))
    return z

HILLS = [(-150, 150, -26, 120, 45, 42), (55, 175, -32, 135, 50, 46), (-40, 215, -45, 160, 60, 62),
         (190, 200, -40, 120, 55, 55)]

def build_trees(coll, detail=1.0):
    trees = []
    rnd = random.Random(11)
    # group A: big lush trees left of the building (also the close-up group)
    gA = [(-34.5, 31.0, 11.5), (-39.0, 37.5, 13.0), (-44.0, 30.5, 10.5), (-48.5, 40.0, 12.5),
          (-53.5, 33.0, 11.0), (-41.0, 46.0, 12.0), (-58.0, 43.0, 13.5), (-33.5, 44.0, 10.0),
          (-63.0, 34.0, 11.0), (-70.0, 41.0, 12.0)]
    # group B: behind/right of the building (above the stands' horizon)
    gB = [(2.0, 52.0, 11.0), (8.0, 58.0, 12.5), (15.0, 53.0, 10.0), (22.0, 60.0, 12.0), (30.0, 55.0, 11.5),
          (-4.0, 58.0, 10.5), (38.0, 61.0, 12.0), (46.0, 56.0, 10.5)]
    # group C: behind the building, peeking over the roof sides
    gC = [(-31.0, 52.0, 12.5), (-24.0, 56.0, 13.0), (-8.0, 54.0, 12.0), (-1.0, 49.0, 10.0)]
    for i, (x, y, h) in enumerate(gA):
        trees.append(_tree("Sky_TreeA_%02d" % i, x, y, h, 100 + i, coll, "near", 0.4, 1.0 * detail))
    for i, (x, y, h) in enumerate(gB + gC):
        trees.append(_tree("Sky_TreeB_%02d" % i, x, y, h, 200 + i, coll, "near", 0.42, 0.9 * detail))
    # far tree line along the horizon and on the hills
    nfar = int(46 * detail)
    for i in range(nfar):
        x = rnd.uniform(-260, 230)
        y = rnd.uniform(78, 150)
        if -40 < x < 10 and y < 95:
            y += 20
        h = rnd.uniform(8, 15)
        gz = _hill_z(HILLS, x, y) - 0.5
        trees.append(_tree("Sky_TreeFar_%02d" % i, x, y, h, 300 + i, coll, "far", 0.6, 0.45 * detail,
                           gz=gz, outline=0.07))
    return trees

# ======================================================================= hills, mountains, far ground
def build_land(coll):
    out = {}
    hm = paint("Sky_Hill", "#6dbb4a", shade="#4b9442", hi="#8fd060", hi_thr=0.62, thr=0.15, soft=0.1,
               tex=0.07, tex_scale=0.02, wob_scale=0.03, wobble=0.1, haze=0.62, coords="world")
    hills = []
    for i, (cx, cy, cz, sx, sy, sz) in enumerate(HILLS):
        mb = MB()
        bmesh.ops.create_uvsphere(mb.bm, u_segments=48, v_segments=24, radius=1.0,
                                  matrix=Matrix.Diagonal((sx, sy, sz, 1.0)))
        for f in mb.bm.faces:
            f.smooth = True
        ob = mb.to_object("Sky_Hill_%d" % i, [hm], coll)
        ob.location = (cx, cy, cz)
        hills.append(ob)
    out["hills"] = hills
    # mountains: faceted, teal-green with lighter lit faces, strong haze
    mm = paint("Sky_Mountain", "#6fae9a", shade="#4d8a8a", hi="#a2d2bd", thr=0.08, hi_thr=0.5, soft=0.02,
               wobble=0.04, wob_scale=0.02, tex=0.06, tex_scale=0.015, haze=0.55, haze_d=260.0,
               coords="world")
    mts = []
    for i, (x, y, H, R, seed) in enumerate(((-46, 200, 100, 85, 3), (22, 240, 64, 80, 8), (-175, 265, 58, 90, 5),
                                           (125, 285, 72, 95, 13))):
        mts.append(_mountain("Sky_Mountain_%d" % i, x, y, H, R, seed, mm, coll))
    out["mountains"] = mts
    # far ground plane (sits slightly below z=0 so near ground from other modules wins)
    gm = paint("Sky_FarGround", "#5cb83e", shade="#5cb83e", tex=0.09, tex_scale=0.03, wobble=0.0,
               haze=0.7, coords="world")
    mb = MB()
    mb.poly([(-700, 22, -0.04), (700, 22, -0.04), (700, 750, -0.04), (-700, 750, -0.04)], [(0, 1, 2, 3)], 0)
    out["ground"] = mb.to_object("Sky_FarGround", [gm], coll)
    # stone plaza + path in front of the building
    pm = paint("Sky_Path", "#e3d7bb", shade="#e3d7bb", tex=0.07, tex_scale=0.3, wobble=0.0, haze=0.35)
    mb = MB()
    mb.poly([(-31, 30.2, -0.02), (1, 30.2, -0.02), (1, 34.8, -0.02), (-31, 34.8, -0.02)], [(0, 1, 2, 3)], 0)
    mb.poly([(-17.0, 22.5, -0.02), (-13.0, 22.5, -0.02), (-13.0, 30.3, -0.02), (-17.0, 30.3, -0.02)],
            [(0, 1, 2, 3)], 0)
    out["path"] = mb.to_object("Sky_Path", [pm], coll)
    return out

def _mountain(name, x, y, H, R, seed, mat, coll, n=26):
    """Stylised peak: heightfield with a sharp tip, curved ridges (ridged noise along angle), faceted."""
    rnd = random.Random(seed)
    mb = MB()
    bm = mb.bm
    off = Vector((seed * 3.1, seed * 1.7, 0))
    px, py = rnd.uniform(-0.12, 0.12) * R, rnd.uniform(-0.1, 0.1) * R
    nr = rnd.randint(4, 6)
    ph = rnd.uniform(0, 6.28)
    grid = []
    for j in range(n + 1):
        row = []
        for i in range(n + 1):
            u, v = (i / n * 2 - 1) * R * 1.25, (j / n * 2 - 1) * R * 1.0
            dx, dy = u - px, (v - py) * 1.25
            r = math.hypot(dx, dy) / R
            a = math.atan2(dy, dx)
            # ridges: a few arms radiating from the peak that bend with distance
            rid = abs(math.sin(nr * 0.5 * (a + 0.35 * r * math.sin(ph + a * 2)) + ph))
            prof = max(0.0, 1 - r) ** 1.3
            z = H * prof * (0.82 + 0.3 * (1 - rid) * min(1.0, r * 2.5))
            z += H * 0.05 * mnoise.noise(Vector((u, v, 0)) * (3.0 / R) + off) * prof ** 0.5
            # shoulder / secondary peak
            sx, sy = u - (px + R * 0.45), v - py
            z = max(z, H * 0.55 * max(0.0, 1 - math.hypot(sx, sy * 1.3) / (R * 0.55)) ** 1.4)
            if r >= 0.98:
                z = min(z, 0) - 6
            row.append(bm.verts.new((u + rnd.uniform(-0.01, 0.01) * R, v, z)))
        grid.append(row)
    fs = []
    for j in range(n):
        for i in range(n):
            a, b, c, d = grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]
            if (i + j) % 2:
                fs += [bm.faces.new((a, b, c)), bm.faces.new((a, c, d))]
            else:
                fs += [bm.faces.new((a, b, d)), bm.faces.new((b, c, d))]
    # make every face point up (heightfield)
    for f in fs:
        f.normal_update()
        if f.normal.z < 0:
            f.normal_flip()
        f.smooth = False
    ob = mb.to_object(name, [mat], coll)
    ob.location = (x, y, 0)
    return ob

# ======================================================================= sky dome, sun, clouds
def _sky_gradient(nt, d):
    x, y, z = _sep(nt, d)
    col = _ramp(nt, _m(nt, "MAXIMUM", z, 0.0), SKY_STOPS)
    dt = _m(nt, "MAXIMUM", _v(nt, "DOT_PRODUCT", d, tuple(T.SUN_DIR)), 0.0)
    g = _m(nt, "ADD", _m(nt, "MULTIPLY", _m(nt, "POWER", dt, 48.0), 0.65),
           _m(nt, "MULTIPLY", _m(nt, "POWER", dt, 6.0), 0.22))
    col = _mix(nt, _m(nt, "MINIMUM", g, 1.0), col, "#fff3cf")
    # painterly brush streaks (very subtle)
    sv = _v(nt, "MULTIPLY", d, (2.2, 2.2, 7.0))
    n = _noise(nt, sv, 1.6, 4.0, 0.6, 0.8)
    col = _mix(nt, 1.0, col, _m(nt, "ADD", 0.965, _m(nt, "MULTIPLY", n, 0.07)), "MULTIPLY")
    return col

def build_dome(coll):
    m, nt = _newmat("Sky_Dome")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    d = _v(nt, "NORMALIZE", tc.outputs["Object"])
    _out(nt, _sky_gradient(nt, d))
    mb = MB()
    bmesh.ops.create_uvsphere(mb.bm, u_segments=64, v_segments=32, radius=DOME_R)
    for f in mb.bm.faces:
        f.smooth = True
    ob = mb.to_object("Sky_Dome", [m], coll)
    return ob

def setup_world_sky():
    """Replace the World shader with the same painted gradient (for reflections / any uncovered sky)."""
    sc = bpy.context.scene
    w = sc.world or bpy.data.worlds.new("Sky_World")
    sc.world = w
    nt = _nodes(w)
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    d = _v(nt, "NORMALIZE", tc.outputs["Generated"])
    _L(nt, _sky_gradient(nt, d), bg.inputs[0])
    _L(nt, bg.outputs[0], out.inputs[0])
    return w

def build_sun(coll):
    sd = T.SUN_DIR.normalized()
    m, nt = _newmat("Sky_SunDisc")
    _out(nt, "#fffbea", strength=9.0)
    mb = MB()
    bmesh.ops.create_uvsphere(mb.bm, u_segments=24, v_segments=12, radius=13.0)
    sun = mb.to_object("Sky_Sun", [m], coll)
    sun.location = sd * SUN_DIST
    # glow sprite facing the origin
    gm, nt = _newmat("Sky_SunGlow")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    r = _m(nt, "MULTIPLY", _v(nt, "DISTANCE", tc.outputs["Generated"], (0.5, 0.5, 0.5)), 2.0)
    a = _m(nt, "POWER", _m(nt, "SUBTRACT", 1.0, r, clamp=True), 2.6)
    _out(nt, "#fff1c8", 2.2, alpha=_m(nt, "MULTIPLY", a, 0.75))
    _blended(gm)
    gm.use_backface_culling = False
    mb = MB()
    s = 150.0
    mb.poly([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [(0, 1, 2, 3)], 0, recalc=False)
    glow = mb.to_object("Sky_SunGlow", [gm], coll)
    glow.location = sd * (SUN_DIST - 15)
    glow.rotation_euler = (-sd).to_track_quat("Z", "Y").to_euler()
    return sun, glow

def _cloud_mat():
    m, nt = _newmat("Sky_Cloud")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    co = tc.outputs["Object"]
    x, y, z = _sep(nt, co)
    lam = _v(nt, "DOT_PRODUCT", geo.outputs["Normal"], tuple(CLOUD_L))
    n = _noise(nt, co, 2.2, 4.0, 0.6, 0.5)
    t = _m(nt, "ADD", _m(nt, "ADD", _m(nt, "MULTIPLY", lam, 0.55), _m(nt, "MULTIPLY", z, 0.75)),
           _m(nt, "MULTIPLY", _m(nt, "SUBTRACT", n, 0.5), 0.35))
    col = _mix(nt, _mr(nt, t, 0.36, 0.46), "#bcc1e8", "#e1e3f6")
    col = _mix(nt, _mr(nt, t, 0.6, 0.68), col, "#ffffff")
    # warm sun-side rim
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs[0].default_value = 0.4
    side = _v(nt, "DOT_PRODUCT", geo.outputs["Normal"], tuple(Vector((-0.8, 0.1, 0.55)).normalized()))
    rim = _m(nt, "MULTIPLY", _mr(nt, lw.outputs["Facing"], 0.55, 0.7), _mr(nt, side, 0.3, 0.5))
    col = _mix(nt, _m(nt, "MULTIPLY", rim, 0.8), col, "#fff2d0")
    col = _haze(nt, col, 0.35, 700.0)
    # soft painterly edge
    n2 = _noise(nt, co, 5.0, 3.0, 0.6, 0.3)
    fe = _m(nt, "ADD", lw.outputs["Facing"], _m(nt, "MULTIPLY", _m(nt, "SUBTRACT", n2, 0.5), 0.5))
    a = _m(nt, "SUBTRACT", 1.0, _mr(nt, fe, 0.2, 0.92))
    a = _m(nt, "MULTIPLY", a, _mr(nt, z, -0.02, 0.12))
    _out(nt, col, 1.0, alpha=a)
    _blended(m)
    return m

def _cloud(name, loc, height, seed, mat, coll, res=0.05, flat=0.17):
    rnd = random.Random(seed)
    mbd = bpy.data.metaballs.new(name + "_mb")
    mbd.resolution = mbd.render_resolution = res
    mbd.threshold = 0.6
    mo = bpy.data.objects.new(name + "_mbo", mbd)
    coll.objects.link(mo)
    W = rnd.uniform(1.8, 2.6)
    main = []
    def ball(c, r, keep=True):
        e = mbd.elements.new()
        e.co = c
        e.radius = r
        if keep:
            main.append((Vector(c), r))
    k = rnd.randint(5, 7)
    for i in range(k):                                   # wide flat base
        xx = -W / 2 + W * (i + rnd.uniform(0.3, 0.7)) / k
        ball((xx, rnd.uniform(-0.2, 0.2), 0.22), rnd.uniform(0.42, 0.52) * (1 - 0.35 * abs(xx) / W))
    tx = rnd.uniform(-0.2, 0.2) * W                      # towering middle, off-centre
    for i in range(rnd.randint(3, 4)):
        ball((tx + rnd.uniform(-W * 0.22, W * 0.22), rnd.uniform(-0.12, 0.12), rnd.uniform(0.5, 0.68)),
             rnd.uniform(0.5, 0.62))
    for i in range(rnd.randint(2, 3)):
        ball((tx + rnd.uniform(-W * 0.1, W * 0.1), rnd.uniform(-0.1, 0.1), rnd.uniform(0.85, 1.0)),
             rnd.uniform(0.42, 0.52))
    # cauliflower bumps on the upper surface
    base = list(main)
    for i in range(18):
        c, r = max(rnd.sample(base, 3), key=lambda cr: cr[0].z)
        d = Vector((rnd.uniform(-1, 1), rnd.uniform(-0.6, 0.6), rnd.uniform(0.0, 1.0))).normalized()
        ball(tuple(c + d * r * 0.62), r * rnd.uniform(0.36, 0.5), keep=False)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(mo.evaluated_get(dg))
    bpy.data.objects.remove(mo, do_unlink=True)
    bpy.data.metaballs.remove(mbd)
    me.name = name
    vs = me.vertices
    zs = [v.co.z for v in vs]
    z0, z1 = min(zs), max(zs)
    zb = z0 + flat * (z1 - z0)
    for v in vs:
        if v.co.z < zb:
            v.co.z = zb - (zb - v.co.z) * 0.12
    zs = [v.co.z for v in vs]
    z0, z1 = min(zs), max(zs)
    sc = 1.0 / (z1 - z0)
    me.transform(Matrix.Diagonal((sc, sc, sc, 1.0)) @ Matrix.Translation((0, 0, -z0)))
    me.shade_smooth()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    ob.location = loc
    ob.scale = (height, height, height)
    ob.rotation_euler = (0, 0, math.atan2(-loc[0], loc[1]) * 0.8)
    ob.visible_shadow = False
    return ob

def _wisp_mat():
    m, nt = _newmat("Sky_Wisp")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    g = tc.outputs["Generated"]
    x, y, z = _sep(nt, g)
    sv = _comb(nt, _m(nt, "MULTIPLY", x, 1.2), _m(nt, "MULTIPLY", y, 3.2), 0.0)
    n = _noise(nt, sv, 2.2, 2.5, 0.55, 0.6)
    r = _m(nt, "MULTIPLY", _v(nt, "LENGTH", _v(nt, "MULTIPLY", _v(nt, "SUBTRACT", g, (0.5, 0.5, 0.5)),
                                                    (2.0, 2.0, 0.0))), 1.0)
    edge = _m(nt, "SUBTRACT", 1.0, _mr(nt, r, 0.45, 1.0))
    a = _m(nt, "MULTIPLY", _mr(nt, n, 0.45, 0.78), edge)
    col = _mix(nt, _mr(nt, n, 0.5, 0.75), "#dde3f6", "#ffffff")
    _out(nt, col, 1.0, alpha=_m(nt, "MULTIPLY", a, 0.38))
    _blended(m)
    m.use_backface_culling = False
    return m

CLOUDS = [  # (x, y, base z, height, seed)
    (260, 540, 40, 125, 1), (-380, 500, 45, 105, 2), (50, 620, 22, 80, 3), (-400, 360, 165, 60, 4),
    (430, 330, 60, 92, 5), (-540, 300, 55, 88, 6), (150, 380, 160, 52, 7), (-80, 590, 45, 78, 9),
    (480, 420, 30, 100, 10), (-20, 380, 215, 38, 11),
]
WISPS = [  # (x, y, z, sx, sy, rotz)
    (-120, 380, 300, 260, 70, 0.5), (200, 420, 330, 300, 60, -0.3), (40, 600, 280, 340, 80, 0.15),
    (-380, 300, 290, 240, 60, 0.9),
]

def build_clouds(coll, detail=1.0):
    cm = _cloud_mat()
    res = max(0.035, 0.05 / max(detail, 0.3))
    out = []
    for i, (x, y, z, h, seed) in enumerate(CLOUDS[:max(3, int(len(CLOUDS) * min(detail, 1.0)))]):
        out.append(_cloud("Sky_Cloud_%02d" % i, (x, y, z), h, seed, cm, coll, res))
    wm = _wisp_mat()
    for i, (x, y, z, sx, sy, rz) in enumerate(WISPS):
        mb = MB()
        mb.poly([(-sx, -sy, 0), (sx, -sy, 0), (sx, sy, 0), (-sx, sy, 0)], [(0, 1, 2, 3)], 0, recalc=False)
        ob = mb.to_object("Sky_Wisp_%d" % i, [wm], coll)
        ob.location = (x, y, z)
        ob.rotation_euler = (0, 0, rz)
        out.append(ob)
    return out

# ======================================================================= v2: moods (overcast / sunset) + town
# Direction TOWARD the (visible or hidden) sun per mood. sunny keeps T.SUN_DIR.
MOOD_SUN = {
    "sunny": tuple(T.SUN_DIR),
    "overcast": tuple(Vector((-0.40, 0.78, 0.48)).normalized()),
    "sunset": tuple(Vector((-0.42, 0.90, 0.13)).normalized()),
}
MOOD_HORIZON = {"sunny": HORIZON, "overcast": "#c8cfdb", "sunset": "#f5d9ab"}
OVERCAST_STOPS = [(0.0, "#ccd2dd"), (0.06, "#c2c9d7"), (0.2, "#afb9cd"), (0.45, "#9ca8c1"), (0.75, "#8e9bb7"),
                  (1.0, "#8592b0")]
SUNSET_STOPS = [(0.0, "#fbe7b8"), (0.04, "#f7d9a6"), (0.12, "#efc5a0"), (0.26, "#d4b0b6"), (0.45, "#b3a1bf"),
                (0.7, "#9a92b8"), (1.0, "#8781aa")]

def _cloud_layer(nt, d, scale, stretch, cover, soft, light2d, seed, detail=3.0, distort=0.5):
    """painted cloud field on a virtual cloud plane (d.xy / d.z): returns (body, lit_edge, core) masks."""
    x, y, z = _sep(nt, d)
    zc = _m(nt, "MAXIMUM", z, 0.035)
    px = _m(nt, "ADD", _m(nt, "MULTIPLY", _m(nt, "DIVIDE", x, zc), scale), seed * 7.31)
    py = _m(nt, "ADD", _m(nt, "MULTIPLY", _m(nt, "DIVIDE", y, zc), scale * stretch), seed * 3.17)
    p = _comb(nt, px, py, seed * 1.3)
    n = _noise(nt, p, 1.0, detail, 0.55, distort)
    p2 = _v(nt, "ADD", p, (light2d[0], light2d[1], 0.0))
    n2 = _noise(nt, p2, 1.0, detail, 0.55, distort)
    body = _mr(nt, n, cover, cover + soft)
    body2 = _mr(nt, n2, cover, cover + soft)
    lit = _m(nt, "MULTIPLY", body, _m(nt, "SUBTRACT", 1.0, body2))
    core = _mr(nt, n, cover + 0.09, cover + 0.09 + soft)
    fade = _mr(nt, z, 0.0, 0.11)
    return (_m(nt, "MULTIPLY", body, fade), _m(nt, "MULTIPLY", lit, fade), _m(nt, "MULTIPLY", core, fade))

def _sky_overcast(nt, d):
    """grey-blue overcast: soft gradient + two layers of soft painted stratus (darker blue-grey bodies,
    lighter lit edges) - refs 24/29/45."""
    x, y, z = _sep(nt, d)
    col = _ramp(nt, _m(nt, "MAXIMUM", z, 0.0), OVERCAST_STOPS)
    # big painterly value blotches
    bl = _noise(nt, _v(nt, "MULTIPLY", d, (1.0, 1.0, 2.5)), 1.4, 2.0, 0.5, 0.3)
    col = _mix(nt, 1.0, col, _mr(nt, bl, 0.3, 0.7, 0.95, 1.05), "MULTIPLY")
    b1, l1, c1 = _cloud_layer(nt, d, 0.42, 2.6, 0.5, 0.05, (0.10, -0.18), 1)
    col = _mix(nt, _m(nt, "MULTIPLY", b1, 0.9), col, "#8996b2")
    col = _mix(nt, _m(nt, "MULTIPLY", c1, 0.55), col, "#7a87a6")
    col = _mix(nt, _m(nt, "MULTIPLY", l1, 0.85), col, "#cdd4e1")
    b2, l2, c2 = _cloud_layer(nt, d, 0.9, 3.4, 0.58, 0.06, (0.08, -0.12), 5, 2.0, 0.8)
    col = _mix(nt, _m(nt, "MULTIPLY", b2, 0.55), col, "#c6cddb")
    col = _mix(nt, _m(nt, "MULTIPLY", l2, 0.6), col, "#e3e7ef")
    sv = _v(nt, "MULTIPLY", d, (2.2, 2.2, 7.0))
    n = _noise(nt, sv, 1.6, 4.0, 0.6, 0.8)
    col = _mix(nt, 1.0, col, _m(nt, "ADD", 0.965, _m(nt, "MULTIPLY", n, 0.07)), "MULTIPLY")
    return col

def _sky_sunset(nt, d, sun_dir):
    """warm low sun: cream-gold horizon -> peach -> lavender top, sun glow, lavender-grey cloud bands with gold
    lit edges, golden clouds near the horizon / sun - refs 37/39/42."""
    x, y, z = _sep(nt, d)
    col = _ramp(nt, _m(nt, "MAXIMUM", z, 0.0), SUNSET_STOPS)
    dt = _m(nt, "MAXIMUM", _v(nt, "DOT_PRODUCT", d, tuple(sun_dir)), 0.0)
    wide = _m(nt, "MULTIPLY", _m(nt, "POWER", dt, 3.0), 0.55)
    col = _mix(nt, _m(nt, "MINIMUM", wide, 1.0), col, "#ffd9a0")
    g = _m(nt, "ADD", _m(nt, "MULTIPLY", _m(nt, "POWER", dt, 40.0), 0.8), _m(nt, "MULTIPLY", _m(nt, "POWER", dt, 9.0), 0.35))
    col = _mix(nt, _m(nt, "MINIMUM", g, 1.0), col, "#fff3cf")
    warmth = _m(nt, "MAXIMUM", _mr(nt, z, 0.22, 0.03), _m(nt, "POWER", dt, 4.0))   # 1 near horizon / sun
    sl = Vector((sun_dir[0], sun_dir[1], 0.0))
    sl = sl.normalized() * 0.16 if sl.length > 1e-4 else Vector((0.0, 0.16, 0.0))
    b1, l1, c1 = _cloud_layer(nt, d, 0.38, 3.0, 0.52, 0.045, (sl.x, sl.y), 2)
    ccol = _mix(nt, warmth, "#9d90b3", "#e7b46a")
    col = _mix(nt, _m(nt, "MULTIPLY", b1, 0.92), col, ccol)
    col = _mix(nt, _m(nt, "MULTIPLY", c1, 0.4), col, _mix(nt, warmth, "#8a7fa6", "#d99a55"))
    col = _mix(nt, _m(nt, "MULTIPLY", l1, 0.95), col, "#ffe1a6")
    b2, l2, c2 = _cloud_layer(nt, d, 0.85, 4.0, 0.6, 0.05, (sl.x * 0.7, sl.y * 0.7), 7, 2.0, 0.8)
    col = _mix(nt, _m(nt, "MULTIPLY", b2, 0.6), col, _mix(nt, warmth, "#c8b2c4", "#f5cf8a"))
    col = _mix(nt, _m(nt, "MULTIPLY", l2, 0.7), col, "#fff0c8")
    sv = _v(nt, "MULTIPLY", d, (2.2, 2.2, 7.0))
    n = _noise(nt, sv, 1.6, 4.0, 0.6, 0.8)
    col = _mix(nt, 1.0, col, _m(nt, "ADD", 0.965, _m(nt, "MULTIPLY", n, 0.07)), "MULTIPLY")
    return col

def sky_color_tree(nt, d, mood="sunny", sun_dir=None):
    """colour socket of the painted sky for direction d (used by the dome and the world)."""
    if mood == "overcast":
        return _sky_overcast(nt, d)
    if mood == "sunset":
        return _sky_sunset(nt, d, Vector(sun_dir or MOOD_SUN["sunset"]).normalized())
    return _sky_gradient(nt, d)

def set_sky_mood(mood="sunny", sun_dir=None):
    """Switch an already built sky (build_sky) to 'sunny' | 'overcast' | 'sunset':
    rewrites the dome material, moves/recolours the sun disc + glow (hidden for overcast), hides the 3D cumulus
    clouds for overcast/sunset (their clouds are painted into the dome), returns the sun direction used."""
    sd = Vector(sun_dir or MOOD_SUN.get(mood, T.SUN_DIR)).normalized()
    dome = bpy.data.objects.get("Sky_Dome")
    if dome is not None:
        m, nt = _newmat("Sky_Dome_" + mood)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        d = _v(nt, "NORMALIZE", tc.outputs["Object"])
        _out(nt, sky_color_tree(nt, d, mood, tuple(sd)))
        dome.data.materials.clear()
        dome.data.materials.append(m)
    sun, glow = bpy.data.objects.get("Sky_Sun"), bpy.data.objects.get("Sky_SunGlow")
    if sun is not None:
        sun.location = sd * SUN_DIST
        sun.hide_render = mood == "overcast"
        m, nt = _newmat("Sky_SunDisc_" + mood)
        _out(nt, "#fff0c4" if mood == "sunset" else "#fffbea", strength=6.0 if mood == "sunset" else 9.0)
        sun.data.materials.clear()
        sun.data.materials.append(m)
        sun.scale = (0.8, 0.8, 0.8) if mood == "sunset" else (1, 1, 1)
    if glow is not None:
        glow.location = sd * (SUN_DIST - 15)
        glow.rotation_euler = (-sd).to_track_quat("Z", "Y").to_euler()
        glow.hide_render = mood == "overcast"
        gm, nt = _newmat("Sky_SunGlow_" + mood)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        r = _m(nt, "MULTIPLY", _v(nt, "DISTANCE", tc.outputs["Generated"], (0.5, 0.5, 0.5)), 2.0)
        a = _m(nt, "POWER", _m(nt, "SUBTRACT", 1.0, r, clamp=True), 2.2 if mood == "sunset" else 2.6)
        _out(nt, "#ffd98f" if mood == "sunset" else "#fff1c8", 2.2, alpha=_m(nt, "MULTIPLY", a, 0.85 if mood == "sunset" else 0.75))
        _blended(gm)
        gm.use_backface_culling = False
        glow.data.materials.clear()
        glow.data.materials.append(gm)
        glow.scale = (1.6, 1.6, 1.6) if mood == "sunset" else (1, 1, 1)
    for ob in bpy.data.objects:
        if ob.name.startswith(("Sky_Cloud_", "Sky_Wisp_")):
            ob.hide_render = mood != "sunny"
            ob.hide_viewport = mood != "sunny"
    return sd

def setup_world_sky_mood(mood="sunny", sun_dir=None, ambient_color="#c9c6f0", ambient=0.1):
    """World for a mood: camera rays see the painted mood sky; lighting rays get the flat ambient (same split as
    lighting._world, so cel thresholds don't move). Call after lighting.setup_lighting()."""
    sc = bpy.context.scene
    w = sc.world or bpy.data.worlds.new("Sky_World")
    sc.world = w
    nt = _nodes(w)
    out = nt.nodes.new("ShaderNodeOutputWorld")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    d = _v(nt, "NORMALIZE", tc.outputs["Generated"])
    bg = nt.nodes.new("ShaderNodeBackground")
    _L(nt, sky_color_tree(nt, d, mood, sun_dir), bg.inputs[0])
    amb = nt.nodes.new("ShaderNodeBackground")
    amb.inputs[0].default_value = T.lin(ambient_color)
    amb.inputs[1].default_value = ambient / max(1e-4, sum(T.lin(ambient_color)[:3]) / 3.0)
    lp = nt.nodes.new("ShaderNodeLightPath")
    ms = nt.nodes.new("ShaderNodeMixShader")
    _L(nt, lp.outputs["Is Camera Ray"], ms.inputs[0])
    _L(nt, amb.outputs[0], ms.inputs[1])
    _L(nt, bg.outputs[0], ms.inputs[2])
    _L(nt, ms.outputs[0], out.inputs["Surface"])
    return w

TOWN_WALLS = ["#f1e4c8", "#f3d6b4", "#efe9dc", "#e9d2b8", "#f6e8cf"]
TOWN_ROOFS = ["#c9503c", "#d76a45", "#b8483a", "#cf5d3f"]

def build_town(coll=None, n=60, seed=3, area=(-230.0, 230.0, 62.0, 210.0), avoid=((-75.0, 60.0, 22.0, 70.0),),
               scale=1.0, haze=0.55):
    """v2: cream houses with red/orange gable roofs scattered behind the stadium (refs 10/11). One mesh,
    painted emission materials (no light / shadow cost). avoid: list of (x0, x1, y0, y1) boxes kept empty."""
    sc = bpy.context.scene
    if coll is None:
        root = bpy.data.collections.get("Sky") or _coll("Sky", sc.collection)
        coll = _coll("Sky_Town", root)
    rnd = random.Random(seed)
    mats = [paint("Sky_TownWall%d" % i, c, shade=None, tex=0.05, haze=haze, wobble=0.0, thr=0.05)
            for i, c in enumerate(TOWN_WALLS)]
    mats += [paint("Sky_TownRoof%d" % i, c, shade=None, tex=0.06, haze=haze, wobble=0.0, thr=0.1)
             for i, c in enumerate(TOWN_ROOFS)]
    mats.append(paint("Sky_TownWin", "#7f9bc4", shade="#6f88b0", tex=0.0, haze=haze, wobble=0.0))
    inks = [ink("Sky_TownInk%d" % i, _ink_hex(c), haze) for i, c in enumerate(TOWN_WALLS + TOWN_ROOFS + ["#7f9bc4"])]
    nW, nR = len(TOWN_WALLS), len(TOWN_ROOFS)
    WIN = nW + nR
    mb = MB()
    placed = 0
    tries = 0
    while placed < n and tries < n * 30:
        tries += 1
        x, y = rnd.uniform(area[0], area[1]), rnd.uniform(area[2], area[3])
        if any(a[0] < x < a[1] and a[2] < y < a[3] for a in avoid):
            continue
        w, dpt = rnd.uniform(6, 11) * scale, rnd.uniform(5, 8) * scale
        h = rnd.uniform(4.5, 8.0) * scale
        rz = rnd.choice([0.0, math.pi / 2]) + rnd.uniform(-0.25, 0.25)
        gz = _hill_z(HILLS, x, y) - 0.3
        R = Matrix.Rotation(rz, 4, "Z")
        T_ = Matrix.Translation((x, y, gz))
        M = T_ @ R
        wm = rnd.randrange(nW)
        rm = nW + rnd.randrange(nR)
        bm = mb.bm
        r = bmesh.ops.create_cube(bm, size=1.0, matrix=M @ Matrix.Translation((0, 0, h / 2)) @
                                  Matrix.Diagonal((w, dpt, h, 1.0)))
        mb._tag(r["verts"], wm)
        rh = dpt * rnd.uniform(0.35, 0.55)
        o = 0.35 * scale
        pts = [(-w / 2 - o, -dpt / 2 - o, h), (w / 2 + o, -dpt / 2 - o, h), (w / 2 + o, 0, h + rh), (-w / 2 - o, 0, h + rh),
               (-w / 2 - o, dpt / 2 + o, h), (w / 2 + o, dpt / 2 + o, h)]
        pts = [tuple(M @ Vector(p)) for p in pts]
        mb.poly(pts, [(0, 1, 2, 3), (3, 2, 5, 4), (0, 3, 4), (1, 5, 2), (0, 4, 5, 1)], rm)
        # windows (front + back faces): small dark quads slightly proud of the wall
        for side in (-1, 1):
            for k in range(max(1, int(w / 2.6))):
                u = -w / 2 + (k + 0.5) * w / max(1, int(w / 2.6))
                for zz in ((1.3, 2.5), (h * 0.62, h * 0.62 + 1.1)) if h > 5.5 else ((1.3, 2.5),):
                    yy = side * (dpt / 2 + 0.03)
                    q = [(u - 0.45, yy, zz[0]), (u + 0.45, yy, zz[0]), (u + 0.45, yy, zz[1]), (u - 0.45, yy, zz[1])]
                    q = [tuple(M @ Vector(p)) for p in q]
                    vs = [bm.verts.new(p) for p in q]
                    f = bm.faces.new(vs if side < 0 else vs[::-1])
                    f.material_index = WIN
        placed += 1
    ob = mb.to_object("Sky_Town", mats, coll, outline=0.12 * scale, inks=inks)
    return ob

# ======================================================================= main entry
def build_sky(detail=1.0, mood=None, town=False):
    """Build sky + far background into the current scene. Returns a dict of the created objects.
    v2: mood=None/'sunny' (default, unchanged) | 'overcast' | 'sunset' -> set_sky_mood() after building.
    town=True adds build_town() (cream houses with red roofs on the horizon, refs 10/11)."""
    _TREE_MATS.clear()
    sc = bpy.context.scene
    root = _coll("Sky", sc.collection)
    c_sky = _coll("Sky_Dome", root)
    c_cl = _coll("Sky_Clouds", root)
    c_bld = _coll("Sky_Building", root)
    c_tr = _coll("Sky_Trees", root)
    c_land = _coll("Sky_Land", root)
    dome = build_dome(c_sky)
    sun, glow = build_sun(c_sky)
    clouds = build_clouds(c_cl, detail)
    bld = build_building(c_bld)
    trees = build_trees(c_tr, detail)
    land = build_land(c_land)
    res = {"collection": root, "dome": dome, "sun": sun, "sun_glow": glow, "clouds": c_cl,
           "cloud_objects": clouds, "building": bld, "trees": trees, "trees_collection": c_tr,
           "mountains": land["mountains"], "hills": land["hills"], "far_ground": land["ground"],
           "path": land["path"]}
    if town:
        res["town"] = build_town(_coll("Sky_Town", root))
    if mood and mood != "sunny":
        res["sun_dir"] = set_sky_mood(mood)
    return res
