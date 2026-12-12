# sets2.py - SHOTLIST2 environments: moods, wet track with reflective puddles, brick facade + gold flip board,
# extras (pull-up rig, mats, goalposts, bench, A-frame sign, REACTION board, stopwatch board, starting blocks, pigeons).
# Builds into the current scene (collection "Env_Sets2"). Objects/materials prefixed "Env_".
#   import sets2 as S2
#   info = S2.setup_mood(sc, "overcast")            # sky dome + sun + world + key light (lighting.setup_lighting)
#   S2.build_wet_track((-6, 6, -40, 30), 0.45, seed=3)
#   L.render_settings(sc, "preview"); S2.enable_reflections(sc, probe_loc=(0, -5, 1.2))   # AFTER render_settings
#   L.setup_compositor(sc, cam, sun_object=bpy.data.objects.get("Sky_Sun"), **info["comp"]); S2.mood_grade(sc, "overcast")
import bpy, bmesh, math, os, random
from mathutils import Vector, Matrix, Euler
import toonlib as T
import stadium as S
import sky as SKY
try:
    import lighting as L
except Exception:   # pragma: no cover
    L = None

lin = T.lin
_C = {}
_TM = {}
_BOARDS = {}
FONT_PATHS = ("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",)


# ================================================================ helpers
def coll():
    c = _C.get("c")
    if c is None or c.name not in bpy.data.collections:
        c = bpy.data.collections.get("Env_Sets2") or bpy.data.collections.new("Env_Sets2")
        if c.name not in T.scene().collection.children:
            T.scene().collection.children.link(c)
        _C["c"] = c
    return c


def _relink(ob):
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    coll().objects.link(ob)
    return ob


def _empty(name, loc=(0, 0, 0), rot_z=0.0, scale=1.0, parent=None):
    e = bpy.data.objects.new(name, None)
    coll().objects.link(e)
    e.location = loc
    e.rotation_euler = (0, 0, rot_z)
    e.scale = (scale, scale, scale)
    if parent:
        e.parent = parent
    return e


def _font():
    for p in FONT_PATHS:
        if os.path.exists(p):
            try:
                return bpy.data.fonts.load(p, check_existing=True)
            except Exception:
                pass
    return None


def _text(name, body, mat, loc, size, parent, rot=(math.pi / 2, 0, 0), align="CENTER"):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.align_x, cu.align_y = align, "CENTER"
    cu.size = size
    f = _font()
    if f:
        cu.font = f
    cu.materials.append(mat)
    ob = bpy.data.objects.new(name, cu)
    coll().objects.link(ob)
    ob.parent = parent
    ob.location, ob.rotation_euler = loc, rot
    ob.visible_shadow = False
    return ob


def tm(hexcol, paint=True, thr=0.45, name=None):
    """cached cel material for props (toonlib.toon, painterly)."""
    key = (hexcol, paint, thr, name)
    m = _TM.get(key)
    try:
        if m is not None:
            m.name
    except ReferenceError:
        m = None
    if m is None:
        m = _TM[key] = T.toon(name or ("Env_P_" + hexcol.lstrip("#")), hexcol, paint=paint, threshold=thr,
                              paint_amt=0.03)
    return m


def flatm(hexcol, strength=1.0, name=None):
    key = ("flat", hexcol, strength, name)
    m = _TM.get(key)
    try:
        if m is not None:
            m.name
    except ReferenceError:
        m = None
    if m is None:
        m = _TM[key] = S.env_mat(name or ("Flat_" + hexcol.lstrip("#")), hexcol, lit=False, paint=0.0, emit=strength)
    return m


def _ink_soft(mat):
    return T.outline_mat(SKY._ink_hex(mat.get("fill", "#888888"), 0.42))


def _obj(mb, name, mats, parent=None, outline=0.02, shadow=True, ink="toon"):
    inks = None
    if outline:
        inks = [T.ink_for(m) if ink == "toon" else _ink_soft(m) for m in mats]
    ob = mb.to_object(name, mats, coll(), parent=parent, outline=outline, inks=inks)
    ob.visible_shadow = shadow
    return ob


def _flat_poly(bm, pts2d, y, mat):
    """planar polygon in the x-z plane at depth y, facing -Y."""
    a = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts2d, pts2d[1:] + pts2d[:1]))
    if a < 0:
        pts2d = pts2d[::-1]
    vs = [bm.verts.new((p[0], y, p[1])) for p in pts2d]
    f = bm.faces.new(vs)
    f.material_index = mat
    return f


def _frame_driver(node_socket, expr="frame/24.0"):
    fc = node_socket.driver_add("default_value")
    fc.driver.type = "SCRIPTED"
    fc.driver.expression = expr
    return fc


# ================================================================ moods
MOODS = {
    "sunny": dict(horizon=None, tint=None, flat=0.0, light={}, key_elev=None, shadow_elev=None, grade=None,
                  comp=dict(haze=0.18, haze_start=25.0, haze_end=230.0, glow=0.2, rays=0.3, bloom=0.1,
                            bloom_threshold=1.0, saturation=1.04, lift=0.02, warm=0.2, vignette=0.1, contrast=3.0,
                            outline_strength=0.72)),
    "overcast": dict(horizon="#c8cfdb", tint="#f4f6fb", flat=0.55, key_elev=0.55, shadow_elev=0.85, grade="#eef2f8",
                     light=dict(sun_angle_deg=9.0, color="#eef0f8", ambient=0.12, ambient_color="#c8cce0",
                                sky_top="#8e9bb7", sky_mid="#a8b3c9", sky_horizon="#c8cfdb"),
                     comp=dict(haze=0.16, haze_start=18.0, haze_end=200.0, haze_color="#c9d0dc", glow=0.0, rays=0.0,
                               bloom=0.04, bloom_threshold=1.0, saturation=0.95, lift=0.05, warm=0.0, vignette=0.14,
                               contrast=0.0, grain=0.008, tame_greens=0.25, outline_strength=0.72)),
    "sunset": dict(horizon="#f5d9ab", tint="#fff1df", flat=0.0, key_elev=0.32, shadow_elev=0.27, grade="#fff2e0",
                   light=dict(energy=6.0, color="#ffd29a", sun_angle_deg=1.5, ambient=0.1, ambient_color="#d8c4e0",
                              sky_top="#8781aa", sky_mid="#d4b0b6", sky_horizon="#fbe7b8"),
                   comp=dict(haze=0.2, haze_start=18.0, haze_end=200.0, haze_color="#f3d3a4", haze_sun_bias=0.6,
                             glow=0.42, glow_core=0.7, rays=0.3, rays_size=0.5, bloom=0.14, bloom_threshold=0.97,
                             saturation=1.05, lift=0.03, warm=0.7, vignette=0.16, contrast=2.0, grain=0.008,
                             outline_strength=0.72)),
}


def setup_mood(scene=None, mood="sunny", sun_dir=None, lighting=True, world=True, shadow_mode="front"):
    """Set the mood on the current scene: sky dome / sun disc / clouds (sky.set_sky_mood), mood haze + tint +
    cel flattening for every env/sky material (scene["env_horizon"/"env_tint"/"env_flat"]), the key light via
    lighting.setup_lighting() and a mood world. shadow_mode 'front' (facades lit, shadows fall away from camera)
    or 'back' (backlit sunset, long shadows toward the camera).
    Returns dict(comp=<recommended L.setup_compositor kwargs>, light=<setup_lighting kwargs>, sun_dir, mood)."""
    sc = scene or bpy.context.scene
    m = MOODS[mood]
    sd = Vector(sun_dir or SKY.MOOD_SUN[mood]).normalized()
    for k, v in (("env_horizon", m["horizon"]), ("env_tint", m["tint"])):
        if v:
            sc[k] = lin(v)[:3]
        elif k in sc:
            del sc[k]
    sc["env_flat"] = float(m["flat"])
    sc["env_mood"] = mood
    SKY.set_sky_mood(mood, tuple(sd))
    kw = dict(m["light"])
    if lighting and L is not None:
        key = L.key_from_sun(sd, m["key_elev"]) if m["key_elev"] else None
        if m["shadow_elev"]:
            if shadow_mode == "back":
                h = Vector((sd.x, sd.y, 0.0)).normalized()
                shadow = Vector((h.x, h.y, math.tan(math.asin(m["shadow_elev"])))).normalized()
            else:
                shadow = L.key_from_sun(sd, m["shadow_elev"], 1.0)
        else:
            shadow = None
        L.setup_lighting(sc, sun_dir=sd, key_dir=key, shadow_dir=shadow, **kw)
        if world and mood != "sunny":
            SKY.setup_world_sky_mood(mood, tuple(sd), kw.get("ambient_color", "#c9c6f0"), kw.get("ambient", 0.1))
    return dict(comp=dict(m["comp"]), light=kw, sun_dir=tuple(sd), mood=mood)


def mood_grade(scene=None, mood="sunny"):
    """Optional: append a final colour multiply (mood grade) to lighting.py's compositor (call after
    L.setup_compositor). Warms/cools characters and environment together."""
    sc = scene or bpy.context.scene
    g = MOODS[mood]["grade"]
    t = sc.compositing_node_group
    if not g or t is None:
        return None
    go = next((n for n in t.nodes if n.bl_idname == "NodeGroupOutput"), None)
    if go is None or not go.inputs[0].links:
        return None
    src = go.inputs[0].links[0].from_socket
    mx = t.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    mx.blend_type = "MULTIPLY"
    mx.inputs[0].default_value = 1.0
    mx.inputs[7].default_value = lin(g)
    t.links.new(src, mx.inputs[6])
    t.links.new(mx.outputs[2], go.inputs[0])
    return mx


def enable_reflections(scene=None, probe_loc=(0.0, 0.0, 1.2), radius=80.0, resolution="2048", parallax=None,
                       exclude=("Hero_", "Rival_", "People_", "Prop_", "Ppl_")):
    """Puddle reflections: EEVEE screen-space ray tracing (on-screen objects) + a sphere light probe that captures
    the sky dome / building / stands for everything off-screen. MUST be called after L.render_settings()
    (which switches ray tracing off). Characters are hidden from the probe (screen-space reflects them).
    Put probe_loc ~1.2 m above the puddles nearest to camera, in open space. Returns the probe object."""
    sc = scene or bpy.context.scene
    ee = sc.eevee
    ee.use_raytracing = True
    try:
        ee.ray_tracing_method = "SCREEN"
    except Exception:
        pass
    o = ee.ray_tracing_options
    for attr, val in (("resolution_scale", "1"), ("screen_trace_quality", 1.0), ("screen_trace_thickness", 0.6),
                      ("trace_max_roughness", 0.5), ("use_denoise", True)):
        try:
            setattr(o, attr, val)
        except Exception:
            pass
    try:
        ee.gi_cubemap_resolution = resolution
    except Exception:
        pass
    ob = bpy.data.objects.get("Env_ReflProbe")
    if ob is None:
        pd = bpy.data.lightprobes.new("Env_ReflProbe", "SPHERE")
        ob = bpy.data.objects.new("Env_ReflProbe", pd)
        coll().objects.link(ob)
    pd = ob.data
    ob.location = probe_loc
    pd.influence_distance = radius
    pd.clip_start = 0.3
    pd.clip_end = 2500.0
    if parallax:
        pd.use_custom_parallax = True
        pd.parallax_distance = parallax
    for o2 in sc.objects:
        if o2.name.startswith(tuple(exclude)):
            o2.hide_probe_sphere = True
    return ob


# ================================================================ wet track
WET = dict(track_lo="#a93c2b", track_hi="#bd4a32", line="#efe5d2", water="#dce5ee", rim="#e6eef0", rim_dark="#5a2430",
           wet="#c5aeae", speck="#6e2620")


def _wet_material(name, lane_w=1.0, density=0.4, seed=1, wetness=0.6, rain=0.3, ripples=(), animate=True,
                  stretch=(0.11, 0.3), line_w=0.05, lines=True, puddle_scale=1.0):
    m = bpy.data.materials.new("Env_" + name)
    nt = T._nodes(m)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    g, sep = T.pos_sep(nt)
    P = g.outputs["Position"]
    x, y = sep.outputs[0], sep.outputs[1]
    u, v = S._uv(nt)
    tval = nt.nodes.new("ShaderNodeValue")
    tval.label = "WetTime"
    if animate:
        _frame_driver(tval.outputs[0])
    tt = tval.outputs[0]
    # ---- painted track
    col = T.ramp3(nt, S._noise(nt, 1.6, P, 5.0, 0.6), [(0.35, WET["track_lo"]), (0.65, WET["track_hi"])])
    col = S._scale_col(nt, col, S._mr(nt, S._noise(nt, 0.15, P, 2.0), 0.3, 0.7, 0.88, 1.06, True))
    vo = nt.nodes.new("ShaderNodeTexVoronoi")
    vo.inputs["Scale"].default_value = 24.0
    S._link(nt, P, vo.inputs["Vector"])
    dots = S._m(nt, "MULTIPLY", S._mr(nt, vo.outputs["Distance"], 0.12, 0.08),
                S._mr(nt, S._noise(nt, 3.0, P, 2.0), 0.48, 0.56))
    col = S._mix(nt, S._m(nt, "MULTIPLY", dots, 0.75), col, WET["speck"])
    if lines:
        fl = S._m(nt, "SUBTRACT", S._m(nt, "FRACT", S._m(nt, "ADD", S._m(nt, "DIVIDE", v, lane_w), 0.5)), 0.5)
        lm = S._band(nt, S._m(nt, "MULTIPLY", fl, lane_w), line_w, 0.008)
        br = S._mr(nt, S._noise(nt, 3.0, P, 3.0), 0.3, 0.5, 0.7, 1.0)
        col = S._mix(nt, S._m(nt, "MULTIPLY", lm, br), col, WET["line"])
    # ---- puddle field in track space (u along, v across) -> long puddles that follow the lanes
    qx = S._m(nt, "ADD", S._m(nt, "MULTIPLY", u, stretch[0] * puddle_scale), seed * 13.7)
    qy = S._m(nt, "ADD", S._m(nt, "MULTIPLY", v, stretch[1] * puddle_scale), seed * 5.1)
    q = S._node(nt, "ShaderNodeCombineXYZ")
    S._link(nt, qx, q.inputs[0])
    S._link(nt, qy, q.inputs[1])
    q.inputs[2].default_value = seed * 0.37
    nz = T.noise(nt, 1.0, q.outputs[0], 2.0)
    nz.inputs["Roughness"].default_value = 0.5
    nz.inputs["Distortion"].default_value = 0.25
    q4 = nt.nodes.new("ShaderNodeVectorMath")
    q4.operation = "SCALE"
    S._link(nt, q.outputs[0], q4.inputs[0])
    q4.inputs["Scale"].default_value = 4.3
    f2 = S._noise(nt, 1.0, q4.outputs[0], 1.0)
    f = S._m(nt, "ADD", nz.outputs[0], S._m(nt, "MULTIPLY", S._m(nt, "SUBTRACT", f2, 0.5), 0.05))
    thr = 0.64 - 0.2 * max(0.0, min(1.0, density))
    water = S._mr(nt, f, thr, thr + 0.0015)
    jit = S._noise(nt, 2.2, P, 2.0)
    wet = S._mr(nt, S._m(nt, "ADD", f, S._m(nt, "MULTIPLY", S._m(nt, "SUBTRACT", jit, 0.5), 0.05)),
                thr - 0.1, thr - 0.012, 0.0, 1.0, True)
    # darker wet ring around the puddles + overall wet tint
    col = S._mix(nt, wetness * 0.35, col, S._mix(nt, 1.0, col, WET["wet"], "MULTIPLY"))
    col = S._mix(nt, S._m(nt, "MULTIPLY", wet, min(1.0, 1.4 * wetness)), col, S._mix(nt, 1.0, col, "#a88686", "MULTIPLY"))
    # ---- cel light (cast shadows on the track, like env_mat)
    diff = nt.nodes.new("ShaderNodeBsdfDiffuse")
    up = S._node(nt, "ShaderNodeCombineXYZ", Z=1.0)
    S._link(nt, up.outputs[0], diff.inputs["Normal"])
    s2r = nt.nodes.new("ShaderNodeShaderToRGB")
    S._link(nt, diff.outputs[0], s2r.inputs[0])
    bw = nt.nodes.new("ShaderNodeRGBToBW")
    S._link(nt, s2r.outputs[0], bw.inputs[0])
    litf = S._mr(nt, bw.outputs[0], 0.37, 0.43)
    flt = S._mood_val(nt, "env_flat")
    litf = S._m(nt, "ADD", litf, S._m(nt, "MULTIPLY", flt, S._m(nt, "SUBTRACT", 0.75, litf)))
    col = S._mix(nt, litf, S._mix(nt, 1.0, col, "#a49ad8", "MULTIPLY"), col)
    cam = nt.nodes.new("ShaderNodeCameraData")
    hf = S._mr(nt, cam.outputs["View Distance"], 18.0, 170.0, 0.0, 0.55)
    col = S._mix(nt, hf, col, S._mood_col(nt, "env_horizon", S.HORIZON))
    tint = S._mood_col(nt, "env_tint", "#ffffff")
    col = S._mix(nt, 1.0, col, tint, "MULTIPLY")
    # ---- rims: thin dark line just outside, wobbly light meniscus line just inside the water edge
    rim_l = S._m(nt, "MULTIPLY", water, S._mr(nt, f, thr + 0.009, thr + 0.0075))
    rim_l = S._m(nt, "MULTIPLY", rim_l, S._mr(nt, S._noise(nt, 0.9, P, 2.0), 0.35, 0.5))
    rim_d = S._m(nt, "MULTIPLY", S._mr(nt, f, thr - 0.0075, thr - 0.006), S._m(nt, "SUBTRACT", 1.0, water))
    # ---- ripples (authored rings around feet + rain rings inside puddles), animated with frame
    ring = None
    for (cx, cy, R) in list(ripples)[:8]:
        dx = S._m(nt, "SUBTRACT", x, cx)
        dy = S._m(nt, "SUBTRACT", y, cy)
        d = S._m(nt, "SQRT", S._m(nt, "ADD", S._m(nt, "MULTIPLY", dx, dx), S._m(nt, "MULTIPLY", dy, dy)))
        for k in range(3):
            ph = S._m(nt, "FRACT", S._m(nt, "ADD", S._m(nt, "MULTIPLY", tt, 0.55), k / 3.0)) if animate else (k + 1) / 3.0
            r = S._m(nt, "MULTIPLY", ph, R) if animate else R * ph
            rr = S._band(nt, S._m(nt, "SUBTRACT", d, r), 0.007 + 0.004 * R, 0.003)
            fade = S._m(nt, "SUBTRACT", 1.0, ph) if animate else 1.0 - 0.6 * ph
            rr = S._m(nt, "MULTIPLY", rr, fade)
            ring = rr if ring is None else S._m(nt, "MAXIMUM", ring, rr)
    if rain > 0:
        rv = nt.nodes.new("ShaderNodeTexVoronoi")
        rv.voronoi_dimensions = "2D"
        rv.inputs["Scale"].default_value = 2.6
        S._link(nt, P, rv.inputs["Vector"])
        sp = nt.nodes.new("ShaderNodeSeparateColor")
        S._link(nt, rv.outputs["Color"], sp.inputs[0])
        ph = S._m(nt, "FRACT", S._m(nt, "ADD", S._m(nt, "MULTIPLY", tt, 0.7), sp.outputs[0]))
        rr = S._band(nt, S._m(nt, "SUBTRACT", rv.outputs["Distance"], S._m(nt, "MULTIPLY", ph, 0.17)), 0.004, 0.002)
        rr = S._m(nt, "MULTIPLY", S._m(nt, "MULTIPLY", rr, S._m(nt, "SUBTRACT", 1.0, ph)),
                  S._m(nt, "MULTIPLY", water, rain * (1.0 if animate else 0.6)))
        rr = S._m(nt, "MULTIPLY", rr, S._mr(nt, sp.outputs[1], 0.35, 0.45))
        ring = rr if ring is None else S._m(nt, "MAXIMUM", ring, rr)
    # ---- shaders
    track_em = nt.nodes.new("ShaderNodeEmission")
    S._link(nt, col, track_em.inputs[0])
    gl = nt.nodes.new("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = 0.0
    wcol = S._mix(nt, litf, S._mix(nt, 1.0, WET["water"], "#8f8fb0", "MULTIPLY"), WET["water"])
    S._link(nt, S._mix(nt, 1.0, wcol, tint, "MULTIPLY"), gl.inputs["Color"])
    base_em = nt.nodes.new("ShaderNodeEmission")
    base_em.inputs[0].default_value = lin("#1e2438")
    base_em.inputs[1].default_value = 0.6
    # faint painterly sheen streaks across the water
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.6, 5.0, 1.0)
    S._link(nt, P, mp.inputs[0])
    sheen = S._mr(nt, S._noise(nt, 0.8, mp.outputs[0], 2.0), 0.62, 0.7, 0.0, 0.08)
    sh_em = nt.nodes.new("ShaderNodeEmission")
    sh_em.inputs[0].default_value = lin("#ffffff")
    add1 = nt.nodes.new("ShaderNodeAddShader")
    S._link(nt, gl.outputs[0], add1.inputs[0])
    S._link(nt, base_em.outputs[0], add1.inputs[1])
    msh = nt.nodes.new("ShaderNodeMixShader")
    S._link(nt, sheen, msh.inputs[0])
    S._link(nt, add1.outputs[0], msh.inputs[1])
    S._link(nt, sh_em.outputs[0], msh.inputs[2])
    mw = nt.nodes.new("ShaderNodeMixShader")
    S._link(nt, water, mw.inputs[0])
    S._link(nt, track_em.outputs[0], mw.inputs[1])
    S._link(nt, msh.outputs[0], mw.inputs[2])
    sh = mw.outputs[0]
    for mask, hexc, a in ((rim_d, WET["rim_dark"], 0.75), (rim_l, WET["rim"], 0.9), (ring, "#eef3f6", 0.85)):
        if mask is None:
            continue
        em = nt.nodes.new("ShaderNodeEmission")
        S._link(nt, S._mix(nt, 1.0, hexc, tint, "MULTIPLY"), em.inputs[0])
        mx = nt.nodes.new("ShaderNodeMixShader")
        S._link(nt, S._m(nt, "MULTIPLY", mask, a), mx.inputs[0])
        S._link(nt, sh, mx.inputs[1])
        S._link(nt, em.outputs[0], mx.inputs[2])
        sh = mx.outputs[0]
    S._link(nt, sh, out.inputs["Surface"])
    m.diffuse_color = lin(WET["track_hi"])
    m["fill"] = WET["track_hi"]
    return m


def _foot_base(nt):
    u, v = S._uv(nt)
    filled = S._m(nt, "FLOOR", u)
    lu = S._m(nt, "FRACT", u)

    def ell(cx, cy, rx, ry, grow=0.0):
        dx = S._m(nt, "DIVIDE", S._m(nt, "SUBTRACT", lu, cx), rx + grow)
        dy = S._m(nt, "DIVIDE", S._m(nt, "SUBTRACT", v, cy), ry + grow)
        return S._m(nt, "ADD", S._m(nt, "MULTIPLY", dx, dx), S._m(nt, "MULTIPLY", dy, dy))

    def shape(g):
        toe = S._mr(nt, ell(0.5, 0.68, 0.36, 0.28, g), 1.0, 0.92)
        heel = S._mr(nt, ell(0.5, 0.24, 0.30, 0.2, g), 1.0, 0.92)
        mid = S._rect(nt, lu, v, 0.24 - g, 0.76 + g, 0.25, 0.68, 0.02)
        return S._m(nt, "MAXIMUM", S._m(nt, "MAXIMUM", toe, heel), mid)
    outer = shape(0.08)
    inner = shape(0.0)
    core = shape(-0.12)
    col = S._mix(nt, inner, WET["rim_dark"], "#8a2f28")
    col = S._mix(nt, S._m(nt, "MULTIPLY", core, filled), col, "#dbe4ec")
    col = S._mix(nt, 1.0, col, S._mood_col(nt, "env_tint", "#ffffff"), "MULTIPLY")
    return col, outer


def build_footprints(prints, size=(0.13, 0.31), filled=0.5, seed=4, z=0.018, name="Env_Footprints"):
    """Wet shoe-print decals. prints: list of (x, y, heading_deg) ; heading 0 = toes toward +Y."""
    rnd = random.Random(seed)
    m = S.env_mat("Footprint", _foot_base, "#8a2f28", lit=False, paint=0.0)
    mb = S.MB()
    w, l = size[0] / 2, size[1] / 2
    for (x, y, hd) in prints:
        a = math.radians(hd)
        c, s = math.cos(a), math.sin(a)
        f = 1.0 if rnd.random() < filled else 0.0
        P = [(-w, -l), (w, -l), (w, l), (-w, l)]
        pts = [(x + px * c - py * s, y + px * s + py * c, z) for px, py in P]
        mb.poly(pts, [(f, 0), (f + 1, 0), (f + 1, 1), (f, 1)])
    ob = _relink(mb.build(name, [m], shadow=False))
    return ob


def footprint_trail(start, end, stride=0.75, gauge=0.13):
    """list of (x, y, heading) alternating left/right footprints from start to end (x, y)."""
    sx, sy = start
    ex, ey = end
    L_ = math.hypot(ex - sx, ey - sy)
    if L_ < 1e-3:
        return []
    dx, dy = (ex - sx) / L_, (ey - sy) / L_
    hd = math.degrees(math.atan2(-dx, dy))
    out = []
    n = int(L_ / stride)
    for i in range(n + 1):
        side = 1 if i % 2 else -1
        out.append((sx + dx * i * stride - dy * side * gauge, sy + dy * i * stride + dx * side * gauge,
                    hd + side * 4.0))
    return out


def build_wet_track(extent=(-6.0, 6.0, -40.0, 30.0), puddle_density=0.4, seed=1, lanes=None, lane_width=1.0,
                    axis="y", wetness=0.6, rain=0.3, ripples=(), footprints=None, oval=False, curbs=True,
                    animate=True, z=0.014, puddle_scale=1.0):
    """Straight multi-lane wet track with reflective puddles (EEVEE ray traced glossy water + painterly rims,
    darker wet ring, track speckles, lane lines, rain/foot ripples).
    extent=(x0, x1, y0, y1) world rectangle (None -> no straight patch); axis 'y' = lanes run along Y.
    puddle_density 0..1, seed changes the puddle layout. ripples: [(x, y, max_radius)] rings (animated).
    footprints: None | True (trail down the middle) | list of (x, y, heading_deg).
    oval=True also makes the stadium's oval Env_Track wet (same look; lanes 0.75 m).
    Call enable_reflections() after L.render_settings(). Returns dict(track, material, footprints, curbs)."""
    res = {}
    if extent is not None:
        x0, x1, y0, y1 = extent
        along = (y0, y1) if axis == "y" else (x0, x1)
        across = (x0, x1) if axis == "y" else (y0, y1)
        width = across[1] - across[0]
        if lanes:
            lane_width = width / lanes
        mat = _wet_material("WetTrack", lane_width, puddle_density, seed, wetness, rain, ripples, animate,
                           puddle_scale=puddle_scale)
        mb = S.MB()
        if axis == "y":
            pts = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
            uvs = [(0, 0), (0, width), (y1 - y0, width), (y1 - y0, 0)]
        else:
            pts = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
            uvs = [(0, 0), (x1 - x0, 0), (x1 - x0, width), (0, width)]
        mb.poly(pts, uvs)
        tr = _relink(mb.build("Env_WetTrack", [mat], shadow=False))
        res["track"], res["material"] = tr, mat
        if curbs:
            cm = S.env_mat("WetCurb", "#ebe7dc", shade="#c0bce4")
            mb = S.MB()
            for c in across:
                if axis == "y":
                    mb.box((c, 0.5 * (y0 + y1), 0.03), (0.06, 0.5 * (y1 - y0), 0.03))
                else:
                    mb.box((0.5 * (x0 + x1), c, 0.03), (0.5 * (x1 - x0), 0.06, 0.03))
            res["curbs"] = _relink(mb.build("Env_WetCurbs", [cm], shadow=True))
        if footprints is True:
            mid = 0.5 * (across[0] + across[1]) + lane_width * 0.5
            if axis == "y":
                footprints = footprint_trail((mid, y0 + 0.6 * (y1 - y0)), (mid, y0 + 0.8 * (y1 - y0)))
            else:
                footprints = footprint_trail((x0 + 0.6 * (x1 - x0), mid), (x0 + 0.8 * (x1 - x0), mid))
    if oval:
        ot = bpy.data.objects.get("Env_Track")
        if ot is not None:
            om = _wet_material("WetOval", 0.75, puddle_density, seed + 11, wetness, rain, ripples, animate,
                               stretch=(0.11, 0.45), line_w=0.028)
            ot.data.materials.clear()
            ot.data.materials.append(om)
            res["oval_material"] = om
    if footprints:
        res["footprints"] = build_footprints(footprints)
    g = bpy.data.objects.get("Env_Ground")
    if g is not None:
        g.visible_shadow = False
    return res


# ================================================================ gold flip board
B_COLS, B_ROWS, B_TW, B_TH, B_DIV, B_FR = 18, 6, 0.47, 0.47, 0.1, 0.27
B_W = B_COLS * B_TW
B_H = B_ROWS * B_TH + B_DIV
ROLE_ICONS = {"SPRINTER": "run", "THROWER": "javelin", "TALL ONE": "reach", "GIANT": "lift"}
BOARD_ROLES = ["SPRINTER", "THROWER", "TALL ONE", "GIANT", "412 OF 412 YOU"]
BOARD_GIANTS = ["GIANT|GIANT", "GIANT|GIANT", "GIANT|GIANT", "GIANT|GIANT", "GIANT|GIANT"]
GIANT_ICONS = [("lift", "javelin"), ("deadlift", "hammer"), ("squat", "flex"), ("flex", "deadlift"), ("lift", "trophy")]


def _tile_base(nt):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sp = nt.nodes.new("ShaderNodeSeparateXYZ")
    S._link(nt, tc.outputs["Object"], sp.inputs[0])
    x, z = sp.outputs[0], sp.outputs[2]
    gx = S._m(nt, "DIVIDE", S._m(nt, "ADD", x, B_W / 2), B_TW)
    col_i = S._m(nt, "FLOOR", gx)
    fx = S._m(nt, "FRACT", gx)
    top = B_H / 2
    gz = S._m(nt, "DIVIDE", S._m(nt, "SUBTRACT", top, z), B_TH)          # rows 0..4 from the top
    gzb = S._m(nt, "DIVIDE", S._m(nt, "ADD", z, B_H / 2), B_TH)          # bottom row 0..1
    isbot = S._mr(nt, z, -B_H / 2 + B_TH + 0.001, -B_H / 2 + B_TH - 0.001)
    fy = S._mix(nt, isbot, S._m(nt, "FRACT", gz), S._m(nt, "SUBTRACT", 1.0, gzb))
    sepf = nt.nodes.new("ShaderNodeSeparateColor")
    S._link(nt, fy, sepf.inputs[0])
    fy = sepf.outputs[0]
    row_i = S._m(nt, "ADD", S._m(nt, "MULTIPLY", S._m(nt, "FLOOR", gz), S._m(nt, "SUBTRACT", 1.0, isbot)),
                 S._m(nt, "MULTIPLY", isbot, 5.0))
    div = S._m(nt, "MULTIPLY", S._mr(nt, z, -B_H / 2 + B_TH, -B_H / 2 + B_TH + 0.004),
               S._mr(nt, z, -B_H / 2 + B_TH + B_DIV, -B_H / 2 + B_TH + B_DIV - 0.004))
    wn = nt.nodes.new("ShaderNodeTexWhiteNoise")
    wn.noise_dimensions = "2D"
    cv = S._node(nt, "ShaderNodeCombineXYZ")
    S._link(nt, col_i, cv.inputs[0])
    S._link(nt, row_i, cv.inputs[1])
    S._link(nt, cv.outputs[0], wn.inputs["Vector"])
    rnd = S._mr(nt, wn.outputs["Value"], 0.0, 1.0, 0.93, 1.06)
    upper = S._mix(nt, S._mr(nt, fy, 0.05, 0.5), "#f7d35c", "#e9b940")
    lower = S._mix(nt, S._mr(nt, fy, 0.5, 0.95), "#e2ad38", "#cf9a2c")
    col = S._mix(nt, S._mr(nt, fy, 0.5, 0.505), upper, lower)
    col = S._scale_col(nt, col, rnd)
    split = S._band(nt, S._m(nt, "SUBTRACT", fy, 0.5), 0.012, 0.004)
    col = S._mix(nt, S._m(nt, "MULTIPLY", split, 0.8), col, "#7a5418")
    hl = S._band(nt, S._m(nt, "SUBTRACT", fy, 0.535), 0.01, 0.004)
    col = S._mix(nt, S._m(nt, "MULTIPLY", hl, 0.6), col, "#ffe58f")
    g = 0.04
    gap = S._m(nt, "MAXIMUM", S._m(nt, "MAXIMUM", S._mr(nt, fx, g, g - 0.01), S._mr(nt, fx, 1 - g, 1 - g + 0.01)),
               S._m(nt, "MAXIMUM", S._mr(nt, fy, g, g - 0.01), S._mr(nt, fy, 1 - g, 1 - g + 0.01)))
    col = S._mix(nt, gap, col, "#3b2a14")
    # diagonal glass glare streaks (ref 32)
    s = S._m(nt, "FRACT", S._m(nt, "DIVIDE", S._m(nt, "ADD", S._m(nt, "MULTIPLY", x, 1.0), S._m(nt, "MULTIPLY", z, 0.55)), 2.9))
    st = S._m(nt, "MAXIMUM", S._m(nt, "MULTIPLY", S._mr(nt, s, 0.08, 0.085), S._mr(nt, s, 0.135, 0.13)),
              S._m(nt, "MULTIPLY", S._mr(nt, s, 0.17, 0.173), S._mr(nt, s, 0.19, 0.187)))
    col = S._mix(nt, S._m(nt, "MULTIPLY", st, 0.55), col, "#fff7d0")
    col = S._mix(nt, div, col, "#e8b63c")
    return col


def _icon_base_fn(color):
    def base(nt):
        u, v = S._uv(nt)
        slot = S._m(nt, "FLOOR", u)
        a = S.picto_uv(nt, slot, S._m(nt, "FRACT", u), v)
        rgb = nt.nodes.new("ShaderNodeRGB")
        rgb.outputs[0].default_value = lin(color)
        return rgb.outputs[0], a
    return base


def build_board(loc=(0, 0, 0), rot_z=0.0, scale=1.0, lines=None, parent=None, name="Env_Board", pigeons=2):
    """Gold flip-tile scoreboard (18 x 5 rows + bottom row), gold frame with rivets, glare streaks.
    Faces -Y in its local frame (origin = board centre). Text via set_board(lines, board=name)."""
    root = _empty(name, loc, rot_z, scale, parent)
    mats = {}
    mats["tile"] = S.env_mat("BoardTiles", _tile_base, "#e9b940", shade="#d8c0b0", thr=0.3, paint=0.03, haze=None)
    mats["gold"] = tm("#e9b73c", name="Env_BoardGold")
    mats["dark"] = tm("#3b2a14", paint=False, name="Env_BoardDark")
    mats["rivet"] = tm("#5a4120", paint=False, name="Env_BoardRivet")
    mb = SKY.MB()
    fw, fh = B_W / 2 + 0.05, B_H / 2 + 0.05
    mb.box(-fw, fw, -0.02, 0.12, -fh, fh, 1)
    F = B_FR
    for (x0, x1, z0, z1) in ((-fw - F, fw + F, fh, fh + F), (-fw - F, fw + F, -fh - F, -fh),
                             (-fw - F, -fw, -fh, fh), (fw, fw + F, -fh, fh)):
        mb.box(x0, x1, -0.16, 0.12, z0, z1, 0)
    mb.box(-fw - F - 0.06, fw + F + 0.06, -0.2, 0.1, fh + F, fh + F + 0.07, 0)
    ob = _obj(mb, name + "_Frame", [mats["gold"], mats["dark"]], parent=root, outline=0.022)
    mb = SKY.MB()
    for sx in (-1, 0, 1):
        for sz in (-1, 1):
            mb.cyl((sx * (fw + F / 2), -0.17, sz * (fh + F / 2)), 0.045, 0.04, 0, seg=12, axis="Y")
    for sx in (-1, 1):
        mb.cyl((sx * (fw + F / 2), -0.17, 0.0), 0.045, 0.04, 0, seg=12, axis="Y")
    _obj(mb, name + "_Rivets", [mats["rivet"]], parent=root, outline=0.0)
    mb = SKY.MB()
    mb.poly([(-B_W / 2, -0.03, -B_H / 2), (B_W / 2, -0.03, -B_H / 2), (B_W / 2, -0.03, B_H / 2), (-B_W / 2, -0.03, B_H / 2)],
            [(0, 1, 2, 3)], 0, recalc=False)
    tiles = mb.to_object(name + "_Tiles", [mats["tile"]], coll(), parent=root)
    tiles.data.polygons[0].normal  # noqa
    if tiles.data.polygons[0].normal.y > 0:
        tiles.data.flip_normals()
    tiles.visible_shadow = False
    mats["text"] = S.env_mat("BoardText", "#2b1d12", lit=False, paint=0.0, haze=None)
    mats["icon"] = S.env_mat("BoardIcon", _icon_base_fn("#2b1d12"), "#2b1d12", lit=False, paint=0.0, haze=None)
    _BOARDS[name] = dict(root=root, mats=mats, objs=[])
    if pigeons:
        for k in range(pigeons):
            xx = -B_W * 0.33 + k * B_W * 0.62
            build_pigeon((xx, -0.05, fh + F + 0.07), rot_z=math.radians(-25 + 50 * k), scale=0.9, parent=root)
    set_board(lines if lines is not None else BOARD_ROLES, board=name)
    return root


def _tile_xz(col, row):
    x = -B_W / 2 + (col + 0.5) * B_TW
    z = (B_H / 2 - (row + 0.5) * B_TH) if row < 5 else (-B_H / 2 + 0.5 * B_TH)
    return x, z


def set_board(lines, icons=None, trophies=None, garble=0.0, seed=0, board="Env_Board"):
    """Set the flip board text. lines: up to 5 rows (+ optional 6th = bottom row). Rules:
    'SPRINTER' / 'THROWER' / 'TALL ONE' / 'GIANT' (any word row) -> icon at col 3, word from col 5, trophy at col 14;
    'A|B' -> two entries (icon col 1 word col 3 | icon col 9 word col 11);  rows starting with a digit ->
    numbers from col 2, 'OF' squeezed into one tile, a trailing word (e.g. YOU) right-aligned to col 16.
    icons: per row icon name (or (left, right) for '|' rows; None = automatic); trophies: per row bool.
    garble 0..1: random letters half-flipped (mid flip-animation look)."""
    st = _BOARDS.get(board)
    if st is None:
        root = bpy.data.objects.get(board)
        if root is None:
            raise RuntimeError("build_board() first")
        st = _BOARDS[board] = dict(root=root, mats=dict(text=bpy.data.materials.get("Env_BoardText"),
                                                      icon=bpy.data.materials.get("Env_BoardIcon")), objs=[])
    for o in st["objs"]:
        try:
            bpy.data.objects.remove(o, do_unlink=True)
        except Exception:
            pass
    st["objs"] = []
    root, mats = st["root"], st["mats"]
    rnd = random.Random(seed)
    glyphs = []     # (col, row, char, size)
    icon_list = []  # (col, row, name)
    for r, line in enumerate(list(lines)[:6]):
        line = str(line).upper()
        ic = icons[r] if icons and r < len(icons) else None
        tr = trophies[r] if trophies and r < len(trophies) else None
        if "|" in line:
            parts = [p.strip() for p in line.split("|")][:2]
            ics = ic if isinstance(ic, (tuple, list)) else (GIANT_ICONS[r % 5] if ic is None else (ic, ic))
            for k, p in enumerate(parts):
                c0 = 1 if k == 0 else 9
                if ics and ics[k]:
                    icon_list.append((c0, r, ics[k]))
                for j, ch in enumerate(p[:6]):
                    glyphs.append((c0 + 2 + j, r, ch, 1.0))
        elif line[:1].isdigit():
            toks = line.split()
            right = None
            if len(toks) >= 4 and toks[-1].isalpha():
                right = toks.pop()
            c = 2
            for t in toks:
                if t == "OF":
                    glyphs.append((c, r, "OF", 0.5))
                    c += 1
                else:
                    for ch in t:
                        glyphs.append((c, r, ch, 1.0))
                        c += 1
                c += 1 if t != "OF" else 0
            if right:
                for j, ch in enumerate(right):
                    glyphs.append((B_COLS - 2 - len(right) + j, r, ch, 1.0))
        else:
            name = ic if ic else next((v for k, v in ROLE_ICONS.items() if k in line), None)
            if name:
                icon_list.append((3, r, name))
            for j, ch in enumerate(line[:B_COLS - 5]):
                glyphs.append((5 + j, r, ch, 1.0))
            if (tr if tr is not None else bool(name)):
                icon_list.append((14, r, "trophy"))
    for (c, r, ch, sz) in glyphs:
        if ch == " " or c >= B_COLS:
            continue
        x, z = _tile_xz(c, r)
        flip = garble and rnd.random() < garble
        body = rnd.choice("ABCDEGKNORSTUVWXZ2345890") if flip else ch
        t = _text("%s_Ch_%d_%d" % (board, r, c), body, mats["text"], (x, -0.045, z - 0.005), 0.42 * sz, root)
        t.data.offset = 0.011 * sz
        if flip:
            t.scale = (1.0, rnd.uniform(0.35, 0.7), 1.0)
            t.location.z += rnd.choice((-1, 1)) * 0.06
        st["objs"].append(t)
    if icon_list:
        mb = S.MB()
        s = B_TW * 0.4
        for (c, r, name) in icon_list:
            x, z = _tile_xz(c, r)
            slot = S.PICTO.get(name, 0)
            mb.poly([(x - s, -0.04, z - s), (x + s, -0.04, z - s), (x + s, -0.04, z + s), (x - s, -0.04, z + s)],
                    [(slot, 0), (slot + 1, 0), (slot + 1, 1), (slot, 1)])
        io = _relink(mb.build(board + "_Icons", [mats["icon"]], shadow=False))
        io.parent = root
        st["objs"].append(io)
    return st["objs"]


def add_board_to_far_building(lines=None, garble=0.0):
    """Mount the gold flip board on sky.py's far building (replacing the blue TRAINING CENTER board look)."""
    bld = bpy.data.objects.get("Sky_Building")
    if bld is None:
        return None
    for n in ("Sky_Building_Text1", "Sky_Building_Text2"):
        o = bpy.data.objects.get(n)
        if o:
            o.hide_render = True
    root = build_board((0.0, -1.5, 5.6), 0.0, 7.7 / (B_W + 2 * B_FR + 0.1), lines, parent=bld, name="Env_FarBoard",
                       pigeons=0)
    if garble:
        set_board(lines or BOARD_ROLES, garble=garble, board="Env_FarBoard")
    return root


# ================================================================ brick facade close-up set
def _brick_base(nt):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sp = nt.nodes.new("ShaderNodeSeparateXYZ")
    S._link(nt, tc.outputs["Object"], sp.inputs[0])
    vec = S._node(nt, "ShaderNodeCombineXYZ")
    S._link(nt, S._m(nt, "ADD", sp.outputs[0], sp.outputs[1]), vec.inputs[0])
    S._link(nt, sp.outputs[2], vec.inputs[1])
    b = nt.nodes.new("ShaderNodeTexBrick")
    S._link(nt, vec.outputs[0], b.inputs["Vector"])
    b.inputs["Color1"].default_value = lin("#ab473a")
    b.inputs["Color2"].default_value = lin("#a03f34")
    b.inputs["Mortar"].default_value = lin("#74302b")
    b.inputs["Scale"].default_value = 1.0
    b.inputs["Mortar Size"].default_value = 0.016
    b.inputs["Mortar Smooth"].default_value = 0.2
    b.inputs["Brick Width"].default_value = 0.26
    b.inputs["Row Height"].default_value = 0.085
    b.inputs["Bias"].default_value = 0.0
    tone = T.ramp3(nt, S._noise(nt, 0.4, tc.outputs["Object"], 3.0), [(0.3, "#9d3f34"), (0.5, "#a8453a"), (0.72, "#b5564a")])
    return S._mix(nt, 0.3, b.outputs["Color"], tone)


def _glass_base(nt):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sp = nt.nodes.new("ShaderNodeSeparateXYZ")
    S._link(nt, tc.outputs["Object"], sp.inputs[0])
    x, z = sp.outputs[0], sp.outputs[2]
    zl = S._m(nt, "FRACT", S._m(nt, "DIVIDE", S._m(nt, "SUBTRACT", z, 1.2), 3.55))
    col = T.ramp3(nt, zl, [(0.1, "#86a7d6"), (0.55, "#6488c0"), (0.9, "#46659a")])
    s = S._m(nt, "FRACT", S._m(nt, "ADD", S._m(nt, "MULTIPLY", x, 0.5), S._m(nt, "MULTIPLY", z, 0.8)))
    band = S._m(nt, "MAXIMUM", S._mr(nt, s, 0.1, 0.09), S._m(nt, "MULTIPLY", S._mr(nt, s, 0.15, 0.155), S._mr(nt, s, 0.2, 0.195)))
    return S._mix(nt, S._m(nt, "MULTIPLY", band, 0.6), col, "#d6e6f6")


def _fwin(mb, xc, zb, w, h, cols=3, rows=4, mt=None):
    TRIM, GLASS, WHITE = mt
    t = 0.15
    mb.box(xc - w / 2, xc + w / 2, -0.03, 0.0, zb, zb + h, GLASS)
    mb.box(xc - w / 2 - t, xc - w / 2, -0.12, 0.0, zb - t, zb + h + t, TRIM)
    mb.box(xc + w / 2, xc + w / 2 + t, -0.12, 0.0, zb - t, zb + h + t, TRIM)
    mb.box(xc - w / 2, xc + w / 2, -0.12, 0.0, zb + h, zb + h + t, TRIM)
    mb.box(xc - w / 2, xc + w / 2, -0.12, 0.0, zb - t, zb, TRIM)
    for k in range(1, cols):
        xx = xc - w / 2 + w * k / cols
        mb.box(xx - 0.025, xx + 0.025, -0.07, -0.02, zb, zb + h, WHITE)
    for k in range(1, rows):
        zz = zb + h * k / rows
        mb.box(xc - w / 2, xc + w / 2, -0.07, -0.02, zz - 0.022, zz + 0.022, WHITE)
    mb.box(xc - w / 2 - t - 0.08, xc + w / 2 + t + 0.08, -0.22, 0.0, zb - t - 0.12, zb - t, TRIM)
    mb.box(xc - w / 2 - t - 0.1, xc + w / 2 + t + 0.1, -0.16, 0.0, zb + h + t, zb + h + t + 0.18, TRIM)


def build_facade(loc=(0.0, 20.0, 0.0), rot_z=0.0, width=26.0, board=True, lines=None, lamps=True, planters=True,
                 pigeons=2, ground=True, name="Env_Facade"):
    """Close-up red-brick facade (refs 30/32/33/52): 3 floors, cream pilasters + string courses, 3x4 sash windows
    with blue glass, green double door with glass panes + transom, stone steps with cheek walls, urns with round
    topiary, globe lamp posts, and the gold flip board above the door (set text with set_board(lines)).
    Local frame: wall front at y=0 facing -Y, door centred at x=0, steps reach y=-2.3. Returns the root empty."""
    root = _empty(name, loc, rot_z)
    M = dict(
        brick=S.env_mat("FcBrick", _brick_base, "#a8453a", shade="#d4b8c8", thr=0.3, paint=0.05, haze=(30, 200, 0.5)),
        trim=S.env_mat("FcTrim", "#efe6d3", shade="#cbc3dc", thr=0.3, paint=0.05, haze=(30, 200, 0.5)),
        glass=S.env_mat("FcGlass", _glass_base, "#6488c0", lit=False, paint=0.0, haze=(30, 200, 0.5)),
        white=S.env_mat("FcMullion", "#f4f0e6", shade="#cfcade", thr=0.3, paint=0.0, haze=(30, 200, 0.5)),
        stone=S.env_mat("FcStone", "#dcd5c6", shade="#bdb6d2", thr=0.3, paint=0.07, haze=(30, 200, 0.5)),
        door=S.env_mat("FcDoor", "#2e6c54", shade="#b0bcd4", thr=0.3, paint=0.05, haze=(30, 200, 0.5)),
        dglass=S.env_mat("FcDoorGlass", "#a7c1d8", lit=False, paint=0.0, haze=(30, 200, 0.5)),
        dark=S.env_mat("FcDark", "#2a3040", shade="#9a9ab8", thr=0.3, paint=0.0, haze=(30, 200, 0.5)),
        green=S.env_mat("FcTopiary", "#5aa244", shade="#8f9fd8", thr=0.35, paint=0.12, haze=(30, 200, 0.5)),
        lamp=S.env_mat("FcLamp", "#fbf7ec", lit=False, paint=0.0, emit=1.05, haze=(30, 200, 0.5)),
        grass=S.env_mat("FcGrass", "#5cb83e", shade="#8f9fd8", thr=0.35, paint=0.12, haze=(30, 200, 0.5)),
    )
    keys = list(M.keys())
    I = {k: i for i, k in enumerate(keys)}
    mats = [M[k] for k in keys]
    mt = (I["trim"], I["glass"], I["white"])
    W2 = width / 2
    H = 11.6
    mb = SKY.MB()
    mb.box(-W2, W2, 0.0, 1.6, 0.0, H, I["brick"])
    mb.box(-W2 - 0.05, W2 + 0.05, -0.1, 0.0, 0.0, 0.75, I["stone"])
    for zc in (4.45, 8.0):
        mb.box(-W2 - 0.05, W2 + 0.05, -0.14, 0.0, zc - 0.12, zc + 0.12, I["trim"])
    mb.box(-W2 - 0.2, W2 + 0.2, -0.4, 0.0, H - 0.45, H - 0.15, I["trim"])
    mb.box(-W2 - 0.3, W2 + 0.3, -0.55, 0.0, H - 0.15, H + 0.1, I["trim"])
    pil = [-W2 + 0.4, -8.4, -2.25, 2.25, 8.4, W2 - 0.4]
    for px in pil:
        w = 0.42 if abs(px) < 3 else 0.38
        mb.box(px - w, px + w, -0.16, 0.0, 0.75, H - 0.45, I["trim"])
        mb.box(px - w - 0.08, px + w + 0.08, -0.24, 0.0, H - 0.85, H - 0.45, I["trim"])
        mb.box(px - w - 0.06, px + w + 0.06, -0.24, 0.0, 0.0, 0.85, I["stone"])
    bays = [-10.6, -6.6, -4.3, 4.3, 6.6, 10.6]
    bays = [-10.6, -5.3, 5.3, 10.6]
    for xc in bays:
        _fwin(mb, xc, 1.35, 1.8, 2.6, 3, 4, mt)
        _fwin(mb, xc, 5.0, 1.8, 2.45, 3, 4, mt)
        _fwin(mb, xc, 8.55, 1.7, 1.95, 3, 3, mt)
    for xc in (-1.0, 1.0) if not board else ():
        _fwin(mb, xc, 5.0, 1.4, 2.45, 2, 4, mt)
    # door + surround + transom
    dz0, dz1 = 1.05, 3.65
    mb.box(-1.75, -1.32, -0.18, 0.0, dz0, 4.4, I["trim"])
    mb.box(1.32, 1.75, -0.18, 0.0, dz0, 4.4, I["trim"])
    mb.box(-1.85, 1.85, -0.24, 0.0, 4.25, 4.55, I["trim"])
    mb.box(-1.32, 1.32, -0.02, 0.0, dz0, 4.25, I["dark"])
    for s in (-1, 1):
        x0, x1 = (-1.3, -0.03) if s < 0 else (0.03, 1.3)
        mb.box(x0, x1, -0.07, -0.01, dz0, dz1, I["door"])
        xc = 0.5 * (x0 + x1)
        for k in range(3):
            z0 = dz0 + 0.62 + k * 0.62
            mb.box(xc - 0.43, xc + 0.43, -0.085, -0.06, z0, z0 + 0.52, I["dglass"])
        mb.box(xc - 0.43, xc + 0.43, -0.09, -0.065, dz0 + 0.12, dz0 + 0.5, I["door"])
        mb.box(s * 0.12 - 0.02, s * 0.12 + 0.02, -0.14, -0.07, dz0 + 1.0, dz0 + 1.7, I["dark"])
    mb.box(-1.3, 1.3, -0.04, -0.01, dz1 + 0.08, 4.2, I["glass"])
    mb.box(-1.3, 1.3, -0.08, -0.01, dz1, dz1 + 0.08, I["trim"])
    for k in range(1, 6):
        xx = -1.3 + 2.6 * k / 6
        mb.box(xx - 0.025, xx + 0.025, -0.07, -0.02, dz1 + 0.08, 4.2, I["white"])
    # steps + landing + cheek walls
    n = 6
    for k in range(n):
        mb.box(-2.7, 2.7, -(0.35 + (n - k) * 0.33), 0.0, 0.0, (k + 1) * 0.175, I["stone"])
    for s in (-1, 1):
        x0, x1 = sorted((s * 2.7, s * 3.35))
        mb.box(x0, x1, -2.6, 0.0, 0.0, 1.35, I["stone"])
        mb.box(x0 - 0.06, x1 + 0.06, -2.66, 0.0, 1.35, 1.48, I["trim"])
        if planters:
            xc = 0.5 * (x0 + x1)
            mb.cyl((xc, -2.2, 1.5), 0.16, 0.12, I["trim"], seg=16)
            mb.cyl((xc, -2.2, 1.75), 0.34, 0.42, I["trim"], seg=20, r2=0.2)
            mb.cyl((xc, -2.2, 1.98), 0.38, 0.07, I["trim"], seg=20)
            mb.ico((xc, -2.2, 2.42), 0.48, I["green"], sub=3)
    if lamps:
        for s in (-1, 1):
            xc = s * 3.9
            mb.box(xc - 0.18, xc + 0.18, -1.08, -0.72, 0.0, 0.35, I["dark"])
            mb.cyl((xc, -0.9, 1.9), 0.06, 3.2, I["dark"], seg=12)
            mb.cyl((xc, -0.9, 3.55), 0.1, 0.12, I["dark"], seg=12)
            mb.ico((xc, -0.9, 3.85), 0.3, I["lamp"], sub=3)
    if ground:
        mb.box(-W2, W2, -1.4, 0.0, 0.0, 0.03, I["grass"])
    fob = _obj(mb, name + "_Mesh", mats, parent=root, outline=0.028, ink="soft")
    if board:
        # cream ledge the board hangs under + the board itself
        mb2 = SKY.MB()
        mb2.box(-5.2, 5.2, -0.62, 0.0, 8.25, 8.5, 0)
        _obj(mb2, name + "_Ledge", [M["trim"]], parent=root, outline=0.025, ink="soft")
        build_board((0.0, -0.3, 6.37), 0.0, 1.0, lines, parent=root, name=name + "_Board", pigeons=0)
        for k in range(pigeons):
            build_pigeon((-3.6 + k * 6.9, -0.4, 8.5), rot_z=math.radians(-20 + 45 * k), scale=1.4, parent=root)
    return root


# ================================================================ extras
def build_pigeon(loc=(0, 0, 0), rot_z=0.0, scale=1.0, parent=None, name="Env_Pigeon"):
    """small grey pigeon (body, head, beak, tail, wing band, feet). Faces -Y."""
    root = _empty(name, loc, rot_z, scale, parent)
    mats = [tm("#9ea4b8"), tm("#7e8499"), tm("#e8a23a", paint=False), tm("#6b7088"), tm("#d9dbe6")]
    mb = SKY.MB()
    mb.ico((0, 0.02, 0.13), 0.1, 0, sub=2, squash=(0.85, 1.35, 0.85))
    mb.ico((0, -0.11, 0.24), 0.058, 1, sub=2)
    mb.cyl((0, -0.17, 0.235), 0.016, 0.05, 2, seg=8, r2=0.004, axis="Y")
    mb.ico((0, 0.15, 0.15), 0.06, 3, sub=1, squash=(0.8, 1.6, 0.35))
    for s in (-1, 1):
        mb.ico((s * 0.07, 0.04, 0.15), 0.06, 4, sub=1, squash=(0.35, 1.2, 0.7))
        mb.cyl((s * 0.03, 0.0, 0.025), 0.008, 0.05, 2, seg=6)
    for s in (-1, 1):
        mb.ico((s * 0.032, -0.135, 0.255), 0.011, 3, sub=1)
    _obj(mb, name + "_Mesh", mats, parent=root, outline=0.006)
    return root


def build_goalposts(loc=(0, 0, 0), rot_z=0.0, width=5.6, height=9.5, bar=3.0, color="#ece9e0", pads=True,
                    name="Env_Goalposts"):
    """rugby H posts (ref 44)."""
    root = _empty(name, loc, rot_z)
    mats = [tm(color), tm("#2a4bb0")]
    mb = SKY.MB()
    for s in (-1, 1):
        mb.cyl((s * width / 2, 0, height / 2), 0.07, height, 0, seg=14)
        if pads:
            mb.cyl((s * width / 2, 0, 0.9), 0.2, 1.8, 1, seg=16)
    mb.cyl((0, 0, bar), 0.06, width, 0, seg=14, axis="X")
    _obj(mb, name + "_Mesh", mats, parent=root, outline=0.018)
    return root


def build_pullup_rig(loc=(0, 0, 0), rot_z=0.0, width=5.0, height=4.1, bend=0.25, mats_grid=True, drops=True,
                     name="Env_PullupRig"):
    """Blue A-frame high-bar rig with cream caps, silver top bar, hanging bent bar (bend = sag in m; animate via
    set_pullup_bend) and a 3x2 grid of blue / teal crash mats (refs 27/29/49/50). Faces -Y."""
    root = _empty(name, loc, rot_z)
    blue, cream, silver, teal, matb, drop = (tm("#2f4fb5"), tm("#efe6d2"), tm("#c9cbe0"), tm("#2e9c8c"),
                                             tm("#3456c0"), tm("#eaf2fb", paint=False))
    mb = SKY.MB()
    hw = width / 2
    for s in (-1, 1):
        x = s * hw
        mb.box(x - 0.11, x + 0.11, -0.11, 0.11, 0.0, height, 0)
        top = Vector((x, 0.0, height - 0.05))
        for foot in (Vector((x + s * 0.9, -0.9, 0.0)), Vector((x + s * 0.9, 0.9, 0.0))):
            v = top - foot
            c = (top + foot) / 2
            rot = Vector((0, 0, 1)).rotation_difference(v.normalized())
            mb.obox(c, (0.17, 0.17, v.length), rot, 0)
        mb.box(x - 0.12 + s * 0.45, x + 0.12 + s * 0.45, -1.05, 1.05, 0.0, 0.12, 0)
        mb.box(x - 0.2, x + 0.2, -0.2, 0.2, height, height + 0.38, 1)
    ob = _obj(mb, name + "_Frame", [blue, cream], parent=root, outline=0.02)
    mb = SKY.MB()
    zt = height + 0.12
    mb.cyl((0, 0, zt), 0.065, width, 0, seg=16, axis="X")
    for s in (-1, 1):
        mb.box(s * 1.05 - 0.05, s * 1.05 + 0.05, -0.025, 0.025, zt - 0.5, zt, 0)
        mb.cyl((s * 1.05, -0.04, zt), 0.09, 0.03, 0, seg=14, axis="Y")
        mb.cyl((s * 1.05, -0.04, zt - 0.48), 0.07, 0.03, 0, seg=14, axis="Y")
    if drops:
        rnd = random.Random(3)
        for k in range(14):
            x = rnd.uniform(-hw + 0.3, hw - 0.3)
            mb.ico((x, 0, zt - 0.09), 0.022, 1, sub=1, squash=(0.8, 0.8, 1.5))
    _obj(mb, name + "_Bar", [silver, drop], parent=root, outline=0.012)
    cu = bpy.data.curves.new(name + "_LowBar", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 0.05
    cu.bevel_resolution = 3
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(2)
    zl = zt - 0.5
    for p, (x, z) in zip(sp.bezier_points, ((-1.05, zl), (0.0, zl - bend), (1.05, zl))):
        p.co = (x, -0.04, z)
        p.handle_left_type = p.handle_right_type = "AUTO"
    cu.materials.append(silver)
    lb = bpy.data.objects.new(name + "_LowBar", cu)
    coll().objects.link(lb)
    lb.parent = root
    if mats_grid:
        mb = SKY.MB()
        cols = [(1, 0, 1), (0, 1, 0)]
        mw, md, mh = 1.62, 1.25, 0.36
        for r in range(2):
            for c in range(3):
                x0 = -1.5 * mw + c * mw + 0.01
                y0 = -md - 0.3 + r * md if r == 0 else 0.3 - md * 0 - 0.3 + 0.01
                y0 = (-md - 0.3 + 0.01) if r == 0 else (-0.3 + 0.01)
                mb.box(x0, x0 + mw - 0.02, y0, y0 + md - 0.02, 0.0, mh, cols[r][c])
        mo = _obj(mb, name + "_Mats", [matb, teal], parent=root, outline=0.02)
        mo.modifiers.new("Bevel", "BEVEL").width = 0.05
        mo.modifiers.move(len(mo.modifiers) - 1, 0)
    return root


def set_pullup_bend(rig="Env_PullupRig", bend=0.25, frame=None):
    """sag of the hanging bar (m); keyframes it when frame is given."""
    lb = bpy.data.objects.get(rig + "_LowBar")
    if lb is None:
        return None
    p = lb.data.splines[0].bezier_points[1]
    zl = lb.data.splines[0].bezier_points[0].co.z
    p.co.z = zl - bend
    if frame is not None:
        p.keyframe_insert("co", frame=frame)
    return lb


def build_bench(loc=(0, 0, 0), rot_z=0.0, length=4.2, bottles=3, name="Env_Bench"):
    """long wooden bench on teal / blue boxes with water bottles (ref 23)."""
    root = _empty(name, loc, rot_z)
    mats = [tm("#a3643f"), tm("#2e9c8c"), tm("#2f55c0"), tm("#2a2f45"), tm("#c9d3e2"), tm("#4a5068")]
    mb = SKY.MB()
    L2 = length / 2
    mb.box(-L2, L2, -0.2, 0.2, 0.62, 0.7, 0)
    for k, x in enumerate((-L2 + 0.55, 0.0, L2 - 0.55)):
        mb.box(x - 0.3, x + 0.3, -0.24, 0.24, 0.0, 0.46, 2 if k == 2 else 1)
        mb.box(x - 0.04, x + 0.04, -0.04, 0.04, 0.46, 0.62, 3)
    for k in range(bottles):
        x = -L2 + 0.4 + k * (length - 0.8) / max(1, bottles - 1)
        mb.cyl((x, 0.0, 0.83), 0.045, 0.26, 4, seg=12)
        mb.cyl((x, 0.0, 0.99), 0.03, 0.06, 5, seg=10)
    _obj(mb, name + "_Mesh", mats, parent=root, outline=0.014)
    return root


def _tile_dark_base(cols, rows, w, h):
    def base(nt):
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sp = nt.nodes.new("ShaderNodeSeparateXYZ")
        S._link(nt, tc.outputs["Object"], sp.inputs[0])
        x, z = sp.outputs[0], sp.outputs[2]
        fx = S._m(nt, "FRACT", S._m(nt, "DIVIDE", S._m(nt, "ADD", x, w / 2), w / cols))
        fy = S._m(nt, "FRACT", S._m(nt, "DIVIDE", S._m(nt, "ADD", z, h / 2), h / rows))
        col = S._mix(nt, S._mr(nt, fy, 0.5, 0.51), "#1a2142", "#232b52")
        g = 0.05
        gap = S._m(nt, "MAXIMUM", S._m(nt, "MAXIMUM", S._mr(nt, fx, g, g - 0.01), S._mr(nt, fx, 1 - g, 1 - g + 0.01)),
                   S._m(nt, "MAXIMUM", S._mr(nt, fy, g, g - 0.01), S._mr(nt, fy, 1 - g, 1 - g + 0.01)))
        col = S._mix(nt, gap, col, "#0e1226")
        col = S._mix(nt, S._m(nt, "MULTIPLY", S._band(nt, S._m(nt, "SUBTRACT", fy, 0.5), 0.01, 0.004), 0.7), col, "#3a4370")
        return col
    return base


def build_aframe_sign(loc=(0, 0, 0), rot_z=0.0, lines=("FINALS:", "21 DAYS"), name="Env_FinalsSign"):
    """blue A-frame board with dark flip tiles and cream letters (ref 23 'FINALS: 21 DAYS')."""
    root = _empty(name, loc, rot_z)
    cols = max(len(l) for l in lines)
    rows = len(lines)
    tw, th = 0.2, 0.27
    W, H = cols * tw, rows * th
    zc = 1.62
    blue, navy, gold = tm("#2f50b2"), tm("#232d66"), tm("#d9a93a")
    mb = SKY.MB()
    b = 0.07
    mb.box(-W / 2 - b, W / 2 + b, -0.04, 0.06, zc - H / 2 - b, zc + H / 2 + b, 0)
    mb.box(-W / 2 - b - 0.03, W / 2 + b + 0.03, -0.06, 0.06, zc + H / 2 + b, zc + H / 2 + b + 0.06, 0)
    for s in (-1, 1):
        for d in (-1, 1):
            top = Vector((s * (W / 2 - 0.12), 0.0, zc - H / 2 - b))
            foot = Vector((s * (W / 2 - 0.12) + d * 0.32, 0.0, 0.0))
            v = top - foot
            rot = Vector((0, 0, 1)).rotation_difference(v.normalized())
            mb.obox((top + foot) / 2, (0.05, 0.05, v.length + 0.04), rot, 1)
    mb.box(-W / 2 - 0.02, W / 2 + 0.02, -0.055, -0.045, zc - H / 2 - 0.02, zc + H / 2 + 0.02, 2)
    _obj(mb, name + "_Frame", [blue, navy, gold], parent=root, outline=0.012)
    pm = S.env_mat("SignTiles", _tile_dark_base(cols, rows, W, H), "#1a2142", lit=False, paint=0.0)
    mb = SKY.MB()
    mb.poly([(-W / 2, -0.062, -H / 2), (W / 2, -0.062, -H / 2), (W / 2, -0.062, H / 2), (-W / 2, -0.062, H / 2)],
            [(0, 1, 2, 3)], 0, recalc=False)
    pn = mb.to_object(name + "_Tiles", [pm], coll(), parent=root)
    if pn.data.polygons[0].normal.y > 0:
        pn.data.flip_normals()
    pn.location = (0, 0, zc)
    tmat = S.env_mat("SignText", "#efe7d2", lit=False, paint=0.0)
    for r, line in enumerate(lines):
        for c, ch in enumerate(line):
            if ch == " ":
                continue
            x = -W / 2 + (c + 0.5) * tw
            z = zc + H / 2 - (r + 0.5) * th
            _text("%s_Ch%d_%d" % (name, r, c), ch, tmat, (x, -0.075, z - 0.005), 0.23, root)
    return root


SEG = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc", "7": "abc",
       "8": "abcdefg", "9": "abcdfg", "-": "g", " ": ""}


def _seg_polys(x0, z0, cw, ch, t):
    """7-segment polygons (x, z) for a digit cell with lower-left (x0, z0)."""
    def hs(xa, xb, z):
        return [(xa, z), (xa + t / 2, z + t / 2), (xb - t / 2, z + t / 2), (xb, z), (xb - t / 2, z - t / 2), (xa + t / 2, z - t / 2)]

    def vs(x, za, zb):
        return [(x, za), (x + t / 2, za + t / 2), (x + t / 2, zb - t / 2), (x, zb), (x - t / 2, zb - t / 2), (x - t / 2, za + t / 2)]
    g = t * 0.18
    xl, xr = x0 + t / 2, x0 + cw - t / 2
    zb, zm, zt = z0 + t / 2, z0 + ch / 2, z0 + ch - t / 2
    return {"a": hs(xl + g, xr - g, zt), "g": hs(xl + g, xr - g, zm), "d": hs(xl + g, xr - g, zb),
            "f": vs(xl, zm + g, zt - g), "b": vs(xr, zm + g, zt - g), "e": vs(xl, zb + g, zm - g), "c": vs(xr, zb + g, zm - g)}


def _digits_object(name, text, parent, origin, cw, ch, t, lit_hex, ghost_hex, y=-0.02, ghost=True):
    lit = S.env_mat("Seg_" + lit_hex.lstrip("#"), lit_hex, lit=False, paint=0.0, emit=1.15)
    gh = S.env_mat("SegGhost_" + ghost_hex.lstrip("#"), ghost_hex, lit=False, paint=0.0)
    bm = bmesh.new()
    x = origin[0]
    for chr_ in text:
        if chr_ in ".:":
            s = t * 0.75
            _flat_poly(bm, [(x + 0.02, origin[1]), (x + 0.02 + s, origin[1]), (x + 0.02 + s, origin[1] + s), (x + 0.02, origin[1] + s)], y, 0)
            if chr_ == ":":
                zz = origin[1] + ch * 0.6
                _flat_poly(bm, [(x + 0.02, zz), (x + 0.02 + s, zz), (x + 0.02 + s, zz + s), (x + 0.02, zz + s)], y, 0)
            x += s + 0.08
            continue
        on = SEG.get(chr_, "")
        for k, pts in _seg_polys(x, origin[1], cw, ch, t).items():
            if k in on:
                _flat_poly(bm, pts, y - 0.004, 0)
            elif ghost:
                _flat_poly(bm, pts, y, 1)
        x += cw + t * 0.9
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(lit)
    me.materials.append(gh)
    ob = bpy.data.objects.new(name, me)
    coll().objects.link(ob)
    ob.parent = parent
    ob.visible_shadow = False
    ob["width"] = x - origin[0]
    return ob


def _digit_width(text, cw, t):
    w = 0.0
    for c in text:
        w += (t * 0.75 + 0.08) if c in ".:" else (cw + t * 0.9)
    return w - t * 0.9


def build_reaction_board(loc=(0, 0, 0), rot_z=0.0, text="0.110", label="REACTION", name="Env_ReactionBoard"):
    """blue-framed timing board on two posts, 'REACTION' label + amber 7-segment digits with ghost
    segments (refs 39-41). Change with set_reaction(text)."""
    root = _empty(name, loc, rot_z)
    W, H, zc = 2.3, 1.25, 2.75
    blue, navy, scr = tm("#2d50b4"), tm("#2a3570"), tm("#121a36", paint=False)
    mb = SKY.MB()
    b = 0.13
    mb.box(-W / 2 - b, W / 2 + b, -0.06, 0.12, zc - H / 2 - b, zc + H / 2 + b, 0)
    mb.box(-W / 2, W / 2, -0.08, -0.06, zc - H / 2, zc + H / 2, 2)
    for s in (-1, 1):
        mb.box(s * 0.75 - 0.08, s * 0.75 + 0.08, 0.0, 0.16, 0.0, zc - H / 2 - b, 1)
    _obj(mb, name + "_Frame", [blue, navy, scr], parent=root, outline=0.018)
    lm = S.env_mat("ReactionLabel", "#f4f2ec", lit=False, paint=0.0)
    _text(name + "_Label", label, lm, (0, -0.1, zc + H / 2 - 0.22), 0.2, root)
    _BOARDS[name] = dict(root=root, zc=zc, W=W, H=H, obj=None)
    set_reaction(text, board=name)
    return root


def set_reaction(text="0.110", board="Env_ReactionBoard"):
    st = _BOARDS.get(board)
    root = st["root"] if st else bpy.data.objects.get(board)
    zc = st["zc"] if st else 2.75
    old = bpy.data.objects.get(board + "_Digits")
    if old:
        bpy.data.objects.remove(old, do_unlink=True)
    cw, ch, t = 0.36, 0.62, 0.085
    w = _digit_width(text, cw, t)
    return _digits_object(board + "_Digits", text, root, (-w / 2, zc - 0.48), cw, ch, t, "#f5b93a", "#252d52", y=-0.1)


def build_stopwatch_board(loc=(0, 0, 0), rot_z=0.0, text="41", name="Env_StopwatchBoard"):
    """dark board with blue frame: stopwatch icon, big white segment number, yellow runner icon (ref 25)."""
    root = _empty(name, loc, rot_z)
    W, H, zc = 2.4, 0.95, 1.65
    blue, navy, scr = tm("#2d50b4"), tm("#26306a"), tm("#141b38", paint=False)
    mb = SKY.MB()
    b = 0.1
    mb.box(-W / 2 - b, W / 2 + b, -0.05, 0.1, zc - H / 2 - b, zc + H / 2 + b, 0)
    mb.box(-W / 2, W / 2, -0.07, -0.05, zc - H / 2, zc + H / 2, 2)
    for s in (-1, 1):
        mb.box(s * (W / 2 - 0.2) - 0.07, s * (W / 2 - 0.2) + 0.07, 0.0, 0.14, 0.0, zc - H / 2 - b, 1)
    _obj(mb, name + "_Frame", [blue, navy, scr], parent=root, outline=0.016)
    mb = S.MB()
    s = 0.3
    for (x, slot) in ((-W / 2 + 0.38, S.PICTO["stopwatch"]),):
        mb.poly([(x - s, -0.08, zc - s), (x + s, -0.08, zc - s), (x + s, -0.08, zc + s), (x - s, -0.08, zc + s)],
                [(slot, 0), (slot + 1, 0), (slot + 1, 1), (slot, 1)])
    io = _relink(mb.build(name + "_IconW", [S.env_mat("IconWhite", _icon_base_fn("#f4f2ec"), "#f4f2ec", lit=False, paint=0.0)], shadow=False))
    io.parent = root
    mb = S.MB()
    x, slot = W / 2 - 0.38, S.PICTO["run"]
    mb.poly([(x - s, -0.08, zc - s), (x + s, -0.08, zc - s), (x + s, -0.08, zc + s), (x - s, -0.08, zc + s)],
            [(slot, 0), (slot + 1, 0), (slot + 1, 1), (slot, 1)])
    io = _relink(mb.build(name + "_IconY", [S.env_mat("IconYellow", _icon_base_fn("#f2c230"), "#f2c230", lit=False, paint=0.0)], shadow=False))
    io.parent = root
    _BOARDS[name] = dict(root=root, zc=zc)
    set_stopwatch(text, board=name)
    return root


def set_stopwatch(text="41", board="Env_StopwatchBoard"):
    st = _BOARDS.get(board)
    root = st["root"] if st else bpy.data.objects.get(board)
    zc = st["zc"] if st else 1.65
    old = bpy.data.objects.get(board + "_Digits")
    if old:
        bpy.data.objects.remove(old, do_unlink=True)
    cw, ch, t = 0.34, 0.62, 0.095
    w = _digit_width(text, cw, t)
    return _digits_object(board + "_Digits", text, root, (-w / 2, zc - 0.31), cw, ch, t, "#f6f3ea", "#20284c", y=-0.08)


def build_starting_blocks(loc=(0, 0, 0), rot_z=0.0, pad="#2f55c0", name="Env_StartBlock"):
    """starting block (centre rail + two angled pedals), toes toward -Y (ref 37)."""
    root = _empty(name, loc, rot_z)
    metal, padm, dark = tm("#b9bdd0"), tm(pad), tm("#3a3f55")
    mb = SKY.MB()
    mb.box(-0.04, 0.04, -0.05, 0.75, 0.0, 0.05, 0)
    for k, (x, y) in enumerate(((-0.11, 0.18), (0.11, 0.42))):
        rot = Euler((math.radians(-50), 0, 0))
        mb.obox((x, y, 0.1), (0.13, 0.04, 0.2), rot, 1)
        mb.box(x - 0.03, x + 0.03, y + 0.02, y + 0.14, 0.0, 0.12, 2)
    for y in (0.0, 0.7):
        mb.box(-0.09, 0.09, y - 0.02, y + 0.02, 0.0, 0.02, 2)
    _obj(mb, name + "_Mesh", [metal, padm, dark], parent=root, outline=0.006)
    return root


def place_starting_blocks(x0, x1, y, lanes=8, rot_z=0.0, pads=("#2f55c0", "#f2f0ea")):
    """one block per lane across x0..x1 at y."""
    out = []
    for k in range(lanes):
        x = x0 + (k + 0.5) * (x1 - x0) / lanes
        out.append(build_starting_blocks((x, y, 0.014), rot_z, pads[k % len(pads)], name="Env_StartBlock%d" % k))
    return out


