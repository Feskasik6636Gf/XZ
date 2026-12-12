# s09 (12.30-17.43 s): HERO's arm in from the left, the fist holds the torn-open cuff (S shape) hanging down;
# stands soft on the left, a big grey stone wall on the right, trees + clouds. Locked-off camera, tiny drift.
# EDIT: composite fx\chalk (308 frames, t=0 = 12.30 s) over the whole shot: its screen position already matches the
# reference wall area, and the wall is out of focus here (a 3D plane would blur the chalk lines).
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import sky as SKY, stadium as ST, hero as H, props2 as P2
import a_util as A

S = begin(9)
SKY.build_sky()
ST.build_stadium(scoreboard=None, grass_center=(-8.0, 0.0, 0.0), grass_radius=(2.0, 8.0))
A.flat_box("Env_ChalkWall", (12.0, -5.0, 2.6), (0.8, 16.0, 5.2), "#8e8f99", outline=0.04)
A.flat_box("Env_WallCap", (11.95, -5.0, 5.25), (0.95, 16.2, 0.18), "#a3a4ad", outline=0.03)

CP = Vector((-10.0, 0.0, 1.5))
TG = Vector((10.0, 1.2, 2.2))
LENS = 28.0
f_ = (TG - CP).normalized()
r_ = f_.cross(Vector((0, 0, 1))).normalized()
u_ = r_.cross(f_)


def screen_pt(sx, sy, dist):
    """world point at screen (sx, sy) [0..1, top-left origin] at forward distance dist."""
    k = 18.0 / LENS
    return CP + (f_ + r_ * ((sx - 0.5) * 2 * k) + u_ * ((0.5 - sy) * 2 * k * 9 / 16)) * dist


# POV forearm + fist, pointing right, back of the hand up
ph = H.build_pov_hand("R", location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0)
hroot = ph["root"]
Y = (r_ * 0.92 + f_ * 0.25 - u_ * 0.05).normalized()
Z = (u_ - f_ * 0.6).normalized()
X = Y.cross(Z).normalized()
Z = X.cross(Y)
hroot.matrix_world = Matrix((X, Y, Z)).transposed().to_4x4()
wrist = screen_pt(0.21, 0.45, 0.58)
H.pov_hand_pose(ph, "fist", frame=1, amount=1.0)
for f in range(1, S.n24 + 1, 4):
    hroot.location = wrist + u_ * (0.006 * math.sin(f / 9.0)) + r_ * (0.004 * math.sin(f / 13.0))
    hroot.keyframe_insert("location", frame=f)

# the open cuff hanging from the fist (top end in the fist), faces the camera
fist = wrist + Y * 0.09 - u_ * 0.02
co = P2.build_cuff_open(location=(0, 0, 0), rotation=(0, 0, 0), scale=1.05)
yaw = math.atan2(f_.y, f_.x) - math.pi / 2          # local -Y toward the camera
for f in range(1, S.n24 + 1, 4):
    sw = 0.06 * math.sin(f / 7.0)
    co.location = fist + u_ * (0.006 * math.sin(f / 9.0)) - Vector((0, 0, 0.14 * 1.05))
    co.rotation_euler = (0.0, sw, yaw)
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f)

cam = make_camera()
key_camera(cam, lambda u, f: CP + r_ * (0.01 * u), lambda u, f: TG + r_ * (0.01 * u), lambda u, f: LENS,
           fstop=3.2, focus_fn=lambda u, f: 0.62)
finish(cam, mood="sunny")
