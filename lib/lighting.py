# lighting.py - final light rig, world, compositor and render settings for the "Training Day" cartoon.
# Owned by the look-dev agent. Only this module adds lights / world / compositor.
#   import lighting as L
#   L.setup_lighting(scene)                         # key sun + lavender ambient world (+ fallback sky gradient)
#   L.render_settings(scene, "preview"|"final")
#   L.setup_compositor(scene, camera)               # haze, sun glow + god rays, bloom, grade, vignette, grain
import bpy, math
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
import toonlib as T

PREFIX = "Light_"

# v6 "premium" grade: clean bright sunlight like the reference. Use: L.setup_compositor(sc, cam, sun_object=sun, **L.PREMIUM)
PREMIUM = dict(haze=0.30, haze_start=14.0, haze_end=170.0, haze_color="#e4ecf0", haze_sun_bias=0.65,
               glow=0.42, glow_core=0.6, rays=0.22, rays_size=0.45, bloom=0.16, bloom_threshold=0.97,
               saturation=0.96, tame_greens=0.6, lift=0.03, warm=0.18, vignette=0.10, contrast=0.0,
               grain=0.006, outline_strength=0.45)
PREMIUM_LIGHT = dict(sun_angle_deg=1.2, ambient=0.12)   # L.setup_lighting(sc, **L.PREMIUM_LIGHT)

def _lin3(h):
    return T.lin(h)[:3]

def _get_obj(name, data):
    ob = bpy.data.objects.get(name)
    if ob is None:
        ob = bpy.data.objects.new(name, data)
    return ob

def key_from_sun(sun_dir, elev=0.30, frontal=1.15):
    """front-left low key derived from the visible sun direction (see toonlib.key_from_sun)."""
    if hasattr(T, "key_from_sun"):
        return T.key_from_sun(sun_dir, elev, frontal)
    s = Vector(sun_dir).normalized()
    h = Vector((s.x * 1.2, -abs(s.y) * frontal, 0.0)).normalized()
    return Vector((h.x, h.y, math.tan(math.asin(min(0.95, elev))))).normalized()

# ====================================================================================== lights + world
def setup_lighting(scene=None, sun_dir=None, key_dir=None, shadow_dir=None, energy=None, ambient=None, color="#fff3dc",
                   sky_top="#3d74d6", sky_mid="#5d9be4", sky_horizon="#b9ddf6", ambient_color="#c9c6f0",
                   sun_angle_deg=0.6, world=True):
    """Creates/updates 'Light_Sun' (key, crisp shadows) and the world.
    sun_dir: direction TOWARD the visible sun (default T.SUN_DIR); stored in scene['sun_dir'] for the compositor.
    key_dir: direction toward the analytic shading key used by toon() terminators (default key_from_sun(sun_dir, 0.42)).
    shadow_dir: direction toward the shadow-casting lamp Light_Sun (default key_from_sun(sun_dir, 0.70, 1.0)).
    energy: key strength (default T.KEY_ENERGY = 4.5 -> toon threshold 0.5 ~ 70 deg).
    ambient: world light seen by materials (default T.AMBIENT); camera rays see the sky gradient instead.
    Returns the key light object."""
    sc = scene or bpy.context.scene
    sun_dir = Vector(sun_dir if sun_dir is not None else T.SUN_DIR).normalized()
    key = Vector(key_dir).normalized() if key_dir is not None else key_from_sun(sun_dir, 0.42)
    sdir = Vector(shadow_dir).normalized() if shadow_dir is not None else key_from_sun(sun_dir, 0.70, 1.0)
    energy = T.KEY_ENERGY if energy is None else energy
    ambient = T.AMBIENT if ambient is None else ambient
    sc.render.engine = "BLENDER_EEVEE"
    try:
        sc.view_settings.view_transform = "Standard"
        sc.view_settings.look = "None"
    except Exception:
        pass
    sc["sun_dir"] = tuple(sun_dir)
    sc["key_dir"] = tuple(key)
    sc["shadow_dir"] = tuple(sdir)

    ld = bpy.data.lights.get(PREFIX + "Sun") or bpy.data.lights.new(PREFIX + "Sun", "SUN")
    ld.energy = energy
    ld.color = _lin3(color)
    ld.angle = math.radians(sun_angle_deg)
    for attr, val in (("use_shadow", True), ("shadow_filter_radius", 1.5), ("use_shadow_jitter", False),
                      ("shadow_maximum_resolution", 0.0005), ("shadow_resolution_scale", 1.0),
                      ("specular_factor", 1.0), ("volume_factor", 0.0)):
        if hasattr(ld, attr):
            try:
                setattr(ld, attr, val)
            except Exception:
                pass
    sun = _get_obj(PREFIX + "Sun", ld)
    if sun.name not in sc.collection.objects:
        sc.collection.objects.link(sun)
    sun.rotation_euler = (-sdir).to_track_quat("-Z", "Y").to_euler()

    ee = sc.eevee
    for attr, val in (("use_shadows", True), ("shadow_ray_count", 1), ("shadow_step_count", 6),
                      ("shadow_resolution_scale", 1.0), ("use_raytracing", False), ("use_fast_gi", False),
                      ("light_threshold", 0.01), ("use_volumetric_shadows", False),
                      ("gi_diffuse_bounces", 0)):
        if hasattr(ee, attr):
            try:
                setattr(ee, attr, val)
            except Exception:
                pass
    if world:
        _world(sc, sun_dir, ambient, ambient_color, sky_top, sky_mid, sky_horizon)
    return sun

def _world(sc, sun_dir, ambient, ambient_color, sky_top, sky_mid, sky_horizon):
    w = bpy.data.worlds.get(PREFIX + "World") or bpy.data.worlds.new(PREFIX + "World")
    sc.world = w
    nt = T._nodes(w)
    out = nt.nodes.new("ShaderNodeOutputWorld")
    # camera rays: fallback painted sky gradient with a warm sun glow (sky.py's dome normally covers it)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    z = T._m(nt, "MAXIMUM", sep.outputs[2], 0.0)
    sky = T.ramp3(nt, z, [(0.0, sky_horizon), (0.22, sky_mid), (0.65, sky_top)])
    dot = T._vm(nt, "DOT_PRODUCT", tc.outputs["Generated"], tuple(sun_dir)).outputs["Value"]
    glow = T._m(nt, "POWER", T._m(nt, "MAXIMUM", dot, 0.0), 24.0)
    gm = T.mix_rgba(nt, "SCREEN")
    nt.links.new(T._m(nt, "MULTIPLY", glow, 0.8), gm.inputs[0])
    nt.links.new(sky, gm.inputs[6])
    gm.inputs[7].default_value = T.lin("#fff4d8")
    bg_cam = nt.nodes.new("ShaderNodeBackground")
    nt.links.new(gm.outputs[2], bg_cam.inputs[0])
    # lighting rays: soft lavender ambient fill (keeps non-toon materials' shadows light, not grey)
    bg_amb = nt.nodes.new("ShaderNodeBackground")
    bg_amb.inputs[0].default_value = T.lin(ambient_color)
    bg_amb.inputs[1].default_value = ambient / max(1e-4, sum(T.lin(ambient_color)[:3]) / 3.0)
    lp = nt.nodes.new("ShaderNodeLightPath")
    ms = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], ms.inputs[0])
    nt.links.new(bg_amb.outputs[0], ms.inputs[1])
    nt.links.new(bg_cam.outputs[0], ms.inputs[2])
    nt.links.new(ms.outputs[0], out.inputs["Surface"])
    w.mist_settings.start = 10.0
    w.mist_settings.depth = 90.0
    w.mist_settings.falloff = "QUADRATIC"
    return w

# ====================================================================================== render settings
def render_settings(scene=None, quality="final", fps=None, source_fps=24, motion_blur=None, shutter=0.5):
    """1920x1080 output. 'preview' = 50 % (960x540), 16 samples, no motion blur. 'final' = 100 %, 64 samples,
    motion blur (shutter 0.5), Standard view transform, 1.5 px Blackman-Harris film filter.
    fps=60: output 60 fps from animation authored at source_fps (24) via Time Stretching
    (frame_map_old=24, frame_map_new=60); frame_start/end are rescaled once (original range kept in
    scene["tl_src_range"]). Motion blur is evaluated on the stretched timeline (shutter in output frames).
    Animation must NOT be held on twos / rendered with frame_step 2 if smooth 60 fps is wanted."""
    sc = scene or bpy.context.scene
    if fps:
        src = sc.get("tl_src_range") or (sc.frame_start, sc.frame_end)
        sc["tl_src_range"] = (int(src[0]), int(src[1]))
        k = float(fps) / float(source_fps)
        sc.render.fps, sc.render.fps_base = int(fps), 1.0
        if abs(k - 1.0) > 1e-6:
            sc.render.frame_map_old, sc.render.frame_map_new = int(source_fps), int(fps)
        else:
            sc.render.frame_map_old = sc.render.frame_map_new = 100
        sc.frame_start = int(round((src[0] - 1) * k)) + 1
        sc.frame_end = int(round(src[1] * k))
    final = quality == "final"
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    sc.render.resolution_percentage = 100 if final else 50
    sc.render.pixel_aspect_x = sc.render.pixel_aspect_y = 1.0
    sc.render.filter_size = 1.5 if final else 1.3
    sc.render.film_transparent = False
    sc.render.use_motion_blur = final if motion_blur is None else bool(motion_blur)
    sc.render.motion_blur_shutter = shutter
    sc.render.use_compositing = True
    try:
        sc.view_settings.view_transform = "Standard"
        sc.view_settings.look = "None"
        sc.view_settings.exposure = 0.0
        sc.view_settings.gamma = 1.0
        sc.display_settings.display_device = "sRGB"
    except Exception:
        pass
    ee = sc.eevee
    ee.taa_render_samples = 64 if final else 16
    for attr, val in (("use_raytracing", False), ("shadow_resolution_scale", 1.0),
                      ("use_overscan", True), ("overscan_size", 3.0), ("motion_blur_steps", 1),
                      ("bokeh_max_size", 100.0), ("use_bokeh_jittered", final)):
        if hasattr(ee, attr):
            try:
                setattr(ee, attr, val)
            except Exception:
                pass
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    return sc

# ====================================================================================== compositor
def sun_screen_pos(scene, camera, sun_object=None, sun_dir=None):
    """normalized (0..1, origin bottom-left) screen position of the sun for the current frame."""
    if sun_object is not None:
        p = sun_object.matrix_world.translation
    else:
        d = Vector(sun_dir if sun_dir is not None else scene.get("sun_dir", T.SUN_DIR)).normalized()
        p = camera.matrix_world.translation + d * 5000.0
    v = world_to_camera_view(scene, camera, p)
    if v.z <= 0:  # behind the camera: push far outside the frame so glow/rays fade away
        return (0.5 - (v.x - 0.5) * 50.0, 0.5 - (v.y - 0.5) * 50.0)
    return (v.x, v.y)

def _cm(t, op, a=None, b=None, c=None, clamp=False):
    n = t.nodes.new("ShaderNodeMath")
    n.operation = op
    n.use_clamp = clamp
    for i, v in enumerate((a, b, c)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            t.links.new(v, n.inputs[i])
    return n.outputs[0]

def _cmr(t, val, a, b, lo=0.0, hi=1.0, smooth=False):
    n = t.nodes.new("ShaderNodeMapRange")
    n.clamp = True
    if smooth:
        n.interpolation_type = "SMOOTHSTEP"
    t.links.new(val, n.inputs["Value"])
    n.inputs[1].default_value, n.inputs[2].default_value = a, b
    n.inputs[3].default_value, n.inputs[4].default_value = lo, hi
    return n.outputs[0]

def _mix(t, blend, fac, a, b):
    n = t.nodes.new("ShaderNodeMix")
    n.data_type = "RGBA"
    n.blend_type = blend
    for i, v in ((0, fac), (6, a), (7, b)):
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        elif isinstance(v, tuple):
            n.inputs[i].default_value = v if len(v) == 4 else tuple(v) + (1.0,)
        else:
            t.links.new(v, n.inputs[i])
    return n.outputs[2]

def _radial(t, uv, sp_node_out, aspect, r0, power=2.0):
    """1/(1+(r/r0)^p) falloff around the (animated) sun position."""
    d = t.nodes.new("ShaderNodeVectorMath"); d.operation = "SUBTRACT"
    t.links.new(uv, d.inputs[0]); t.links.new(sp_node_out, d.inputs[1])
    sc_ = t.nodes.new("ShaderNodeVectorMath"); sc_.operation = "MULTIPLY"
    t.links.new(d.outputs[0], sc_.inputs[0]); sc_.inputs[1].default_value = (aspect, 1.0, 0.0)
    ln = t.nodes.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"
    t.links.new(sc_.outputs[0], ln.inputs[0])
    q = _cm(t, "POWER", _cm(t, "DIVIDE", ln.outputs["Value"], r0), power)
    return _cm(t, "DIVIDE", 1.0, _cm(t, "ADD", q, 1.0))

def setup_compositor(scene=None, camera=None, sun_object=None, haze=0.6, haze_start=8.0, haze_end=75.0,
                     haze_color="#d3e8fa", glow=0.8, rays=0.5, bloom=0.35, vignette=0.22, grain=0.009,
                     saturation=1.05, lift=0.06, warm=0.35, screen_outlines=True, outline_strength=0.45,
                     frames=None, rays_depth=150.0, contrast=0.0, bloom_threshold=0.9, haze_sun_bias=0.0,
                     tame_greens=0.0, rays_size=0.6, glow_core=0.9):
    """Builds scene.compositing_node_group:
      haze (depth based, starts at haze_start m -> never on characters near camera) -> warm sun glow (radial,
      anchored to the sun's screen position, keyframed per frame) -> god rays (Glare Sun Beams on the sky near the
      sun, occluded by geometry) -> bloom on brights -> grade (lavender lift, warm highlights, saturation) ->
      vignette -> fine grain/paper.
    sun_object: optional object marking the sun disc (e.g. from sky.py); else scene['sun_dir'] at infinity.
    screen_outlines: also calls T.screen_space_outlines(camera, outline_strength).
    frames: iterable of frames to key the sun position on (default scene range).
    Returns the node tree."""
    sc = scene or bpy.context.scene
    cam = camera or sc.camera
    vl = sc.view_layers[0]
    vl.use_pass_z = True
    aspect = sc.render.resolution_x / float(sc.render.resolution_y)

    old = bpy.data.node_groups.get(PREFIX + "Comp")
    if old is not None:
        bpy.data.node_groups.remove(old)
    t = bpy.data.node_groups.new(PREFIX + "Comp", "CompositorNodeTree")
    t.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    N, Lk = t.nodes, t.links
    rl = N.new("CompositorNodeRLayers")
    img = rl.outputs["Image"]
    Z = rl.outputs["Depth"]
    ic = N.new("CompositorNodeImageCoordinates")
    Lk.new(img, ic.inputs[0])
    uv = ic.outputs["Normalized"]

    # animated sun position (vector socket we keyframe; feeds radial masks and the sun-beams glare)
    sp = N.new("ShaderNodeVectorMath"); sp.operation = "ADD"
    sp.inputs[1].default_value = (0, 0, 0)
    sp_sock = sp.inputs[0]

    # ---- 1. atmospheric haze on the background (depth), warmer toward the sun
    hz = _cmr(t, Z, haze_start, haze_end, 0.0, 1.0)
    hz = _cm(t, "POWER", hz, 0.6)
    far = _cmr(t, Z, 2000.0, 1e6, 1.0, 0.45)        # world background (sky) gets less haze
    hz = _cm(t, "MULTIPLY", _cm(t, "MULTIPLY", hz, far), haze)
    sun_wide = _radial(t, uv, sp.outputs[0], aspect, 0.45, 2.0)
    if haze_sun_bias > 0:   # haze mostly toward the sun, clear air elsewhere
        hz = _cm(t, "MULTIPLY", hz, _cm(t, "ADD", 1.0 - haze_sun_bias,
                                          _cm(t, "MULTIPLY", _radial(t, uv, sp.outputs[0], aspect, 0.6, 1.5), haze_sun_bias)))
    hcol = _mix(t, "MIX", sun_wide, T.lin(haze_color), T.lin("#fff2d9"))
    img = _mix(t, "MIX", hz, img, hcol)

    # ---- 2. warm sun glow (stronger on far things; near characters only get a light veil)
    depth_w = _cmr(t, Z, 4.0, 40.0, 0.35, 1.0)
    core = _radial(t, uv, sp.outputs[0], aspect, 0.07, 2.0)
    wide = _radial(t, uv, sp.outputs[0], aspect, 0.5, 1.6)
    g = _cm(t, "ADD", _cm(t, "MULTIPLY", core, glow_core), _cm(t, "MULTIPLY", wide, 0.45))
    g = _cm(t, "MULTIPLY", _cm(t, "MULTIPLY", g, depth_w), glow)
    img = _mix(t, "SCREEN", g, img, T.lin("#fff0cf"))

    # ---- 3. god rays: bright sky around the sun, occluded by geometry, streaked toward the sun
    if rays > 0:
        sky = _cm(t, "ADD", _cmr(t, Z, rays_depth * 0.8, rays_depth, 0.0, 0.75), _cmr(t, Z, 20.0, rays_depth * 0.8, 0.0, 0.25))
        src = _cm(t, "MULTIPLY", _cm(t, "ADD", _cm(t, "MULTIPLY", core, 2.0), _cm(t, "MULTIPLY", wide, 0.6)), sky)
        srcc = _mix(t, "MULTIPLY", 1.0, (1, 1, 1, 1), T.lin("#fff0d0"))
        srcc = _mix(t, "MULTIPLY", 1.0, srcc, src)
        beams = N.new("CompositorNodeGlare")
        beams.inputs["Type"].default_value = "Sun Beams"
        beams.inputs["Quality"].default_value = "High"
        beams.inputs["Threshold"].default_value = 0.0
        beams.inputs["Strength"].default_value = 1.0
        beams.inputs["Size"].default_value = rays_size
        Lk.new(srcc, beams.inputs["Image"])
        sp_beam = beams.inputs["Sun Position"]
        rr = _mix(t, "MULTIPLY", 1.0, beams.outputs["Glare"], (rays, rays, rays, 1.0))
        img = _mix(t, "ADD", 1.0, img, rr)
    else:
        sp_beam = None

    # ---- 4. bloom on brights only (warm)
    if bloom > 0:
        bl = N.new("CompositorNodeGlare")
        bl.inputs["Type"].default_value = "Bloom"
        bl.inputs["Quality"].default_value = "High"
        bl.inputs["Threshold"].default_value = bloom_threshold
        bl.inputs["Smoothness"].default_value = 0.3
        bl.inputs["Strength"].default_value = bloom
        bl.inputs["Size"].default_value = 0.75
        bl.inputs["Tint"].default_value = (1.0, 0.9, 0.75, 1.0)
        Lk.new(img, bl.inputs["Image"])
        img = bl.outputs["Image"]

    # ---- 5. grade: lavender-blue lift in the darks, warm highlights, saturation
    bw = N.new("CompositorNodeRGBToBW")
    Lk.new(img, bw.inputs[0])
    lum = bw.outputs[0]
    sh = _cm(t, "POWER", _cm(t, "SUBTRACT", 1.0, lum, clamp=True), 2.0)
    img = _mix(t, "ADD", _cm(t, "MULTIPLY", sh, lift), img, T.lin("#5b5fa8"))
    hl = _cmr(t, lum, 0.45, 1.0, 0.0, 1.0, smooth=True)
    img = _mix(t, "MULTIPLY", _cm(t, "MULTIPLY", hl, warm), img, (1.07, 1.0, 0.88, 1.0))
    if tame_greens > 0:   # pull neon grass back toward the reference's softer sunlit green
        sp_c = N.new("CompositorNodeSeparateColor"); sp_c.mode = "HSV"
        Lk.new(img, sp_c.inputs[0])
        h_, s_, v_ = sp_c.outputs[0], sp_c.outputs[1], sp_c.outputs[2]
        gmask = _cm(t, "MULTIPLY", _cmr(t, h_, 0.17, 0.24, 0.0, 1.0, smooth=True), _cmr(t, h_, 0.40, 0.47, 1.0, 0.0, smooth=True))
        gmask = _cm(t, "MULTIPLY", gmask, _cmr(t, s_, 0.25, 0.6, 0.0, 1.0))
        s2_ = _cm(t, "MULTIPLY", s_, _cm(t, "SUBTRACT", 1.0, _cm(t, "MULTIPLY", gmask, tame_greens * 0.32)))
        v2_ = _cm(t, "MULTIPLY", v_, _cm(t, "ADD", 1.0, _cm(t, "MULTIPLY", gmask, tame_greens * 0.08)))
        h2_ = _cm(t, "SUBTRACT", h_, _cm(t, "MULTIPLY", gmask, tame_greens * 0.05))   # nudge toward yellow-green
        cc_ = N.new("CompositorNodeCombineColor"); cc_.mode = "HSV"
        Lk.new(h2_, cc_.inputs[0]); Lk.new(s2_, cc_.inputs[1]); Lk.new(v2_, cc_.inputs[2])
        img = cc_.outputs[0]
    hs = N.new("CompositorNodeHueSat")
    hs.inputs["Saturation"].default_value = saturation
    Lk.new(img, hs.inputs["Image"])
    img = hs.outputs["Image"]
    if contrast:   # crisp, clear-air look (v5)
        bc = N.new("CompositorNodeBrightContrast")
        bc.inputs["Contrast"].default_value = contrast
        Lk.new(img, bc.inputs["Image"])
        img = bc.outputs["Image"]

    # ---- 6. vignette
    if vignette > 0:
        c = N.new("ShaderNodeVectorMath"); c.operation = "SUBTRACT"
        Lk.new(uv, c.inputs[0]); c.inputs[1].default_value = (0.5, 0.5, 0.0)
        c2 = N.new("ShaderNodeVectorMath"); c2.operation = "MULTIPLY"
        Lk.new(c.outputs[0], c2.inputs[0]); c2.inputs[1].default_value = (aspect, 1.0, 0.0)
        ln = N.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"
        Lk.new(c2.outputs[0], ln.inputs[0])
        r = _cm(t, "DIVIDE", ln.outputs["Value"], 0.5 * math.sqrt(aspect * aspect + 1.0))
        v = _cmr(t, r, 0.5, 1.05, 0.0, 1.0, smooth=True)
        v = _cm(t, "SUBTRACT", 1.0, _cm(t, "MULTIPLY", v, vignette))
        img = _mix(t, "MULTIPLY", 1.0, img, v)
        # tint the vignette slightly lavender instead of grey
        img = _mix(t, "ADD", _cm(t, "MULTIPLY", _cm(t, "SUBTRACT", 1.0, v), 0.25), img, T.lin("#3a3a78"))

    # ---- 7. fine grain + paper texture (very low strength, grain animated per frame)
    if grain > 0:
        nz = N.new("ShaderNodeTexNoise")
        nz.noise_dimensions = "4D"
        nz.inputs["Scale"].default_value = 0.7
        nz.inputs["Detail"].default_value = 0.0
        Lk.new(ic.outputs["Pixel"], nz.inputs["Vector"])
        wsock = nz.inputs["W"]
        pp = N.new("ShaderNodeTexNoise")
        pp.inputs["Scale"].default_value = 6.0
        pp.inputs["Detail"].default_value = 6.0
        pp.inputs["Roughness"].default_value = 0.7
        Lk.new(uv, pp.inputs["Vector"])
        gr = _cm(t, "MULTIPLY", _cm(t, "SUBTRACT", nz.outputs["Fac"], 0.5), grain * 2.5)
        pa = _cm(t, "MULTIPLY", _cm(t, "SUBTRACT", pp.outputs["Fac"], 0.5), grain * 1.5)
        add = _cm(t, "ADD", gr, pa)
        img = _mix(t, "ADD", 1.0, img, add)
    else:
        wsock = None

    go = N.new("NodeGroupOutput")
    Lk.new(img, go.inputs[0])
    sc.compositing_node_group = t

    # ---- keyframes: sun screen position per frame, grain seed per frame
    if cam is not None:
        fr = list(frames) if frames is not None else list(range(sc.frame_start, sc.frame_end + 1))
        cur = sc.frame_current
        q = sc.render.frame_map_old / float(sc.render.frame_map_new)   # time stretching (fps=60): keys in anim time
        for f in fr:
            sc.frame_set(f)
            x, y = sun_screen_pos(sc, cam, sun_object)
            kf = f * q if q != 1.0 else f
            sp_sock.default_value = (x, y, 0.0)
            sp_sock.keyframe_insert("default_value", frame=kf)
            if sp_beam is not None:
                sp_beam.default_value = (x, y)
                sp_beam.keyframe_insert("default_value", frame=kf)
        sc.frame_set(cur)
        if len(fr) == 1:  # still: also leave the plain value set
            pass
    if wsock is not None:
        for f, wv in ((sc.frame_start, 0.0), (sc.frame_start + 1, 1.37)):
            wsock.default_value = wv
            wsock.keyframe_insert("default_value", frame=f)
        try:
            for fc in t.animation_data.action.layers[0].strips[0].channelbag(t.animation_data.action_slot).fcurves:
                if "W" in fc.data_path or fc.data_path.endswith("inputs[4].default_value"):
                    pass
            _extrapolate_linear(t)
        except Exception as ex:
            print("lighting: grain extrapolation skipped:", ex)
    if screen_outlines and cam is not None:
        n = T.screen_space_outlines(cam, strength=outline_strength) if hasattr(T, "screen_space_outlines") else 0
        print("lighting: screen-space outline drivers:", n)
    return t

def _extrapolate_linear(idblock):
    ad = idblock.animation_data
    if ad is None or ad.action is None:
        return
    act = ad.action
    try:
        fcs = act.layers[0].strips[0].channelbag(ad.action_slot).fcurves
    except Exception:
        fcs = getattr(act, "fcurves", [])
    for fc in fcs:
        if fc.data_path.startswith('nodes["Noise Texture"]') or "Noise" in fc.data_path:
            fc.extrapolation = "LINEAR"
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
