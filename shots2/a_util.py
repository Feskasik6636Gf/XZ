# a_util.py - small helpers shared by shots 01-09 (shot agent A). Lib files are untouched.
import math
import bpy
from mathutils import Vector, Matrix
import toonlib as T

FX = None


def fx_dir(name):
    import os
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(os.path.dirname(here), "fx", name)


def f24(t_rel):
    """24-fps frame number for a time (s) relative to the shot start."""
    return 1.0 + t_rel * 24.0


def hard_cut(objs, frame):
    """Make every key at 24-fps `frame` CONSTANT, so values jump at frame+1 (internal cut inside one shot)."""
    for ob in objs:
        for idb in (ob, getattr(ob, "data", None)):
            ad = getattr(idb, "animation_data", None) if idb is not None else None
            if not ad or not ad.action:
                continue
            for fc in _fcurves(ad.action):
                for kp in fc.keyframe_points:
                    if abs(kp.co.x - frame) < 0.01:
                        kp.interpolation = "CONSTANT"


def _fcurves(action):
    try:
        return list(action.fcurves)
    except Exception:
        out = []
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    out += list(bag.fcurves)
        return out


def gold_wraps(d):
    """Recolour the strongman's wrist wraps gold (ref)."""
    gold = bpy.data.materials.get("Rival_WrapGold") or T.toon("Rival_WrapGold", "#e8b425", rim=True, hi=True,
                                                             shade=T.lin("#b98a5a"))
    for o in d.get("wraps", []):
        for sl in o.material_slots:
            if sl.material and sl.material.name.startswith("Rival_Wrap") and sl.material != gold:
                sl.material = gold


def shift_building(dx=0.0, dy=0.0, trees=True):
    """Move sky.py's building (and its tree groups) sideways so it reads from a camera clear of the stands."""
    b = bpy.data.objects.get("Sky_Building")
    if b:
        b.location.x += dx
        b.location.y += dy
    if trees:
        for o in bpy.data.objects:
            if o.name.startswith("Sky_Tree") and o.parent is None:
                o.location.x += dx
                o.location.y += dy


def flat_box(name, loc, size, color, rot_z=0.0, outline=0.02):
    """Simple toon box (walls, blocks)."""
    m = T.toon(name + "_M", color, rim=False, paint=True)
    return T.prim("cube", name, m, loc=loc, size=(size[0] / 2, size[1] / 2, size[2] / 2), rot=(0, 0, rot_z),
                  outline=outline)


def field_line(name, p0, p1, width=0.12, z=0.012):
    """White painted line on the grass from p0 to p1 (x, y)."""
    a, b = Vector((p0[0], p0[1], z)), Vector((p1[0], p1[1], z))
    d = b - a
    bpy.ops.mesh.primitive_plane_add(size=1)
    o = bpy.context.active_object
    o.name = name
    o.scale = (d.length, width, 1)
    o.location = (a + b) / 2
    o.rotation_euler = (0, 0, math.atan2(d.y, d.x))
    m = bpy.data.materials.new(name + "_M")
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    nt.nodes.remove(bs)
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs[0].default_value = (0.86, 0.9, 0.86, 1)
    nt.links.new(em.outputs[0], nt.nodes["Material Output"].inputs[0])
    o.data.materials.append(m)
    o.visible_shadow = False
    return o


def detach_plates(bar_root, side="L"):
    """Unparent the plates of one barbell end (keeping world position) and re-centre their origins.
    Returns the plate objects (so they can fly off on impact)."""
    bpy.context.view_layer.update()
    out = []
    for o in list(bar_root.children):
        if "_Plate." + side in o.name or "_Clamp." + side in o.name or "_Lever." + side in o.name:
            mw = o.matrix_world.copy()
            o.parent = None
            o.matrix_world = mw
            c = sum((Vector(v.co) for v in o.data.vertices), Vector()) / max(1, len(o.data.vertices))
            o.data = o.data.copy()
            o.data.transform(Matrix.Translation(-c))
            o.matrix_world = mw @ Matrix.Translation(c)
            out.append(o)
    return out


def copy_detached(objs):
    """World-space, unparented, re-centred copies of objs (current frame), for pieces that break away."""
    bpy.context.view_layer.update()
    out = []
    for o in objs:
        mw = o.matrix_world.copy()
        c = o.copy()
        c.data = o.data.copy()
        c.animation_data_clear()
        for col in o.users_collection:
            col.objects.link(c)
        c.parent = None
        c.matrix_world = mw
        ctr = sum((Vector(v.co) for v in c.data.vertices), Vector()) / max(1, len(c.data.vertices))
        c.data.transform(Matrix.Translation(-ctr))
        c.matrix_world = mw @ Matrix.Translation(ctr)
        c.name = o.name + "_Fly"
        out.append(c)
    return out


def key_vis(objs, frame, visible):
    for o in objs:
        o.hide_render = not visible
        o.hide_viewport = not visible
        o.keyframe_insert("hide_render", frame=frame)
        o.keyframe_insert("hide_viewport", frame=frame)
