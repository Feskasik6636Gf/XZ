# s05 (11.40-16.90): "You send the order down your arm..." Camera glides along the arm from shoulder to hand while a
# small glowing spark (the order) travels down it.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vo_common import *
S = begin(5)
B = bedroom("strained", reach=0.85, arm_out=True)
h = B["hero"]
A = bone_pos(h, "upper_arm.L"); E = bone_pos(h, "forearm.L"); W = bone_pos(h, "hand.L"); HP = hand_pos(h)
print("ARM", A, E, W, HP)
spark = T.prim("sphere", "FX_Spark", HM._emit("FX_SparkMat", "#bfe6ff", 9.0), size=(0.022, 0.022, 0.022), shadow=False)
def along(t):
    pts = [A, E, W, HP]
    t = max(0.0, min(0.999, t)) * 3
    i = int(t)
    return pts[i].lerp(pts[i + 1], t - i) + Vector((0, 0, 0.075))
for f in range(1, S.n24 + 1):
    u = (f - 1) / (S.n24 - 1)
    spark.location = along(ease((u - 0.1) / 0.75))
    s = 1.0 if 0.08 < u < 0.9 else 0.0
    spark.scale = (s, s, s)
    spark.keyframe_insert("location", frame=f); spark.keyframe_insert("scale", frame=f)
def pos(u, f):
    k = ease(u)
    p = A.lerp(HP, k)
    return p + Vector((-0.30, -0.42, 0.34))
cam = make_camera()
key_camera(cam, pos, lambda u, f: A.lerp(HP, ease(u)) + Vector((0, 0.05, 0)), lambda u, f: 35.0, fstop=3.5)
finish_in(cam, comp=dict(bloom=0.35))
