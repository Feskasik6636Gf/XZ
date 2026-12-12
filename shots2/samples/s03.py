# s03 (4.77-5.93 s): HERO angry, brick building behind (ref 04 framing).
# Ref: 4.77-5.33 knees-up medium with a fast push-in, hard cut at 5.33 to a head-and-shoulders close-up.
# (5.83-5.93 is a white flash into shot 04: add it in the edit.)
# The building + its trees are shifted 14 m left so a camera at x~-28 sees it clear of the stands.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import sky as SKY, stadium as ST, hero as H
import a_util as A

S = begin(3)
SKY.build_sky()
ST.build_stadium(scoreboard=None, grass_center=(-27.5, 13.5, 0.0), grass_radius=(2.0, 7.0))
A.shift_building(dx=-14.0, dy=10.0)
A.field_line("Env_LineA", (-31.0, 9.5), (-29.0, 44.0))
A.field_line("Env_LineB", (-24.5, 9.5), (-12.0, 26.0))

HX = -27.3
HY = 15.5
h = H.build_hero(location=(HX, HY, 0.0), rotation_z=math.radians(-8))
H.set_expression(h, "angry", frame=1)
H.set_look(h, 0.0, frame=1)
H.set_blink(h, 0.0, frame=18); H.set_blink(h, 1.0, frame=20); H.set_blink(h, 0.0, frame=22)
rig = h["rig"]
for f in range(1, S.n24 + 1, 2):   # breathing + curl wiggle
    rig.pose.bones["chest"].rotation_quaternion = Quaternion((1, 0, 0), 0.03 * math.sin(f / 6.0))
    rig.pose.bones["chest"].keyframe_insert("rotation_quaternion", frame=f)
    if "curl" in rig.pose.bones:
        rig.pose.bones["curl"].rotation_quaternion = Quaternion((1, 0, 0), 0.25 * math.sin(f / 2.5))
        rig.pose.bones["curl"].keyframe_insert("rotation_quaternion", frame=f)

CUT = 14   # last 24-fps frame of part A (5.33 s)


def pos(u, f):
    if f <= CUT:
        k = ease_out((f - 1) / (CUT - 1))
        return Vector((HX - 1.35, HY - 5.4, 1.0)).lerp(Vector((HX - 1.05, HY - 3.7, 1.12)), k)
    k = (f - CUT - 1) / max(1, S.n24 - CUT - 1)
    return Vector((HX - 0.5, HY - 2.05, 1.15)).lerp(Vector((HX - 0.46, HY - 1.85, 1.17)), k)


def tgt(u, f):
    if f <= CUT:
        return Vector((HX - 1.7, HY + 30.0, 3.6))
    return Vector((HX - 0.9, HY + 30.0, 4.6))


cam = make_camera()
key_camera(cam, pos, tgt, lambda u, f: 30.0 if f <= CUT else 35.0, fstop=4.0,
           focus_fn=lambda u, f: (Vector((HX, HY, 1.3)) - pos(u, f)).length)
A.hard_cut([cam], CUT)
finish(cam, mood="sunny")
