# s16 (57.80-60.30): "The alarm keeps ringing." Wide from the window corner: hero stuck in bed, the phone buzzing.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vo_common import *
S = begin(16)
B = bedroom("tired", ring=(1, S.n24))
h = B["hero"]
H.set_look(h, 0.9, frame=1)
def pos(u, f):
    return Vector((2.05, -1.9, 1.75)).lerp(Vector((1.95, -1.75, 1.7)), u)
cam = make_camera()
key_camera(cam, pos, lambda u, f: Vector((0.45, 0.35, 0.75)), lambda u, f: 24.0)
finish_in(cam)
