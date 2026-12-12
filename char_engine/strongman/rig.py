"""Builds the strongman in Blender (bpy) from build/parts.npz:
meshes + toon materials + outlines + armature with skin weights + face decals.

    from strongman import rig
    ch = rig.build()           # returns Character
    ch.pose(1, poses.POSES["stand"]); ch.face(1, poses.EMOTIONS["grin"])
"""
import os
import json
import math
import numpy as np
import bpy
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree

from . import shade
from .shade import X, PAL, LINE, DETAIL, layered, toon, flat, outline_mat, attr, mix, rgb, new_mat, finish
from . import face as facemod

HERE = os.path.dirname(os.path.abspath(__file__))
NPZ = os.path.join(HERE, "build", "parts.npz")

# head transform used by gen.py (model -> final)
HEAD_DZ, HEAD_DY = -0.12, -0.038
HEAD_PIVOT = (0.0, -0.04 + HEAD_DY, 1.625 + HEAD_DZ)
HEAD_SCALE = 1.15


def head_xf(p):
    x, y, z = p
    y += HEAD_DY; z += HEAD_DZ
    return tuple(HEAD_PIVOT[i] + (c - HEAD_PIVOT[i]) * HEAD_SCALE for i, c in enumerate((x, y, z)))


# outline thickness per part (metres)
OUT_W = {"body": 0.0085, "head": 0.0028, "beard": 0.0030, "hair": 0.0034, "shorts": 0.0075,
         "belt": 0.0060, "buckle": 0.0016, "tape": 0.0032, "shoes": 0.0065}
SMOOTH = {"belt": 4, "shoes": 4, "head": 8, "beard": 6, "hair": 2}
HEAD_PARTS = {"head", "beard", "hair"}


def _gt(name, v):
    return lambda nt: attr(nt, name).gt(v)


def _band(name, w):
    return lambda nt: attr(nt, name).abs().lt(w)


def _both(a, b):
    return lambda nt: a(nt) * b(nt)


def materials(chin=None):
    M = {}
    M["body"] = layered("SM_Body", "skin", [
        (_gt("chalk", 0.0), "chalk_light"),
        (_gt("chalk", 0.2), "chalk"),
        (_gt("sock", 0.0), "sock"),
        (_gt("tank", 0.0), "tank"),
        (_both(_gt("tank", 0.0), _gt("stripe", 0.5)), "white"),
    ], threshold=0.12, lines=[_both(_band("tank", 0.0024), _gt("tank", -0.03))],
        shadow=shade.blob_shadow(chin) if chin else None)
    M["head"] = toon("SM_Head", "skin_face", 0.12)
    M["beard"] = layered("SM_Beard", "beard", [(lambda nt: attr(nt, "btop").lt(0.011), "beard_top")], threshold=0.25)
    M["hair"] = toon("SM_Hair", "hair", 0.30)
    M["shorts"] = layered("SM_Shorts", "shorts", [
        (lambda nt: attr(nt, "hem").lt(0.009), "white"),
        (_both(lambda nt: attr(nt, "side").lt(0.005), _gt("x", 0.13)), "white"),
    ], threshold=0.12, lines=[lambda nt: attr(nt, "hem").lt(0.0115) * attr(nt, "hem").gt(0.009)])
    M["belt"] = layered("SM_Belt", "belt", [
        (lambda nt: ((attr(nt, "bz").abs() - 0.044).abs()).lt(0.0012), "belt_stitch")], threshold=0.12)
    M["buckle"] = toon("SM_Buckle", "buckle")
    M["tape"] = layered("SM_Tape", "tape", [
        (lambda nt: (((attr(nt, "s") + 0.1) * 90.0).fract() - 0.5).abs().lt(0.07), "tape_line")])

    def shoe_stripe(nt):
        z = attr(nt, "z"); y = attr(nt, "y")
        return ((z - (y * 0.55 + 0.075)).abs().lt(0.011)) * attr(nt, "x").gt(0.165)
    M["shoes"] = layered("SM_Shoes", "sock", [(shoe_stripe, "stripe_blue"),
                                              (lambda nt: attr(nt, "z").lt(0.03), "sole")])
    M["line"] = flat("SM_Line", LINE)
    M["detail"] = flat("SM_Detail", DETAIL)
    M["outline"] = outline_mat()
    M["eye"] = facemod.eye_material()
    M["brow"] = facemod.brow_material()
    M["mouth"] = facemod.mouth_material()
    return M


def add_outline(ob, w, mat):
    ob.data.materials.append(mat)
    mod = ob.modifiers.new("Outline", "SOLIDIFY")
    mod.thickness = w
    mod.offset = 1.0
    mod.use_flip_normals = True
    mod.use_rim = False
    mod.material_offset = len(ob.data.materials) - 1
    return mod


def mesh_from(name, v, f, attrs):
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.ravel())
    me.loops.add(f.size)
    me.loops.foreach_set("vertex_index", f.ravel())
    me.polygons.add(len(f))
    me.polygons.foreach_set("loop_start", np.arange(0, f.size, 3))
    me.polygons.foreach_set("loop_total", np.full(len(f), 3))
    me.update()
    me.validate()
    me.polygons.foreach_set("use_smooth", np.ones(len(f), bool))
    for an, a in attrs.items():
        at = me.attributes.new(an, "FLOAT", "POINT")
        at.data.foreach_set("value", a)
    return me


def stroke(name, pts, width, mat, taper=True, coll=None):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = width
    cu.bevel_resolution = 2
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(pts) - 1)
    n = len(pts)
    for i, (bp, p) in enumerate(zip(sp.bezier_points, pts)):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = "AUTO"
        if taper and n > 2:
            t = i / (n - 1)
            bp.radius = 0.35 + 0.65 * math.sin(math.pi * min(max(t, 0.08), 0.92))
    ob = bpy.data.objects.new(name, cu)
    (coll or bpy.context.scene.collection).objects.link(ob)
    ob.data.materials.append(mat)
    ob.visible_shadow = False
    return ob


class Character:
    def __init__(self):
        self.arm = None
        self.parts = {}
        self.eyes = []
        self.brows = []
        self.mouth = None
        self.rest = {}

    # ------------------------------------------------------------ posing helpers
    def pb(self, name):
        return self.arm.pose.bones[name]

    def key_bones(self, frame, names=None):
        for pb in self.arm.pose.bones:
            if names and pb.name not in names:
                continue
            pb.keyframe_insert("rotation_quaternion", frame=frame)
            if pb.name in ("root", "hips"):
                pb.keyframe_insert("location", frame=frame)

    def reset(self):
        for pb in self.arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = (1, 0, 0, 0)
            pb.location = (0, 0, 0)
        bpy.context.view_layer.update()

    def aim(self, bone, direction, roll_deg=0.0):
        """point a bone (its Y axis) along a world-space direction, keeping the
        twist that comes from the parent (minimal rotation)."""
        pb = self.pb(bone)
        bpy.context.view_layer.update()
        mw = self.arm.matrix_world
        cur = (mw.to_3x3() @ pb.matrix.to_3x3()).normalized()
        cur_y = (cur @ Vector((0, 1, 0))).normalized()
        d = Vector(direction).normalized()
        q = cur_y.rotation_difference(d)
        if roll_deg:
            q = Quaternion(d, math.radians(roll_deg)) @ q
        new_world = q.to_matrix() @ cur
        m_arm = mw.to_3x3().inverted() @ new_world
        mat = m_arm.to_4x4()
        mat.translation = pb.matrix.translation
        pb.matrix = mat
        bpy.context.view_layer.update()

    def rot(self, bone, euler_deg, mode="XYZ"):
        """local rotation of a bone on top of its rest (degrees)"""
        from mathutils import Euler
        pb = self.pb(bone)
        pb.rotation_quaternion = Euler([math.radians(a) for a in euler_deg], mode).to_quaternion()
        bpy.context.view_layer.update()

    def world_rot(self, bone, axis, deg):
        """rotate a bone about a world axis (degrees) through its head"""
        pb = self.pb(bone)
        bpy.context.view_layer.update()
        mw = self.arm.matrix_world
        cur = mw.to_3x3() @ pb.matrix.to_3x3()
        q = Quaternion(Vector(axis).normalized(), math.radians(deg))
        new_world = q.to_matrix() @ cur
        m_arm = mw.to_3x3().inverted() @ new_world
        mat = m_arm.to_4x4()
        mat.translation = pb.matrix.translation
        pb.matrix = mat
        bpy.context.view_layer.update()

    def head_world(self, bone):
        bpy.context.view_layer.update()
        return self.arm.matrix_world @ self.pb(bone).head

    def tail_world(self, bone):
        bpy.context.view_layer.update()
        return self.arm.matrix_world @ self.pb(bone).tail

    def two_bone(self, upper, lower, target, pole):
        """analytic 2-bone IK: aims upper/lower so the chain end reaches target"""
        a = self.head_world(upper)
        l1 = (self.rest[upper][1] - self.rest[upper][0]).length
        l2 = (self.rest[lower][1] - self.rest[lower][0]).length
        t = Vector(target)
        d = t - a
        dist = min(max(d.length, 1e-4), (l1 + l2) * 0.9995)
        dn = d.normalized()
        cosA = (l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist)
        A = math.acos(max(-1, min(1, cosA)))
        pv = Vector(pole) - a
        side = (pv - dn * pv.dot(dn))
        if side.length < 1e-6:
            side = dn.orthogonal()
        side.normalize()
        mid = a + (dn * math.cos(A) + side * math.sin(A)) * l1
        self.aim(upper, mid - a)
        self.aim(lower, t - self.head_world(lower))


def build(npz=NPZ, with_details=True):
    scene = bpy.context.scene
    data = np.load(npz)
    bones = json.loads(bytes(data["__bones"]).decode())
    chin = bpy.data.objects.new("SM_ChinShadow", None)
    scene.collection.objects.link(chin)
    chin.location = (0.0, -0.03, 1.475)
    chin.scale = (0.105, 0.12, 0.045)
    M = materials(None)
    ch = Character()
    ch.chin = chin
    ch.materials = M

    # ---------------- armature
    ad = bpy.data.armatures.new("StrongmanRig")
    arm = bpy.data.objects.new("Strongman", ad)
    scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for name, (h, t, parent) in bones.items():
        eb = ad.edit_bones.new(name)
        eb.head = h; eb.tail = t
        eb.roll = 0.0
    for name, (h, t, parent) in bones.items():
        if parent:
            ad.edit_bones[name].parent = ad.edit_bones[parent]
            ad.edit_bones[name].use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    ch.arm = arm
    ch.rest = {n: (Vector(h), Vector(t)) for n, (h, t, p) in bones.items()}
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
    arm.hide_render = True

    # ---------------- meshes
    names = sorted({k.split("__")[0] for k in data.files if not k.startswith("__")})
    for name in names:
        v = data[name + "__v"]; f = data[name + "__f"]
        attrs = {k.split("__a__")[1]: data[k] for k in data.files
                 if k.startswith(name + "__a__") and not k.split("__a__")[1].startswith("w_")}
        me = mesh_from(name, v, f, attrs)
        ob = bpy.data.objects.new("SM_" + name, me)
        scene.collection.objects.link(ob)
        me.materials.append(M[name])
        if name == "body":
            for k in data.files:
                if k.startswith("body__a__w_"):
                    bn = k.split("__a__w_")[1]
                    w = data[k]
                    vg = ob.vertex_groups.new(name=bn)
                    idx = np.nonzero(w > 0.002)[0]
                    for i in idx:
                        vg.add([int(i)], float(w[i]), "REPLACE")
        ch.parts[name] = ob

    body = ch.parts["body"]
    # weights for clothes etc.: copy from the body surface
    for name in ("shorts", "belt", "tape", "shoes", "buckle"):
        ob = ch.parts[name]
        for g in body.vertex_groups:
            ob.vertex_groups.new(name=g.name)
        dt = ob.modifiers.new("dt", "DATA_TRANSFER")
        dt.object = body
        dt.use_vert_data = True
        dt.data_types_verts = {"VGROUP_WEIGHTS"}
        dt.vert_mapping = "POLYINTERP_NEAREST"
        dt.layers_vgroup_select_src = "ALL"
        dt.layers_vgroup_select_dst = "NAME"
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier="dt")

    # ---------------- face patches + detail strokes (before skinning: rest pose)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    bvh_head = BVHTree.FromObject(ch.parts["head"], dg)
    bvh_beard = BVHTree.FromObject(ch.parts["beard"], dg)

    def to_world(mx, mz):
        p = head_xf((mx, 0.0, mz))
        return p[0], p[2]

    S = HEAD_SCALE
    for sx, sd in ((1, "L"), (-1, "R")):
        e = facemod.make_patch(f"SM_eye.{sd}", (sx * 0.036, 1.8035), (0.024, 0.016), sx, bvh_head, to_world,
                               M["eye"], facemod.EYE_DEFAULT, res=(80, 54), offset=0.0012)
        b = facemod.make_patch(f"SM_brow.{sd}", (sx * 0.040, 1.8195), (0.034, 0.016), sx, bvh_head, to_world,
                               M["brow"], facemod.BROW_DEFAULT, res=(70, 34), offset=0.0018)
        ch.eyes.append(e); ch.brows.append(b)
    # mouth patch sits on the beard (fallback to head where there is no beard)
    ch.mouth = facemod.make_patch("SM_mouth", (0.0, 1.716), (0.062, 0.048), 1, bvh_beard, to_world,
                                  M["mouth"], facemod.MOUTH_DEFAULT, res=(110, 84), offset=0.0012)

    details = []
    if with_details:
        details += face_strokes(M)
        details += body_strokes(M, body)

    # ---------------- outlines, smoothing, skinning
    for name, ob in ch.parts.items():
        if name in SMOOTH:
            sm = ob.modifiers.new("Smooth", "SMOOTH")
            sm.factor = 0.5
            sm.iterations = SMOOTH[name]
        if name in HEAD_PARTS:
            continue
        mod = ob.modifiers.new("Armature", "ARMATURE")
        mod.object = arm
        ob.parent = arm          # follow the armature object when it is moved/turned
    for name, ob in ch.parts.items():
        add_outline(ob, OUT_W.get(name, 0.004), M["outline"])

    # rigid head: parent to the head bone
    head_objs = [chin] + [ch.parts[n] for n in HEAD_PARTS] + ch.eyes + ch.brows + [ch.mouth] + \
        [d for d in details if d.get("sm_head")]
    for ob in head_objs:
        bone_parent(ob, arm, "head")
    for d in details:
        if d.get("sm_skinned"):
            m = d.modifiers.new("Armature", "ARMATURE")
            m.object = arm
            d.parent = arm
    ch.details = details
    ch.reset()
    return ch


def bone_parent(ob, arm, bone):
    mw = ob.matrix_world.copy()
    ob.parent = arm
    ob.parent_type = "BONE"
    ob.parent_bone = bone
    bpy.context.view_layer.update()
    ob.matrix_world = mw


def face_strokes(M):
    """wrinkles / lines drawn on the face (model coords -> head space)"""
    out = []

    def st(name, pts, w, mat="line", taper=True):
        ob = stroke(name, [head_xf(p) for p in pts], w * HEAD_SCALE, M[mat], taper)
        ob["sm_head"] = 1
        out.append(ob)

    for sx in (-1, 1):
        st("crow1", [(sx * 0.066, -0.087, 1.806), (sx * 0.074, -0.081, 1.809), (sx * 0.079, -0.076, 1.811)], 0.0005, "detail")
        st("crow2", [(sx * 0.066, -0.088, 1.800), (sx * 0.075, -0.082, 1.799), (sx * 0.08, -0.077, 1.797)], 0.0005, "detail")
        st("bag", [(sx * 0.026, -0.1005, 1.789), (sx * 0.040, -0.0995, 1.786), (sx * 0.054, -0.094, 1.790)], 0.0005, "detail")
        st("earc", [(sx * 0.111, -0.002, 1.812), (sx * 0.114, 0.012, 1.804), (sx * 0.114, 0.016, 1.79),
                    (sx * 0.111, 0.006, 1.778)], 0.0009)
        st("nostril", [(sx * 0.005, -0.1305, 1.765), (sx * 0.012, -0.1265, 1.7625)], 0.0008, "line", False)
        st("forehead", [(sx * 0.004, -0.106, 1.846), (sx * 0.028, -0.108, 1.850), (sx * 0.05, -0.105, 1.848)], 0.0004, "detail")
    st("noseside", [(0.007, -0.111, 1.83), (0.009, -0.118, 1.81), (0.011, -0.125, 1.79), (0.014, -0.129, 1.772)], 0.0008)
    return out


def body_strokes(M, body):
    """muscle lines snapped on the rest body; skinned by copying the body weights"""
    dg = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(body, dg)
    out = []

    def bl(name, xz, width, back=False):
        pts = []
        for x, z in xz:
            o, dv = ((x, 1.0, z), (0, -1, 0)) if back else ((x, -1.0, z), (0, 1, 0))
            hit = bvh.ray_cast(Vector(o), Vector(dv))
            if hit[0] is None:
                continue
            pts.append(tuple(hit[0] + hit[1] * 0.0015))
        if len(pts) >= 2:
            ob = stroke(name, pts, width, M["detail"])
            out.append(ob)

    for sx in (-1, 1):
        bl("clav", [(sx * 0.045, 1.335), (sx * 0.10, 1.345), (sx * 0.15, 1.36)], 0.0013)
        bl("necktend", [(sx * 0.035, 1.47), (sx * 0.05, 1.41), (sx * 0.06, 1.355)], 0.0012)
        bl("pecline", [(sx * 0.02, 1.30), (sx * 0.012, 1.275)], 0.0011)
        bl("knee", [(sx * 0.10, 0.50), (sx * 0.125, 0.485), (sx * 0.15, 0.50)], 0.0012)
        bl("delt", [(sx * 0.225, 1.30), (sx * 0.255, 1.25), (sx * 0.28, 1.21)], 0.0011)
        bl("bicep", [(sx * 0.298, 1.20), (sx * 0.31, 1.14), (sx * 0.313, 1.09)], 0.0010)
        bl("forearm", [(sx * 0.335, 1.00), (sx * 0.339, 0.94), (sx * 0.343, 0.89)], 0.0009)
        bl("quad", [(sx * 0.07, 0.58), (sx * 0.085, 0.53), (sx * 0.10, 0.50)], 0.0010)
        bl("calf", [(sx * 0.11, 0.40), (sx * 0.12, 0.33), (sx * 0.125, 0.27)], 0.0011, back=True)
        bl("shoulderblade", [(sx * 0.12, 1.30), (sx * 0.15, 1.22), (sx * 0.14, 1.15)], 0.0010, back=True)
        bl("shin", [(sx * 0.112, 0.40), (sx * 0.115, 0.30), (sx * 0.118, 0.24)], 0.0009)
    # convert to meshes and copy skin weights from the body
    res = []
    for ob in out:
        bpy.context.view_layer.objects.active = ob
        for o in bpy.context.selected_objects:
            o.select_set(False)
        ob.select_set(True)
        bpy.ops.object.convert(target="MESH")
        mo = bpy.context.view_layer.objects.active
        for g in body.vertex_groups:
            mo.vertex_groups.new(name=g.name)
        dt = mo.modifiers.new("dt", "DATA_TRANSFER")
        dt.object = body
        dt.use_vert_data = True
        dt.data_types_verts = {"VGROUP_WEIGHTS"}
        dt.vert_mapping = "NEAREST"
        dt.layers_vgroup_select_src = "ALL"
        dt.layers_vgroup_select_dst = "NAME"
        bpy.ops.object.modifier_apply(modifier="dt")
        mo["sm_skinned"] = 1
        res.append(mo)
    return res


def skin_details(ch):
    for d in ch.details:
        if d.get("sm_skinned"):
            d.parent = None
            m = d.modifiers.new("Armature", "ARMATURE")
            m.object = ch.arm


def _apply_face(ch, emo, frame=None):
    from . import face as F
    e = dict(F.EYE_DEFAULT); e.update({k: v for k, v in emo.get("eye", {}).items() if k not in ("L", "R")})
    b = dict(F.BROW_DEFAULT); b.update({k: v for k, v in emo.get("brow", {}).items() if k not in ("L", "R")})
    m = dict(F.MOUTH_DEFAULT); m.update(emo.get("mouth", {}))
    for ob, base, key in [(o, e, "eye") for o in ch.eyes] + [(o, b, "brow") for o in ch.brows] + [(ch.mouth, m, "mouth")]:
        vals = dict(base)
        if key != "mouth":
            sd = ob.name.split(".")[-1]
            vals.update(emo.get(key, {}).get(sd, {}))
        for k, v in vals.items():
            ob[k] = float(v)
            if frame is not None:
                ob.keyframe_insert(f'["{k}"]', frame=frame)
    if frame is not None:
        for ob in ch.eyes + ch.brows + [ch.mouth]:
            if ob.animation_data and ob.animation_data.action:
                _constant(ob)


def _constant(ob):
    pass


Character.face = lambda self, emo, frame=None: _apply_face(self, emo, frame)
