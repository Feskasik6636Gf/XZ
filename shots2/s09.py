# s09 (29.50-32.80): "Overnight, one thing about you changed." Slow push on the face, colour drains a little.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vo_common import *
S = begin(9)
B = bedroom("neutral")
h = B["hero"]
HC = Vector((0.0, HM.BED_Y1 - 0.30, HM.MAT_TOP + 0.43))
FN = Vector((0.0, -math.cos(math.radians(HM.PROP_DEG)), math.sin(math.radians(HM.PROP_DEG)))).normalized()
H.set_expression(h, "neutral", frame=1); H.set_expression(h, "surprised", frame=40)
H.set_look(h, 0.0, frame=1)
def pos(u, f):
    return HC + FN * lerp(2.4, 1.3, ease(u)) + Vector((0.05, 0, 0))
cam = make_camera()
key_camera(cam, pos, lambda u, f: HC, lambda u, f: 40.0, fstop=3.0)
finish_in(cam, comp=dict(saturation=0.85, warm=0.05, vignette=0.3))
