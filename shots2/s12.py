# s12 (41.00-44.20): "Weaker than a baby born four minutes ago." A newborn grips the hero's finger; the hero's hand
# tries to pull back and can't.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vo_common import *
S = begin(12)
sheet = HM._mat("hosp_sheet", "#eef3fb", rim=False, threshold=0.42)
bg = HM._mat("hosp_wall", "#cfe3e6", rim=False, paint=True)
T.prim("cube", "Hosp_Bed", sheet, loc=(0, 0, -0.05), size=(1.5, 1.5, 0.05), outline=0, shadow=False)
T.prim("cube", "Hosp_Wall", bg, loc=(0, 1.2, 0.8), size=(3, 0.05, 1.6), outline=0, shadow=False)
b = HM.build_baby((0.0, 0.0, 0.0), rot_z=0.0)
bh = b["hand"].matrix_world.translation if False else None
bpy.context.view_layer.update()
BH = b["hand"].matrix_world.translation.copy()
ph = H.build_pov_hand("R", (BH.x + 0.03, BH.y - 0.15, BH.z + 0.02), (0, 0, math.radians(8)), scale=0.85)
root = ph["root"] if isinstance(ph, dict) and "root" in ph else None
for f, a in ((1, 0.0), (S.n24, 1.0)):
    H.pov_hand_pose(ph, "reach", f, 1.0)
if root:
    base = root.location.copy()
    for f in range(1, S.n24 + 1, 2):
        u = (f - 1) / (S.n24 - 1)
        tug = 0.012 * max(0.0, math.sin(u * math.pi * 3)) if u > 0.3 else 0.0
        root.location = base + Vector((0, -tug, 0))
        root.keyframe_insert("location", frame=f)
C = Vector((0.03, 0.02, 0.12))
def pos(u, f):
    return C + Vector((0.42, -0.62, 0.55)).lerp(Vector((0.36, -0.52, 0.47)), ease(u))
cam = make_camera()
key_camera(cam, pos, lambda u, f: C, lambda u, f: 35.0, fstop=4.0)
finish_in(cam)
