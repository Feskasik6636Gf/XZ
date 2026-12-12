# s14 (49.80-52.10): "...with one merciful exception." A warm red heart glows to life over the hero's chest.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vo_common import *
S = begin(14)
B = bedroom("strained")
h = B["hero"]
C = Vector((0.06, 0.33, 0.87))
ht = HM.build_heart(C, size=0.08, glow=1.2)
for f, s in ((1, 0.0), (8, 0.0), (13, 1.25), (16, 0.92), (19, 1.0)):
    ht.scale = (s, s, s); ht.keyframe_insert("scale", frame=f)
HM.beat(ht, 20, S.n24, amp=0.12)
def pos(u, f):
    return C + Vector((0.35, -1.55, 0.55)).lerp(Vector((0.25, -1.2, 0.42)), ease(u))
cam = make_camera()
key_camera(cam, pos, lambda u, f: C + Vector((0, 0, -0.05)), lambda u, f: 35.0, fstop=3.5)
finish_in(cam, comp=dict(bloom=0.4, saturation=0.9))
