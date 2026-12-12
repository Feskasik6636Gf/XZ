# s04 (8.60-11.40): "You can see it. You can hear it." Face close-up on the pillow, eyes slide to the phone.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vo_common import *
S = begin(4)
B = bedroom("strained", ring=(1, S.n24))
h = B["hero"]
HC = Vector((0.0, HM.BED_Y1 - 0.30, HM.MAT_TOP + 0.43))
FN = Vector((0.0, -math.cos(math.radians(HM.PROP_DEG)), math.sin(math.radians(HM.PROP_DEG)))).normalized()
H.set_look(h, 0.0, frame=1); H.set_look(h, 0.9, frame=12); H.set_look(h, 0.9, frame=S.n24)
H.set_blink(h, 0.0, frame=30); H.set_blink(h, 1.0, frame=32); H.set_blink(h, 0.0, frame=35)
H.set_expression(h, "strained", frame=1); H.set_expression(h, "surprised", frame=22)
def pos(u, f):
    return HC + FN * lerp(1.25, 1.05, ease(u)) + Vector((-0.18, 0, 0.05))
cam = make_camera()
key_camera(cam, pos, lambda u, f: HC + Vector((0.03, 0, -0.03)), lambda u, f: 50.0, fstop=2.8)
finish_in(cam)
