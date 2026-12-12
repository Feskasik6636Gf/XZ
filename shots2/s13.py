# s13 (44.20-49.80): "Every muscle you own has been turned down to the lowest setting found anywhere in the human
# race..." A giant STRENGTH knob turns from 10 down to 0; the hero beside it sags.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vo_common import *
S = begin(13)
cyc = HM._mat("studio", "#cfc6ea", rim=False, paint=True, paint_amt=0.04)
T.prim("cube", "Studio_Floor", cyc, loc=(0, 0, -0.05), size=(12, 12, 0.05), outline=0, shadow=True)
T.prim("cube", "Studio_Wall", cyc, loc=(0, 4.0, 3), size=(12, 0.05, 3.2), outline=0, shadow=False)
d = HM.build_dial((-1.1, 1.2, 1.6), scale=1.0)
for f in range(1, S.n24 + 1, 2):
    u = (f - 1) / (S.n24 - 1)
    HM.set_dial(d, 10 - 10 * ease((u - 0.08) / 0.6), frame=f)
h = H.build_hero(location=(1.1, 0.7, 0), rotation_z=math.radians(-12))
for k in ("cuffs", "ankle_cuffs"):
    for sd in (h.get(k) or {}).values():
        for o in (sd if isinstance(sd, (list, tuple)) else [sd]):
            o.hide_render = True
H.reset_pose(h); H.key_pose(h, 1); H.set_expression(h, "neutral", frame=1)
H.reset_pose(h); H.key_pose(h, int(S.n24 * 0.3))
H.pose_preset(h, "bent_over"); H.key_pose(h, int(S.n24 * 0.72)); H.key_pose(h, S.n24)
H.set_expression(h, "surprised", frame=int(S.n24 * 0.25)); H.set_expression(h, "exhausted", frame=int(S.n24 * 0.7))
def pos(u, f):
    return Vector((-0.45, -5.4, 1.6)).lerp(Vector((-0.4, -4.6, 1.5)), ease(u))
cam = make_camera()
key_camera(cam, pos, lambda u, f: Vector((-0.2, 1.0, 1.35)), lambda u, f: 35.0)
finish_in(cam, comp=dict(vignette=0.2))
