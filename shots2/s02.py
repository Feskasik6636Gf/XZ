# s02 (2.60-5.00): "...the first thing you learn is that you cannot turn it off." Hero in bed, medium from the
# foot of the bed, slightly high; eyes snap open, then strain. Slow push-in.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vo_common import *

S = begin(2)
B = bedroom("neutral", reach=0.1, ring=(1, 200))
h = B["hero"]
H.set_blink(h, 1.0, frame=1); H.set_blink(h, 1.0, frame=8); H.set_blink(h, 0.0, frame=11)
H.set_expression(h, "neutral", frame=12); H.set_expression(h, "surprised", frame=15)
H.set_expression(h, "surprised", frame=34); H.set_expression(h, "strained", frame=42)
H.set_look(h, 0.0, frame=20); H.set_look(h, 0.8, frame=28)
hp = head_pos(h)
print("HEAD", hp)

def pos(u, f):
    k = ease(u)
    return Vector((0.55, -2.55, 1.95)).lerp(Vector((0.40, -1.75, 1.62)), k)

def tgt(u, f):
    return hp + Vector((0.15, -0.55, -0.05))

cam = make_camera()
key_camera(cam, pos, tgt, lambda u, f: 32.0, fstop=4.5, focus_fn=lambda u, f: (hp - pos(u, f)).length)
finish_in(cam)
