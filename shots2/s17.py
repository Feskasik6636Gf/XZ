# s17 (60.30-63.50): "It will ring for a very long time." Time-lapse: the window light slides across the bed and
# the room goes warm, then dusky, while the phone keeps buzzing.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vo_common import *
S = begin(17)
B = bedroom("tired", ring=(1, S.n24))
h = B["hero"]
z = HM.MAT_TOP + 0.05
patch = HM.build_light_patch([(-0.2, -0.9, z), (0.6, -0.9, z), (0.6, -0.1, z), (-0.2, -0.1, z)], alpha=0.5)
patch.location = (0, 0, 0)
for f in range(1, S.n24 + 1, 2):
    u = (f - 1) / (S.n24 - 1)
    patch.location = (lerp(0.9, -1.6, u), lerp(-0.3, 0.9, u), lerp(0.0, -0.5, u))
    patch.keyframe_insert("location", frame=f)
    H.set_blink(h, 1.0 if (f % 22) < 2 else 0.0, frame=f)
sky = bpy.data.materials.get("Home_WinSky")
def dusk(sc):
    em = [n for n in sky.node_tree.nodes if n.type == "EMISSION"][0]
    for f, s in ((1, 1.0), (S.n24, 0.35)):
        em.inputs[1].default_value = s
        em.inputs[1].keyframe_insert("default_value", frame=f)
    sun = bpy.data.objects.get("Light_Sun")
    if sun:
        e0 = sun.data.energy
        for f, k in ((1, 1.0), (S.n24, 0.45)):
            sun.data.energy = e0 * k
            sun.data.keyframe_insert("energy", frame=f)
def pos(u, f):
    return Vector((-1.6, -2.4, 1.9))
cam = make_camera()
key_camera(cam, pos, lambda u, f: Vector((0.3, 0.2, 0.7)), lambda u, f: 24.0)
finish_in(cam, before_render=dusk)
