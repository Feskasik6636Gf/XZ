# s08 (11.83-12.30 s): the cuff latch snaps open with dark dust specks (ECU, same set as s07); hard cut at
# 12.10 s to a wider look across the arm: the cuff springs open and drops off the wrist, stadium soft behind.
# EDIT: fx\dust specks over 11.83-12.10 s.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import sky as SKY, stadium as ST, hero as H, props2 as P2
import a_util as A

S = begin(8)
SKY.build_sky()
ST.build_stadium(detail=0.0, scoreboard=None)
CUT = 7

h = H.build_hero(location=(-6.0, 4.6, 0.0), rotation_z=math.radians(-35))
H.pose_preset(h, "cuff_strap", frame=1, amount=0.85)
H.pose_preset(h, "cuff_strap", frame=CUT, amount=0.95)
bpy.context.scene.frame_set(1)
bpy.context.view_layer.update()
cuffo = h["cuffs"]["L"]
cuff = cuffo[0].matrix_world.translation.copy()
FW = Vector((math.sin(math.radians(-35)), -math.cos(math.radians(-35)), 0.0))
SIDE = Vector((-FW.y, FW.x, 0.0))

# part A: tiny snap jolt + dust
for o in cuffo:
    s0 = o.scale.copy()
    for f, k in ((1, 1.0), (3, 1.0), (4, 1.06), (5, 0.98), (6, 1.0)):
        o.scale = s0 * k
        o.keyframe_insert("scale", frame=f)
A.key_vis(cuffo, CUT, True); A.key_vis(cuffo, CUT + 1, False)
dust = P2.build_debris(location=tuple(cuff + SIDE * 0.06), name="Prop_Dust", n_frag=0, n_clod=14, n_puff=0,
                       ring=False, spread=0.08, seed=3)
for o in dust["clods"]:
    o.scale = o.scale * 0.18
P2.animate_debris(dust, f0=3, frames=12, fps=24, speed=0.6, seed=4)

# part B: the open cuff drops off the wrist
co = P2.build_cuff_open(location=tuple(cuff), rotation=(0, 0, math.radians(-35)), scale=1.0)
parts = [co] + list(co.children_recursive)
A.key_vis(parts, CUT, False); A.key_vis(parts, CUT + 1, True)
for f in range(CUT + 1, S.n24 + 1):
    t = (f - CUT - 1) / 24.0
    co.location = cuff + Vector((0, 0, -0.10 - 0.25 * t)) + FW * 0.04
    co.rotation_euler = (0.0, 0.15 * math.sin(t * 9), math.radians(55) + 0.3 * t)
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f)


def pos(u, f):
    if f <= CUT:
        return cuff + FW * 0.12 + Vector((0.06, 0.0, 0.34))
    return cuff + SIDE * 0.62 + FW * 0.10 + Vector((0, 0, 0.02))


def tgt(u, f):
    if f <= CUT:
        return cuff + Vector((0.0, 0.0, -0.02))
    return cuff - SIDE * 0.2 + FW * 0.12 + Vector((0.0, 0.0, -0.12))


cam = make_camera()
key_camera(cam, pos, tgt, lambda u, f: 32.0, fstop=2.8,
           focus_fn=lambda u, f: (pos(u, f) - cuff).length, roll_fn=lambda u, f: math.radians(160 if f <= CUT else 0))
A.hard_cut([cam], CUT)
finish(cam, mood="sunny")
