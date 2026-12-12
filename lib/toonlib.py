# toonlib.py - SHARED cel-shading toolkit for every asset module (hero, rival, stadium, sky).
# API is FROZEN: keep these function names/signatures working. Internals may be upgraded by the look-dev agent.
# Usage inside Blender:  import sys; sys.path.insert(0, LIB_DIR); import toonlib as T
#
# v2 (look-dev): toon() = crisp single shadow step (1-2 px AA band), hue-preserving lavender shadow,
#   view-space cream rim crescent that always reads on the sun side (left), view-dependent hard highlight,
#   optional painterly variation (paint=True). Cast shadows are received (EEVEE Shader-to-RGB).
#   Outlines: even-thickness inverted hull + screen_space_outlines(camera) to keep line width ~uniform on screen.
#   add_lineart(collection, thickness, color): optional Grease-Pencil Line Art for inner/crease lines.
import bpy, bmesh, math, random
from mathutils import Vector, Matrix, Quaternion

def scene():
    return bpy.context.scene

def reset_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)

def lin(h, a=1.0):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c) + (a,)

# Shadow tint (multiplied with the fill, then hue/saturation preserved). Tuned so the hero fill #dcd8ee
# lands on the spec's shadow #aca3d0 and strongman skin #c98858 on ~#9a5d3c.
SHADE = lin("#cac1e0")
RIM_COL = lin("#f6e6ae")        # cream rim light (spec #f4e3a8, a touch brighter: it is not graded down)
RIM_DIR = Vector((-0.85, 0.25, 0.45)).normalized()
INK = "#1c1a30"
SUN_DIR = Vector((-0.45, 0.75, 0.50)).normalized()   # direction TOWARD the visible sun (upper-left, behind subject)
# Key light used for cel shading. Raw Shader-to-RGB of a white diffuse = KEY_ENERGY/pi * cos -> threshold 0.5 ~ 72 deg.
KEY_ENERGY = 4.5
KEY_COLOR = "#fff3dc"
AMBIENT = 0.10                  # world light seen by materials (lighting.py); shifts the threshold a little
_KEY_GAIN = KEY_ENERGY / math.pi * 0.92   # S2R luminance of a white diffuse facing the key (key colour lum ~0.92)

def key_from_sun(sun_dir, elev=0.30, frontal=1.15):
    """Cartoon cheat: the visible sun sits upper-left BEHIND the subject (glow, god rays, rim), but the shading key
    comes from the front-left, low, so faces read lit with a lavender crescent on the right (ref 07).
    elev = sin(key elevation)."""
    s = Vector(sun_dir).normalized()
    h = Vector((s.x * 1.2, -abs(s.y) * frontal, 0.0)).normalized()
    return Vector((h.x, h.y, math.tan(math.asin(min(0.95, elev))))).normalized()

KEY_DIR = key_from_sun(SUN_DIR, 0.42)   # default; lighting.setup_lighting() writes the live value to scene["key_dir"]
# direction toward the SHADOW-CASTING sun lamp (higher than the shading key so cast shadows stay compact and
# the ground is far from the terminator); live value in scene["shadow_dir"]
SHADOW_DIR = key_from_sun(SUN_DIR, 0.70, 1.0)

# ================================================================ materials
def _nodes(m):
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    nt.nodes.clear()
    return nt

def mix_rgba(nt, blend="MIX", fac=None):
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type = "RGBA"
    n.blend_type = blend
    if fac is not None:
        n.inputs[0].default_value = fac
    return n  # 0 fac, 6 A, 7 B -> out 2

def math_node(nt, op, a=None, b=None):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n

def _m(nt, op, a=None, b=None, c=None, clamp=False):
    """math helper returning the output socket (accepts sockets or numbers, 3 inputs)."""
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    n.use_clamp = clamp
    for i, v in enumerate((a, b, c)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]

def _vm(nt, op, a=None, b=None):
    n = nt.nodes.new("ShaderNodeVectorMath")
    n.operation = op
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (tuple, list, Vector)):
            n.inputs[i].default_value = tuple(v)[:3]
        else:
            nt.links.new(v, n.inputs[i])
    return n

def _maprange(nt, val, a, b, lo=0.0, hi=1.0):
    n = nt.nodes.new("ShaderNodeMapRange")
    n.clamp = True
    nt.links.new(val, n.inputs["Value"])
    for sock, v in ((1, a), (2, b)):
        if isinstance(v, (int, float)):
            n.inputs[sock].default_value = v
        else:
            nt.links.new(v, n.inputs[sock])
    n.inputs[3].default_value = lo
    n.inputs[4].default_value = hi
    return n.outputs[0]

def _shadow_color(nt, base_sock, shade, hue_keep, sat_boost, val_mul):
    """multiply by the lavender tint, then pull hue back toward the fill and keep (boost) saturation."""
    mul = mix_rgba(nt, "MULTIPLY", 1.0)
    nt.links.new(base_sock, mul.inputs[6])
    if isinstance(shade, (tuple, list)):
        mul.inputs[7].default_value = tuple(shade)[:3] + (1.0,) if len(shade) >= 3 else shade
    else:
        nt.links.new(shade, mul.inputs[7])
    sb = nt.nodes.new("ShaderNodeSeparateColor"); sb.mode = "HSV"
    sm = nt.nodes.new("ShaderNodeSeparateColor"); sm.mode = "HSV"
    nt.links.new(base_sock, sb.inputs[0])
    nt.links.new(mul.outputs[2], sm.inputs[0])
    hb, s_b = sb.outputs[0], sb.outputs[1]
    hm, s_m, v_m = sm.outputs[0], sm.outputs[1], sm.outputs[2]
    # keep factor fades out for unsaturated fills (grey has no meaningful hue)
    kf = _m(nt, "MULTIPLY", _maprange(nt, s_b, 0.04, 0.22), hue_keep)
    dh = _m(nt, "SUBTRACT", hm, hb)
    dh = _m(nt, "SUBTRACT", dh, _m(nt, "ROUND", dh))            # wrap to [-0.5, 0.5]
    h = _m(nt, "ADD", hb, _m(nt, "MULTIPLY", dh, _m(nt, "SUBTRACT", 1.0, kf)))
    h = _m(nt, "FRACT", h)
    s = _m(nt, "MULTIPLY", s_m, sat_boost, clamp=True)
    v = _m(nt, "MULTIPLY", v_m, val_mul)
    cc = nt.nodes.new("ShaderNodeCombineColor"); cc.mode = "HSV"
    nt.links.new(h, cc.inputs[0]); nt.links.new(s, cc.inputs[1]); nt.links.new(v, cc.inputs[2])
    return cc.outputs[0]

def _paint(nt, base_sock, amt, scale):
    """very subtle painterly value/temperature variation in object space (backgrounds)."""
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = noise(nt, scale, tc.outputs["Object"], detail=4.0)
    n1.inputs["Roughness"].default_value = 0.6
    n2 = noise(nt, scale * 7.0, tc.outputs["Object"], detail=2.0)
    n2.inputs["Distortion"].default_value = 0.8
    f = _m(nt, "ADD", _m(nt, "MULTIPLY", _m(nt, "SUBTRACT", n1.outputs["Fac"], 0.5), amt * 2.0),
           _m(nt, "MULTIPLY", _m(nt, "SUBTRACT", n2.outputs["Fac"], 0.5), amt))
    f = _m(nt, "ADD", f, 1.0)
    mul = mix_rgba(nt, "MULTIPLY", 1.0)
    nt.links.new(base_sock, mul.inputs[6])
    nt.links.new(f, mul.inputs[7])
    # temperature drift: warm where the big noise is high, cool where low
    temp = mix_rgba(nt, "MIX")
    nt.links.new(_m(nt, "MULTIPLY", _maprange(nt, n1.outputs["Fac"], 0.3, 0.7), 1.0), temp.inputs[0])
    temp.inputs[6].default_value = (0.94, 0.97, 1.06, 1)
    temp.inputs[7].default_value = (1.05, 1.0, 0.94, 1)
    mul2 = mix_rgba(nt, "MULTIPLY", amt * 3.0)
    nt.links.new(mul.outputs[2], mul2.inputs[6])
    nt.links.new(temp.outputs[2], mul2.inputs[7])
    return mul2.outputs[2]

def _rim_mask(nt, rim_amt, rim_dir):
    """view-space crescent on the sun side. Width = fraction of the silhouette radius (rim_amt 0.55 ~ 6%)."""
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    w = max(0.004, (1.0 - rim_amt) * 0.18)
    # radial position on the silhouette: sin(angle between normal and view) (1 at the outline)
    ni = _vm(nt, "DOT_PRODUCT", geo.outputs["Normal"], geo.outputs["Incoming"]).outputs["Value"]
    ni = _m(nt, "ABSOLUTE", ni)
    radial = _m(nt, "SQRT", _m(nt, "SUBTRACT", 1.0, _m(nt, "MULTIPLY", ni, ni), clamp=True))
    # normal in camera space -> 2D screen direction
    vt = nt.nodes.new("ShaderNodeVectorTransform")
    vt.vector_type, vt.convert_from, vt.convert_to = "NORMAL", "WORLD", "CAMERA"
    nt.links.new(geo.outputs["Normal"], vt.inputs[0])
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(vt.outputs[0], sep.inputs[0])
    n2 = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(sep.outputs[0], n2.inputs[0]); nt.links.new(sep.outputs[1], n2.inputs[1])
    n2n = _vm(nt, "NORMALIZE", n2.outputs[0])
    # sun direction in camera space, forced to the left half of the screen
    st = nt.nodes.new("ShaderNodeVectorTransform")
    st.vector_type, st.convert_from, st.convert_to = "VECTOR", "WORLD", "CAMERA"
    st.inputs[0].default_value = tuple(rim_dir)
    ss = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(st.outputs[0], ss.inputs[0])
    rx = _m(nt, "MULTIPLY", _m(nt, "MAXIMUM", _m(nt, "ABSOLUTE", ss.outputs[0]), 0.55), -1.0)
    ry = _m(nt, "ADD", _m(nt, "MULTIPLY", _m(nt, "MINIMUM", _m(nt, "MAXIMUM", ss.outputs[1], -0.3), 1.0), 0.3), 0.05)
    r2 = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(rx, r2.inputs[0]); nt.links.new(ry, r2.inputs[1])
    r2n = _vm(nt, "NORMALIZE", r2.outputs[0])
    d = _vm(nt, "DOT_PRODUCT", n2n.outputs[0], r2n.outputs[0]).outputs["Value"]
    c = _maprange(nt, d, 0.15, 0.75)                              # crescent: thick in the middle, tapering
    weff = _m(nt, "MULTIPLY", _m(nt, "SQRT", c), w)
    edge = _m(nt, "SUBTRACT", 1.0, weff)
    return _m(nt, "GREATER_THAN", radial, edge)

def _scene_vec(nt, prop, default):
    """normalized vector from scene[prop] (View-Layer attribute), falling back to `default` when unset."""
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_type = "VIEW_LAYER"
    at.attribute_name = prop
    has = _m(nt, "GREATER_THAN", _vm(nt, "LENGTH", at.outputs["Vector"]).outputs["Value"], 0.01)
    km = nt.nodes.new("ShaderNodeMix")
    km.data_type = "VECTOR"
    nt.links.new(has, km.inputs[0])
    km.inputs[4].default_value = tuple(default)
    nt.links.new(at.outputs["Vector"], km.inputs[5])
    return _vm(nt, "NORMALIZE", km.outputs[1]).outputs[0]

def _light_factor(nt, threshold, soft):
    """0 = shadow, 1 = lit.  Terminator from the SMOOTH analytic N.key (scene['key_dir'] via a View-Layer attribute,
    fallback KEY_DIR) -> no faceted self-shadow 'terminator' artifacts on low-poly shapes.  Cast shadows from other
    objects come from EEVEE Shader-to-RGB visibility, trusted only away from the terminator."""
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    key = _scene_vec(nt, "key_dir", KEY_DIR)
    sdir = _scene_vec(nt, "shadow_dir", SHADOW_DIR)
    nl = _vm(nt, "DOT_PRODUCT", geo.outputs["Normal"], key).outputs["Value"]
    ns = _vm(nt, "DOT_PRODUCT", geo.outputs["Normal"], sdir).outputs["Value"]
    cthr = (threshold - AMBIENT) / _KEY_GAIN
    s2 = soft / _KEY_GAIN
    lit_a = _maprange(nt, nl, cthr - s2, cthr + s2)
    # received shadows
    diff = nt.nodes.new("ShaderNodeBsdfDiffuse")
    diff.inputs["Color"].default_value = (1, 1, 1, 1)
    s2r = nt.nodes.new("ShaderNodeShaderToRGB")
    nt.links.new(diff.outputs[0], s2r.inputs[0])
    bw = nt.nodes.new("ShaderNodeRGBToBW")
    nt.links.new(s2r.outputs[0], bw.inputs[0])
    vis = _m(nt, "DIVIDE", _m(nt, "SUBTRACT", bw.outputs[0], AMBIENT),
             _m(nt, "MULTIPLY", _m(nt, "MAXIMUM", ns, 0.05), _KEY_GAIN))
    visf = _maprange(nt, vis, 0.35, 0.6)
    trust = _maprange(nt, ns, 0.12, 0.3)      # ignore faceted self-shadow near the lamp's own terminator
    shad = _m(nt, "MULTIPLY", _m(nt, "SUBTRACT", 1.0, visf), trust)
    return _m(nt, "MULTIPLY", lit_a, _m(nt, "SUBTRACT", 1.0, shad))

def toon(name, color="#ffffff", base=None, shade=SHADE, threshold=0.5, rim=False, rim_amt=0.55, hi=False,
         paint=False, soft=0.02, hue_keep=0.55, sat_boost=1.05, shadow_value=1.0, rim_col=None,
         rim_dir=None, hi_amt=0.3, hi_size=0.5, paint_amt=0.035, paint_scale=2.5):
    """Cel material.  threshold: light level of the shadow step (0.5 ~ 70 deg from the key light).
    rim/rim_amt: cream crescent on the sun side (higher rim_amt = thinner).  hi: small hard white highlight.
    paint=True: subtle painterly noise (backgrounds).  soft: half-width of the AA band of the shadow step.
    base: callable(nt) -> color socket (procedural fills)."""
    m = bpy.data.materials.new(name)
    nt = _nodes(m)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    lit = _light_factor(nt, threshold, soft)
    # --- fill
    if base is None:
        rgb = nt.nodes.new("ShaderNodeRGB")
        rgb.outputs[0].default_value = lin(color)
        base_sock = rgb.outputs[0]
    else:
        base_sock = base(nt)
    if paint:
        base_sock = _paint(nt, base_sock, paint_amt, paint_scale)
    shadow = _shadow_color(nt, base_sock, shade, hue_keep, sat_boost, shadow_value)
    mix = mix_rgba(nt)
    nt.links.new(lit, mix.inputs[0])
    nt.links.new(shadow, mix.inputs[6])
    nt.links.new(base_sock, mix.inputs[7])
    col = mix.outputs[2]
    if hi:  # hard view-dependent highlight shape on the lit side
        gl = nt.nodes.new("ShaderNodeBsdfGlossy")
        gl.inputs["Roughness"].default_value = 0.08 + 0.14 * hi_size
        gl.inputs["Color"].default_value = (1, 1, 1, 1)
        s2 = nt.nodes.new("ShaderNodeShaderToRGB")
        nt.links.new(gl.outputs[0], s2.inputs[0])
        b2 = nt.nodes.new("ShaderNodeRGBToBW")
        nt.links.new(s2.outputs[0], b2.inputs[0])
        hf = _maprange(nt, b2.outputs[0], 3.6, 3.7)
        hf = _m(nt, "MULTIPLY", _m(nt, "MULTIPLY", hf, lit), hi_amt)
        hm = mix_rgba(nt, "SCREEN")
        nt.links.new(hf, hm.inputs[0])
        nt.links.new(col, hm.inputs[6])
        hm.inputs[7].default_value = (1, 1, 1, 1)
        col = hm.outputs[2]
    if rim:
        rmask = _rim_mask(nt, rim_amt, Vector(rim_dir) if rim_dir is not None else SUN_DIR)
        rm = mix_rgba(nt)
        nt.links.new(rmask, rm.inputs[0])
        nt.links.new(col, rm.inputs[6])
        rm.inputs[7].default_value = lin(rim_col) if isinstance(rim_col, str) else (rim_col or RIM_COL)
        col = rm.outputs[2]
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(col, em.inputs[0])
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    m.diffuse_color = lin(color)
    m["fill"] = color
    return m

def flat(name, color, strength=1.0):
    m = bpy.data.materials.new(name)
    nt = _nodes(m)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs[0].default_value = lin(color)
    em.inputs[1].default_value = strength
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    m.diffuse_color = lin(color)
    return m

def outline_mat(ink=INK):
    m = bpy.data.materials.new("Outline")
    nt = _nodes(m)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs[0].default_value = lin(ink)
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    lp = nt.nodes.new("ShaderNodeLightPath")
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Shadow Ray"], mx.inputs[0])
    nt.links.new(em.outputs[0], mx.inputs[1])
    nt.links.new(tr.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    m.use_backface_culling = True
    if hasattr(m, "use_backface_culling_shadow"):
        m.use_backface_culling_shadow = True
    if hasattr(m, "use_transparent_shadow"):
        m.use_transparent_shadow = True    # hull never darkens the cel shadow shapes
    m.diffuse_color = lin(ink)
    m["ink"] = ink
    return m

OUTLINE = outline_mat()
_INKS = {}

def ink_hex(fill):
    """dark navy ink tinted by the fill (colored lines like the reference)."""
    h = fill.lstrip("#")
    r, g, b = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    k = 0.2
    return "#%02x%02x%02x" % (min(255, int(r * k + 0x1c * 0.40)), min(255, int(g * k + 0x1a * 0.40)),
                              min(255, int(b * k + 0x30 * 0.40)))

def ink_for(mat):
    fill = mat.get("fill") if mat is not None else None
    if not fill:
        return OUTLINE
    m = _INKS.get(fill)
    try:
        if m is not None:
            m.name  # raises ReferenceError if the datablock was removed (scene reset)
    except ReferenceError:
        m = None
    if m is None:
        m = _INKS[fill] = outline_mat(ink_hex(fill))
    return m

def pos_sep(nt):
    g = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(g.outputs["Position"], sep.inputs[0])
    return g, sep

def noise(nt, scale, vec=None, detail=3.0):
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    if vec is not None:
        nt.links.new(vec, n.inputs["Vector"])
    return n

def ramp3(nt, fac_sock, stops):
    r = nt.nodes.new("ShaderNodeValToRGB")
    cr = r.color_ramp
    while len(cr.elements) < len(stops):
        cr.elements.new(0.5)
    for el, (p, c) in zip(cr.elements, stops):
        el.position, el.color = p, lin(c)
    nt.links.new(fac_sock, r.inputs[0])
    return r.outputs[0]

# ================================================================ mesh helpers
OUTLINE_EVEN = False   # set T.OUTLINE_EVEN = True before building rigid hard-edged props for an even-thickness hull
                       # (leave False for armature-deformed meshes: even offset spikes at elbows/armpits/cloth edges)
def finish(ob, name, mat, loc, rot, outline, smooth, subsurf, parent, shadow=True):
    ob.name = name
    ob.location = loc
    ob.rotation_euler = rot
    ob.data.materials.append(mat)
    if smooth and hasattr(ob.data, "polygons"):
        ob.data.polygons.foreach_set("use_smooth", [True] * len(ob.data.polygons))
    if subsurf:
        s = ob.modifiers.new("Subsurf", "SUBSURF")
        s.levels = s.render_levels = subsurf
    if outline:
        sol = ob.modifiers.new("Outline", "SOLIDIFY")
        sol.thickness = outline
        sol.offset = 1.0
        sol.use_flip_normals = True
        sol.use_rim = False
        sol.use_even_offset = OUTLINE_EVEN  # opt-in: even shell on hard props; spikes on deforming folds
        sol.use_quality_normals = True
        sol.material_offset = len(ob.data.materials)
        ob.data.materials.append(ink_for(mat))
        ob["outline_base"] = float(outline)  # used by screen_space_outlines()
    if parent:
        ob.parent = parent
    ob.visible_shadow = shadow
    return ob

def prim(kind, name, mat, loc=(0, 0, 0), size=(1, 1, 1), rot=(0, 0, 0), outline=0.0,
         smooth=True, subsurf=0, parent=None, shadow=True, **kw):
    if kind == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=kw.get("seg", 40), ring_count=kw.get("rings", 20), radius=1)
    elif kind == "cube":
        bpy.ops.mesh.primitive_cube_add(size=2)
        smooth = bool(subsurf) and smooth   # hard box unless subdivided (faceted subsurf cubes = blocky cel shadows)
    elif kind == "cyl":
        bpy.ops.mesh.primitive_cylinder_add(vertices=kw.get("seg", 32), radius=1, depth=2)
    elif kind == "cone":
        bpy.ops.mesh.primitive_cone_add(vertices=kw.get("seg", 32), radius1=kw["r1"], radius2=kw["r2"], depth=2)
    elif kind == "torus":
        bpy.ops.mesh.primitive_torus_add(major_radius=kw["R"], minor_radius=kw["r"],
                                         major_segments=64, minor_segments=16)
    elif kind == "grid":
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=kw.get("xs", 20), y_subdivisions=kw.get("ys", 10), size=2)
    ob = bpy.context.active_object
    ob.data.transform(Matrix.Diagonal((size[0], size[1], size[2], 1.0)))
    return finish(ob, name, mat, loc, rot, outline, smooth, subsurf, parent, shadow)

def limb(name, p1, p2, r1, mat, r2=None, outline=0.013, parent=None, subsurf=0):
    p1, p2 = Vector(p1), Vector(p2)
    v = p2 - p1
    rot = Vector((0, 0, 1)).rotation_difference(v.normalized()).to_euler()
    return prim("cone", name, mat, loc=(p1 + p2) / 2, size=(1, 1, v.length / 2), rot=rot,
                outline=outline, parent=parent, subsurf=subsurf, r1=r1, r2=r2 if r2 else r1, seg=40)

def text(name, body, mat, loc, rot, size, parent=None, extrude=0.0):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    cu.size = size
    cu.extrude = extrude
    ob = bpy.data.objects.new(name, cu)
    scene().collection.objects.link(ob)
    ob.location, ob.rotation_euler = loc, rot
    cu.materials.append(mat)
    if parent:
        ob.parent = parent
    return ob

# ================================================================ outline width control (new, optional)
def screen_space_outlines(camera=None, strength=0.45, ref_dist=4.0, ref_lens=35.0, lo=0.15, hi=3.0, objects=None):
    """Make inverted-hull widths closer to constant on screen. Adds a driver to every 'Outline' solidify
    (objects built with finish()/prim()/limb(), or any object with an 'Outline' SOLIDIFY modifier):
        thickness = base * clamp(((dist/lens) / (ref_dist/ref_lens)) ** strength, lo, hi)
    strength 0 = world-constant (old behaviour), 1 = fully screen-constant. 0.6 gives ~12 px close-ups at 85 mm
    and ~3-4 px wides for base 0.012 m at 1080p. Base = the `outline` value passed at build time.
    Drivers are simple expressions (work headless without Python auto-exec) and follow camera animation."""
    sc = scene()
    cam = camera or sc.camera
    if cam is None:
        return 0
    k = ref_lens / ref_dist
    n = 0
    for ob in (objects or sc.objects):
        mod = ob.modifiers.get("Outline") if hasattr(ob, "modifiers") else None
        if mod is None or mod.type != "SOLIDIFY":
            continue
        base = float(ob.get("outline_base", mod.thickness))
        ob["outline_base"] = base
        try:
            mod.driver_remove("thickness")
        except Exception:
            pass
        fc = mod.driver_add("thickness")
        drv = fc.driver
        drv.type = "SCRIPTED"
        v = drv.variables.new(); v.name = "d"; v.type = "LOC_DIFF"
        v.targets[0].id = ob; v.targets[1].id = cam
        v2 = drv.variables.new(); v2.name = "l"; v2.type = "SINGLE_PROP"
        v2.targets[0].id_type = "CAMERA"; v2.targets[0].id = cam.data; v2.targets[0].data_path = "lens"
        # scale compensation: solidify thickness is in local units
        sx = max(1e-4, ob.matrix_world.to_scale().length / math.sqrt(3.0))
        drv.expression = "%.6f*min(max(pow(max(d,0.05)*%.6f/max(l,1.0),%.4f),%.4f),%.4f)" % (
            base / sx, k, strength, lo, hi)
        n += 1
    return n

# ================================================================ Grease Pencil Line Art (inner / crease lines)
def _taper_group():
    """GN group: taper Grease Pencil stroke radius toward both ends (sumi-e style ink)."""
    g = bpy.data.node_groups.get("TL_StrokeTaper")
    if g is not None:
        return g
    g = bpy.data.node_groups.new("TL_StrokeTaper", "GeometryNodeTree")
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, Lk = g.nodes, g.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    g2c = N.new("GeometryNodeGreasePencilToCurves")
    sp = N.new("GeometryNodeSplineParameter")
    mn = N.new("ShaderNodeMath"); mn.operation = "MINIMUM"
    om = N.new("ShaderNodeMath"); om.operation = "SUBTRACT"; om.inputs[0].default_value = 1.0
    Lk.new(sp.outputs["Factor"], om.inputs[1])
    Lk.new(sp.outputs["Factor"], mn.inputs[0]); Lk.new(om.outputs[0], mn.inputs[1])
    mr = N.new("ShaderNodeMapRange"); mr.clamp = True
    mr.inputs[1].default_value, mr.inputs[2].default_value = 0.0, 0.3
    mr.inputs[3].default_value, mr.inputs[4].default_value = 0.15, 1.0
    Lk.new(mn.outputs[0], mr.inputs[0])
    rad = N.new("GeometryNodeInputRadius")
    mul = N.new("ShaderNodeMath"); mul.operation = "MULTIPLY"
    Lk.new(rad.outputs[0], mul.inputs[0]); Lk.new(mr.outputs[0], mul.inputs[1])
    scr = N.new("GeometryNodeSetCurveRadius")
    Lk.new(gi.outputs[0], g2c.inputs[0])
    Lk.new(g2c.outputs[0], scr.inputs["Curve"])
    Lk.new(mul.outputs[0], scr.inputs["Radius"])
    c2g = N.new("GeometryNodeCurvesToGreasePencil")
    Lk.new(scr.outputs[0], c2g.inputs[0])
    if "Instances as Layers" in c2g.inputs:
        c2g.inputs["Instances as Layers"].default_value = True
    Lk.new(c2g.outputs[0], go.inputs[0])
    return g
def add_lineart(collection, thickness=0.004, color="#2a2540", crease_deg=120.0, name="LineArt",
                taper=True, opacity=0.85, intersections=True, contour=False):
    """Optional tapered inner lines (creases, intersections; contour off because the hull draws silhouettes).
    collection: bpy.types.Collection or name. thickness: stroke radius in meters.
    Returns the Grease Pencil object (or None if Line Art is unavailable)."""
    sc = scene()
    if isinstance(collection, str):
        collection = bpy.data.collections.get(collection)
    if collection is None:
        return None
    gp = None
    for coll_name in ("grease_pencils", "grease_pencils_v3"):
        try:
            gp = getattr(bpy.data, coll_name).new(name)
            if gp.bl_rna.identifier == "GreasePencil":
                break
            gp = None
        except Exception as ex:
            print("toonlib.add_lineart:", coll_name, ex)
    if gp is None:
        return None
    ob = bpy.data.objects.new(name, gp)
    sc.collection.objects.link(ob)
    layer = gp.layers.new("Lines")
    try:
        layer.frames.new(sc.frame_start)
    except Exception:
        pass
    mat = bpy.data.materials.new(name + "_Ink")
    bpy.data.materials.create_gpencil_data(mat)
    mat.grease_pencil.color = lin(color)[:3] + (1.0,)
    gp.materials.append(mat)
    mod = ob.modifiers.new("LineArt", "LINEART")
    mod.source_type = "COLLECTION"
    mod.source_collection = collection
    mod.target_layer = "Lines"
    mod.target_material = mat
    mod.use_contour = contour
    mod.use_crease = True
    mod.crease_threshold = math.radians(crease_deg)
    mod.use_intersection = intersections
    mod.use_material = False
    mod.use_edge_mark = True
    mod.use_loose = False
    mod.radius = thickness
    mod.opacity = opacity
    mod.use_crease_on_smooth = False
    mod.smooth_tolerance = 0.1
    mod.chaining_image_threshold = 0.01
    if taper:
        try:
            gm = ob.modifiers.new("Taper", "NODES")
            gm.node_group = _taper_group()
        except Exception as ex:
            print("toonlib.add_lineart: taper unavailable:", ex)
        try:
            sm = ob.modifiers.new("Smooth", "GREASE_PENCIL_SMOOTH")
            sm.factor = 0.6
            sm.step = 2
        except Exception:
            pass
    return ob

# ================================================================ preview helpers (lighting.py owns the final rig)
def preview_rig(sky_top="#3f78d8", sky_bottom="#a9d6f5", energy=KEY_ENERGY):
    """Quick rig for asset previews. Uses lighting.setup_lighting() (front-left key, lavender ambient)
    when available; falls back to a plain sun + gradient world."""
    sc = scene()
    try:
        import lighting as _L
        return _L.setup_lighting(sc, energy=energy, sky_top=sky_top, sky_horizon=sky_bottom)
    except Exception as ex:
        print("toonlib.preview_rig: lighting.py unavailable (%s), using fallback" % ex)
    sc.render.engine = "BLENDER_EEVEE"
    sc.view_settings.view_transform = "Standard"
    sun_data = bpy.data.lights.new("Sun", "SUN")
    sun_data.energy = energy
    sun_data.angle = math.radians(1.0)
    sun = bpy.data.objects.new("Sun", sun_data)
    sc.collection.objects.link(sun)
    sun.rotation_euler = (-SHADOW_DIR).to_track_quat("-Z", "Y").to_euler()
    sc["key_dir"] = tuple(KEY_DIR)
    sc["shadow_dir"] = tuple(SHADOW_DIR)
    sc["sun_dir"] = tuple(SUN_DIR)
    w = bpy.data.worlds.new("World")
    sc.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.elements[0].position, r.color_ramp.elements[0].color = 0.5, lin(sky_bottom)
    r.color_ramp.elements[1].position, r.color_ramp.elements[1].color = 0.8, lin(sky_top)
    nt.links.new(sep.outputs[2], r.inputs[0])
    nt.links.new(r.outputs[0], bg.inputs[0])
    nt.links.new(bg.outputs[0], out.inputs[0])
    return sun

def preview_camera(loc, target, lens=35.0):
    sc = scene()
    cd = bpy.data.cameras.new("Cam")
    cd.lens = lens
    cam = bpy.data.objects.new("Cam", cd)
    sc.collection.objects.link(cam)
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    return cam

def render_still(path, res=(960, 540), samples=16, frame=1):
    sc = scene()
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    try:
        sc.eevee.taa_render_samples = samples
    except Exception:
        pass
    sc.frame_set(frame)
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
