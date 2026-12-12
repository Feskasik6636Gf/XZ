"""Pose and emotion library.

World axes: the character faces -Y, +X is his LEFT, +Z is up.
A pose is a function(ch) that bends bones from the rest pose; an emotion is a
dict of face-decal values plus an optional head tilt (deg) and eye look.
"""
import math
from mathutils import Vector

# ------------------------------------------------------------------ helpers


def _side(sd):
    return 1 if sd == "L" else -1


def fist(ch, sd, amount=1.0):
    ch.rot(f"fingers.{sd}", (-105 * amount, 0, 0))


def open_hand(ch, sd, spread=0.0):
    ch.rot(f"fingers.{sd}", (10 * spread, 0, 0))


def _cs(ch):
    return ch.arm.matrix_world.to_3x3()


def arm(ch, sd, upper, fore, hand=None, shoulder=None):
    """upper/fore/hand: directions in character space written for the LEFT arm; mirrored for R"""
    s = _side(sd)
    m = lambda d: _cs(ch) @ Vector((d[0] * s, d[1], d[2]))
    if shoulder:
        ch.aim(f"shoulder.{sd}", m(shoulder))
    ch.aim(f"upper_arm.{sd}", m(upper))
    ch.aim(f"forearm.{sd}", m(fore))
    ch.aim(f"hand.{sd}", m(hand if hand else fore))


def leg(ch, sd, thigh, shin, foot=None):
    s = _side(sd)
    m = lambda d: _cs(ch) @ Vector((d[0] * s, d[1], d[2]))
    ch.aim(f"thigh.{sd}", m(thigh))
    ch.aim(f"shin.{sd}", m(shin))
    ch.aim(f"foot.{sd}", m(foot if foot else (0.0, -0.92, -0.25)))


def head(ch, yaw=0.0, pitch=0.0, roll=0.0, neck_share=0.4):
    """yaw + = turn to his left; pitch + = look up; roll + = tilt to his left"""
    c = _cs(ch)
    for b, k in (("neck", neck_share), ("head", 1 - neck_share)):
        if yaw:
            ch.world_rot(b, c @ Vector((0, 0, 1)), yaw * k)
        if pitch:
            ch.world_rot(b, c @ Vector((1, 0, 0)), -pitch * k)
        if roll:
            ch.world_rot(b, c @ Vector((0, 1, 0)), -roll * k)


def torso(ch, bend=0.0, twist=0.0, side=0.0):
    """bend + = lean forward; twist + = turn chest to his left"""
    c = _cs(ch)
    for b, k in (("spine", 0.45), ("chest", 0.55)):
        if bend:
            ch.world_rot(b, c @ Vector((1, 0, 0)), bend * k)
        if twist:
            ch.world_rot(b, c @ Vector((0, 0, 1)), twist * k)
        if side:
            ch.world_rot(b, c @ Vector((0, 1, 0)), -side * k)


# ------------------------------------------------------------------ poses
def stand(ch):
    """frame 16: heavy relaxed stance, arms hang away from the body"""
    arm(ch, "L", (0.12, 0.05, -1), (0.06, -0.12, -1))
    arm(ch, "R", (0.12, 0.05, -1), (0.06, -0.12, -1))
    open_hand(ch, "L"); open_hand(ch, "R")


def arms_up(ch):
    """frame 14: both fists up, victory"""
    arm(ch, "L", (0.85, 0.05, 0.45), (0.05, 0.0, 1), (0, 0, 1))
    arm(ch, "R", (0.85, 0.05, 0.45), (0.05, 0.0, 1), (0, 0, 1))
    fist(ch, "L"); fist(ch, "R")


def arms_wide(ch):
    """frames 02/09: arms spread wide, palms up"""
    arm(ch, "L", (1, -0.15, 0.1), (0.9, -0.35, 0.35))
    arm(ch, "R", (1, -0.15, 0.1), (0.9, -0.35, 0.35))
    open_hand(ch, "L", 1); open_hand(ch, "R", 1)


def chalk_clap(ch):
    """frame 17: arms forward, rubbing chalk between the hands"""
    arm(ch, "L", (0.25, -0.9, -0.35), (-0.55, -0.85, 0.05), (-0.6, -0.8, 0.0))
    arm(ch, "R", (0.25, -0.9, -0.35), (-0.45, -0.88, 0.12), (-0.5, -0.85, 0.1))
    open_hand(ch, "L"); open_hand(ch, "R")


def fist_pump(ch):
    """frame 18: one fist up near the face"""
    arm(ch, "R", (0.25, -0.35, -0.9), (-0.25, -0.55, 0.8), (-0.1, -0.3, 1))
    fist(ch, "R")
    arm(ch, "L", (0.12, 0.05, -1), (0.06, -0.12, -1))


def flex(ch):
    """double biceps"""
    arm(ch, "L", (1, 0.05, 0.05), (0.1, -0.15, 1), (0, -0.2, 1))
    arm(ch, "R", (1, 0.05, 0.05), (0.1, -0.15, 1), (0, -0.2, 1))
    fist(ch, "L"); fist(ch, "R")


def point(ch):
    arm(ch, "R", (0.2, -0.95, -0.1), (0.1, -1, 0.05))
    ch.rot("fingers.R", (-20, 0, 0))
    arm(ch, "L", (0.12, 0.05, -1), (0.06, -0.12, -1))


def hands_on_hips(ch):
    arm(ch, "L", (0.75, 0.25, -0.6), (-0.55, -0.05, -0.8), (-0.4, -0.1, -0.9))
    arm(ch, "R", (0.75, 0.25, -0.6), (-0.55, -0.05, -0.8), (-0.4, -0.1, -0.9))
    fist(ch, "L", 0.6); fist(ch, "R", 0.6)


def ready_bend(ch):
    """frames 06/07: bent over, gripping something low"""
    torso(ch, bend=55)
    head(ch, pitch=25)
    leg(ch, "L", (0.05, -0.55, -0.83), (0.02, 0.35, -0.94))
    leg(ch, "R", (0.05, -0.55, -0.83), (0.02, 0.35, -0.94))
    ch.pb("hips").location = (0, 0, -0.18)
    arm(ch, "L", (0.1, -0.5, -0.85), (0.05, -0.2, -1))
    arm(ch, "R", (0.1, -0.5, -0.85), (0.05, -0.2, -1))
    fist(ch, "L"); fist(ch, "R")


def hold_front(ch):
    """frame 01: carrying a weight plate in front of the chest"""
    torso(ch, bend=-8)
    arm(ch, "L", (0.2, -0.85, -0.45), (-0.25, -0.75, 0.6))
    arm(ch, "R", (0.2, -0.85, -0.45), (-0.25, -0.75, 0.6))
    fist(ch, "L"); fist(ch, "R")


POSES = {"stand": stand, "arms_up": arms_up, "arms_wide": arms_wide, "chalk_clap": chalk_clap,
         "fist_pump": fist_pump, "flex": flex, "point": point, "hands_on_hips": hands_on_hips,
         "ready_bend": ready_bend, "hold_front": hold_front}

# ------------------------------------------------------------------ emotions
# eye/brow values are applied to both sides; "L"/"R" sub-dicts override one side
EMOTIONS = {
    "neutral": dict(eye=dict(open=0.85), brow=dict(), mouth=dict()),
    "serious": dict(eye=dict(open=0.75, tilt=0.35, squint=0.25), brow=dict(raise_=-0.4, tilt=0.6),
                    mouth=dict(width=0.8, smile=-0.2)),
    "grin": dict(eye=dict(open=0.8, squint=0.35), brow=dict(raise_=0.3, arch=0.4),
                 mouth=dict(open=0.75, width=1.05, smile=0.55, teeth_up=1.0, tongue=1.0)),
    "smile_teeth": dict(eye=dict(open=0.8, squint=0.3), brow=dict(raise_=0.2, arch=0.3),
                        mouth=dict(open=0.35, width=1.0, smile=0.7, teeth_up=1.0, teeth_low=0.6)),
    "laugh": dict(eye=dict(open=0.55, squint=0.45), brow=dict(raise_=0.6, arch=0.5),
                  mouth=dict(open=1.0, width=0.85, smile=0.35, teeth_up=0.8, tongue=1.0), head=dict(pitch=18)),
    "content": dict(eye=dict(open=0.0, smile=-0.4), brow=dict(raise_=0.2, arch=0.3),
                    mouth=dict(width=0.6, smile=0.15)),
    "effort": dict(eye=dict(open=0.0, smile=0.4, squint=0.6), brow=dict(raise_=-0.6, tilt=0.9),
                   mouth=dict(open=0.25, width=1.05, smile=0.1, teeth_up=1.0, teeth_low=1.0)),
    "surprised": dict(eye=dict(open=1.0, iris=0.8), brow=dict(raise_=1.0, arch=0.8),
                      mouth=dict(open=0.6, width=0.45, round=1.0)),
    "angry": dict(eye=dict(open=0.7, tilt=0.9, squint=0.3), brow=dict(raise_=-0.8, tilt=1.2, thick=1.15),
                  mouth=dict(open=0.3, width=0.9, smile=-0.5, teeth_up=1.0, teeth_low=1.0)),
    "sad": dict(eye=dict(open=0.65, tilt=-0.8), brow=dict(raise_=0.2, tilt=-1.0),
                mouth=dict(width=0.65, smile=-0.6), head=dict(pitch=-10)),
    "smug": dict(eye=dict(open=0.55, squint=0.2, look_x=0.6), brow=dict(raise_=0.1, L=dict(raise_=0.7)),
                 mouth=dict(open=0.1, width=0.8, smile=0.6, shift=0.4, teeth_up=0.6)),
}

# visemes for lip sync (mouth values only)
VISEMES = {
    "rest": dict(open=0.0, width=0.9, smile=0.05),
    "MBP": dict(open=0.0, width=0.8, smile=-0.05),
    "small": dict(open=0.22, width=0.8, teeth_up=0.8),
    "E": dict(open=0.35, width=1.05, smile=0.25, teeth_up=1.0, teeth_low=0.5),
    "A": dict(open=0.75, width=0.95, teeth_up=0.8, tongue=1.0),
    "O": dict(open=0.6, width=0.5, round=1.0, teeth_up=0.3),
    "U": dict(open=0.25, width=0.4, round=1.0),
    "FV": dict(open=0.15, width=0.9, teeth_up=1.0),
}
