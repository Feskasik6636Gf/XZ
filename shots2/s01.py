# s01 (0.00-2.60): "Your alarm goes off at 7..." ECU: the phone buzzing on the nightstand, 7:00 ALARM. Low push-in.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vo_common import *
S = begin(1)
B = bedroom("neutral", ring=(1, S.n24))
P = B["phone"]["base"]
def pos(u, f):
    return Vector((P.x - 0.42, P.y - 0.40, P.z + 0.20)).lerp(Vector((P.x - 0.22, P.y - 0.22, P.z + 0.14)), ease_out(u)) \
        + shake(f, 0.004)
cam = make_camera()
key_camera(cam, pos, lambda u, f: P + Vector((0.02, 0.0, 0.0)), lambda u, f: 45.0, fstop=2.8,
           focus_fn=lambda u, f: (P - pos(u, f)).length)
finish_in(cam)
