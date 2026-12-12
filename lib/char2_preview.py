# char2_preview.py - previews of the v7 hero/strongman additions -> previews\char2_*.png (960x540, 16 samples)
#   blender -b --factory-startup --python lib\char2_preview.py -- <groups: hand,hero,rival | all> [shot filter]
import sys, os, time, math
LIB = os.path.dirname(os.path.abspath(__file__))
WD = os.path.dirname(LIB)
sys.path.insert(0, LIB)
import bpy
from mathutils import Vector
import toonlib as T
import hero as H
import rival as R
import props as P

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
GROUPS = (argv[0] if argv and argv[0] != "-" else "all").split(",")
ONLY = set(argv[1].split(",")) if len(argv) > 1 and argv[1] != "-" else None
OUT = os.path.join(WD, "previews")
t0 = time.time()


def want(g):
    return "all" in GROUPS or g in GROUPS

def ok(name):
    return ONLY is None or name in ONLY

def scene(sky_top="#3f78d8", sky_bottom="#a9d6f5", ground=True):
    T.reset_scene()
    T.preview_rig(sky_top=sky_top, sky_bottom=sky_bottom)
    if ground:
        T.prim("grid", "Prev_Ground", T.toon("Prev_Grass", "#5cb83e", shade=T.lin("#b8c0e8")),
               loc=(0, 6, 0), size=(30, 30, 1), xs=2, ys=2)

def shot(name, loc, tgt, lens, frame=1):
    if not ok(name):
        return
    T.preview_camera(loc, tgt, lens)
    bpy.context.scene.camera.data.clip_start = 0.02
    t = time.time()
    T.render_still(os.path.join(OUT, "char2_%s.png" % name), frame=frame)
    print("RENDER %s %.1fs" % (name, time.time() - t))


# ------------------------------------------------------------------ POV hand (refs 12, 13, 16)
if want("hand"):
    scene(ground=False)
    ph = H.build_pov_hand("R", location=(0, 0, 0), rotation=(0, 0, math.pi))   # pointing -Y: key light from the front
    print("POV HAND %.1fs" % (time.time() - t0))
    H.pov_hand_pose(ph, "reach")
    shot("hand_reach", (-0.16, 0.36, 0.20), (0.02, -0.06, -0.01), 30)
    H.pov_hand_pose(ph, "swipe")
    shot("hand_swipe", (0.30, 0.05, 0.12), (0.0, -0.08, 0.0), 30)
    H.pov_hand_pose(ph, "open")
    shot("hand_open", (-0.08, 0.16, 0.11), (0.01, -0.07, 0.0), 30)
    H.pov_hand_pose(ph, "fist")
    shot("hand_fist", (-0.12, 0.25, 0.14), (0.01, -0.04, 0.0), 30)

# ------------------------------------------------------------------ hero faces + poses
if want("hero"):
    scene()
    h = H.build_hero(location=(0, 0, 0), rotation_z=0.0)
    print("HERO %.1fs" % (time.time() - t0))
    HC = Vector((0, 0, 1.42))
    # eye ECU (18): stadium reflection, angry brows, stress marks
    H.set_eye_detail(h, True, "stadium")
    H.set_expression(h, "angry")
    H.set_stress(h, 1.0)
    shot("eye_ecu", (-0.05, -0.80, 1.47), (-0.05, 0.0, 1.455), 85)
    # face close (19): navy irises, angry, talking mouth off
    H.set_eye_detail(h, True, "navy")
    shot("eye_face", (-0.03, -1.45, 1.43), (0.0, 0.0, 1.40), 85)
    # one eye half closed (20)
    H.set_eye_detail(h, True, "crowd")
    H.set_expression(h, "one_eye_half")
    H.set_stress(h, 1.0)
    shot("eye_half", (-0.02, -0.95, 1.47), (-0.02, 0.0, 1.455), 85)
    H.set_eye_detail(h, False)
    H.set_stress(h, 0.0)
    # tired face (21)
    H.set_expression(h, "tired")
    shot("tired", (0.0, -1.30, 1.40), (0.0, 0.0, 1.39), 85)
    # talk shape check (19, simple eyes)
    H.set_expression(h, "angry")
    H.set_talk(h, "a")
    shot("talk", (0.0, -1.30, 1.40), (0.0, 0.0, 1.39), 85)
    H.set_talk(h, None)
    # pull-up (27): effort face
    H.set_expression(h, "effort")
    bar_c = H.pose_pullup(h, lift=1.0)
    bar = T.limb("Prev_PullBar", bar_c + Vector((-0.75, 0, 0)), bar_c + Vector((0.75, 0, 0)), 0.018,
                 T.toon("Prev_Steel", "#c6cad8", rim=True, hi=True), outline=0.004)
    shot("pullup", (0.25, -3.0, 0.85), (0.0, 0.0, 1.45), 35)
    bpy.data.objects.remove(bar, do_unlink=True)
    # bent over, exhausted (47)
    H.set_expression(h, "exhausted")
    H.pose_preset(h, "bent_over")
    shot("exhausted", (-2.3, -2.1, 0.95), (0.0, -0.2, 0.80), 40)
    # cuff strap arms (07)
    H.set_expression(h, "angry")
    H.pose_preset(h, "cuff_strap", amount=0.4)
    bpy.context.view_layer.update()
    C = h["cuffs"]["L"][0].matrix_world.translation.copy()
    shot("cuffstrap", C + Vector((-0.10, -0.22, 0.42)), C, 35)
    # walk (22): heavy trudge, keyed every frame; render the passing + contact frames from the side
    H.set_expression(h, "tired")
    H.walk_cycle(h, 1, 90, speed=0.55, direction=(1, 0))
    for f in (1, 18):
        bpy.context.scene.frame_set(f)
        p = h["root"].matrix_world.translation
        shot("walk_f%02d" % f, (p.x + 0.4, p.y - 3.4, 1.0), (p.x, p.y, 0.85), 40, frame=f)

# ------------------------------------------------------------------ strongman
if want("rival"):
    scene()
    d = R.build_rival(location=(0, 0, 0), rotation_z=0.0)
    rig = d["rig"]
    print("RIVAL %.1fs" % (time.time() - t0))
    R.set_expression(d, "grin")
    bar = P.build_barbell(location=(0, 0, 1.5), rotation=(0, 0, 0), plates=4, name="Prop_BarbellSwing")
    for ph in ("a", "b", "c"):
        loc, rot = R.pose_hammer_swing(rig, ph)
        bar.location, bar.rotation_euler = loc, rot
        shot("swing_" + ph, (-2.2, -4.6, 0.55), (0.1, 0.0, 1.35), 28)
    loc, rot = R.pose_overhead_press(rig, 1.0)
    bar.location, bar.rotation_euler = loc, rot
    shot("press", (0.3, -5.2, 1.0), (0.0, 0.0, 1.85), 32)
    bar.location = (0, 0, -5)
    bars = R.hold_bent_bars(d)
    shot("bentbars", (-0.35, -2.15, 1.85), (0.0, -0.1, 1.80), 40)
    shot("grin", (-0.30, -1.15, 2.08), (0.0, -0.02, 2.08), 60)
    for b in bars.values():
        bpy.data.objects.remove(b, do_unlink=True)
    R.set_expression(d, "smirk")
    R.pose_wipe_forehead(rig, 0.4)
    shot("wipe", (0.4, -2.8, 0.9), (0.0, 0.0, 1.85), 32)
    R.walk_cycle(d, 1, 70, speed=1.15, direction=(0, -1))
    for f in (1, 16):
        bpy.context.scene.frame_set(f)
        p = d["root"].matrix_world.translation
        shot("rivalwalk_f%02d" % f, (p.x - 3.6, p.y - 2.0, 1.2), (p.x, p.y, 1.1), 35, frame=f)
print("TOTAL %.1fs" % (time.time() - t0))
