# shots2/d_common.py - small shared helpers for shots 37-52 (shot agent D). No lib changes.
# Usage in a shot:  from d_common import *   (after the sys.path line; it pulls in common.*)
from common import *
import sky as SKY, stadium as ST, sets2 as S2, people as P

SPR_COLS = [  # sprinter tracksuit variations (ref 37/38: green, navy, white/red, grey, teal)
    dict(top="#5d7f55", top2="#e6dcc0", bottom="#2c3550"),
    dict(top="#3f4f78", top2="#d9d2bc", bottom="#2a3048"),
    dict(top="#9aa3b5", top2="#e9e4d6", bottom="#2c3040"),
    dict(top="#4f7d78", top2="#e0d8c4", bottom="#262c3a"),
    dict(top="#c9c4b8", top2="#6a7aa0", bottom="#30364a"),
]


def probe(loc, parallax=None):
    """finish(reflections=True) calls sets2.enable_reflections() with the default probe; point it at this shot."""
    orig = getattr(S2.enable_reflections, "_orig", S2.enable_reflections)

    def f(scene=None, **k):
        return orig(scene, probe_loc=loc, parallax=parallax)
    f._orig = orig
    S2.enable_reflections = f


def grass():
    M = ST._mats()
    return ST._ground(M)


def person(kind, loc, rz_deg=0.0, **kw):
    return P.build_person(kind, location=loc, rotation_z=math.radians(rz_deg), **kw)


def key_obj(ob, f, loc=None, rot=None, scale=None):
    """key location / euler rotation (degrees) / uniform scale of an object or a person's root."""
    if isinstance(ob, dict):
        ob = ob["root"]
    if loc is not None:
        ob.location = loc
        ob.keyframe_insert("location", frame=f)
    if rot is not None:
        ob.rotation_mode = "XYZ"
        ob.rotation_euler = [math.radians(a) for a in rot]
        ob.keyframe_insert("rotation_euler", frame=f)
    if scale is not None:
        ob.scale = (scale, scale, scale)
        ob.keyframe_insert("scale", frame=f)


def hide_after(ob, f):
    """visible until 24-fps frame f, hidden from f on."""
    for o in [ob] + list(ob.children_recursive):
        for ff, h in ((1, False), (f - 1, False), (f, True)):
            o.hide_render = h
            o.keyframe_insert("hide_render", frame=max(1, ff))


def show_from(ob, f):
    for o in [ob] + list(ob.children_recursive):
        for ff, h in ((1, True), (f - 1, True), (f, False)):
            o.hide_render = h
            o.keyframe_insert("hide_render", frame=max(1, ff))


def sunset_track_set(board=True, track=(-40.0, 12.0, 6.0, 19.0), lanes=10, seed=7, stadium=False, sky_detail=0.6):
    """sunset sky + far brick building (+ gold board) + grass + a wet straight track with lanes along X."""
    SKY.build_sky(detail=sky_detail, mood="sunset")
    if board:
        S2.add_board_to_far_building(S2.BOARD_ROLES[:4])
    if stadium:
        ST.build_stadium(detail=0.0, variant="overcast", crowd="none", scoreboard=None)
    else:
        grass()
    S2.build_wet_track(track, 0.6, seed=seed, axis="x", lanes=lanes, animate=False, curbs=False)


def blocks_scene(n_spr=8, x=-12.0, y0=9.0, dy=1.1, blonde=4, judge_loc=(-13.0, 19.6, 0.0), building_shift=(-7.0, -10.0)):
    """shots 37/38: sprinters in the set position on the wet track (lanes along X, facing +X), blocks behind
    their feet, the starter (judge, arm up, no flag) in the back, far brick building + gold board behind."""
    sunset_track_set(track=(-40.0, 14.0, y0 - 1.6, y0 + n_spr * dy + 1.0), lanes=n_spr + 2)
    b = bpy.data.objects.get("Sky_Building")
    if b and building_shift:
        b.location.x += building_shift[0]; b.location.y += building_shift[1]
    spr = []
    for i in range(n_spr):
        y = y0 + i * dy
        if i == blonde:
            p = person("sprinter_blonde", (x, y, 0), 90, seed=i)
        else:
            kind = "sprinter_dark" if i % 3 == 1 else "fan" if i % 3 == 2 else "sprinter_dark"
            c = dict(SPR_COLS[i % len(SPR_COLS)])
            c["skin"] = ["#6b4430", "#c99a74", "#8a5a3c", "#e0b48e", "#5a3a2a"][i % 5]
            p = person(kind, (x + 0.05 * math.sin(i), y, 0), 90, seed=i, colors=c,
                       **({"coat": "jacket"} if kind == "fan" else {}))
        P.pose(p, "set", frame=1)
        S2.build_starting_blocks((x - 0.42, y, 0), math.radians(90), ("#2f55c0", "#f2f0ea")[i % 2],
                                 name="Env_SB%d" % i)
        spr.append(p)
    j = person("judge", judge_loc, 165, flag=False)
    P.pose(j, "arm_up", frame=1, side="R")
    return spr, j




def aim_quat(direction, axis=(1, 0, 0)):
    """quaternion turning local `axis` onto world `direction` (props that lie along X, e.g. the javelin)."""
    return Vector(axis).rotation_difference(Vector(direction).normalized())


def key_quat(ob, f, q):
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = q
    ob.keyframe_insert("rotation_quaternion", frame=f)


def rig_scene(n24):
    """shots 49/50 (overcast): blue pull-up rig on the field, TALL WOMAN hanging one-armed from the bar (gentle
    swing), athletes slumped / falling on the mats around it, overcast blue stands behind."""
    SKY.build_sky(detail=0.6, mood="overcast")
    ST.build_stadium(detail=0.0, variant="overcast", scoreboard=None)
    rig = S2.build_pullup_rig((0.0, -6.0, 0), 0.0, width=5.0, height=4.1, bend=0.25)
    tw = person("tall_woman", (0.0, -6.0, 0), 0, seed=1)
    P.pose(tw, "arm_up", frame=1, side="R")
    bpy.context.view_layer.update()
    pb = tw["rig"].pose.bones["hand.R"]
    hand = tw["rig"].matrix_world @ pb.tail
    root = tw["root"]
    off = Vector((0.55 - hand.x, -6.0 - hand.y, 4.0 - hand.z))      # hand on the bar, right of centre
    base = root.location + off
    for f in range(1, n24 + 1, 2):
        s = math.sin(f * 0.35)
        key_obj(tw, f, loc=base + Vector((0, 0.02 * s, 0)), rot=(4.0 * s, 0, 0))
    a = person("fan", (-1.45, -6.6, -0.1), 25, seed=3, sex="m", coat="hoodie",
               colors=dict(top="#f2f2ee", bottom="#2c3040", skin="#8a5a3c"))
    P.pose(a, "set", frame=1)
    key_obj(a, 1, rot=(-62, 0, 25))
    b = person("fan", (-0.35, -6.2, 0.35), -30, seed=5, sex="m", colors=dict(top="#d9d0b8", bottom="#3a4256", skin="#e0b48e"))
    P.pose(b, "stand", frame=1)
    key_obj(b, 1, loc=(-0.35, -6.2, 0.35), rot=(0, 0, -30))
    key_obj(b, max(2, n24 // 2), loc=(-0.45, -6.0, 0.6), rot=(55, 10, -30))
    key_obj(b, n24, loc=(-0.5, -5.9, 0.53), rot=(84, 12, -30))
    c = person("sprinter_dark", (1.95, -6.1, 0.35), -35, seed=6, colors=dict(top="#3f4f78", bottom="#3f4f78", skin="#5a3a2a"))
    P.pose(c, "set", frame=1)
    key_obj(c, 1, rot=(-40, 0, -35))
    return rig, tw


