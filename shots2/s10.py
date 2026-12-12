# s10 (32.80-38.20): "Out of more than 8 billion people alive right now, you are the weakest." The gold flip board on
# the brick facade flips to the ranking; the hero stands tiny at the foot of the steps. Crane up to the board.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import sky as SKY, sets2 as S2, hero as H
S = begin(10)
SKY.build_sky()
LINES = ["STRENGTH", "8000000000 OF", "8000000000 YOU"]
fac = S2.build_facade(loc=(0, 20, 0), lines=LINES)
h = H.build_hero(location=(0.0, 16.6, 0.0), rotation_z=math.radians(180))
for k in ("cuffs", "ankle_cuffs"):
    for sd in (h.get(k) or {}).values():
        for o in (sd if isinstance(sd, (list, tuple)) else [sd]):
            o.hide_render = True
H.set_expression(h, "surprised", frame=1)
BOARD = Vector((0, 19.6, 6.37))
def pos(u, f):
    k = ease(u)
    return Vector((1.6, 9.5, 1.2)).lerp(Vector((0.8, 11.0, 3.4)), k)
def tgt(u, f):
    return Vector((0, 16.6, 1.4)).lerp(BOARD, ease(u * 1.3))
cam = make_camera()
key_camera(cam, pos, tgt, lambda u, f: lerp(30.0, 38.0, u))
def flip_handler(sc):
    n60 = sc.frame_end
    def h_(scene, *a):
        u = (scene.frame_current - 1) / max(1, n60 - 1)
        g = max(0.0, 1.0 - u / 0.35)
        S2.set_board(LINES, garble=g, seed=int(scene.frame_current // 3), board="Env_Facade_Board")
    bpy.app.handlers.frame_change_pre.append(h_)
finish(cam, mood="sunny", before_render=flip_handler)
