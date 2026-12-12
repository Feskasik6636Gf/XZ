# rival_preview.py - preview stills for the rival + props.
# blender -b --factory-startup --python lib\rival_preview.py [-- rest,full,face,props,hands]
import sys, os, time, math
LIB = os.path.dirname(os.path.abspath(__file__))
WD = os.path.dirname(LIB)
sys.path.insert(0, LIB)
for m in ("toonlib", "rival_geo", "rival", "props"):
    sys.modules.pop(m, None)
import bpy
import numpy as np
from mathutils import Vector
import toonlib as T
import rival_geo as G
import rival as R
import props as P

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SHOTS = argv[0].split(",") if argv and argv[0] != "-" else ["rest", "full", "face", "head", "hands", "cuff", "props"]
OUT = os.path.join(WD, "previews")
t0 = time.time()

T.reset_scene()
T.preview_rig()


def grass_base(nt):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = T.noise(nt, 0.6, tc.outputs["Object"], detail=4.0)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    st = T.math_node(nt, "SINE", T.math_node(nt, "MULTIPLY", sep.outputs[1], math.pi / 4).outputs[0])
    gt = T.math_node(nt, "GREATER_THAN", st.outputs[0], 0.0)
    f = T.math_node(nt, "ADD", T.math_node(nt, "MULTIPLY", n.outputs["Fac"], 0.6).outputs[0],
                    T.math_node(nt, "MULTIPLY", gt.outputs[0], 0.12).outputs[0])
    return T.ramp3(nt, f.outputs[0], [(0.25, "#4fab36"), (0.45, "#5cb83e"), (0.62, "#6cc548")])


ground_mat = T.toon("Prev_Grass", "#5cb83e", base=grass_base, shade=T.lin("#b8c0e8"))
T.prim("grid", "Prev_Ground", ground_mat, loc=(0, 6, 0), size=(30, 30, 1), xs=2, ys=2)

d = R.build_rival(location=(0, 0, 0), rotation_z=0.0)
rig = d["rig"]
print("RIVAL built in %.1fs" % (time.time() - t0))

# props display table area at x = +5
P.build_barbell(location=(5.0, 0.4, 0.225), rotation=(0, 0, 0.35), plates=4, name="Prop_BarbellFloor")
cuff = P.build_cuff("500 KG", location=(4.45, -0.8, 0.12), rotation=(0, math.radians(90), 0))
wrist_mat = T.toon("Prev_HeroSkin", "#dcd8ee", shade=T.lin("#aca3d0"), rim=True)
T.limb("Prev_Wrist", (4.25, -0.8, 0.12), (4.75, -0.8, 0.12), 0.045, wrist_mat, outline=0.003)
P.build_dumbbell(location=(5.55, -0.55, 0.07), rotation=(0, 0, math.radians(70)))
P.build_kettlebell(location=(4.0, -0.2, 0.0))
print("PROPS built in %.1fs" % (time.time() - t0))


def shot(name, loc, target, lens):
    T.preview_camera(loc, target, lens)
    path = os.path.join(OUT, "rival_%s.png" % name)
    T.render_still(path, samples=16)
    print("RENDERED", path, "%.1fs" % (time.time() - t0))


if "rest" in SHOTS:
    R.pose_reset(rig)
    shot("rest", (0.0, -7.0, 1.25), (0, 0, 1.15), 35)
if "restup" in SHOTS:
    R.pose_reset(rig)
    shot("restup", (-0.9, -3.0, 1.85), (0, 0, 1.7), 50)
if "restside" in SHOTS:
    R.pose_reset(rig)
    shot("restside", (-5.5, -1.2, 1.25), (0, 0, 1.15), 40)

bar = None
if any(s in SHOTS for s in ("full", "face", "hands")):
    R.pose_stand(rig)
    c, rot = R.pose_hold_barbell(rig)
    R.pose_chest_tilt(rig, 4)
    bar = P.build_barbell(location=c, rotation=(0, 0, 0), plates=4, name="Prop_BarbellHeld")
if "full" in SHOTS:
    shot("full", (-3.4, -5.6, 1.5), (0, -0.1, 1.15), 35)
if "face" in SHOTS:
    shot("face", (-1.0, -2.45, 2.1), (0, -0.1, 1.86), 60)
if "hands" in SHOTS:
    shot("hands", (-0.9, -1.6, 1.75), (0.0, -0.42, 1.5), 50)
if "cuff" in SHOTS:
    shot("cuff", (4.27, -1.30, 0.34), (4.47, -0.8, 0.11), 50)
if "head" in SHOTS:
    shot("head", (-0.55, -1.25, 2.16), (0, -0.02, 2.1), 85)
# ---- v6 shots (framing of ref 02 / 03 / 01)
if any(s.startswith("v6") for s in SHOTS):
    R.set_expression(d, "grin")
    if bar is None:
        R.pose_stand(rig)
        c, rot = R.pose_hold_barbell(rig, height=1.56)
        R.pose_chest_tilt(rig, 4)
        bar = P.build_barbell(location=c, rotation=(0, 0, 0), plates=4, name="Prop_BarbellHeld")
    rb = rig.pose.bones["head"]
    rb.rotation_mode = "XYZ"
    rb.rotation_euler = (math.radians(-6), math.radians(4), math.radians(-14))
    bpy.context.view_layer.update()
if "v6face" in SHOTS:
    shot("v6_face", (-0.30, -1.12, 1.92), (0.05, -0.02, 2.06), 32)
if "v6full" in SHOTS:
    shot("v6_full", (-1.05, -3.35, 0.22), (0.05, 0.0, 1.16), 22)
if "v6plate" in SHOTS:
    shot("v6_plate", (5.05, 0.02, 0.36), (5.72, 0.62, 0.24), 26)
if "props" in SHOTS:
    shot("props", (3.75, -1.85, 0.75), (4.85, -0.2, 0.12), 45)
print("DONE %.1fs" % (time.time() - t0))
