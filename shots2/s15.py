# s15 (52.10-57.80): "Your heart still beats normally, because without that exception, this story would already be
# over." Heart close-up on a dark backdrop, beating steadily; a green ECG trace draws across.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vo_common import *
S = begin(15)
dark = HM._mat("dark_bg", "#1d2140", rim=False, paint=True, paint_amt=0.06)
T.prim("cube", "Dark_Wall", dark, loc=(0, 3.0, 0), size=(10, 0.05, 6), outline=0, shadow=False)
ht = HM.build_heart((0, 0, 0.15), size=0.42, glow=0.6)
HM.beat(ht, 1, S.n24, amp=0.10)
ecg = HM.build_ecg((-1.9, 1.2, -0.55), length=3.8, height=0.42, beats=6)
HM.draw_ecg(ecg, 1, S.n24)
def pos(u, f):
    a = math.radians(lerp(-12, 10, u))
    r = lerp(4.2, 3.7, ease(u))
    return Vector((math.sin(a) * r, -math.cos(a) * r, 0.35))
cam = make_camera()
key_camera(cam, pos, lambda u, f: Vector((0, 0.3, 0.0)), lambda u, f: 35.0)
finish_in(cam, comp=dict(bloom=0.5, vignette=0.35))
