# s07 (9.60-11.83 s): ECU looking down on HERO's left forearm: the right hand works the latch of the 1000 LB cuff;
# grass + red track soft below. Slow drift. EDIT: fx\glint star on the latch at ~11.1 s.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import sky as SKY, stadium as ST, hero as H
import a_util as A

S = begin(7)
SKY.build_sky()
ST.build_stadium(detail=0.0, scoreboard=None, grass_center=(-6.0, 4.0, 0.0), grass_radius=(1.5, 4.0))

h = H.build_hero(location=(-6.0, 4.6, 0.0), rotation_z=math.radians(-35))
for f in range(1, S.n24 + 1, 3):
    u = (f - 1) / (S.n24 - 1)
    H.pose_preset(h, "cuff_strap", frame=f, amount=0.15 + 0.7 * ease(min(1.0, u * 1.25)) + 0.03 * math.sin(f / 2.0))
bpy.context.scene.frame_set(1)
bpy.context.view_layer.update()
cuff = h["cuffs"]["L"][0].matrix_world.translation.copy()

tx = h["cuffs"]["L"][2]
lab = sum((tx.matrix_world @ Vector(c) for c in tx.bound_box), Vector()) / 8.0
NL = (lab - cuff).normalized()          # label normal: camera looks straight down onto the 1000 LB face
print("LABEL N", tuple(round(x, 2) for x in NL))
FW = Vector((math.sin(math.radians(-35)), -math.cos(math.radians(-35)), 0.0))
cam = make_camera()
key_camera(cam,
           lambda u, f: cuff + FW * 0.06 + Vector((0.0, 0.0, 0.50)) + Vector((0.0, 0.0, -0.06)) * ease(u),
           lambda u, f: cuff + Vector((0.0, 0.0, -0.03)),
           lambda u, f: 32.0, fstop=2.8, focus_fn=lambda u, f: 0.5,
           roll_fn=lambda u, f: math.radians(0))
finish(cam, mood="sunny")
