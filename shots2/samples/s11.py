# s11 (18.43-19.03 s): the LED scoreboard on the stone wall, smoke/rubble along the wall, a white crack races across
# the board. Starts soft (end of the shot-10 zoom), focus snaps in, slight push.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import sky as SKY, stadium as ST
import helpers_b as B

S = begin(11)
SKY.build_sky(detail=0.7)
ST.build_stadium(detail=0.0, scoreboard=None, crowd="none")
SKY.build_town(n=40, seed=8, area=(-200.0, -95.0, -90.0, 60.0), avoid=())
WX, WY = -74.0, -19.5          # wall at the open (left) end of the oval, facing +X
crack_pts = [(-2.6, 4.75), (-1.4, 5.35), (0.2, 6.0), (1.6, 6.9), (3.2, 7.9)]
wb = B.wall_board(loc=(WX, WY, 0.0), rot_z=math.pi / 2, wall_w=40.0, wall_h=4.2, board_w=8.0, board_h=3.9,
                  board_x=1.0, crack_pts=crack_pts)
B.key_crack(wb["crack"], 3, S.n24 - 1)
B.rubble(26, WX + 0.9, WX + 2.6, WY - 14, WY + 14, 0.0, size=(0.35, 0.8), seed=2, name="ShotB_RubBase")
B.rubble(14, WX + 0.1, WX + 0.9, WY - 9, WY + 10, 4.3, size=(0.18, 0.32), seed=5, name="ShotB_RubTop")

cam = make_camera()
key_camera(cam,
           lambda u, f: Vector((-56.0, -21.5, 5.6)).lerp(Vector((-57.0, -21.3, 5.6)), ease(u)),
           lambda u, f: Vector((WX, WY + 0.5, 4.3)),
           lambda u, f: 34.0, fstop=2.0,
           focus_fn=lambda u, f: lerp(6.0, 19.0, ease_out(min(1, u / 0.35))))
finish(cam, mood="sunny", comp=dict(haze=0.25, haze_start=30.0))

