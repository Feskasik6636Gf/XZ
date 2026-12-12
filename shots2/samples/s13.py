# s13 (19.47-20.03 s): POV - the flat hand swipes left-to-right across frame, background (board, wall) blurred,
# a white card flutters at the top right.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import sky as SKY, stadium as ST, hero as H
import helpers_b as B

S = begin(13)
SKY.build_sky(detail=0.6)
ST.build_stadium(detail=0.0, scoreboard=None, crowd="none")
SKY.build_town(n=40, seed=8, area=(-200.0, -95.0, -90.0, 60.0), avoid=())
WX, WY = -74.0, -19.5
crack_pts = [(-2.6, 4.75), (-1.4, 5.35), (0.2, 6.0), (1.6, 6.9), (3.2, 7.9)]
wb = B.wall_board(loc=(WX, WY, 0.0), rot_z=math.pi / 2, wall_w=40.0, wall_h=4.2, board_w=8.0, board_h=3.9,
                  board_x=1.0, crack_pts=crack_pts, led_on=False)

cam = make_camera()
key_camera(cam,
           lambda u, f: Vector((-62.0, -16.5, 2.4)) + shake(f, 0.01),
           lambda u, f: Vector((-74.0, -13.0, 4.4)),
           lambda u, f: 24.0, fstop=1.8, focus_fn=lambda u, f: 0.45)

ph = H.build_pov_hand("R")
for f in range(1, S.n24 + 1):
    u = (f - 1) / (S.n24 - 1)
    e = ease_out(u)
    B.key_in_cam(ph["root"], cam, f, (lerp(-0.12, 0.03, e), lerp(-0.06, -0.01, e), -0.33),
                 (1.0, 0.28, lerp(-0.05, -0.15, e)), (0.0, 1.0, 0.6))
H.pov_hand_pose(ph, "swipe", frame=1, amount=1.0)
# white card fluttering top right
card = T.prim("cube", "ShotB_Card", T.toon("ShotB_CardM", "#f4f2fa", rim=False), size=(0.09, 0.002, 0.06),
              outline=0.003)
for f in range(1, S.n24 + 1):
    u = (f - 1) / (S.n24 - 1)
    B.key_in_cam(card, cam, f, (0.42 + 0.05 * u, 0.30 + 0.03 * math.sin(u * 5), -1.2),
                 (math.cos(u * 3), math.sin(u * 3), 0.3), (0.2, 0.3, 1.0))
B.force_key(B.cam_key_dir(cam, (-0.3, 0.8, 0.5)))
finish(cam, mood="sunny")


