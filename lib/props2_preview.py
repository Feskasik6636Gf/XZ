# props2_preview.py - preview stills for props2 -> previews/props2_*.png (960x540, 16 samples, one at a time)
# blender -b --factory-startup --python lib\props2_preview.py [-- phone,clip,bars,smash,misc]
import sys, os, time, math
LIB = os.path.dirname(os.path.abspath(__file__))
WD = os.path.dirname(LIB)
sys.path.insert(0, LIB)
for m in ("toonlib", "rival_geo", "props", "props2"):
    sys.modules.pop(m, None)
import bpy
import toonlib as T
import props2 as P2

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SHOTS = argv[0].split(",") if argv and argv[0] != "-" else ["phone", "clip", "bars", "smash", "misc"]
OUT = os.path.join(WD, "previews")
t0 = time.time()
T.reset_scene()
T.preview_rig()
gm = T.toon("Prev2_Grass", "#5cb83e", shade=T.lin("#b8c0e8"))
T.prim("grid", "Prev2_Ground", gm, loc=(0, 6, 0), size=(60, 60, 1), xs=2, ys=2)


def shot(name, loc, target, lens):
    T.preview_camera(loc, target, lens)
    T.screen_space_outlines(bpy.context.scene.camera, strength=0.5)
    p = os.path.join(OUT, "props2_%s.png" % name)
    T.render_still(p, samples=16)
    print("RENDERED", p, "%.1fs" % (time.time() - t0))


# x layout: phone 0, clipboard 3, bars/cuff 6, smash 10, misc 15
if "phone" in SHOTS:
    P2.build_phone_in_hand(location=(0, 0, 1.3), rotation=(math.radians(-8), 0, math.radians(4)))
    P2.build_phone_in_hand(location=(-0.42, 0.15, 1.18), rotation=(math.radians(-5), 0, math.radians(-14)),
                           name="Prop_PhoneHand2", skin="dark", sleeve="green")
if "clip" in SHOTS:
    P2.build_clipboard(location=(3, 0, 1.2), rotation=(math.radians(-20), 0, math.radians(-4)), circle_progress=0.8)
    P2.build_pencil(location=(3.13, -0.07, 1.1), rotation=(math.radians(-20), math.radians(25), math.radians(-160)),
                    style="yellow")
    P2.build_pencil(location=(2.78, -0.05, 1.3), rotation=(0, math.radians(30), math.radians(-20)), style="cream",
                    name="Prop_PencilCream")
if "bars" in SHOTS:
    P2.build_bent_bars(location=(6.0, 0, 0.9))
    P2.build_cuff_open(location=(6.65, -0.1, 1.05), rotation=(0, math.radians(-8), 0), scale=1.6)
if "smash" in SHOTS:
    d = P2.build_debris(location=(10, 0, 1.0), spread=1.0)
    d["ring"].scale = (0.7, 0.7, 0.7)
    d["ring"].location = (0, -0.3, 0.1)
    P2.build_smoke_puff(location=(10.9, 0.5, 1.6), size=0.35)
if "misc" in SHOTS:
    P2.build_javelin(location=(15.0, 0.6, 1.9), rotation=(0, math.radians(-25), math.radians(8)))
    for k, c in enumerate(("yellow", "red", "teal")):
        P2.build_umbrella(location=(14.0 + k * 0.8, 1.2, 0.3), name="Prop_Umb_" + c, color=c, open=True)
    P2.build_umbrella(location=(16.5, 0.8, 0.0), rotation=(0, math.radians(10), 0), name="Prop_UmbClosed",
                      color="red", open=False)
    P2.build_tape_reel(location=(15.2, -0.6, 1.0), rotation=(0, 0, math.radians(10)), tape_length=2.0)
print("BUILT %.1fs" % (time.time() - t0))
if "phone" in SHOTS:
    shot("phone", (0.05, -0.75, 1.12), (-0.08, 0, 1.2), 40)
if "clip" in SHOTS:
    shot("clip", (3.05, -0.75, 1.45), (3.0, 0, 1.17), 38)
if "bars" in SHOTS:
    shot("bars", (6.3, -3.0, 1.2), (6.3, 0, 1.05), 40)
    shot("cuff", (7.15, -1.25, 1.45), (6.68, -0.1, 1.03), 40)
if "smash" in SHOTS:
    shot("smash", (10.0, -4.2, 1.4), (10.2, 0, 1.1), 35)
if "misc" in SHOTS:
    shot("misc", (15.2, -3.6, 1.5), (15.2, 0.5, 1.0), 35)
print("DONE %.1fs" % (time.time() - t0))
