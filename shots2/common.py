# shots2/common.py - shared framework for the 52 shots of the 70 s recreation (see SHOTLIST2.md).
# Each shot is shots2\sNN.py:
#     from common import *
#     S = begin(NN)                  # reset scene, timing (authored at 24 fps, rendered at 60 fps)
#     ... build set / cast with lib modules, animate on 24-fps frame numbers 1..S.n24 ...
#     cam = make_camera(); key_camera(cam, pos_fn, tgt_fn, lens_fn, fstop=..., roll_fn=...)
#     finish(cam, mood="sunny"|"overcast"|"sunset", comp=dict(...))
# Run:  blender -b --factory-startup --python shots2\sNN.py -- <still|anim|gui> <frames60 "1,40" or -> <preview|final>
#   still -> previews\v7\sNN_fXXX.png (frames are 60-fps frame numbers; "-" = first, middle, last)
#   anim  -> renders\v7\sNN\####.png  (1..S.n60)
#   gui   -> opens in the Blender window (camera view) and saves scenes\sNN.blend
import sys, os, math, time
HERE = os.path.dirname(os.path.abspath(__file__))
WD = os.path.dirname(HERE)
LIB = os.path.join(WD, "lib")
for p in (LIB, HERE):
    if p not in sys.path:
        sys.path.insert(0, p)
import bpy
from mathutils import Vector, Quaternion, Euler, Matrix
import toonlib as T
import lighting as L

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
MODE = ARGV[0] if len(ARGV) > 0 else "still"
FR = ARGV[1] if len(ARGV) > 1 and ARGV[1] != "-" else ""
QUAL = ARGV[2] if len(ARGV) > 2 else "preview"
RES720 = QUAL.endswith("720")          # user: render at 720p
if RES720:
    QUAL = QUAL[:-3] or "final"

# shot timing table (VO video "teeest": cuts follow the voiceover phrases, see SHOTLIST_VO.md)
CUTS_VO = [0, 2.60, 5.00, 8.60, 11.40, 16.90, 21.00, 25.60, 29.50, 32.80, 38.20, 41.00, 44.20, 49.80, 52.10,
           57.80, 60.30, 63.50]
# old reference timing table (start, end seconds) - from SHOTLIST2.md (shot 26 ends at 39.25: real cut, 27 starts there)
CUTS = [0, 2.43, 4.77, 5.93, 8.13, 8.80, 9.60, 11.83, 12.30, 17.43, 18.43, 19.03, 19.47, 20.03, 20.43, 21.13,
        21.97, 22.50, 23.97, 25.57, 26.30, 26.83, 27.10, 29.50, 33.50, 34.77, 39.25, 40.97, 41.63, 43.63, 45.17,
        46.77, 48.87, 49.20, 49.87, 52.97, 53.47, 54.03, 54.37, 55.83, 56.53, 59.03, 61.30, 61.87, 63.40, 64.60,
        65.07, 65.43, 66.27, 66.80, 67.47, 68.17, 70.20]
REF = r"C:\Users\WAHEGURU\Videos\Screen Recordings\Screen Recording 2026-12-09 194055.mp4"

class Shot:
    pass

def shot_span(n):
    return CUTS_VO[n - 1], CUTS_VO[n]

def begin(n):
    """Reset the scene for shot n. Animate with 24-fps frame numbers 1..S.n24 (time stretched to 60 fps at finish)."""
    S = Shot()
    S.n = n
    S.t0, S.t1 = shot_span(n)
    S.dur = S.t1 - S.t0
    S.n60 = int(round(S.t1 * 60)) - int(round(S.t0 * 60))      # exact 60-fps frame count (cuts land on frames)
    S.n24 = max(2, int(math.ceil(S.n60 * 24 / 60.0)) + 1)
    S.t_start = time.time()
    T.reset_scene()
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, S.n24
    sc.render.fps = 24
    sc.frame_set(1)
    S.scene = sc
    globals()["_S"] = S
    print("SHOT %02d  %.2f-%.2f s  %d frames@60" % (n, S.t0, S.t1, S.n60))
    return S

def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)

def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3

def ease_in(t):
    t = max(0.0, min(1.0, t))
    return t ** 3

def lerp(a, b, t):
    return a + (b - a) * t

def shake(f, amp, seed=1.0):
    return Vector((math.sin(f * 2.31 + seed) * amp, math.sin(f * 1.73 + seed * 2) * amp * 0.5,
                   math.sin(f * 2.97 + seed * 3) * amp))

def make_camera(name="Cam"):
    cd = bpy.data.cameras.new(name)
    cd.clip_start, cd.clip_end = 0.02, 3000.0
    cam = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    return cam

def key_camera(cam, pos_fn, tgt_fn, lens_fn, fstop=None, focus_fn=None, roll_fn=None):
    """pos/tgt/lens(/focus/roll) = functions of (u, f): u = 0..1 over the shot, f = 24-fps frame. Keyed every 24-fps
    frame; Bezier interpolation gives smooth 60-fps in-betweens."""
    S = _S
    if fstop:
        cam.data.dof.use_dof = True
        cam.data.dof.aperture_fstop = fstop
    cam.rotation_mode = "QUATERNION"
    for f in range(1, S.n24 + 1):
        u = (f - 1) / max(1, S.n24 - 1)
        p, t = Vector(pos_fn(u, f)), Vector(tgt_fn(u, f))
        q = (t - p).to_track_quat("-Z", "Y")
        if roll_fn:
            q = q @ Quaternion((0, 0, 1), roll_fn(u, f))
        cam.location = p
        cam.rotation_quaternion = q
        cam.data.lens = lens_fn(u, f)
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_quaternion", frame=f)
        cam.data.keyframe_insert("lens", frame=f)
        if fstop:
            cam.data.dof.focus_distance = focus_fn(u, f) if focus_fn else (t - p).length
            cam.data.keyframe_insert("dof.focus_distance", frame=f)

def thicken_character_lines(prefixes=("Hero_", "Rival_", "Ppl_"), k=1.45):
    for o in bpy.data.objects:
        m = o.modifiers.get("Outline") if o.type == "MESH" else None
        if m and o.name.startswith(prefixes):
            o["outline_base"] = m.thickness * k

COMP_DEFAULT = dict(haze=0.18, haze_start=25.0, haze_end=230.0, glow=0.2, rays=0.3, bloom=0.1, bloom_threshold=1.0,
                    saturation=1.04, lift=0.02, warm=0.2, vignette=0.1, contrast=3.0, outline_strength=0.72)

def finish(cam, mood=None, comp=None, reflections=False, samples_final=24, sun_object="Sky_Sun", mood_kw=None,
           light_kw=None, before_render=None):
    """Lighting + mood + grade, 24->60 fps time stretch, then render/save per MODE."""
    S = _S
    sc = bpy.context.scene
    kw = dict(COMP_DEFAULT)
    if mood:
        try:
            import sets2
            mk = sets2.setup_mood(sc, mood, **(mood_kw or {}))   # needs sky.build_sky() in the scene
            kw.update(mk.get("comp", {}))
        except Exception as ex:
            print("MOOD fallback", mood, ex)
            L.setup_lighting(sc)
    else:
        L.setup_lighting(sc, **(light_kw or {}))
    if comp:
        kw.update(comp)
    L.render_settings(sc, QUAL)
    if RES720:
        sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1280, 720, 100
    if reflections:
        try:
            import sets2
            sets2.enable_reflections()
        except Exception as ex:
            print("REFLECTIONS skipped", ex)
    thicken_character_lines()
    sun = bpy.data.objects.get(sun_object) if sun_object else None
    sc.frame_start, sc.frame_end = 1, S.n24
    L.setup_compositor(sc, cam, sun_object=sun, **kw)
    if QUAL == "final":
        sc.eevee.taa_render_samples = samples_final
    # 60 fps: authored on 24-fps timing, time-stretched (smooth in-betweens)
    sc.render.fps = 60
    sc.render.frame_map_old, sc.render.frame_map_new = 24, 60
    sc.frame_start, sc.frame_end = 1, S.n60
    if before_render:
        before_render(sc)
    print("READY %.1fs" % (time.time() - S.t_start))
    tag = "s%02d" % S.n
    if MODE == "gui":
        os.makedirs(os.path.join(WD, "scenes"), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WD, "scenes", tag + ".blend"))
        def _show():
            for win in bpy.context.window_manager.windows:
                for area in win.screen.areas:
                    if area.type == "VIEW_3D":
                        sp = area.spaces.active
                        sp.shading.type = "RENDERED"
                        sp.overlay.show_overlays = False
                        sp.region_3d.view_perspective = "CAMERA"
            return None
        bpy.app.timers.register(_show, first_interval=2.0)
        return
    if MODE == "still":
        os.makedirs(os.path.join(WD, "previews", "v7"), exist_ok=True)
        frames = [int(x) for x in FR.split(",")] if FR else sorted({1, max(1, S.n60 // 2), S.n60})
        for f in frames:
            sc.frame_set(f)
            sc.render.filepath = os.path.join(WD, "previews", "v7", "%s_f%03d.png" % (tag, f))
            bpy.ops.render.render(write_still=True)
            print("STILL", f, "%.1fs" % (time.time() - S.t_start))
    else:
        out = os.path.join(WD, "renders", "v7", tag)
        os.makedirs(out, exist_ok=True)
        sc.render.filepath = os.path.join(out, "####")
        sc.render.image_settings.file_format = "PNG"
        if FR:
            a, b = [int(x) for x in FR.split(",")]
            sc.frame_start, sc.frame_end = a, b
        bpy.ops.render.render(animation=True)
    print("DONE %.1fs" % (time.time() - S.t_start))
