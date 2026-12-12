# s07 (21.00-25.60): "Your fingers crawl across the sheet like something that has been stepped on." Very low shot
# along the sheet: the hand inches toward the phone, fingers curling and dragging.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vo_common import *
S = begin(7)
B = bedroom("strained", reach=0.85, arm_out=True, ring=(1, S.n24))
h = B["hero"]
for f in range(1, S.n24 + 1, 4):
    u = (f - 1) / (S.n24 - 1)
    HM.arm_on_sheet(h, "L", 0.85 + 0.15 * ease(u), frame=f)
    H.fist(h, "L", 0.15 + 0.35 * (0.5 + 0.5 * math.sin(f / 3.0)), frame=f)
HM.arm_on_sheet(h, "L", 0.85, frame=None)
bpy.context.scene.frame_set(1)
HP = hand_pos(h)
P = B["phone"]["base"]
def pos(u, f):
    return Vector((HP.x + 0.12, HP.y - 0.55, HP.z + 0.06)).lerp(Vector((HP.x + 0.16, HP.y - 0.48, HP.z + 0.05)), u)
cam = make_camera()
key_camera(cam, pos, lambda u, f: HP.lerp(P, 0.35) + Vector((0, 0, -0.02)), lambda u, f: 28.0, fstop=2.0,
           focus_fn=lambda u, f: (HP - pos(u, f)).length)
finish_in(cam)
