# s06 (8.80-9.60 s): HERO face close-up, angry, slow push-in; the strongman's fist + one bent bar in the left
# foreground; brick building soft behind (same layout as s03: building shifted so the stands don't block it).
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import sky as SKY, stadium as ST, hero as H, rival as R
import a_util as A

S = begin(6)
SKY.build_sky()
ST.build_stadium(scoreboard=None, grass_center=(-27.5, 13.5, 0.0), grass_radius=(2.0, 7.0))
A.shift_building(dx=-14.0, dy=10.0)
A.field_line("Env_LineA", (-31.0, 9.5), (-29.0, 44.0))

HX, HY = -27.3, 15.5
h = H.build_hero(location=(HX, HY, 0.0), rotation_z=math.radians(-12))
H.set_expression(h, "angry", frame=1)
H.set_look(h, -0.25, frame=1)
H.set_blink(h, 0.0, frame=10); H.set_blink(h, 1.0, frame=12); H.set_blink(h, 0.0, frame=14)
rig = h["rig"]
for f in range(1, S.n24 + 1, 2):
    rig.pose.bones["chest"].rotation_quaternion = Quaternion((1, 0, 0), 0.025 * math.sin(f / 5.0))
    rig.pose.bones["chest"].keyframe_insert("rotation_quaternion", frame=f)

# strongman just off the left edge: only his right fist + bar show
TGT = Vector((HX - 0.71, HY - 0.70, 0.0))
d = R.build_rival(location=(0, 0, 0), rotation_z=math.radians(90))
A.gold_wraps(d)
bars = R.hold_bent_bars(d, height=1.20)
d["root"].location = TGT - Vector((0.40, -0.22, 0.0))
for nm in ("Prop_BentBar.L", "Prop_BentBar.R"):
    bl = bpy.data.objects.get(nm)
    if bl:
        bl.hide_render = bl.hide_viewport = True
bpy.context.view_layer.update()
rr = d["rig"]
fistw = rr.matrix_world @ rr.pose.bones["hand.R"].tail
import props2 as P2
# one big bent bar through the fist, leaning left (the 2nd bar of the pair sits 1.6 m right, off screen)
vd = Vector((0.32, 1.38, 0.0)).normalized(); rv = Vector((vd.y, -vd.x, 0.0))
spot = Vector((HX - 0.42, HY - 1.38, 0.0)) + vd * 0.7 - rv * 0.30          # screen x ~0.08 at 0.7 m
d["root"].location += Vector((spot.x - fistw.x, spot.y - fistw.y, 0.0))      # fist follows the bar
P2.build_bent_bars(location=(spot.x + rv.x * 0.8, spot.y + rv.y * 0.8, fistw.z + 0.08),
                   rotation=(0, math.radians(-8), math.atan2(rv.y, rv.x)), spread=1.6)

P0, P1 = Vector((HX - 0.42, HY - 1.38, 1.36)), Vector((HX - 0.38, HY - 1.15, 1.38))
cam = make_camera()
key_camera(cam,
           lambda u, f: P0.lerp(P1, ease(u)),
           lambda u, f: Vector((HX - 0.10, HY, 1.42)),
           lambda u, f: 35.0, fstop=2.8, focus_fn=lambda u, f: (Vector((HX, HY, 1.42)) - P0.lerp(P1, ease(u))).length)
finish(cam, mood="sunny")
