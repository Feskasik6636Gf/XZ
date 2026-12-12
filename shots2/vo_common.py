# vo_common.py - shared bedroom builder for the VO shots (s01-s09, s16, s17).
from common import *
import home as HM
import hero as H

INTERIOR_LIGHT = dict(sun_dir=(0.85, -0.25, 0.48), energy=4.2)
INTERIOR_COMP = dict(haze=0.0, glow=0.12, rays=0.0, bloom=0.12, vignette=0.16, warm=0.25, contrast=3.0)


def bedroom(expr="neutral", reach=0.0, blanket=True, phone=True, glass=True, ring=None, arm_out=False):
    room = HM.build_bedroom()
    h = H.build_hero(location=(0, 0, 0))
    HM.lay_hero(h, room)
    H.set_expression(h, expr, frame=1)
    HM.arm_on_sheet(h, "L", reach, frame=1)
    HM.arm_on_sheet(h, "R", 0.0, frame=1)
    out = dict(room=room, hero=h)
    if blanket:
        skip = ("upper_arm.L", "forearm.L") if arm_out else ()
        out["blanket"] = HM.build_blanket(room, top=0.26, hero=h, skip=skip, x_max=0.42 if arm_out else None)
    st = room["stand_top"]
    if phone:
        out["phone"] = HM.build_phone((st.x - 0.10, st.y - 0.10, st.z + 0.001), (0, 0, math.radians(-20)))
        if ring:
            HM.ring_phone(out["phone"], ring[0], ring[1])
    if glass:
        out["glass"] = HM.build_glass((st.x + 0.06, st.y - 0.12, st.z), fill=0.5)
    return out


def head_pos(h):
    bpy.context.view_layer.update()
    rig = h["rig"]
    return rig.matrix_world @ rig.pose.bones["head"].head


def hand_pos(h, side="L"):
    bpy.context.view_layer.update()
    rig = h["rig"]
    return rig.matrix_world @ rig.pose.bones["hand." + side].tail


def bone_pos(h, name, tail=False):
    bpy.context.view_layer.update()
    rig = h["rig"]
    pb = rig.pose.bones[name]
    return rig.matrix_world @ (pb.tail if tail else pb.head)


def finish_in(cam, comp=None, before_render=None):
    c = dict(INTERIOR_COMP)
    c.update(comp or {})
    finish(cam, mood=None, comp=c, light_kw=INTERIOR_LIGHT, sun_object=None, before_render=before_render)
