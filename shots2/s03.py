# s03 (5.00-8.60): "The phone is right there, a few inches from your hand." Low shot over the mattress edge:
# hero's hand in the foreground, the buzzing phone behind. Rack focus hand -> phone.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vo_common import *
S = begin(3)
B = bedroom("strained", reach=1.0, arm_out=True, ring=(1, S.n24))
h = B["hero"]
HP = hand_pos(h)
P = B["phone"]["base"]
print("HAND", HP, "PHONE", P)
def pos(u, f):
    return Vector((HP.x - 0.30, HP.y - 0.42, HP.z + 0.16)).lerp(Vector((HP.x - 0.22, HP.y - 0.36, HP.z + 0.13)), u)
def tgt(u, f):
    return HP.lerp(P, 0.55)
def focus(u, f):
    k = ease((u - 0.35) / 0.3)
    return lerp((HP - pos(u, f)).length, (P - pos(u, f)).length, k)
cam = make_camera()
key_camera(cam, pos, tgt, lambda u, f: 32.0, fstop=2.2, focus_fn=focus)
finish_in(cam)
