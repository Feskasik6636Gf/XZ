# s02 (2.43-4.77 s): STRONGMAN winds up the barbell like a hammer (full body, mid distance), low ground camera,
# HERO's leg + sash + cuff cropped in the right foreground, cream stone wall left, stands right, sun top-right.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import sky as SKY, stadium as ST, rival as R, props as P, hero as H
import a_util as A

S = begin(2)
SKY.build_sky()
ST.build_stadium(scoreboard=None, grass_center=(-8.2, -3.0, 0.0), grass_radius=(2.0, 9.0))
for o in bpy.data.objects.get("Sky_Building").children_recursive:   # not in ref 02: stands only
    o.hide_render = True
A.flat_box("Env_StoneWall", (-17.0, 4.0, 1.2), (15.0, 0.8, 2.4), "#e3d2b4", rot_z=math.radians(52), outline=0.03)

# strongman: slow wind-up circle, the bar swings round to point at the hero by the end
d = R.build_rival(location=(-9.0, 0.0, 0.0), rotation_z=math.radians(-28))
A.gold_wraps(d)
R.set_expression(d, "grin")
bar = P.build_barbell(location=(0, 0, 0), plates=4, plate_radius=0.25)
rt = d["root"]
R0 = math.radians(-28)
for f in range(1, S.n24 + 1):              # whole body turns with the swing: wind-up twist -> follow-through
    u = (f - 1) / (S.n24 - 1)
    ph = 1.75 * (u ** 1.6)
    rt.rotation_euler = (0, 0, R0 - math.radians(25) * math.cos(u * math.pi * 0.5) + math.radians(18) * u ** 2)
    rt.keyframe_insert("rotation_euler", frame=f)
    bpy.context.view_layer.update()
    loc, rot = R.pose_hammer_swing(d["rig"], ph)
    R.key_pose(d["rig"], f)
    bar.location, bar.rotation_euler = loc, rot
    bar.keyframe_insert("location", frame=f); bar.keyframe_insert("rotation_euler", frame=f)

# hero: back/side in the right foreground, facing the strongman
h = H.build_hero(location=(-7.55, -3.59, 0.0), rotation_z=math.radians(-160))
H.set_expression(h, "angry")
H.fist(h, "R", 0.4, frame=1); H.fist(h, "L", 0.4, frame=1)

cam = make_camera()
key_camera(cam,
           lambda u, f: Vector((-7.9, -4.55, 0.35)) + Vector((0.04, 0.10, 0.02)) * ease(u),
           lambda u, f: Vector((-9.0, 0.0, 1.5)),
           lambda u, f: 26.0, fstop=5.6, focus_fn=lambda u, f: 4.7)
finish(cam, mood="sunny", mood_kw=dict(sun_dir=(0.4, 0.6, 0.7)), comp=dict(rays=0.45, glow=0.2))
