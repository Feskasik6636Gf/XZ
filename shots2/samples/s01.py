# s01 (0.00-2.43 s). Ref has a hard cut at 1.43 s:
#  A 0.00-1.43: a barbell end (big plate stack) flies past the camera, the camera tracks it, dutch angle, blurred
#               stands top-left. EDIT: lay fx\streak (speed lines) over 0.00-1.43 s.
#  B 1.43-2.43: STRONGMAN grin close-up from a low angle, the barbell held up like a hammer, gold wrist wrap, blue sky.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import sky as SKY, stadium as ST, rival as R, props as P
import a_util as A

S = begin(1)
SKY.build_sky()
ST.build_stadium(scoreboard=None)
CUT = 35            # last 24-fps frame of part A (1.43 s)

# ---- A: flying barbell (bar along local X; the L plates are the ones we watch)
bar = P.build_barbell(location=(0, 0, 0), plates=5, plate_radius=0.30, name="Prop_FlyBar")


def bar_c(f):
    t = (f - 1) / 24.0
    return Vector((-8.0 + 7.0 * t, -3.0 + 1.2 * t, 1.7 + 0.25 * math.sin(t * 2.0)))


def bar_r(f):
    t = (f - 1) / 24.0
    return Euler((0.6 + 2.2 * t, 0.12 * t, math.radians(28) + 0.08 * t))


def plates(f):
    return bar_c(f) + bar_r(f).to_matrix() @ Vector((0.85, 0, 0))


for f in range(1, CUT + 2):
    bar.location = bar_c(f)
    bar.rotation_euler = bar_r(f)
    bar.keyframe_insert("location", frame=f)
    bar.keyframe_insert("rotation_euler", frame=f)
A.key_vis([bar] + list(bar.children), CUT, True)
A.key_vis([bar] + list(bar.children), CUT + 1, False)

# ---- B: strongman holding the bar up like a hammer (wind-up pose), grinning
RX, RY = 30.0, -24.0
d = R.build_rival(location=(RX, RY, 0.0), rotation_z=math.radians(-10))
A.gold_wraps(d)
R.set_expression(d, "grin")
bar2 = P.build_barbell(location=(0, 0, 0), plates=4, plate_radius=0.30, name="Prop_Barbell")
rig = d["rig"]
for f in range(CUT, S.n24 + 1, 2):
    ph = 0.05 + 0.10 * (f - CUT) / max(1, S.n24 - CUT)       # tiny drift of the wind-up
    loc, rot = R.pose_hammer_swing(rig, ph)
    R.key_pose(rig, f)
    bar2.location, bar2.rotation_euler = loc, rot
    bar2.keyframe_insert("location", frame=f)
    bar2.keyframe_insert("rotation_euler", frame=f)
bpy.context.view_layer.update()
head = rig.matrix_world @ rig.pose.bones["head"].head


def pos(u, f):
    if f <= CUT:
        c = bar_c(f)
        k = (f - 1) / (CUT - 1)
        return c + Vector((-0.05 - 0.15 * k, -1.05, 0.30))
    k = ease((f - CUT - 1) / max(1, S.n24 - CUT - 1))
    return head + Vector((0.1, -1.2, -0.35)) + Vector((0.05, 0.12, 0.0)) * k


def tgt(u, f):
    if f <= CUT:
        return plates(f) + Vector((-0.2, 0.0, -0.05))
    return head + Vector((-0.25, 0.0, 0.1))


def roll(u, f):
    return math.radians(-18) if f <= CUT else math.radians(4)


cam = make_camera()
key_camera(cam, pos, tgt, lambda u, f: 24.0 if f <= CUT else 26.0, fstop=2.8,
           focus_fn=lambda u, f: (plates(f) - pos(u, f)).length if f <= CUT
           else (head - pos(u, f)).length, roll_fn=roll)
A.hard_cut([cam], CUT)
finish(cam, mood="sunny")
