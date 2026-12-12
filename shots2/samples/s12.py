# s12 (19.03-19.47 s): POV - the hero's right hand reaches in from the left (back of the hand, fingers drooping),
# blue sky + cloud, the cracked scoreboard on the wall at the right.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import sky as SKY, stadium as ST, hero as H
import helpers_b as B

S = begin(12)
SKY.build_sky(detail=0.7)
ST.build_stadium(detail=0.0, scoreboard=None, crowd="none")
SKY.build_town(n=40, seed=8, area=(-200.0, -95.0, -90.0, 60.0), avoid=())
WX, WY = -74.0, -19.5
crack_pts = [(-2.6, 4.75), (-1.4, 5.35), (0.2, 6.0), (1.6, 6.9), (3.2, 7.9)]
wb = B.wall_board(loc=(WX, WY, 0.0), rot_z=math.pi / 2, wall_w=40.0, wall_h=4.2, board_w=8.0, board_h=3.9,
                  board_x=1.0, crack_pts=crack_pts, led_on=False)
B.rubble(16, WX + 0.1, WX + 0.9, WY - 12, WY + 10, 4.3, size=(0.18, 0.32), seed=5, name="ShotB_RubTop")

cam = make_camera()
key_camera(cam,
           lambda u, f: Vector((-56.0, -25.0, 1.6)) + Vector((0.3 * u, 0.0, 0.05 * u)),
           lambda u, f: Vector((-74.0, -28.5, 7.6)),
           lambda u, f: 26.0, fstop=5.6, focus_fn=lambda u, f: 0.6)

ph = H.build_pov_hand("R")
for f in range(1, S.n24 + 1):
    u = (f - 1) / (S.n24 - 1)
    e = ease(u)
    B.key_in_cam(ph["root"], cam, f, (lerp(-0.12, -0.07, e), lerp(0.11, 0.08, e), -0.42),
                 (1.0, lerp(-0.1, -0.25, e), -0.45), (0.0, 0.3, 1.0))
H.pov_hand_pose(ph, "reach", frame=1, amount=0.75)
H.pov_hand_pose(ph, "reach", frame=S.n24, amount=1.0)
B.force_key(B.cam_key_dir(cam))
finish(cam, mood="sunny")


