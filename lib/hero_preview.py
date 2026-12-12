# hero_preview.py - preview stills for the hero module.
#   blender -b --factory-startup --python lib\hero_preview.py [-- full,face,pose,expr]
import bpy, sys, os, time, math
from mathutils import Vector
LIB = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, LIB)
DEV = False
if os.environ.get("HERO_FROZEN_TOONLIB") != "1":
    try:   # preview with the look-dev's upcoming toonlib if it imports cleanly (same frozen API)
        import toonlib_dev
        sys.modules["toonlib"] = toonlib_dev
        DEV = True
    except Exception as ex:
        print("toonlib_dev unavailable:", ex)
import toonlib as T
import hero as H

WD = os.path.dirname(LIB)
OUT = os.path.join(WD, "previews")
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
want = set((args[0] if args and args[0] != "-" else "v6").split(","))

t0 = time.time()
T.reset_scene()
sun = T.preview_rig()
if not DEV:
    # cartoon cheat used by the final rig (lighting.key_from_sun): shading key from the front-left
    s = T.SUN_DIR
    key = Vector((s.x * 1.3, -abs(s.y), min(max(s.z * 0.7, 0.2), 0.45))).normalized()
    sun.rotation_euler = (-key).to_track_quat("-Z", "Y").to_euler()
print("PREVIEW toonlib:", "dev" if DEV else "frozen")

hero = H.build_hero(location=(0, 0, 0), rotation_z=0.0)
print("HERO BUILD %.1fs" % (time.time() - t0))

g = T.prim("grid", "Prev_Ground", T.toon("Prev_Grass", "#5cb83e"), size=(12, 12, 1), xs=4, ys=4)

def cam(loc, tgt, lens):
    c = T.preview_camera(loc, tgt, lens)
    return c

def shot(name, loc, tgt, lens):
    cam(loc, tgt, lens)
    t = time.time()
    T.render_still(os.path.join(OUT, "hero_%s.png" % name))
    print("RENDER %s %.1fs" % (name, time.time() - t))

if "v6" in want:
    # ref 04: full body on grass, hero on the right third, eye-level camera
    H.set_expression(hero, "angry")
    shot("v6_full", (-0.55, -5.3, 1.05), (-0.78, 0, 0.9), 50)
    # ref 07: face close-up, 85 mm
    shot("v6_face", (-0.42, -2.62, 1.43), (0, 0, 1.40), 85)
    # ref 08: cuff close-up, forearm held forward, looking down at the cuff
    H.reset_pose(hero)
    rig = hero["rig"]
    H.aim_bone(rig, "upper_arm.R", (-0.25, -0.55, -0.8))
    H.aim_bone(rig, "forearm.R", (0.45, -0.88, 0.05))
    H.aim_bone(rig, "hand.R", (0.5, -0.86, 0.0))
    H.fist(hero, "R", 1.0)
    bpy.context.view_layer.update()
    cp = hero["cuffs"]["R"][0].matrix_world.translation.copy()
    shot("v6_cuff", cp + Vector((-0.20, -0.16, 0.24)), cp + Vector((0.0, -0.01, 0.0)), 50)
    H.pose_preset(hero, "flex")
    H.set_expression(hero, "strained")
    shot("v6_pose", (-1.3, -4.0, 1.25), (0, 0, 1.0), 42)
    H.reset_pose(hero)
    for e in ("neutral", "surprised", "blink"):
        H.set_expression(hero, "neutral")
        H.set_blink(hero, 1.0 if e == "blink" else 0.0)
        if e == "surprised":
            H.set_expression(hero, e)
        cam((-0.3, -2.3, 1.48), (0, 0, 1.40), 85)
        T.render_still(os.path.join(OUT, "hero_v6_expr_%s.png" % e), res=(480, 270), samples=8)
    H.set_blink(hero, 0.0)
if "full" in want:
    H.set_expression(hero, "neutral")
    shot("full", (-1.55, -4.4, 1.15), (0, 0, 0.86), 45)
if "face" in want:
    H.set_expression(hero, "angry")
    shot("face", (-0.45, -2.5, 1.5), (0, 0, 1.36), 70)
if "pose" in want:
    H.pose_preset(hero, "flex")
    H.set_expression(hero, "strained")
    shot("pose", (-1.3, -4.0, 1.25), (0, 0, 1.0), 42)
    H.reset_pose(hero)
if "detail" in want or "expr" in want:
    H.set_expression(hero, "neutral")
    cam((-0.25, -1.1, 0.62), (-0.24, 0, 0.52), 60)       # right hand + cuff (screen left, lit side)
    T.render_still(os.path.join(OUT, "hero_detail_hand.png"), res=(480, 270), samples=8)
    cam((1.2, 3.2, 1.6), (0, 0, 1.25), 50)                # back: headband knot + tails
    T.render_still(os.path.join(OUT, "hero_detail_back.png"), res=(480, 270), samples=8)
if "expr" in want:
    for e in ("neutral", "surprised", "strained"):
        H.set_expression(hero, e)
        cam((-0.3, -2.3, 1.48), (0, 0, 1.40), 85)
        T.render_still(os.path.join(OUT, "hero_expr_%s.png" % e), res=(480, 270), samples=8)
print("TOTAL %.1fs" % (time.time() - t0))
