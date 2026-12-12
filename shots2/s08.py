# s08 (25.60-29.50): "This is not sleep, and you are not sick." Overhead, slowly turning, eyes wide open.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vo_common import *
S = begin(8)
B = bedroom("surprised", ring=(1, S.n24))
h = B["hero"]
H.set_look(h, 0.0, frame=1)
C = Vector((0.1, 0.05, 0.6))
def pos(u, f):
    return C + Vector((0.0, -0.25, lerp(3.3, 3.0, u)))
def roll(u, f):
    return math.radians(lerp(-8, 6, u))
cam = make_camera()
key_camera(cam, pos, lambda u, f: C, lambda u, f: 24.0, roll_fn=roll)
finish_in(cam)
