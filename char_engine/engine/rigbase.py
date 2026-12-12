"""Builds the blond character in Blender (bpy) from build/parts.npz:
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
HEAD_DZ, HEAD_DY = -0.040, 0.0
HEAD_PIVOT = (0.0, -0.04 + HEAD_DY, 1.625 + HEAD_DZ)
HEAD_SCALE = 0.92


def head_xf(p):
    x, y, z = p
    y += HEAD_DY; z += HEAD_DZ
    return tuple(HEAD_PIVOT[i] + (c - HEAD_PIVOT[i]) * HEAD_SCALE for i, c in enumerate((x, y, z)))


# outline thickness per part (metres)
OUT_W = {"body": 0.0045, "head": 0.0026, "hair": 0.0040, "tank": 0.0045,
         "pants": 0.0050, "shoes": 0.0040}
SMOOTH = {"shoes": 4, "pants": 2}
HEAD_PARTS = {"head", "hair"}
CLOTHES = ("tank", "pants", "shoes")


def _gt(name, v):
    return lambda nt: attr(nt, name).gt(v)


def _band(name, w):
    return lambda nt: attr(nt, name).abs().lt(w)


def _both(a, b):
    return lambda nt: a(nt) * b(nt)


def materials(chin=None):
    M = {}
    M["body"] = toon("WM_Body", "skin", 0.10)
    M["head"] = toon("WM_Head", "skin_face", 0.10)
    M["hair"] = layered("WM_Hair", "hair", [(lambda nt: attr(nt, "tie").lt(0.0), "tie")], threshold=0.10,
                        lines=[lambda nt: attr(nt, "part").lt(0.0015),
                               lambda nt: attr(nt, "comb").lt(0.035) * attr(nt, "z").gt(1.70)], line_col="#3a3946")
    M["tank"] = layered("WM_Tank", "tank", [(lambda nt: attr(nt, "trim").lt(0.007), "trim")], threshold=0.10)
    M["pants"] = layered("WM_Pants", "pants", [(lambda nt: attr(nt, "stripe").lt(0.10), "stripe")], threshold=0.10)
    M["shoes"] = layered("WM_Shoes", "shoe", [(lambda nt: attr(nt, "z").lt(0.010), "sole")], threshold=0.10)
    M["line"] = flat("WM_Line", LINE)
    M["detail"] = flat("WM_Detail", DETAIL)
    M["outline"] = outline_mat()
    M["eye"] = facemod.eye_material()
    M["brow"] = facemod.brow_material()
    M["mouth"] = facemod.mouth_material()
    return M


HEM_RIB = 0.972


def add_outline(ob, w, mat):
    ob.data.materials.append(mat)
    mod = ob.modifiers.new("Outline", "SOLIDIFY")
    mod.thickness = w
    mod.offset = 1.0
    mod.use_flip_normals = True
    mod.use_rim = False
    mod.material_offset = len(ob.data.materials) - 1
    if False and "nose" in ob.data.attributes:      # no hull line around the nose seen from the front
        a = ob.data.attributes["nose"]
        n = np.zeros(len(ob.data.vertices), np.float32); a.data.foreach_get("value", n)
        vg = ob.vertex_groups.new(name="ol")
        wts = np.clip((n - 0.003) / 0.008, 0, 1)
        for w in np.unique(np.round(wts, 2)):
            idx = np.nonzero(np.round(wts, 2) == w)[0].tolist()
            vg.add(idx, float(w), "REPLACE")
        mod.vertex_group = "ol"
        mod.thickness_vertex_group = 0.0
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
    chin.location = (0.0, -0.03, 1.545)
    chin.scale = (0.105, 0.12, 0.045)
    M = materials(None)
    ch = Character()
    ch.chin = chin
    ch.materials = M

    # ---------------- armature
    ad = bpy.data.armatures.new("WomanRig")
    arm = bpy.data.objects.new("Woman", ad)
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
        ob = bpy.data.objects.new("WM_" + name, me)
        scene.collection.objects.link(ob)
        me.materials.append(M[name])
        if name == "body" or (name + "__a__w_hips") in data.files:
            for k in data.files:
                if k.startswith(name + "__a__w_"):
                    bn = k.split("__a__w_")[1]
                    w = data[k]
                    vg = ob.vertex_groups.new(name=bn)
                    idx = np.nonzero(w > 0.002)[0]
                    for i in idx:
                        vg.add([int(i)], float(w[i]), "REPLACE")
        ch.parts[name] = ob

    body = ch.parts["body"]
    # weights for clothes etc.: copy from the body surface
    for name in CLOTHES:
        ob = ch.parts[name]
        if ob.vertex_groups:
            continue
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

    def to_world(mx, mz):
        p = head_xf((mx, 0.0, mz))
        return p[0], p[2]

    S = HEAD_SCALE
    ch.blush = []
    for sx, sd in ((1, "L"), (-1, "R")):
        e = facemod.make_patch(f"WM_eye.{sd}", (sx * 0.039, 1.711), (0.030, 0.021), sx, bvh_head, to_world,
                               M["eye"], facemod.EYE_DEFAULT, res=(80, 60), offset=0.0010)
        b = facemod.make_patch(f"WM_brow.{sd}", (sx * 0.040, 1.746), (0.038, 0.016), sx, bvh_head, to_world,
                               M["brow"], facemod.BROW_DEFAULT, res=(80, 34), offset=0.0012)
        ch.eyes.append(e); ch.brows.append(b)
    ch.mouth = facemod.make_patch("WM_mouth", (0.0, 1.634), (0.028, 0.024), 1, bvh_head, to_world,
                                  M["mouth"], facemod.MOUTH_DEFAULT, res=(80, 68), offset=0.0010)
    ch.blush = []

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
        ch.blush + [d for d in details if d.get("sm_head")]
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
    return []


def freckle_patch(M, bvh, to_world):
    ob = facemod.make_patch("BL_freckles", (0.0, 1.688), (0.072, 0.020), 1, bvh, to_world, M["freckle"], {},
                            res=(240, 70), offset=0.0008)
    rng = np.random.default_rng(7)
    pts = []
    for sx in (-1, 1):
        n = 0
        while n < 17:
            x = rng.uniform(0.014, 0.062); z = rng.uniform(-0.016, 0.010) - 0.08 * (x - 0.04) ** 2 * 10
            if x < 0.024 and z > -0.004:
                continue
            pts.append((sx * x, z, rng.uniform(0.0011, 0.0017))); n += 1
    pts = np.array(pts)
    me = ob.data
    pu = np.zeros(len(me.vertices), np.float32); pv = np.zeros_like(pu)
    me.attributes["pu"].data.foreach_get("value", pu); me.attributes["pv"].data.foreach_get("value", pv)
    d = np.full(len(pu), -1.0, np.float32)
    for x, z, r in pts:
        d = np.maximum(d, r - np.sqrt((pu - x) ** 2 + (pv - z) ** 2))
    a = me.attributes.new("frk", "FLOAT", "POINT")
    a.data.foreach_set("value", d)
    return ob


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
        bl("neck", [(sx * 0.024, 1.545), (sx * 0.018, 1.490), (sx * 0.010, 1.430)], 0.0007)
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
    for ob in getattr(ch, "blush", []):
        ob["blush"] = float(emo.get("blush", 0.0))
        if frame is not None:
            ob.keyframe_insert('["blush"]', frame=frame)
    if frame is not None:
        for ob in ch.eyes + ch.brows + [ch.mouth]:
            if ob.animation_data and ob.animation_data.action:
                _constant(ob)


def _constant(ob):
    pass


Character.face = lambda self, emo, frame=None: _apply_face(self, emo, frame)
