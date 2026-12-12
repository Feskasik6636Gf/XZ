# s06 (16.90-21.00): "...and your arm receives it, considers it, and barely moves." Hand close-up: tiny twitches.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vo_common import *
S = begin(6)
B = bedroom("strained", reach=0.85, arm_out=True)
h = B["hero"]
HP = hand_pos(h)
for f, a in ((1, 0.0), (22, 0.0), (30, 0.22), (38, 0.05), (52, 0.05), (58, 0.30), (66, 0.12), (S.n24, 0.1)):
    H.fist(h, "L", a, frame=f)
def pos(u, f):
    return HP + Vector((-0.20, -0.36, 0.20)).lerp(Vector((-0.16, -0.30, 0.17)), u)
cam = make_camera()
key_camera(cam, pos, lambda u, f: HP + Vector((0.02, 0.02, -0.02)), lambda u, f: 40.0, fstop=2.5)
finish_in(cam)
