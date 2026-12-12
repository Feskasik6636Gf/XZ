# s05 (8.13-8.80 s): STRONGMAN chest-up, holding the two bent bars, grinning; cream stone wall behind, stands
# right, dumbbells. Slow push-in; head dips at the end (ref has tiny re-frames at 8.40/8.60).
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import sky as SKY, stadium as ST, rival as R, props as P
import a_util as A

S = begin(5)
SKY.build_sky()
ST.build_stadium(scoreboard=(-14.0, 6.0, 0.0, 1.0), grass_center=(-8.0, -2.5, 0.0), grass_radius=(2.0, 7.0))
A.flat_box("Env_StoneWall", (-12.5, 4.6, 1.25), (12.0, 0.7, 2.5), "#e6d6ba", outline=0.03)
for i, x in enumerate((-6.6, -6.2)):
    P.build_dumbbell(location=(x, -0.6 + 0.1 * i, 0.15 + 0.3 * i), rotation=(0, 0, 0.3))

d = R.build_rival(location=(-8.0, -2.0, 0.0), rotation_z=math.radians(6))
A.gold_wraps(d)
R.set_expression(d, "grin")
R.hold_bent_bars(d)
rig = d["rig"]
for f in (1, 9, S.n24):
    hb = rig.pose.bones["head"]
    hb.rotation_mode = "XYZ"
    hb.rotation_euler = (math.radians({1: 0, 9: -3}.get(f, 7)), 0, math.radians({1: 4, 9: 0}.get(f, -3)))
    hb.keyframe_insert("rotation_euler", frame=f)
bpy.context.view_layer.update()
head = rig.matrix_world @ rig.pose.bones["head"].head

cam = make_camera()
key_camera(cam,
           lambda u, f: Vector((-8.05, -3.7, 1.46)).lerp(Vector((-8.03, -3.5, 1.48)), ease(u)),
           lambda u, f: head + Vector((0.0, 0.0, -0.10)),
           lambda u, f: 30.0, fstop=3.5, focus_fn=lambda u, f: 1.4)
finish(cam, mood="sunny")
