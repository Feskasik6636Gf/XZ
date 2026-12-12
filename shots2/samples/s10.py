# s10 (17.43-18.43 s): aerial wide of the packed stadium from high in the stands (stands on the left, track curving
# away, stone wall + LED scoreboard at the far end, smash crater on the field); ends on a fast zoom into the board.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import sky as SKY, stadium as ST
import helpers_b as B

S = begin(10)
SKY.build_sky(detail=0.8, town=True)
ST.build_stadium(detail=0.0, variant="aerial", scoreboard=None)
# far-end wall + board (built in the stadium's own layout, at the open left end), then the set is mirrored so the
# stands sit on the left of frame like the reference
wb = B.wall_board(loc=(-76.0, -12.0, 0.0), rot_z=math.pi / 2, wall_w=70.0, wall_h=7.0, wall_d=1.2, board_w=11.0,
                  board_h=5.2, board_x=5.0)
B.rubble(14, -14.0, -2.0, -22.0, -14.0, 0.0, size=(0.5, 1.3), seed=4, name="ShotB_Crater")
SKY.build_town(n=70, seed=5, area=(-330.0, -95.0, -170.0, 150.0), avoid=())
B.mirror_world()
board = Vector((76.0, -7.0, wb["board_z"]))

cam = make_camera()
P0, P1 = Vector((-30.0, 15.0, 13.0)), Vector((-27.0, 14.5, 12.6))
T0, T1 = Vector((50.0, -12.0, 3.5)), Vector((52.0, -10.0, 3.8))
def pos(u, f):
    return P0.lerp(P1, ease(min(1, u / 0.7))) + shake(f, 0.04)
def tgt(u, f):
    t = T0.lerp(T1, ease(min(1, u / 0.7)))
    return t.lerp(board, ease_in((u - 0.68) / 0.32)) if u > 0.68 else t
def lens(u, f):
    return lerp(22.0, 24.0, u / 0.7) if u < 0.7 else lerp(24.0, 85.0, ease_in((u - 0.7) / 0.3))
key_camera(cam, pos, tgt, lens)
finish(cam, mood="sunny", comp=dict(haze=0.3, haze_start=40.0, haze_end=260.0))


