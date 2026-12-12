# rival.py - "Brick", the ORIGINAL rival strongman for the Training Day cartoon (Blender 5.2, EEVEE).
# build_rival(location, rotation_z) -> dict. Does not reset the scene, add lights, camera or world.
# Built in rig space (feet on z=0, facing -Y, character's LEFT = +X, suffix .L), then the root empty is placed.
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix, Quaternion, Euler
import toonlib as T
import rival_geo as G

# ---------------------------------------------------------------- look constants
SKIN = "#d08f5c"
HAIR = "#b0502e"
BEARD = "#94402a"
BLUE = "#2f4fb0"
BLUE_SHADE = T.lin("#c4bfcc")      # #2f4fb0 -> ~#223a85
SHADE_WARM = T.lin("#c2a6ba")      # warm-lavender multiply -> skin shadow ~#975434
OL_BODY = 0.0058                   # inverted-hull thickness (m)
OL_HEAD = 0.0045
OL_SMALL = 0.0025
LINE_W = 0.0036                    # inner muscle line width (m)
INK_SKIN = "#5b3022"
INK_DARK = "#1b1826"

# ---------------------------------------------------------------- skeleton (rig space, metres)
S_L = Vector((0.355, 0.01, 1.752))            # shoulder joint
_ua = Vector((math.sin(math.radians(34)), 0.03, -math.cos(math.radians(34)))).normalized()
E_L = S_L + _ua * 0.41                      # elbow
_fa = Vector((math.sin(math.radians(30)), -0.10, -math.cos(math.radians(30)))).normalized()
W_L = E_L + _fa * 0.35                      # wrist
H_L = Vector((0.15, 0.015, 1.03))          # hip joint
K_L = Vector((0.16, -0.02, 0.57))           # knee
A_L = Vector((0.16, 0.035, 0.115))         # ankle
TOE_L = Vector((0.17, -0.17, 0.035))
HC = Vector((0.0, -0.005, 2.125))            # head centre (head-local origin)
HEAD_SCALE = 1.08
HAND_SCALE = 1.12


def mirror(v):
    return Vector((-v[0], v[1], v[2]))


def _hand_matrix(side=1):
    """canonical hand (fingers -Z, palm normal -X, thumb -Y) -> rig space, left hand; right = mirrored."""
    dH = _fa.copy()
    n = Vector((-1, 0, 0))
    n = (n - dH * n.dot(dH)).normalized()
    X = -n
    Z = -dH
    Y = Z.cross(X)
    M = (Matrix((X, Y, Z)).transposed() @ Matrix.Diagonal((HAND_SCALE,) * 3)).to_4x4()
    M.translation = W_L
    return M


# finger definitions in canonical hand space: name, base, direction, lengths, radii
FINGERS = [
    ("index", (0.002, -0.037, -0.106), (0.0, -0.10, -1.0), (0.050, 0.032, 0.027), 0.0128),
    ("middle", (0.002, -0.0125, -0.110), (0.0, -0.02, -1.0), (0.055, 0.035, 0.028), 0.0132),
    ("ring", (0.002, 0.0125, -0.107), (0.0, 0.05, -1.0), (0.050, 0.033, 0.027), 0.0125),
    ("pinky", (0.002, 0.036, -0.099), (0.0, 0.13, -1.0), (0.041, 0.027, 0.023), 0.0112),
]
THUMB = ("thumb", (-0.012, -0.034, -0.026), (-0.42, -0.58, -0.70), (0.046, 0.035, 0.030), 0.0150)


def _finger_joints(base, d, lens):
    d = np.array(d, dtype=float)
    d /= np.linalg.norm(d)
    J = [np.array(base, dtype=float)]
    for L in lens:
        J.append(J[-1] + d * L)
    return J, d


def _bones():
    """name -> (head, tail, parent, z_align_vec or None, connect, deform)"""
    B = {}
    B["root"] = (Vector((0, 0, 0)), Vector((0, 0.45, 0)), None, None, False, False)
    B["hips"] = (Vector((0, 0.015, 0.98)), Vector((0, 0.01, 1.18)), "root", Vector((0, -1, 0)), False, True)
    B["spine"] = (Vector((0, 0.01, 1.18)), Vector((0, 0.0, 1.42)), "hips", Vector((0, -1, 0)), True, True)
    B["chest"] = (Vector((0, 0.0, 1.42)), Vector((0, 0.015, 1.86)), "spine", Vector((0, -1, 0)), True, True)
    B["neck"] = (Vector((0, 0.015, 1.86)), Vector((0, 0.0, 2.0)), "chest", Vector((0, -1, 0)), True, True)
    B["head"] = (Vector((0, 0.0, 2.0)), Vector((0, 0.0, 2.30)), "neck", Vector((0, -1, 0)), True, True)
    Mh = _hand_matrix()
    for side, sx in (("L", 1), ("R", -1)):
        f = (lambda v: v.copy()) if sx > 0 else mirror
        B["upper_arm." + side] = (f(S_L), f(E_L), "chest", Vector((0, -1, 0)), False, True)
        B["forearm." + side] = (f(E_L), f(W_L), "upper_arm." + side, Vector((0, -1, 0)), True, True)
        palm_n = Mh.to_3x3() @ Vector((-1, 0, 0))
        hand_t = W_L + _fa * 0.10
        B["hand." + side] = (f(W_L), f(hand_t), "forearm." + side, f(palm_n), True, True)
        for (nm, base, d, lens, r) in FINGERS + [THUMB]:
            J, dd = _finger_joints(base, d, lens)
            Jw = [Mh @ Vector(j) for j in J]
            zal = palm_n if nm != "thumb" else (palm_n * 0.55 + (Mh.to_3x3() @ Vector((0, 1, 0))) * 0.85)
            for k in range(3):
                nmk = "%s.%02d.%s" % (nm, k + 1, side)
                par = ("hand." + side) if k == 0 else "%s.%02d.%s" % (nm, k, side)
                B[nmk] = (f(Jw[k]), f(Jw[k + 1]), par, f(zal), k > 0, True)
        B["thigh." + side] = (f(H_L), f(K_L), "hips", Vector((0, -1, 0)), False, True)
        B["shin." + side] = (f(K_L), f(A_L), "thigh." + side, Vector((0, -1, 0)), True, True)
        B["foot." + side] = (f(A_L), f(TOE_L), "shin." + side, Vector((0, 0, 1)), True, True)
    return B


BODY_BONES = ["hips", "spine", "chest", "neck", "head",
              "upper_arm.L", "forearm.L", "hand.L", "upper_arm.R", "forearm.R", "hand.R",
              "thigh.L", "shin.L", "foot.L", "thigh.R", "shin.R", "foot.R"]


def _build_rig(coll):
    arm = bpy.data.armatures.new("Rival_RigData")
    arm.display_type = "OCTAHEDRAL"
    rig = bpy.data.objects.new("Rival_Rig", arm)
    coll.objects.link(rig)
    rig.show_in_front = True
    vl = bpy.context.view_layer
    prev = vl.objects.active
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    vl.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for name, (h, t, par, zal, con, dfm) in _bones().items():
        eb = arm.edit_bones.new(name)
        eb.head, eb.tail = h, t
        if zal is not None:
            eb.align_roll(zal)
        if par:
            eb.parent = arm.edit_bones[par]
            eb.use_connect = con
        eb.use_deform = dfm
    bpy.ops.object.mode_set(mode="OBJECT")
    vl.objects.active = prev
    return rig


# ---------------------------------------------------------------- materials
def _mats():
    M = {}
    M["skin"] = T.toon("Rival_Skin", SKIN, shade=SHADE_WARM, rim=True, hi=True)
    M["skin_head"] = T.toon("Rival_SkinHead", SKIN, shade=SHADE_WARM, rim=True, hi=False)
    M["stubble"] = T.toon("Rival_Stubble", "#9c7363", base=_stubble_base, shade=SHADE_WARM, rim=True)
    M["stubble"]["fill"] = "#9c7363"
    HAIR_SHADE = T.lin("#b9abbf")              # #b0502e lit -> ~#7e3420 shadow
    M["hair"] = T.toon("Rival_Hair", HAIR, base=_hair_base, shade=HAIR_SHADE, rim=True)
    M["hair"]["fill"] = HAIR
    M["fade"] = T.toon("Rival_HairFade", "#9a4428", shade=HAIR_SHADE, rim=True)
    M["beard"] = T.toon("Rival_Beard", BEARD, base=_beard_base, shade=T.lin("#d2c2cc"), rim=True)
    M["beard"]["fill"] = BEARD
    M["singlet"] = T.toon("Rival_Singlet", BLUE, shade=BLUE_SHADE, rim=True, hi=True)
    M["panel"] = T.toon("Rival_SingletPanel", "#86a4e6", shade=BLUE_SHADE, rim=True)
    M["trim"] = T.toon("Rival_Trim", "#7f9ee6", shade=BLUE_SHADE, rim=False)
    M["shorts"] = T.toon("Rival_Shorts", BLUE, shade=BLUE_SHADE, rim=True)
    M["belt"] = T.toon("Rival_Belt", "#6e4a31", base=_belt_base, shade=T.lin("#c2adb8"), rim=True, hi=True)
    M["belt"]["fill"] = "#6e4a31"
    M["silver"] = T.toon("Rival_Silver", "#3d3843", shade=T.lin("#b4aed6"), rim=True, hi=True)
    M["wrap"] = T.toon("Rival_Wrap", "#f4f1ea", base=_wrap_base, shade=T.lin("#c6bfe2"), rim=True)
    M["wrap"]["fill"] = "#f4f1ea"
    M["boot"] = T.toon("Rival_Shoe", "#f3f0ea", shade=T.lin("#c4bde4"), rim=True, hi=True)
    M["sole"] = T.toon("Rival_Sole", "#cfd3e3", shade=T.lin("#b3add8"), rim=False)
    M["lace"] = T.flat("Rival_Lace", "#2f4fb0")
    M["sock"] = T.toon("Rival_Sock", "#f6f4ef", shade=T.lin("#c6bfe2"), rim=True)
    M["teeth"] = T.toon("Rival_Teeth", "#fbfaf6", shade=T.lin("#d6d0ec"))
    M["mouth_in"] = T.flat("Rival_MouthInner", "#4a1a1c")
    M["eyewhite"] = T.toon("Rival_EyeWhite", "#f3efe8", shade=T.lin("#cdc6e6"))
    M["iris"] = T.flat("Rival_Iris", "#557a9c")
    M["pupil"] = T.flat("Rival_Pupil", "#14111c")
    M["catch"] = T.flat("Rival_Catch", "#ffffff")
    M["ink"] = T.flat("Rival_InkDark", INK_DARK)
    M["inkskin"] = T.flat("Rival_InkSkin", INK_SKIN)
    M["inkskin_l"] = T.flat("Rival_InkSkinLight", "#7a4430")
    M["concha"] = T.flat("Rival_EarInner", "#9a5d3c")
    M["brow"] = T.flat("Rival_Brow", "#6e2a18")
    return M


def _strands(nt, scale=(60.0, 60.0, 3.0)):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    vm = nt.nodes.new("ShaderNodeVectorMath")
    vm.operation = "MULTIPLY"
    nt.links.new(tc.outputs["Generated"], vm.inputs[0])
    vm.inputs[1].default_value = scale
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 1.0
    n.inputs["Detail"].default_value = 1.0
    nt.links.new(vm.outputs[0], n.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    return n, sep


def _hair_base(nt):
    # ginger flat-top: lighter strands toward the top edge, darker streaks lower down
    n, sep = _strands(nt)
    top = T.math_node(nt, "GREATER_THAN", sep.outputs[2], 0.80)
    st = T.math_node(nt, "GREATER_THAN", n.outputs["Fac"], 0.52)
    hi_ = T.math_node(nt, "MAXIMUM", T.math_node(nt, "MULTIPLY", top.outputs[0], st.outputs[0]).outputs[0],
                      T.math_node(nt, "GREATER_THAN", sep.outputs[2], 0.95).outputs[0])
    lo_ = T.math_node(nt, "LESS_THAN", n.outputs["Fac"], 0.36)
    m1 = T.mix_rgba(nt)
    nt.links.new(lo_.outputs[0], m1.inputs[0])
    m1.inputs[6].default_value = T.lin(HAIR)
    m1.inputs[7].default_value = T.lin("#93401f")
    m2 = T.mix_rgba(nt)
    nt.links.new(hi_.outputs[0], m2.inputs[0])
    nt.links.new(m1.outputs[2], m2.inputs[6])
    m2.inputs[7].default_value = T.lin("#d9824e")
    return m2.outputs[2]


def _beard_base(nt):
    n, sep = _strands(nt, (90.0, 90.0, 9.0))
    lo_ = T.math_node(nt, "LESS_THAN", n.outputs["Fac"], 0.38)
    hi_ = T.math_node(nt, "GREATER_THAN", n.outputs["Fac"], 0.66)
    m1 = T.mix_rgba(nt)
    nt.links.new(lo_.outputs[0], m1.inputs[0])
    m1.inputs[6].default_value = T.lin(BEARD)
    m1.inputs[7].default_value = T.lin("#6a2716")
    m2 = T.mix_rgba(nt)
    nt.links.new(hi_.outputs[0], m2.inputs[0])
    nt.links.new(m1.outputs[2], m2.inputs[6])
    m2.inputs[7].default_value = T.lin("#a5492a")
    return m2.outputs[2]


def _stubble_base(nt):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 260.0
    n.inputs["Detail"].default_value = 0.0
    nt.links.new(tc.outputs["Generated"], n.inputs["Vector"])
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.interpolation = "CONSTANT"
    r.color_ramp.elements[0].color = T.lin("#9c7363")
    r.color_ramp.elements[1].position = 0.64
    r.color_ramp.elements[1].color = T.lin("#6c5056")
    nt.links.new(n.outputs["Fac"], r.inputs[0])
    return r.outputs[0]


def _belt_base(nt):
    # UV v in [0,1] across the belt -> dashed stitch lines near both edges
    uv = nt.nodes.new("ShaderNodeUVMap")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(uv.outputs[0], sep.inputs[0])
    du = T.math_node(nt, "MULTIPLY", sep.outputs[0], 160.0)
    fr = T.math_node(nt, "FRACT", du.outputs[0])
    dash = T.math_node(nt, "LESS_THAN", fr.outputs[0], 0.55)
    e1 = T.math_node(nt, "ABSOLUTE", T.math_node(nt, "SUBTRACT", sep.outputs[1], 0.13).outputs[0])
    e2 = T.math_node(nt, "ABSOLUTE", T.math_node(nt, "SUBTRACT", sep.outputs[1], 0.87).outputs[0])
    mn = T.math_node(nt, "MINIMUM", e1.outputs[0], e2.outputs[0])
    near = T.math_node(nt, "LESS_THAN", mn.outputs[0], 0.035)
    st = T.math_node(nt, "MULTIPLY", near.outputs[0], dash.outputs[0])
    mix = T.mix_rgba(nt)
    nt.links.new(st.outputs[0], mix.inputs[0])
    mix.inputs[6].default_value = T.lin("#6e4a31")
    mix.inputs[7].default_value = T.lin("#b58c63")
    return mix.outputs[2]


def _wrap_base(nt):
    uv = nt.nodes.new("ShaderNodeUVMap")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(uv.outputs[0], sep.inputs[0])
    a = T.math_node(nt, "MULTIPLY", sep.outputs[1], 7.0)
    b = T.math_node(nt, "ADD", a.outputs[0], sep.outputs[0])
    fr = T.math_node(nt, "FRACT", b.outputs[0])
    ln = T.math_node(nt, "LESS_THAN", fr.outputs[0], 0.07)
    mix = T.mix_rgba(nt)
    nt.links.new(ln.outputs[0], mix.inputs[0])
    mix.inputs[6].default_value = T.lin("#f4f1ea")
    mix.inputs[7].default_value = T.lin("#b7b0cc")
    return mix.outputs[2]


# ---------------------------------------------------------------- body (metaball union of muscle ellipsoids)
META_S, META_T = 3.0, 0.6
META_K = math.sqrt(1.0 - (META_T / META_S) ** (1.0 / 3.0))   # surface at K*radius*size
META_R = 1.0 / META_K


def _elements():
    """list of (co Vector, axes (ax,ay,az), rot Matrix3, {bone: share})"""
    I = Matrix.Identity(3)
    els = []

    def add(co, axes, bones, rot=None, side=None):
        els.append((Vector(co), axes, rot if rot is not None else I, bones))

    def ry(deg):
        return Matrix.Rotation(math.radians(deg), 3, "Y")

    def rx(deg):
        return Matrix.Rotation(math.radians(deg), 3, "X")

    # --- torso (centre)
    add((0, 0.02, 1.05), (0.175, 0.13, 0.12), {"hips": 1})
    add((0, 0.005, 1.17), (0.19, 0.14, 0.11), {"hips": 0.5, "spine": 0.5})
    add((0, 0.0, 1.29), (0.205, 0.15, 0.12), {"spine": 1})
    add((0, 0.005, 1.43), (0.215, 0.15, 0.13), {"spine": 0.4, "chest": 0.6})
    add((0, 0.012, 1.57), (0.235, 0.155, 0.15), {"chest": 1})
    add((0, 0.025, 1.71), (0.225, 0.14, 0.11), {"chest": 1})
    add((0, 0.075, 1.66), (0.19, 0.095, 0.15), {"chest": 1})            # upper back
    add((0, 0.012, 1.965), (0.09, 0.088, 0.11), {"neck": 1})            # neck
    add((0, 0.03, 1.875), (0.10, 0.09, 0.05), {"neck": 0.5, "chest": 0.5})
    add((0, -0.055, 1.245), (0.13, 0.08, 0.13), {"spine": 1})            # front belly wall
    for sx in (1, -1):
        sd = "L" if sx > 0 else "R"
        # pecs, lats, traps, glutes
        add((sx * 0.108, -0.072, 1.625), (0.115, 0.07, 0.082), {"chest": 1}, rot=ry(sx * 12))
        add((sx * 0.15, 0.055, 1.52), (0.115, 0.095, 0.18), {"chest": 0.7, "spine": 0.3}, rot=ry(-sx * 8))
        add((sx * 0.115, 0.03, 1.855), (0.135, 0.08, 0.066), {"chest": 0.6, "neck": 0.4}, rot=ry(sx * 27))
        add((sx * 0.082, 0.09, 1.0), (0.10, 0.08, 0.10), {"hips": 1})
        # ---- arm
        f = (lambda v: Vector(v)) if sx > 0 else (lambda v: mirror(Vector(v)))
        S, E, W = f(S_L), f(E_L), f(W_L)
        du, df = (E - S).normalized(), (W - E).normalized()
        Ru = G.frame_from(du, (0, -1, 0))
        Rf = G.frame_from(df, (0, -1, 0))
        lat_u = Ru.col[0] * (1 if Ru.col[0].x * sx > 0 else -1)
        add(S + Vector((sx * 0.010, 0.0, 0.012)), (0.10, 0.106, 0.118), {"upper_arm." + sd: 0.6, "chest": 0.4}, rot=Ru)
        add(S + du * 0.22 + lat_u * 0.01, (0.07, 0.075, 0.10), {"upper_arm." + sd: 0.8, "chest": 0.2}, rot=Ru)
        add(S + du * 0.21 + Vector((0, -0.028, 0)), (0.074, 0.07, 0.12), {"upper_arm." + sd: 1}, rot=Ru)   # biceps
        add(S + du * 0.19 + Vector((0, 0.03, 0)), (0.07, 0.075, 0.13), {"upper_arm." + sd: 1}, rot=Ru)     # triceps
        add(E, (0.058, 0.058, 0.06), {"upper_arm." + sd: 0.5, "forearm." + sd: 0.5}, rot=Rf)
        add(E + df * 0.10 + lat_u * 0.012, (0.074, 0.066, 0.12), {"forearm." + sd: 1}, rot=Rf)
        add(E + df * 0.25, (0.054, 0.044, 0.10), {"forearm." + sd: 1}, rot=Rf)
        add(W - df * 0.015, (0.045, 0.034, 0.032), {"forearm." + sd: 0.7, "hand." + sd: 0.3}, rot=Rf)
        # ---- leg
        H, K, A = f(H_L), f(K_L), f(A_L)
        dt, ds = (K - H).normalized(), (A - K).normalized()
        Rt = G.frame_from(dt, (0, -1, 0))
        Rs = G.frame_from(ds, (0, -1, 0))
        add(H + dt * 0.08 + Vector((sx * 0.012, 0, 0)), (0.118, 0.12, 0.13), {"thigh." + sd: 0.6, "hips": 0.4}, rot=Rt)
        add(H + dt * 0.25 + Vector((sx * 0.005, -0.018, 0)), (0.11, 0.112, 0.17), {"thigh." + sd: 1}, rot=Rt)
        add(K + Vector((-sx * 0.035, -0.03, 0.10)), (0.058, 0.052, 0.07), {"thigh." + sd: 1}, rot=Rt)
        add(H + dt * 0.26 + Vector((0, 0.03, 0)), (0.10, 0.09, 0.17), {"thigh." + sd: 1}, rot=Rt)
        add(K, (0.064, 0.064, 0.068), {"thigh." + sd: 0.5, "shin." + sd: 0.5}, rot=Rs)
        add(K + ds * 0.14 + Vector((0, 0.03, 0)), (0.083, 0.083, 0.12), {"shin." + sd: 1}, rot=Rs)
        add(K + ds * 0.32, (0.056, 0.056, 0.12), {"shin." + sd: 1}, rot=Rs)
        add(A, (0.048, 0.05, 0.045), {"shin." + sd: 0.6, "foot." + sd: 0.4}, rot=Rs)
    return els


def _field(V, el):
    co, axes, R, _ = el
    L = (V - np.array(co)) @ np.array(R)        # local coords (columns of R are local axes)
    q = ((L / (np.array(axes) * META_R)) ** 2).sum(1)
    return META_S * np.clip(1 - q, 0, None) ** 3


def _build_body(coll, M, rig):
    els = _elements()
    mb = bpy.data.metaballs.new("Rival_BodyMeta")
    mb.resolution = mb.render_resolution = 0.0105
    mb.threshold = META_T
    for co, axes, R, _ in els:
        e = mb.elements.new(type="ELLIPSOID")
        e.co = co
        e.radius = META_R
        e.size_x, e.size_y, e.size_z = axes
        e.rotation = R.to_quaternion()
        e.stiffness = META_S
        try:
            e.use_scale_stiffness = False
        except Exception:
            pass
    tmp = bpy.data.objects.new("Rival_BodyMeta", mb)
    bpy.context.scene.collection.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp, do_unlink=True)
    bpy.data.metaballs.remove(mb)
    me.name = "Rival_Body"
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0008)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    V = G.coords(me)
    E = G.edges_np(me)
    V = G.laplace(V, E, iters=4, lam=0.55, mu=-0.57)
    G.set_coords(me, V)
    ob = bpy.data.objects.new("Rival_Body", me)
    coll.objects.link(ob)
    me.materials.append(M["skin"])
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    # weights from the muscle fields
    Wt = np.zeros((len(V), len(BODY_BONES)))
    bi = {b: i for i, b in enumerate(BODY_BONES)}
    for el in els:
        fv = _field(V, el)
        for b, sh in el[3].items():
            Wt[:, bi[b]] += sh * fv
    # vertices outside every field (rare) -> nearest element
    zero = Wt.sum(1) < 1e-6
    if zero.any():
        for i in np.nonzero(zero)[0]:
            d = [np.linalg.norm(V[i] - np.array(e[0])) for e in els]
            for b, sh in els[int(np.argmin(d))][3].items():
                Wt[i, bi[b]] += sh
    Wt /= Wt.sum(1, keepdims=True)
    Wt = G.laplace(Wt, E, iters=6, lam=0.5)
    Wt[Wt < 0.02] = 0
    Wt /= Wt.sum(1, keepdims=True)
    G.assign_weights(ob, Wt, BODY_BONES)
    G.armature_mod(ob, rig)
    G.outline(ob, OL_BODY)
    return ob, V, np.array([list(p.vertices) for p in me.polygons], dtype=object), Wt


# ---------------------------------------------------------------- limb-ray helpers for lines / lofts
LIMBS = {
    "uarm": (S_L, E_L), "farm": (E_L, W_L), "thigh": (H_L, K_L), "shin": (K_L, A_L),
    "torso": (Vector((0, 0.01, 1.0)), Vector((0, 0.01, 2.0))),
}


def _limb_frame(name):
    p0, p1 = LIMBS[name]
    d = (p1 - p0).normalized()
    fr = Vector((0, -1, 0))
    fr = (fr - d * fr.dot(d)).normalized()
    lat = d.cross(fr)
    if lat.x < 0:
        lat = -lat
    return p0, p1, d, fr, lat


def _limb_points(surf, name, spec, n=40):
    """spec: list of (t, angle_deg). angle 0=front,90=lateral(out),180=back,270=medial."""
    p0, p1, d, fr, lat = _limb_frame(name)
    ts = np.array([s[0] for s in spec], dtype=float)
    an = np.radians(np.array([s[1] for s in spec], dtype=float))
    ctrl = np.stack([ts, np.cos(an), np.sin(an)], 1)
    dense = G.catmull(ctrl, n)
    P, N = [], []
    for t, c, s in dense:
        o = np.array(p0.lerp(p1, t))
        dirv = c * np.array(fr) + s * np.array(lat)
        dirv /= np.linalg.norm(dirv)
        r = surf.ray(o, dirv)
        if r is None:
            continue
        P.append(r[0])
        n_ = r[1] if np.dot(r[1], dirv) > 0 else -r[1]
        N.append(n_)
    return np.array(P), np.array(N)


BODY_LINES = [
    # (limb, [(t, angle)], width scale, mirror)
    ("uarm", [(-0.02, 22), (0.12, 40), (0.30, 62), (0.47, 80)], 1.0, True),        # front deltoid border
    ("uarm", [(0.0, 152), (0.18, 132), (0.34, 112), (0.47, 92)], 0.9, True),       # rear deltoid border
    ("uarm", [(0.52, 86), (0.68, 92), (0.82, 100)], 0.8, True),                    # biceps / triceps groove
    ("uarm", [(0.80, -40), (0.88, -5), (0.84, 30)], 0.8, True),                    # biceps lower edge
    ("uarm", [(0.86, 150), (0.95, 175), (0.88, 205)], 0.7, True),                  # elbow
    ("farm", [(0.06, 70), (0.30, 40), (0.58, 15)], 0.9, True),                     # brachioradialis
    ("farm", [(0.10, -30), (0.42, -18), (0.70, -10)], 0.7, True),                  # flexor
    ("farm", [(0.30, -60), (0.50, -75), (0.75, -70)], 0.5, True),                  # vein
    ("torso", [(0.838, 4), (0.845, 28), (0.858, 52), (0.856, 68)], 1.0, True),     # collarbone
    ("torso", [(0.975, 58), (0.92, 35), (0.865, 10)], 0.9, True),                  # neck muscle
    ("torso", [(0.69, 64), (0.645, 52), (0.60, 36)], 0.9, True),                   # pec / armpit edge
    ("torso", [(0.935, 62), (0.895, 76)], 0.7, True),                              # trap
    ("torso", [(0.575, 0), (0.625, 0)], 0.8, False),                               # sternum line
    ("thigh", [(0.70, -50), (0.82, -30), (0.90, -8)], 0.9, True),                  # vastus medialis
    ("thigh", [(0.55, 65), (0.75, 50), (0.90, 35)], 0.8, True),                    # outer quad
    ("shin", [(0.02, -40), (0.07, 0), (0.02, 40)], 0.8, True),                     # knee cap
    ("shin", [(0.12, 150), (0.30, 175), (0.42, 185)], 0.8, True),                  # calf split
    ("shin", [(0.14, 100), (0.30, 112), (0.40, 125)], 0.7, True),                  # calf side
]


def _body_lines(coll, M, rig, surf, wsrc):
    Vs, Fs = [], []
    off = 0
    for limb, spec, ws, mir in BODY_LINES:
        P, N = _limb_points(surf, limb, spec, n=36)
        if len(P) < 3:
            continue
        W = G.taper(len(P), LINE_W * ws, 0.3, 0.3)
        v, f = G.ribbon(P, N, W, off=0.0016)
        for vv, ff in ((v, f),) + (((v * np.array([-1, 1, 1]), [x[::-1] for x in f]),) if mir else ()):
            Vs.append(vv)
            Fs += [[i + off for i in fc] for fc in ff]
            off += len(vv)
    V = np.vstack(Vs)
    ob = G.mesh_obj("Rival_BodyLines", V, Fs, coll, mats=[M["inkskin"]], smooth=False)
    G.assign_weights(ob, wsrc.sample(V), BODY_BONES)
    G.armature_mod(ob, rig)
    ob.visible_shadow = False
    return ob


# ---------------------------------------------------------------- clothing (cut copies of the body)
def _garment(name, body, field, offset, mat, rig, coll, panel_fn=None, panel_mat=None):
    bm = bmesh.new()
    bm.from_mesh(body.data)
    lay = G.bm_cut(bm, field)
    inside = set(G.bm_inside_faces(bm, lay))
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f not in inside], context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    pidx = None
    if panel_fn is not None:
        bm.verts.ensure_lookup_table()
        Pp = np.array([v.co[:] for v in bm.verts])
        play = G.bm_cut(bm, panel_fn(Pp))
        pidx = [1 if sum(v[play] for v in f_.verts) > 0 else 0 for f_ in bm.faces]
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * offset
    loops = G.boundary_loops(bm)
    me = bpy.data.meshes.new(name)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    for vg in body.vertex_groups:
        ob.vertex_groups.new(name=vg.name)
    bm.to_mesh(me)
    bm.free()
    me.materials.clear()
    me.materials.append(mat)
    if panel_mat is not None:
        me.materials.append(panel_mat)
    me.polygons.foreach_set("material_index", pidx if pidx is not None else [0] * len(me.polygons))
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    G.armature_mod(ob, rig)
    G.outline(ob, OL_BODY * 0.9)
    return ob, loops


def _trim(name, loops, keep, radius, mat, rig, coll, wsrc, sides=8):
    Vs, Fs, off = [], [], 0
    for L in loops:
        if not keep(L):
            continue
        P = G.smooth_path(G.resample(L, 0.008), iters=4)
        v, f = G.tube(P, radius, sides=sides, closed=True)
        Vs.append(v)
        Fs += [[i + off for i in fc] for fc in f]
        off += len(v)
    if not Vs:
        return None
    V = np.vstack(Vs)
    ob = G.mesh_obj(name, V, Fs, coll, mats=[mat])
    G.assign_weights(ob, wsrc.sample(V), BODY_BONES)
    G.armature_mod(ob, rig)
    G.outline(ob, OL_SMALL)
    return ob


def _clothes(coll, M, rig, body, V, Wt, wsrc):
    x, y, z = V[:, 0], V[:, 1], V[:, 2]
    ax = np.abs(x)
    bi = {b: i for i, b in enumerate(BODY_BONES)}
    arms = sum(Wt[:, bi[b]] for b in ("upper_arm.L", "upper_arm.R", "forearm.L", "forearm.R", "hand.L", "hand.R"))
    # ---- singlet
    z_front = 1.585 + 3.5 * ax ** 2
    z_back = 1.70 + 0.6 * ax ** 2
    wy = G.smoothstep(-0.07, 0.07, y)
    ztop = z_front * (1 - wy) + z_back * wy
    side = G.smoothstep(0.155, 0.215, ax)
    ztop = ztop * (1 - side) + 1.455 * side
    f_panel = ztop - z
    f_strap = 0.030 - np.abs(ax - 0.135)
    f_strap = np.minimum(f_strap, z - 1.50)
    f_top = np.maximum(f_panel, f_strap)
    f_sing = np.minimum.reduce([z - 1.10, f_top, 0.30 - arms, 0.45 - Wt[:, bi["neck"]], 2.0 - z])
    def side_panel(P, half=0.16):
        a = np.degrees(np.arctan2(np.abs(P[:, 0]), -P[:, 1]))     # 0 front .. 180 back
        centre = 92 - 14 * G.smoothstep(1.15, 1.5, P[:, 2])          # stripe leans forward toward the armpit
        return np.minimum.reduce([half * 60 - np.abs(a - centre), (P[:, 2] - 1.0) * 100, (1.53 - P[:, 2]) * 100])
    singlet, sloops = _garment("Rival_Singlet", body, f_sing, 0.0055, M["singlet"], rig, coll,
                               panel_fn=lambda P: side_panel(P), panel_mat=M["panel"])
    trim_s = _trim("Rival_SingletTrim", sloops, lambda L: L[:, 2].mean() > 1.3, 0.0036, M["trim"], rig, coll, wsrc)
    # ---- shorts
    def thigh_t(sx):
        H = np.array(H_L) * np.array([sx, 1, 1])
        K = np.array(K_L) * np.array([sx, 1, 1])
        d = K - H
        L = np.linalg.norm(d)
        return ((V - H) @ (d / L)) / L
    tt = np.where(x >= 0, thigh_t(1), thigh_t(-1))
    f_sh = np.minimum.reduce([1.205 - z, 0.42 - tt, 0.3 - arms])
    shorts, hloops = _garment("Rival_Shorts", body, f_sh, 0.0095, M["shorts"], rig, coll,
                              panel_fn=lambda P: side_panel(P, 0.10), panel_mat=M["panel"])
    trim_h = _trim("Rival_ShortsHem", hloops, lambda L: L[:, 2].mean() < 1.0, 0.0055, M["trim"], rig, coll, wsrc)
    return singlet, shorts, trim_s, trim_h


def _belt(coll, M, rig, surf, wsrc):
    nu, nv = 120, 9
    G_ = np.zeros((nv, nu, 3))
    for j in range(nu):
        th = 2 * np.pi * j / nu
        back = 0.5 - 0.5 * math.cos(th)            # 0 front .. 1 back
        zb = 1.118 - 0.040 * back
        zt = 1.252 + 0.040 * back
        for i in range(nv):
            zz = zb + (zt - zb) * i / (nv - 1)
            o = np.array((0, 0.0, zz))
            d = np.array((math.sin(th), -math.cos(th), 0.0))
            r = surf.ray(o, d)
            dist = np.linalg.norm(r[0][:2] - o[:2]) if r is not None else 0.2
            G_[i, j] = o + d * dist
    # smooth radii around and across to get a stiff leather band
    R = np.linalg.norm(G_[:, :, :2], axis=2)
    R = np.maximum.accumulate(R[::-1], axis=0)[::-1] * 0 + R.max(0, keepdims=True)  # vertical walls: max radius per column
    for _ in range(6):
        R = 0.25 * np.roll(R, 1, 1) + 0.5 * R + 0.25 * np.roll(R, -1, 1)
    R += 0.016
    U = G_[:, :, :2] / np.linalg.norm(G_[:, :, :2], axis=2, keepdims=True)
    G_[:, :, :2] = U * R[:, :, None]
    verts = G_.reshape(-1, 3)
    faces = []
    for i in range(nv - 1):
        for j in range(nu):
            j2 = (j + 1) % nu
            faces.append([i * nu + j, i * nu + j2, (i + 1) * nu + j2, (i + 1) * nu + j])
    ob = G.mesh_obj("Rival_Belt", verts, faces, coll, mats=[M["belt"]])
    uvl = ob.data.uv_layers.new(name="UVMap")
    uvs = []
    for f in faces:
        for vi in f:
            i, j = divmod(vi, nu)
            uu = j / nu
            if vi in (f[1], f[2]) and j == 0:
                uu = 1.0
            uvs += [uu, i / (nv - 1)]
    uvl.data.foreach_set("uv", uvs)
    sol = ob.modifiers.new("Thick", "SOLIDIFY")
    sol.thickness = 0.012
    sol.offset = -1.0
    G.assign_weights(ob, wsrc.sample(verts), BODY_BONES)
    G.armature_mod(ob, rig)
    G.outline(ob, OL_BODY * 0.8)
    # buckle (front), keeper loop, rivets
    fr = G_[:, 0]
    zc = fr[:, 2].mean()
    yf = fr[:, 1].min() - 0.004
    w, h, t = 0.042, 0.042, 0.0055
    path = []
    for k in range(64):
        a = 2 * math.pi * k / 64
        c, s = math.cos(a), math.sin(a)
        px = math.copysign(abs(c) ** 0.45, c) * w
        pz = math.copysign(abs(s) ** 0.45, s) * h
        path.append((px, yf - 0.006, zc + pz))
    bv, bf = G.tube(np.array(path), t, sides=8, closed=True)
    pv, pf = G.tube(np.array([(-w * 0.95, yf - 0.009, zc), (w * 0.2, yf - 0.012, zc)]), 0.0042, sides=8)
    pv2, pf2 = G.tube(np.array([(0.0, yf - 0.009, zc + 0.003), (0.0, yf - 0.011, zc - 0.024)]), 0.0035, sides=6)
    Vb = np.vstack([bv, pv, pv2])
    Fb = bf + [[i + len(bv) for i in f] for f in pf] + [[i + len(bv) + len(pv) for i in f] for f in pf2]
    buckle = G.mesh_obj("Rival_BeltBuckle", Vb, Fb, coll, mats=[M["silver"]])
    G.assign_weights(buckle, wsrc.sample(Vb), BODY_BONES)
    G.armature_mod(buckle, rig)
    G.outline(buckle, OL_SMALL)
    return ob, buckle


def _wraps(coll, M, rig, surf, side, limb="farm", t0=0.72, t1=0.995, name="Rival_Wrap", mat="wrap",
           bones=("forearm", "hand"), thick=0.0065):
    """white wrist wraps (or socks with limb="shin"); built on the left limb then mirrored"""
    p0, p1, d, fr, lat = _limb_frame(limb)
    nu, ts = 40, np.linspace(t0, t1, 9)
    rows = []
    lastR = None
    for t in ts:
        o = np.array(p0.lerp(p1, min(t, 1.0))) + np.array(d) * max(0.0, t - 1.0) * (p1 - p0).length
        ring = []
        for j in range(nu):
            a = 2 * np.pi * j / nu
            dirv = math.cos(a) * np.array(fr) + math.sin(a) * np.array(lat)
            r = surf.ray(o, dirv) if t <= 0.97 else None
            if r is not None:
                rad = np.linalg.norm(r[0] - o)
            else:
                rad = lastR[j] * 0.995 if lastR is not None else 0.045
            ring.append(rad)
        ring = np.array(ring)
        for _ in range(3):
            ring = 0.25 * np.roll(ring, 1) + 0.5 * ring + 0.25 * np.roll(ring, -1)
        lastR = ring
        rows.append([o + (math.cos(2 * np.pi * j / nu) * np.array(fr) + math.sin(2 * np.pi * j / nu) * np.array(lat)) * (ring[j] + thick) for j in range(nu)])
    Gd = np.array(rows)
    if side == "R":
        Gd = Gd * np.array([-1, 1, 1])
    verts = Gd.reshape(-1, 3)
    nv = len(ts)
    faces = []
    for i in range(nv - 1):
        for j in range(nu):
            j2 = (j + 1) % nu
            f = [i * nu + j, i * nu + j2, (i + 1) * nu + j2, (i + 1) * nu + j]
            faces.append(f if side == "L" else f[::-1])
    ob = G.mesh_obj(name + "." + side, verts, faces, coll, mats=[M[mat]])
    uvl = ob.data.uv_layers.new(name="UVMap")
    uvs = []
    for f in faces:
        js = [vi % nu for vi in f]
        for vi in f:
            i, j = divmod(vi, nu)
            uu = j / nu
            if j == 0 and max(js) == nu - 1:
                uu = 1.0
            uvs += [uu, i / (nv - 1)]
    uvl.data.foreach_set("uv", uvs)
    sol = ob.modifiers.new("Thick", "SOLIDIFY")
    sol.thickness = 0.005
    sol.offset = -1.0
    W = np.zeros((len(verts), 2))
    for i in range(nv):
        h = 0.35 * float(G.smoothstep(0.90, 1.0, ts[i]))
        W[i * nu:(i + 1) * nu] = (1 - h, h)
    G.assign_weights(ob, W, [bones[0] + "." + side, bones[1] + "." + side])
    G.armature_mod(ob, rig)
    G.outline(ob, OL_SMALL * 1.2)
    return ob


# ---------------------------------------------------------------- hands
def _hands(coll, M, rig):
    Mh = _hand_matrix()
    Vs, Fs, Ws, names = [], [], [], []
    off = 0

    def add_island(v, f, wdict):
        nonlocal off
        Vs.append(v)
        Fs.extend([[i + off for i in fc] for fc in f])
        for nm in wdict:
            if nm not in names:
                names.append(nm)
        Ws.append((len(v), wdict))
        off += len(v)

    # palm
    pv, pf = G.superellipsoid((0.026, 0.054, 0.062), p=2.7, seg=40, rings=24)
    pv = pv + np.array((0.003, 0.0, -0.058))
    # slight cupping: palm side (x<0) knuckle pad bulge
    add_island(pv, pf, {"hand": np.ones(len(pv))})
    # thenar
    tv, tf = G.superellipsoid((0.02, 0.024, 0.036), p=2.0, seg=24, rings=14)
    R = G.frame_from(Vector(THUMB[2]), (1, 0, 0))
    tv = tv @ np.array(R).T + np.array((-0.012, -0.03, -0.047))
    add_island(tv, tf, {"thumb.01": np.full(len(tv), 0.55), "hand": np.full(len(tv), 0.45)})
    # fingers
    for (nm, base, d, lens, r0) in FINGERS + [THUMB]:
        J, dd = _finger_joints(base, d, lens)
        xh = np.array((1.0, 0, 0))
        a1 = xh - dd * np.dot(xh, dd)
        a1 /= np.linalg.norm(a1)
        a2 = np.cross(dd, a1)
        rings_t = []          # (pos along finger s from J0, radius, weights)
        Ltot = sum(lens)
        start = -0.014
        cum = np.concatenate([[0], np.cumsum(lens)])
        ss = np.concatenate([np.linspace(start, Ltot - r0 * 0.8, 22)])
        verts, faces = [], []
        sides = 12
        wl = {"%s.%02d" % (nm, k + 1): [] for k in range(3)}
        for s in ss:
            k = int(np.clip(np.searchsorted(cum, s, side="right") - 1, 0, 2))
            rad = r0 * (1.0 - 0.18 * s / Ltot)
            for jn in cum[1:3]:
                rad *= 1.0 + 0.06 * math.exp(-((s - jn) / 0.006) ** 2)
            c = J[0] + dd * s
            for jj in range(sides):
                a = 2 * np.pi * jj / sides
                verts.append(c + a1 * math.cos(a) * rad * 0.9 + a2 * math.sin(a) * rad)
            # weights with blend at joints
            w = np.zeros(3)
            w[k] = 1.0
            for kk, jn in ((1, cum[1]), (2, cum[2])):
                h = float(G.smoothstep(jn - 0.005, jn + 0.005, s))
                if kk - 1 == k and s > jn - 0.005:
                    w[k] = 1 - h
                    w[kk] = h
                elif kk == k and s < jn + 0.005:
                    w[kk] = h
                    w[kk - 1] = 1 - h
            for k3 in range(3):
                wl["%s.%02d" % (nm, k3 + 1)] += [w[k3]] * sides
        nr = len(ss)
        for i in range(nr - 1):
            for jj in range(sides):
                j2 = (jj + 1) % sides
                faces.append([i * sides + jj, i * sides + j2, (i + 1) * sides + j2, (i + 1) * sides + jj])
        # rounded tip cap
        tipc = J[0] + dd * ss[-1]
        last = (nr - 1) * sides
        rad_t = r0 * (1.0 - 0.18 * ss[-1] / Ltot)
        prev = list(range(last, last + sides))
        for ci, ang in enumerate((0.45, 0.85, 1.2)):
            base_i = len(verts)
            for jj in range(sides):
                a = 2 * np.pi * jj / sides
                rr = rad_t * math.cos(ang)
                verts.append(tipc + dd * rad_t * math.sin(ang) + a1 * math.cos(a) * rr * 0.9 + a2 * math.sin(a) * rr)
            for k3 in range(3):
                wl["%s.%02d" % (nm, k3 + 1)] += [1.0 if k3 == 2 else 0.0] * sides
            cur = list(range(base_i, base_i + sides))
            for jj in range(sides):
                j2 = (jj + 1) % sides
                faces.append([prev[jj], prev[j2], cur[j2], cur[jj]])
            prev = cur
        tip_i = len(verts)
        verts.append(tipc + dd * rad_t * 1.0)
        for k3 in range(3):
            wl["%s.%02d" % (nm, k3 + 1)] += [1.0 if k3 == 2 else 0.0]
        for jj in range(sides):
            faces.append([prev[jj], prev[(jj + 1) % sides], tip_i])
        add_island(np.array(verts), faces, {k_: np.array(v_) for k_, v_ in wl.items()})
    # assemble canonical -> rig space (left) and mirrored right
    Vc = np.vstack(Vs)
    Wc = np.zeros((len(Vc), len(names)))
    o = 0
    for n_, wd in Ws:
        for nm, arr in wd.items():
            Wc[o:o + n_, names.index(nm)] = arr
        o += n_
    VL = G.xform(Vc, Mh)
    VR = VL * np.array([-1, 1, 1])
    FL = Fs
    FR = [[i + len(VL) for i in f[::-1]] for f in Fs]
    V = np.vstack([VL, VR])
    allnames = [n + ".L" for n in names] + [n + ".R" for n in names]
    W = np.zeros((len(V), len(allnames)))
    W[:len(VL), :len(names)] = Wc
    W[len(VL):, len(names):] = Wc
    ob = G.mesh_obj("Rival_Hands", V, FL + FR, coll, mats=[M["skin"]])
    G.assign_weights(ob, W, allnames)
    G.armature_mod(ob, rig)
    G.outline(ob, OL_SMALL * 1.5)
    # knuckle / nail lines on the back of each finger (canonical +X side)
    lv, lf, lo = [], [], 0
    lw = []
    for (nm, base, d, lens, r0) in FINGERS + [THUMB]:
        J, dd = _finger_joints(base, d, lens)
        xh = np.array((1.0, 0, 0))
        a1 = xh - dd * np.dot(xh, dd)
        a1 /= np.linalg.norm(a1)
        a2 = np.cross(dd, a1)
        for k, jn in enumerate((1, 2)):
            c = J[jn]
            Ltot = sum(lens)
            s = sum(lens[:jn])
            rad = r0 * (1.0 - 0.18 * s / Ltot) * 1.06
            pts = [c + a1 * math.cos(a) * rad * 0.9 * 1.04 + a2 * math.sin(a) * rad * 1.04 for a in np.linspace(-0.9, 0.9, 9)]
            nrm = [a1 * math.cos(a) + a2 * math.sin(a) for a in np.linspace(-0.9, 0.9, 9)]
            v, f = G.ribbon(np.array(pts), np.array(nrm), G.taper(9, 0.0018, 0.4, 0.4), off=0.0)
            lv.append(v)
            lf += [[i + lo for i in fc] for fc in f]
            lo += len(v)
            bn = "%s.%02d" % (nm, jn)
            bn2 = "%s.%02d" % (nm, jn + 1)
            lw.append((len(v), bn, bn2))
    LV = np.vstack(lv)
    lnames = sorted({b for _, a, c in lw for b in (a, c)})
    LW = np.zeros((len(LV), len(lnames)))
    o = 0
    for n_, a, c in lw:
        LW[o:o + n_, lnames.index(a)] = 0.5
        LW[o:o + n_, lnames.index(c)] = 0.5
        o += n_
    LVL = G.xform(LV, Mh)
    LVR = LVL * np.array([-1, 1, 1])
    lob = G.mesh_obj("Rival_HandLines", np.vstack([LVL, LVR]), lf + [[i + len(LVL) for i in f[::-1]] for f in lf],
                     coll, mats=[M["inkskin"]], smooth=False)
    LWall = np.zeros((2 * len(LV), 2 * len(lnames)))
    LWall[:len(LV), :len(lnames)] = LW
    LWall[len(LV):, len(lnames):] = LW
    G.assign_weights(lob, LWall, [n + ".L" for n in lnames] + [n + ".R" for n in lnames])
    G.armature_mod(lob, rig)
    lob.visible_shadow = False
    return ob, lob


# ---------------------------------------------------------------- boots
def _boots(coll, M, rig):
    mb = bpy.data.metaballs.new("Rival_BootMeta")
    mb.resolution = mb.render_resolution = 0.008
    mb.threshold = META_T
    A = A_L

    def el(co, axes, R=None):
        e = mb.elements.new(type="ELLIPSOID")
        e.co = co
        e.radius = META_R
        e.size_x, e.size_y, e.size_z = axes
        e.rotation = (R or Matrix.Identity(3)).to_quaternion()
        e.stiffness = META_S
    el((A.x, A.y + 0.005, 0.135), (0.070, 0.078, 0.060))
    el((A.x, A.y + 0.02, 0.10), (0.072, 0.085, 0.07))
    el((A.x + 0.005, A.y - 0.08, 0.07), (0.07, 0.10, 0.05))
    el((A.x + 0.01, A.y - 0.17, 0.055), (0.062, 0.07, 0.042))
    el((A.x, A.y + 0.06, 0.06), (0.06, 0.05, 0.05))
    tmp = bpy.data.objects.new("Rival_BootMeta", mb)
    bpy.context.scene.collection.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp, do_unlink=True)
    bpy.data.metaballs.remove(mb)
    V = G.coords(me)
    F = [list(p.vertices) for p in me.polygons]
    E = G.edges_np(me)
    V[:, 2] = np.maximum(V[:, 2], 0.028)          # flat bottom (sole sits below)
    V = G.laplace(V, E, iters=3, lam=0.5, mu=-0.52)
    top = V[:, 2] > 0.170
    V[top, 2] = 0.170 + (V[top, 2] - 0.170) * 0.2
    bpy.data.meshes.remove(me)
    out = []
    for side, sx in (("L", 1), ("R", -1)):
        Vb = V * np.array([sx, 1, 1])
        Fb = F if sx > 0 else [f[::-1] for f in F]
        ob = G.mesh_obj("Rival_Boot." + side, Vb, Fb, coll, mats=[M["boot"]])
        Wb = np.zeros((len(Vb), 2))
        h = G.smoothstep(0.12, 0.18, Vb[:, 2])
        Wb[:, 0], Wb[:, 1] = 1 - h, h
        G.assign_weights(ob, Wb, ["foot." + side, "shin." + side])
        G.armature_mod(ob, rig)
        G.outline(ob, OL_BODY)
        # sole
        sv, sf = G.superellipsoid((0.078, 0.165, 0.022), p=[3.2], seg=40, rings=16)
        sv = sv + np.array((A.x + 0.006, A.y - 0.07, 0.022))
        sv[:, 2] = np.maximum(sv[:, 2], 0.0)
        sv[:, 0] *= 1
        sv = sv * np.array([sx, 1, 1])
        so = G.mesh_obj("Rival_Sole." + side, sv, sf if sx > 0 else [f[::-1] for f in sf], coll, mats=[M["sole"]])
        G.rigid(so, "foot." + side)
        G.armature_mod(so, rig)
        G.outline(so, OL_BODY * 0.8)
        # laces: zig-zag on the front of the shaft
        surf = G.Surface(Vb, Fb)
        pts = []
        for i in range(5):
            zz = 0.075 + i * 0.02
            yy = -0.2
            pts.append((sx * (A.x + (0.022 if i % 2 else -0.022) * sx), yy, zz))
        lp, ln = surf.project_dir(G.catmull(pts, 50), (0, 1, 0))
        lv, lf = G.ribbon(lp, ln, 0.006, off=0.002)
        lo = G.mesh_obj("Rival_Laces." + side, lv, lf, coll, mats=[M["lace"]], smooth=False)
        Wl = np.zeros((len(lv), 2))
        h = G.smoothstep(0.12, 0.18, lv[:, 2])
        Wl[:, 0], Wl[:, 1] = 1 - h, h
        G.assign_weights(lo, Wl, ["foot." + side, "shin." + side])
        G.armature_mod(lo, rig)
        # blue side stripe (outer side of the sneaker)
        sw = [(sx * 0.5, A.y + 0.075, 0.105), (sx * 0.5, A.y + 0.01, 0.07), (sx * 0.5, A.y - 0.07, 0.065),
              (sx * 0.5, A.y - 0.13, 0.085)]
        sp, sn = surf.project_dir(G.catmull(sw, 40), (-sx, 0, 0), back=0.0)
        sv_, sf_ = G.ribbon(sp, sn, G.taper(len(sp), 0.020, 0.15, 0.6), off=0.0018)
        if sx < 0:
            sf_ = [f_[::-1] for f_ in sf_]
        stp = G.mesh_obj("Rival_ShoeStripe." + side, sv_, sf_, coll, mats=[M["lace"]], smooth=False)
        G.rigid(stp, "foot." + side)
        G.armature_mod(stp, rig)
        out += [ob, so, lo, stp]
    return out


# ---------------------------------------------------------------- head
def _head_shape(D):
    x, y, z = D[:, 0], D[:, 1], D[:, 2]
    p = 2.5 + 1.3 * G.smoothstep(0.0, 0.9, -z)
    ax, ay, az = 0.099, 0.118, 0.155
    s = np.abs(x / ax) ** p + np.abs(y / ay) ** p + np.abs(z / az) ** p
    P = D * (s ** (-1.0 / p))[:, None]
    px, py, pz = P[:, 0].copy(), P[:, 1].copy(), P[:, 2].copy()
    front = G.smoothstep(0.0, 0.9, -py / ay)
    low = G.smoothstep(0.0, 1.0, -pz / az)
    px *= 1 - 0.30 * front * low ** 1.4                       # jaw tapers to a broad square chin
    px *= 1 - 0.06 * G.smoothstep(0.05, 0.15, pz)               # narrower crown
    py += 0.022 * G.smoothstep(0.05, 0.155, pz) * (py < 0)       # forehead slopes back
    fm = G.smoothstep(-0.05, -0.09, py)                         # front mask
    py -= 0.011 * np.exp(-((pz - 0.03) / 0.013) ** 2) * np.exp(-(px / 0.075) ** 4) * fm   # brow ridge
    py += 0.007 * np.exp(-((np.abs(px) - 0.043) / 0.019) ** 2 - ((pz - 0.002) / 0.016) ** 2) * fm  # eye sockets
    # nose: narrow bridge -> wide tip
    tz = np.clip((0.035 - pz) / 0.075, 0, 1)                   # 0 at bridge top, 1 at tip (z=-0.04)
    prof = 0.029 * tz ** 1.2 * (pz > -0.042) + 0.029 * np.exp(-((pz + 0.042) / 0.007) ** 2) * (pz <= -0.042)
    sx = 0.0085 + 0.010 * tz
    py -= prof * np.exp(-(px / sx) ** 2) * fm
    py -= 0.008 * np.exp(-((np.abs(px) - 0.019) / 0.008) ** 2 - ((pz + 0.040) / 0.009) ** 2) * fm  # nose wings
    px += np.sign(px) * 0.006 * np.exp(-((np.abs(px) - 0.07) / 0.02) ** 2 - ((pz + 0.005) / 0.025) ** 2) * fm  # cheekbones
    py -= 0.009 * np.exp(-(px / 0.042) ** 2 - ((pz + 0.082) / 0.03) ** 2) * fm                    # muzzle
    py -= 0.004 * np.exp(-(px / 0.03) ** 2 - ((pz + 0.098) / 0.008) ** 2) * fm                    # lower lip
    py -= 0.013 * np.exp(-(px / 0.034) ** 4 - ((pz + 0.132) / 0.022) ** 2) * fm                   # square chin
    return np.stack([px, py, pz], 1)


def _ang_front(P):
    """angle from front (-Y) in degrees, 0..180"""
    return np.degrees(np.abs(np.arctan2(P[:, 0], -P[:, 1])))


HAIRLINE = ([0, 30, 48, 62, 72, 79, 84, 90, 106, 125, 150, 180],
            [0.080, 0.076, 0.062, 0.066, 0.010, -0.010, 0.000, 0.036, 0.036, -0.02, -0.065, -0.075])
BEARDLINE = ([0, 10, 18, 26, 40, 58, 72, 80, 85, 90, 108, 122, 180],
             [-0.051, -0.051, -0.047, -0.046, -0.044, -0.026, 0.006, 0.030, 0.030, -0.065, -0.105, -0.30, -0.30])
STUBLINE = ([0, 20, 40, 58, 70, 77, 82, 86, 180],
            [-0.090, -0.092, -0.096, -0.070, -0.032, -0.012, -0.012, -0.30, -0.30])


def _head(coll, M, rig):
    D, F = G.uvsphere(192, 96)
    V = _head_shape(D)
    # --- skin head with stubble region (clean iso-line cut)
    bm = bmesh.new()
    for v in V:
        bm.verts.new(v)
    bm.verts.ensure_lookup_table()
    for f in F:
        try:
            bm.faces.new([bm.verts[i] for i in f])
        except ValueError:
            pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bm.verts.ensure_lookup_table()
    P = np.array([v.co[:] for v in bm.verts])
    zl = np.interp(_ang_front(P), *STUBLINE)
    f_st = np.minimum(zl - P[:, 2], 0.05 - P[:, 1])
    lay = G.bm_cut(bm, f_st)
    for fc in bm.faces:
        fc.material_index = 1 if sum(v[lay] for v in fc.verts) > 0 else 0
        fc.smooth = True
    me = bpy.data.meshes.new("Rival_Head")
    bm.to_mesh(me)
    bm.free()
    head = bpy.data.objects.new("Rival_Head", me)
    coll.objects.link(head)
    me.materials.append(M["skin_head"])
    me.materials.append(M["skin_head"])          # (old stubble slot; the beard shell covers the jaw now)
    sub = head.modifiers.new("Subsurf", "SUBSURF")
    sub.levels = sub.render_levels = 1
    Vh = G.coords(me)
    Fh = [list(p.vertices) for p in me.polygons]
    surf = G.Surface(Vh, Fh)
    parts = {"head": head}
    # --- hair: shell above the hairline, re-shaped into a flat-top
    bm = bmesh.new()
    bm.from_mesh(me)
    P = np.array([v.co[:] for v in bm.verts])
    hl = np.interp(_ang_front(P), *HAIRLINE)
    lay = G.bm_cut(bm, P[:, 2] - hl)
    inside = set(G.bm_inside_faces(bm, lay))
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f not in inside], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.normal_update()
    zA, ztop = 0.062, 0.228
    # actual head cross-section radius at z = zA (walls of the flat-top stand on it)
    phis = np.linspace(-np.pi, np.pi, 181)
    RAt = []
    for ph in phis:
        r = surf.ray((0, 0, zA), (math.cos(ph), math.sin(ph), 0))
        RAt.append(np.linalg.norm(r[0][:2]) if r is not None else 0.1)
    RAt = np.array(RAt)
    for v in bm.verts:
        p = Vector(v.co)
        n = v.normal
        s = float(G.smoothstep(0.0, 0.155, p.z))
        th = 0.0035 + 0.060 * s ** 1.6
        q = p + n * th
        if q.z > zA:
            phi = math.atan2(q.y, q.x)
            RA = float(np.interp(phi, phis, RAt)) + 0.0045 + 0.004 * max(0.0, -math.sin(phi))
            rq = math.hypot(q.x, q.y)
            zt = ztop + 0.010 * max(0.0, -math.sin(phi)) + 0.0085 * abs(math.sin(phi * 11.0)) ** 0.5
            w = float(G.smoothstep(zA, zA + 0.05, q.z))
            rn = max(rq, RA * (0.985 + 0.03 * w)) if rq > RA * 0.55 else rq
            hz = min(q.z, zt) if rq > RA * 0.55 else zt + 0.004 * (1 - rq / RA)
            if rq > RA * 0.55 and q.z > zt - 0.02:
                hz = zt - 0.012 * float(G.smoothstep(RA * 0.85, RA * 1.05, rq)) * 0.4
            q = Vector((q.x / max(rq, 1e-6) * rn, q.y / max(rq, 1e-6) * rn, hz))
        v.co = q
    hme = bpy.data.meshes.new("Rival_Hair")
    bm.to_mesh(hme)
    bm.free()
    hair = bpy.data.objects.new("Rival_Hair", hme)
    coll.objects.link(hair)
    hme.materials.append(M["hair"])
    hme.materials.append(M["fade"])
    Hc = G.coords(hme)
    mi = []
    for p in hme.polygons:
        c = Hc[list(p.vertices)].mean(0)
        a = math.degrees(abs(math.atan2(c[0], -c[1])))
        mi.append(1 if (c[2] < 0.040 and a > 55) else 0)
    hme.polygons.foreach_set("material_index", mi)
    hme.polygons.foreach_set("use_smooth", [True] * len(hme.polygons))
    sol = hair.modifiers.new("Thick", "SOLIDIFY")
    sol.thickness = 0.003
    sol.offset = -1
    sub = hair.modifiers.new("Subsurf", "SUBSURF")
    sub.levels = sub.render_levels = 1
    parts["hair"] = hair
    # --- full trimmed beard + moustache: shell over the jaw, thicker toward the chin
    bm = bmesh.new()
    bm.from_mesh(me)
    P = np.array([v.co[:] for v in bm.verts])
    bl = np.interp(_ang_front(P), *BEARDLINE)
    lay = G.bm_cut(bm, np.minimum(bl - P[:, 2], 0.09 - P[:, 1]))
    inside = set(G.bm_inside_faces(bm, lay))
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f not in inside], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.normal_update()
    for v in bm.verts:
        z = v.co.z
        th = 0.005 + 0.0065 * float(G.smoothstep(-0.08, -0.16, z)) + 0.002 * float(G.smoothstep(-0.03, -0.08, z))
        v.co += v.normal * th
    bme = bpy.data.meshes.new("Rival_Beard")
    bm.to_mesh(bme)
    bm.free()
    beard = bpy.data.objects.new("Rival_Beard", bme)
    coll.objects.link(beard)
    bme.materials.append(M["beard"])
    bme.polygons.foreach_set("use_smooth", [True] * len(bme.polygons))
    sol = beard.modifiers.new("Thick", "SOLIDIFY")
    sol.thickness = 0.004
    sol.offset = -1
    sub = beard.modifiers.new("Subsurf", "SUBSURF")
    sub.levels = sub.render_levels = 1
    parts["beard"] = beard
    Vb_ = G.coords(bme)
    Fb_ = [[i + len(Vh) for i in p.vertices] for p in bme.polygons]
    surf = G.Surface(np.vstack([Vh, Vb_]), Fh + Fb_)      # decals land on the beard where it covers the face
    # --- ears
    ears = []
    for sx in (1, -1):
        ev, ef = G.superellipsoid((0.013, 0.024, 0.038), p=2.2, seg=32, rings=16)
        Re = (Matrix.Rotation(math.radians(sx * -22), 3, "Z") @ Matrix.Rotation(math.radians(-12), 3, "X"))
        Re = np.array(Re)
        ec = np.array((sx * 0.104, 0.018, -0.012))
        Ve = ev @ Re.T + ec
        Fe = ef if sx > 0 else [f[::-1] for f in ef]
        Ve_m = Ve.copy()
        eo = G.mesh_obj("Rival_Ear." + ("L" if sx > 0 else "R"), Ve_m, Fe, coll, mats=[M["skin"]])
        ears.append(eo)
        # inner C line + concha patch (ear-local yz on the outer face)
        def onear(u, w, outer=1.0):
            a = np.array((0.013, 0.024, 0.038))
            xl = a[0] * max(0.0, 1 - abs(u / a[1]) ** 2.2 - abs(w / a[2]) ** 2.2) ** (1 / 2.2)
            return (np.array((sx * xl * outer, u, w)) @ Re.T) + ec, (np.array((sx, 0, 0)) @ Re.T)
        cpts = [(-0.004, 0.026), (0.010, 0.022), (0.015, 0.004), (0.010, -0.016), (0.0, -0.025)]
        dense = G.catmull(cpts, 24)
        P_, N_ = zip(*[onear(u, w, 1.0) for u, w in dense])
        lv, lf = G.ribbon(np.array(P_), np.array(N_), G.taper(len(P_), 0.0028, 0.3, 0.3), off=0.0016)
        cv = []
        for (u, w) in G.circle2d((0.003, -0.002), 1.0, 16):
            pass
        conch2d = [(0.003 + 0.0065 * math.cos(t), -0.003 + 0.011 * math.sin(t)) for t in np.linspace(0, 2 * np.pi, 18, endpoint=False)]
        pts2, tris = G.fill2d(conch2d, 1)
        cP, cN = zip(*[onear(u, w, 1.0) for u, w in pts2])
        cP = np.array(cP) + np.array(cN) * 0.0012
        if sx < 0:
            lf = [f[::-1] for f in lf]
            tris = [t[::-1] for t in tris]
        Vd = np.vstack([lv, cP])
        Fd = lf + [[i + len(lv) for i in t] for t in tris]
        mi_ = [0] * len(lf) + [1] * len(tris)
        do = G.mesh_obj("Rival_EarLines." + ("L" if sx > 0 else "R"), Vd, Fd, coll, mats=[M["inkskin"], M["concha"]], smooth=False, mat_idx=mi_)
        ears.append(do)
    for e in ears:
        if e.name.startswith("Rival_Ear.") or e.name.startswith("Rival_Ear"):
            pass
    parts["ears"] = ears
    # --- face decals (projected from the front, head-local x,z)
    face = _face(coll, M, surf)
    parts.update(face)
    # place every head part on the head bone
    objs = [head, hair, beard] + ears + [o for k, o in face.items() if isinstance(o, bpy.types.Object)]
    for o in objs:
        o.location = HC
        o.scale = (HEAD_SCALE,) * 3
        G.rigid(o, "head")
        G.armature_mod(o, rig)
        if o.name.startswith(("Rival_Brow", "Rival_Eye", "Rival_Iris", "Rival_Mouth", "Rival_Grin", "Rival_FaceLines", "Rival_EarLines")):
            o.visible_shadow = False
    G.outline(head, OL_HEAD)
    G.outline(hair, OL_HEAD)
    G.outline(beard, OL_HEAD)
    for e in ears:
        if e.name.startswith("Rival_Ear.") :
            G.outline(e, OL_HEAD * 0.8)
    return parts


def _almond(ic, oc, hu, hl, n=22, peak=0.85):
    ic, oc = np.array(ic, float), np.array(oc, float)
    d = oc - ic
    L = np.linalg.norm(d)
    u = d / L
    nr = np.array((-u[1], u[0]))
    if nr[1] < 0:
        nr = -nr
    t = np.linspace(0, 1, n)
    up = [ic + u * L * tt + nr * hu * math.sin(math.pi * tt ** peak) for tt in t]
    lo = [ic + u * L * tt - nr * hl * math.sin(math.pi * tt) for tt in t]
    return np.array(up), np.array(lo)


def _face(coll, M, surf):
    out = {}
    Y = (0, 1, 0)

    def proj_line(pts2, w, start=0.25, end=0.25, off=0.0018, n=40, smooth=True, minf=0.1):
        dense = G.catmull(pts2, n) if smooth else np.asarray(pts2, float)
        p3 = np.array([(x, -0.5, z) for x, z in dense])
        P, N = surf.project_dir(p3, Y, back=0.0)
        return G.ribbon(P, N, G.taper(len(P), w, start, end, min_frac=minf), off=off)

    def proj_fill(poly2, off, lev=2):
        pts2, tris = G.fill2d(poly2, lev)
        p3 = np.array([(x, -0.5, z) for x, z in pts2])
        res = [surf.ray(p, Y) for p in p3]
        V = np.array([r[0] + (r[1] if r[1][1] < 0 else -r[1]) * off for r in res])
        return V, [list(t)[::-1] for t in tris]

    def combine(parts):
        Vs, Fs, mi, o = [], [], [], 0
        for (v, f, m) in parts:
            Vs.append(v)
            Fs += [[i + o for i in fc] for fc in f]
            mi += [m] * len(f)
            o += len(v)
        return np.vstack(Vs), Fs, mi

    for sx, sd in ((1, "L"), (-1, "R")):
        ic = (sx * 0.024, 0.001)
        oc = (sx * 0.061, 0.008)
        up, lo = _almond(ic, oc, 0.0086, 0.0040)
        poly = list(map(tuple, up)) + list(map(tuple, lo[::-1][1:-1]))
        # eye: dark rim, white
        big_up, big_lo = _almond((ic[0] - sx * 0.0015, ic[1]), (oc[0] + sx * 0.002, oc[1]), 0.0103, 0.0052)
        big = list(map(tuple, big_up)) + list(map(tuple, big_lo[::-1][1:-1]))
        v1, f1 = proj_fill(big, 0.0012)
        v2, f2 = proj_fill(poly, 0.0017)
        # upper lid: heavy line extending past the outer corner with a sharp tail
        lid = list(map(tuple, up[2:])) + [(oc[0] + sx * 0.007, oc[1] - 0.0025)]
        v3, f3 = proj_line(lid, 0.0034, 0.25, 0.35, off=0.0026)
        crease = [(sx * 0.031, 0.0118), (sx * 0.045, 0.0158), (sx * 0.058, 0.0135)]
        v4, f4 = proj_line(crease, 0.0015, 0.4, 0.4, off=0.0016)
        lower = [(sx * 0.040, -0.0045), (sx * 0.050, -0.003), (sx * 0.058, 0.002)]
        v5, f5 = proj_line(lower, 0.0013, 0.4, 0.4, off=0.0019)
        bag = [(sx * 0.033, -0.010), (sx * 0.044, -0.0115), (sx * 0.053, -0.0085)]
        v6, f6 = proj_line(bag, 0.0011, 0.45, 0.45, off=0.0016)
        crow = [(sx * 0.066, 0.006), (sx * 0.073, 0.002)]
        v7, f7 = proj_line(crow, 0.0011, 0.4, 0.4, off=0.0016, smooth=False)
        if sx < 0:
            f1 = [f[::-1] for f in f1]
            f2 = [f[::-1] for f in f2]
        V, Fs, mi = combine([(v1, f1, 0), (v2, f2, 1), (v3, f3, 0), (v4, f4, 2), (v5, f5, 2), (v6, f6, 2), (v7, f7, 2)])
        out["eye_" + sd] = G.mesh_obj("Rival_Eye." + sd, V, Fs, coll, mats=[M["ink"], M["eyewhite"], M["inkskin"]], smooth=False, mat_idx=mi)
        # iris (clipped by the eye shape), pupil, catch-light
        icn = (sx * 0.0405, 0.0055)
        iris = G.clip_poly(G.circle2d(icn, 0.0066, 28), poly)
        pup = G.clip_poly(G.circle2d(icn, 0.0034, 20), poly)
        vi, fi = proj_fill(iris, 0.0021, 2)
        vp, fp = proj_fill(pup, 0.0024, 1)
        vc, fc_ = proj_fill(G.circle2d((icn[0] + sx * 0.0022, icn[1] + 0.0022), 0.0014, 10), 0.0027, 0)
        if sx < 0:
            fi, fp, fc_ = [[f[::-1] for f in ff] for ff in (fi, fp, fc_)]
        V, Fs, mi = combine([(vi, fi, 0), (vp, fp, 1), (vc, fc_, 2)])
        out["iris_" + sd] = G.mesh_obj("Rival_Iris." + sd, V, Fs, coll, mats=[M["iris"], M["pupil"], M["catch"]], smooth=False, mat_idx=mi)
        # brow: thick angular, low at the inner end (confident / stern)
        top = [(sx * 0.016, 0.0265), (sx * 0.034, 0.0345), (sx * 0.056, 0.0365), (sx * 0.073, 0.028)]
        bot = [(sx * 0.074, 0.025), (sx * 0.056, 0.028), (sx * 0.034, 0.0255), (sx * 0.017, 0.018)]
        tp = G.catmull(top, 16)
        bt = G.catmull(bot, 16)
        bpoly = list(map(tuple, tp)) + list(map(tuple, bt))
        vb, fb = proj_fill(bpoly, 0.0022, 2)
        if sx < 0:
            fb = [f[::-1] for f in fb]
        out["brow_" + sd] = G.mesh_obj("Rival_Brow." + sd, vb, fb, coll, mats=[M["brow"]], smooth=False)
    # --- expression A: confident closed smirk (left corner up) with a lower lip that reads on the beard
    smirk = [(-0.030, -0.0800), (-0.012, -0.0830), (0.010, -0.0822), (0.028, -0.0778), (0.037, -0.0705)]
    m1 = proj_line(smirk, 0.0036, 0.15, 0.2, off=0.0022)
    lip = list(map(tuple, G.catmull([(-0.019, -0.0858), (0.0, -0.0868), (0.019, -0.0850)], 12))) + \
        list(map(tuple, G.catmull([(0.017, -0.0905), (0.0, -0.0945), (-0.017, -0.0912)], 12)))
    vl, fl = proj_fill(lip, 0.0016, 1)
    m3 = proj_line([(-0.012, -0.0952), (0.0, -0.0968), (0.012, -0.0950)], 0.0016, 0.4, 0.4, off=0.0021)
    V, Fs, mi = combine([(vl, fl, 1), (m1[0], m1[1], 0), (m3[0], m3[1], 0)])
    out["mouth"] = G.mesh_obj("Rival_Mouth", V, Fs, coll, mats=[M["mouth_in"], M["skin_head"]], smooth=False, mat_idx=mi)
    # --- expression B: big open grin with white teeth (ref 02)
    top = [(-0.051, -0.0645), (-0.031, -0.0715), (0.0, -0.0736), (0.031, -0.0715), (0.051, -0.0645)]
    bot = [(0.051, -0.0645), (0.038, -0.0880), (0.0, -0.1025), (-0.038, -0.0880), (-0.051, -0.0645)]
    outer = list(map(tuple, G.catmull(top, 24))) + list(map(tuple, G.catmull(bot, 24)[1:-1]))
    ti = [(-0.045, -0.0675), (-0.027, -0.0735), (0.0, -0.0753), (0.027, -0.0735), (0.045, -0.0675)]
    bi = [(0.045, -0.0675), (0.034, -0.0868), (0.0, -0.0995), (-0.034, -0.0868), (-0.045, -0.0675)]
    inner = list(map(tuple, G.catmull(ti, 24))) + list(map(tuple, G.catmull(bi, 24)[1:-1]))
    vo, fo = proj_fill(outer, 0.0016, 2)
    vt, ft = proj_fill(inner, 0.0021, 2)
    bite = proj_line([(-0.045, -0.0700), (-0.022, -0.0825), (0.0, -0.0850), (0.022, -0.0825), (0.045, -0.0700)],
                     0.0026, 0.1, 0.1, off=0.0025)
    G_ = [(vo, fo, 0), (vt, ft, 1), (bite[0], bite[1], 0)]
    for x0 in (-0.030, -0.019, -0.0075, 0.0075, 0.019, 0.030):
        ztop = -0.0745 + 0.004 * (abs(x0) / 0.03) ** 2
        zb = -0.0830 + 0.010 * (abs(x0) / 0.04) ** 2
        tl = proj_line([(x0, ztop), (x0 * 1.02, zb)], 0.0011, 0.15, 0.15, off=0.0026, smooth=False, n=6)
        G_.append((tl[0], tl[1], 2))
    for x0 in (-0.022, -0.008, 0.008, 0.022):
        zt_ = -0.0845 + 0.006 * (abs(x0) / 0.03) ** 2
        tl = proj_line([(x0, zt_), (x0 * 0.98, zt_ - 0.007)], 0.0010, 0.15, 0.15, off=0.0026, smooth=False, n=6)
        G_.append((tl[0], tl[1], 2))
    for sx in (1, -1):    # cheeks pushed up by the grin
        cl = proj_line([(sx * 0.047, -0.030), (sx * 0.057, -0.046), (sx * 0.056, -0.060)], 0.0018, 0.3, 0.4, off=0.0024)
        G_.append((cl[0], cl[1], 3))
    V, Fs, mi = combine(G_)
    out["grin"] = G.mesh_obj("Rival_Grin", V, Fs, coll, mats=[M["mouth_in"], M["teeth"], M["inkskin_l"], M["inkskin"]],
                             smooth=False, mat_idx=mi)
    out["grin"].hide_render = out["grin"].hide_viewport = True
    # nose, crow's feet, forehead wrinkles, cheek lines (beard hides the lower face)
    L = []
    L.append(proj_line([(-0.0085, 0.024), (-0.0125, 0.0), (-0.0165, -0.026), (-0.0185, -0.036)], 0.0022, 0.3, 0.3, off=0.0022))
    L.append(proj_line([(-0.024, -0.040), (-0.020, -0.047), (-0.011, -0.0495)], 0.0024, 0.3, 0.3, off=0.0018))
    L.append(proj_line([(0.011, -0.0495), (0.019, -0.047), (0.023, -0.041)], 0.0020, 0.3, 0.3, off=0.0018))
    L.append(proj_line([(0.071, -0.016), (0.065, -0.034)], 0.0013, 0.4, 0.4, off=0.0018, smooth=False))
    L.append(proj_line([(-0.071, -0.016), (-0.065, -0.034)], 0.0013, 0.4, 0.4, off=0.0018, smooth=False))
    L.append(proj_line([(-0.003, 0.034), (-0.006, 0.026)], 0.0012, 0.4, 0.4, off=0.0018, smooth=False))     # brow knot
    L.append(proj_line([(0.004, 0.035), (0.007, 0.027)], 0.0012, 0.4, 0.4, off=0.0018, smooth=False))
    for zf, w in ((0.056, 0.030), (0.066, 0.024)):                                                       # forehead
        L.append(proj_line([(-w, zf - 0.002), (0.0, zf + 0.001), (w, zf - 0.002)], 0.0012, 0.35, 0.35, off=0.0018))
    for sx in (1, -1):
        L.append(proj_line([(sx * 0.050, 0.064), (sx * 0.060, 0.052), (sx * 0.063, 0.040)], 0.0012, 0.3, 0.3, off=0.0018))  # temple vein
        L.append(proj_line([(sx * 0.067, 0.000), (sx * 0.075, -0.004)], 0.0011, 0.4, 0.4, off=0.0018, smooth=False))
    V, Fs, mi = combine([(v, f, 0) for v, f in L])
    out["face_lines"] = G.mesh_obj("Rival_FaceLines", V, Fs, coll, mats=[M["inkskin"]], smooth=False)
    return out


# ---------------------------------------------------------------- public API
def build_rival(location=(1.2, 0.2, 0.0), rotation_z=0.0):
    coll = G.new_coll("Rival")
    M = _mats()
    root = bpy.data.objects.new("Rival_Root", None)
    root.empty_display_size = 0.5
    coll.objects.link(root)
    rig = _build_rig(coll)
    rig.parent = root
    body, V, F, Wt = _build_body(coll, M, rig)
    surf = G.Surface(V, [list(p.vertices) for p in body.data.polygons])
    wsrc = G.WeightSource(V, Wt, BODY_BONES)
    lines = _body_lines(coll, M, rig, surf, wsrc)
    singlet, shorts, trim_s, trim_h = _clothes(coll, M, rig, body, V, Wt, wsrc)
    belt, buckle = _belt(coll, M, rig, surf, wsrc)
    wraps = [_wraps(coll, M, rig, surf, s) for s in ("L", "R")]
    socks = [_wraps(coll, M, rig, surf, s, limb="shin", t0=0.74, t1=0.97, name="Rival_Sock", mat="sock",
                    bones=("shin", "foot"), thick=0.004) for s in ("L", "R")]
    hands, hand_lines = _hands(coll, M, rig)
    boots = _boots(coll, M, rig)
    head = _head(coll, M, rig)
    root.location = location
    root.rotation_euler = (0, 0, rotation_z)
    bpy.context.view_layer.update()
    d = dict(root=root, rig=rig, body=body, body_lines=lines, singlet=singlet, shorts=shorts, belt=belt,
             buckle=buckle, wraps=wraps, socks=socks, hands=hands, hand_lines=hand_lines, boots=boots, collection=coll,
             materials=M)
    d.update(head)
    return d


# ---------------------------------------------------------------- posing helpers
def _upd():
    bpy.context.view_layer.update()


def pose_reset(rig):
    for pb in rig.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.location = (0, 0, 0)
        pb.rotation_euler = (0, 0, 0)
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.scale = (1, 1, 1)
    _upd()


def _aim(rig, name, y_dir, z_hint=None, head=None):
    pb = rig.pose.bones[name]
    rest = rig.data.bones[name].matrix_local
    y = Vector(y_dir).normalized()
    if z_hint is None:
        cur = pb.matrix.to_3x3()
        q = cur.col[1].rotation_difference(y)
        z_hint = q @ cur.col[2]
    z = (Vector(z_hint) - y * Vector(z_hint).dot(y)).normalized()
    x = y.cross(z)
    Mx = Matrix((x, y, z)).transposed().to_4x4()
    Mx.translation = pb.matrix.translation if head is None else Vector(head)
    pb.matrix = Mx
    _upd()


def set_fingers(rig, side, curl=0.0, thumb=None, spread=0.0):
    """curl in degrees per joint (0 = straight, ~75 = fist/grip)."""
    thumb = curl * 0.6 if thumb is None else thumb
    for nm, k_scale in (("index", 1.0), ("middle", 1.0), ("ring", 1.0), ("pinky", 1.0)):
        for k, f in ((1, 0.95), (2, 1.1), (3, 0.75)):
            pb = rig.pose.bones["%s.%02d.%s" % (nm, k, side)]
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = (math.radians(curl * f * k_scale), 0, 0)
    for k, f in ((1, 0.5), (2, 0.8), (3, 0.9)):
        pb = rig.pose.bones["thumb.%02d.%s" % (k, side)]
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = (math.radians(thumb * f), 0, 0)
    _upd()


def pose_stand(rig):
    """relaxed standing: arms lowered toward the body, slight elbow bend, loose fingers"""
    pose_reset(rig)
    for side, sx in (("L", 1), ("R", -1)):
        S = rig.pose.bones["upper_arm." + side].head
        _aim(rig, "upper_arm." + side, Vector((sx * 0.30, 0.02, -1.0)))
        _aim(rig, "forearm." + side, Vector((sx * 0.22, -0.30, -1.0)))
        set_fingers(rig, side, 25, 10)
    return rig


def _two_bone(S, target, L1, L2, pole):
    d = target - S
    dist = min(d.length, (L1 + L2) * 0.999)
    n = d.normalized()
    a = math.acos(max(-1, min(1, (L1 * L1 + dist * dist - L2 * L2) / (2 * L1 * dist))))
    q = (pole - n * pole.dot(n)).normalized()
    E = S + n * (L1 * math.cos(a)) + q * (L1 * math.sin(a))
    W = S + n * dist
    return E, W


def pose_hold_barbell(rig, height=1.50, forward=0.44, half_width=0.27, bar_radius=0.018):
    """Bar held horizontally in front of the chest (overhand grip). All in rig space.
    Returns (bar_centre_world, bar_rotation_euler_world) for props.build_barbell()."""
    pose_reset(rig)
    yh = Vector((0, -0.97, -0.25)).normalized()             # hand points forward, over the bar
    zh = Vector((0, -0.25, -1.0))                            # palm faces down onto the bar
    zh = (zh - yh * zh.dot(yh)).normalized()
    centre = Vector((0, -forward, height))
    hs = HAND_SCALE
    for side, sx in (("L", 1), ("R", -1)):
        grip = centre + Vector((sx * half_width, 0, 0))
        S = rig.pose.bones["upper_arm." + side].head.copy()
        L1 = rig.data.bones["upper_arm." + side].length
        L2 = rig.data.bones["forearm." + side].length
        yy = (yh + Vector((-sx * 0.12, 0, 0))).normalized()
        zz = zh.copy()
        for it in range(3):          # straighten the wrist: blend hand direction toward the forearm
            Wt = grip - yy * 0.092 * hs - zz * (0.026 * hs + bar_radius + 0.005)
            E, W = _two_bone(S, Wt, L1, L2, Vector((sx * 0.9, 0.35, -1.0)))
            fd = (W - E).normalized()
            yy = (yh + Vector((-sx * 0.12, 0, 0)) + fd * 0.7).normalized()
            zz = (zh - yy * zh.dot(yy)).normalized()
        _aim(rig, "upper_arm." + side, E - S)
        _aim(rig, "forearm." + side, W - E)
        _aim(rig, "hand." + side, yy, z_hint=zz)
        set_fingers(rig, side, 78, 40)
    mw = rig.matrix_world
    return mw @ centre, (mw.to_euler())


def pose_chest_tilt(rig, deg=6.0):
    pb = rig.pose.bones["chest"]
    pb.rotation_mode = "XYZ"
    pb.rotation_euler.x = math.radians(deg)
    _upd()

def set_expression(d, name="smirk", frame=None):
    """Switch Brick's mouth: "smirk" (closed, confident) or "grin" (big open smile, teeth).
    d = dict from build_rival(). If frame is given, the visibility is keyframed (constant) at that frame."""
    show = {"smirk": d["mouth"], "grin": d["grin"]}
    if name not in show:
        raise ValueError("expression must be 'smirk' or 'grin'")
    for key, ob in show.items():
        hidden = key != name
        ob.hide_render = ob.hide_viewport = hidden
        if frame is not None:
            ob.keyframe_insert("hide_render", frame=frame)
            ob.keyframe_insert("hide_viewport", frame=frame)
    return name


# ##################################################################################################
# v7 additions (HERO + STRONGMAN agent, SHOTLIST2): hammer swing, bent bars, wipe, overhead press, walk
# All poses work in rig space and return world-space prop placements. Key them with key_pose(rig, frame).
# ##################################################################################################
import gait as GT

BAR_GRIP_X = 0.555          # hammer swing: grip midpoint sits this far from the bar centre (near plates at 0.704)


def key_pose(rig, frame):
    """keyframe every bone (rotation in its own mode + location) at `frame`."""
    for pb in rig.pose.bones:
        pb.keyframe_insert("rotation_quaternion" if pb.rotation_mode == "QUATERNION" else "rotation_euler", frame=frame)
        pb.keyframe_insert("location", frame=frame)


def _rot(rig, name, deg, axis):
    pb = rig.pose.bones[name]
    pb.rotation_mode = "XYZ"
    q = GT.q_about(rig, name, axis, math.radians(deg)) @ pb.rotation_euler.to_quaternion()
    pb.rotation_euler = q.to_euler("XYZ")


def _grip_bar(rig, side, grip, yh, zh, pole, bar_radius=0.018, curl=78, thumb=40):
    """hand closes on a bar at `grip` (rig space): yh = finger direction, zh = palm -> bar direction."""
    _upd()
    hs = HAND_SCALE
    yh, zh = Vector(yh).normalized(), Vector(zh)
    S = rig.pose.bones["upper_arm." + side].head.copy()
    L1 = rig.data.bones["upper_arm." + side].length
    L2 = rig.data.bones["forearm." + side].length
    yy = yh.copy()
    zz = (zh - yy * zh.dot(yy)).normalized()
    for _ in range(3):
        Wt = grip - yy * 0.092 * hs - zz * (0.026 * hs + bar_radius + 0.005)
        E, W = _two_bone(S, Wt, L1, L2, Vector(pole))
        fd = (W - E).normalized()
        yy = (yh + fd * 0.7).normalized()
        zz = (zh - yy * zh.dot(yy)).normalized()
    _aim(rig, "upper_arm." + side, E - S)
    _aim(rig, "forearm." + side, W - E)
    _aim(rig, "hand." + side, yy, z_hint=zz)
    set_fingers(rig, side, curl, thumb)
    return E, W


def _legs_stance(rig, width=0.30, drop=0.07, front=(0.06, -0.06), toe_out=0.25):
    """wide athletic stance: hips drop, feet planted at (+-width, front[L/R]) with knees out over the toes."""
    pb = rig.pose.bones["hips"]
    pb.location = GT.loc_local(rig, "hips", (0, 0, -drop))
    _upd()
    for (side, sx), fy in zip((("L", 1), ("R", -1)), front):
        H = rig.pose.bones["thigh." + side].head.copy()
        A = Vector((sx * width, A_L.y + fy, A_L.z))
        L1 = rig.data.bones["thigh." + side].length
        L2 = rig.data.bones["shin." + side].length
        E, W = _two_bone(H, A, L1, L2, Vector((sx * 0.45, -1.0, 0.0)))
        _aim(rig, "thigh." + side, E - H)
        _aim(rig, "shin." + side, W - E)
        _aim(rig, "foot." + side, Vector((sx * toe_out, -0.93, -0.36)), z_hint=Vector((0, 0, 1)))


def _bar_world(rig, centre, d):
    """world (location, euler) for props.build_barbell() whose local X lies along d (rig space)."""
    d = Vector(d).normalized()
    ref = Vector((0, 0, 1)) if abs(d.z) < 0.95 else Vector((0, -1, 0))
    z = (ref - d * ref.dot(d)).normalized()
    y = z.cross(d)
    R3 = Matrix((d, y, z)).transposed()
    mw = rig.matrix_world
    return mw @ Vector(centre), (mw.to_3x3() @ R3).to_euler()


# hammer swing key poses (refs 02, 04): grip midpoint G, bar direction d (grip -> far plates), twists (deg)
SWING = {
    "a": dict(G=(-0.24, -0.40, 1.62), d=(-0.30, 0.45, 0.84), chest=-26, spine=-10, hips=-6, lean=-4, head=14),
    "b": dict(G=(-0.18, -0.46, 1.40), d=(-0.86, -0.50, 0.06), chest=-10, spine=-4, hips=-3, lean=3, head=6),
    "c": dict(G=(0.03, -0.48, 1.36), d=(0.86, -0.50, 0.02), chest=6, spine=3, hips=2, lean=6, head=-12),
}


def pose_hammer_swing(rig, phase="a", stance=True):
    """Barbell held at ONE end like a giant hammer (refs 02, 04). phase 'a' (wind-up over the right shoulder),
    'b' (mid-swing, bar to his right-front), 'c' (strike: bar horizontal to his left-front) or a float 0..2
    blending a->b->c. Returns (bar_location_world, bar_rotation_world) for props.build_barbell / its root."""
    if isinstance(phase, str):
        k = SWING[phase]
    else:
        x = max(0.0, min(2.0, float(phase)))
        i = min(int(x), 1)
        u = x - i
        A, Bk = SWING["ab"[i]], SWING["bc"[i]]
        k = {}
        for key in A:
            if key in ("G", "d"):
                k[key] = tuple(A[key][j] + (Bk[key][j] - A[key][j]) * u for j in range(3))
            else:
                k[key] = A[key] + (Bk[key] - A[key]) * u
    pose_stand(rig)
    if stance:
        _legs_stance(rig)
    _rot(rig, "hips", k["hips"], (0, 0, 1))
    _rot(rig, "spine", k["spine"], (0, 0, 1))
    _rot(rig, "spine", k["lean"] * 0.5, (1, 0, 0))
    _rot(rig, "chest", k["chest"], (0, 0, 1))
    _rot(rig, "chest", k["lean"] * 0.5, (1, 0, 0))
    _rot(rig, "head", k["head"] - (k["chest"] + k["spine"] + k["hips"]) * 0.5, (0, 0, 1))
    _upd()
    G_ = Vector(k["G"])
    d = Vector(k["d"]).normalized()
    body = Vector((0, 0, 1.55))
    zh = G_ - body
    zh = (zh - d * zh.dot(d)).normalized()
    yh = d.cross(zh)
    if yh.z > 0:
        yh = -yh
    _grip_bar(rig, "L", G_ - d * 0.085, yh, zh, (0.9, 0.3, -1.0))      # left hand at the end (near the plates)
    _grip_bar(rig, "R", G_ + d * 0.085, yh, zh, (-0.9, 0.3, -1.0))
    return _bar_world(rig, G_ + d * BAR_GRIP_X, d)


def hammer_swing_anim(d, bar_root, f0, f1, phase0=0.0, phase1=2.0, ease_in=1.8, stance=True):
    """Key the swing on every frame f0..f1 (rig + bar root). ease_in > 1: slow wind-up, fast strike."""
    rig = d["rig"]
    for f in range(int(f0), int(f1) + 1):
        u = (f - f0) / max(1, f1 - f0)
        ph = phase0 + (phase1 - phase0) * (u ** ease_in)
        loc, rot = pose_hammer_swing(rig, ph, stance)
        key_pose(rig, f)
        if bar_root is not None:
            bar_root.location, bar_root.rotation_euler = loc, rot
            bar_root.keyframe_insert("location", frame=f)
            bar_root.keyframe_insert("rotation_euler", frame=f)


def pose_bent_bars(rig, height=1.45, half_width=0.22, forward=0.40):
    """Two vertical bars gripped in the fists at chest height, knuckles forward (ref 05).
    Returns {side: grip frame (world 4x4, local Z = bar axis, local X = outward)} for build_bent_bar()."""
    pose_stand(rig)
    out = {}
    for side, sx in (("L", 1), ("R", -1)):
        grip = Vector((sx * half_width, -forward, height))
        _grip_bar(rig, side, grip, (-sx, -0.15, 0.0), (0, 1, 0), (sx * 1.0, 0.4, -0.7), bar_radius=0.022, curl=82, thumb=45)
        M = Matrix.Identity(4)
        M.col[0] = Vector((sx, 0, 0, 0))
        M.col[1] = Vector((0, sx, 0, 0))
        M.col[2] = Vector((0, 0, 1, 0))
        M.translation = grip
        out[side] = rig.matrix_world @ M
    return out


def build_bent_bar(matrix_world, name="Prop_BentBar", length=1.25, bend=0.16, radius=0.022, coll=None):
    """steel bar bent outward at the top (ref 05). Local Z = bar axis (grip at the origin), bend toward local +X."""
    n = 28
    zs = np.linspace(-0.45 * length, 0.55 * length, n)
    path = [(bend * (max(0.0, z) / (0.55 * length)) ** 2 + 0.25 * bend * (min(0.0, z) / (0.45 * length)) ** 2, 0.0, z) for z in zs]
    V, F = G.tube(path, radius, sides=14)
    coll = coll or bpy.context.scene.collection
    mat = bpy.data.materials.get("Prop_BentBarSteel") or T.toon("Prop_BentBarSteel", "#b8bccb", shade=T.lin("#b4aed6"), rim=True, hi=True)
    ob = G.mesh_obj(name, V, F, coll, mats=[mat])
    G.outline(ob, 0.003)
    ob.matrix_world = matrix_world
    return ob


def hold_bent_bars(d, **kw):
    """pose_bent_bars + build both bars + parent them to the hand bones (they follow later poses)."""
    rig = d["rig"]
    frames = pose_bent_bars(rig, **kw)
    _upd()
    bars = {}
    for side, M in frames.items():
        ob = build_bent_bar(M, "Prop_BentBar." + side, coll=d["collection"])
        ob.parent = rig
        ob.parent_type = "BONE"
        ob.parent_bone = "hand." + side
        _upd()
        ob.matrix_world = M
        bars[side] = ob
    d["bent_bars"] = bars
    return bars


def pose_wipe_forehead(rig, t=0.0, tilt=7.0):
    """Right forearm wipes across the forehead (ref 51); t 0 = wrist at the right temple .. 1 = swept across."""
    pose_stand(rig)
    _rot(rig, "head", tilt, (1, 0, 0))
    _rot(rig, "head", -6, (0, 1, 0))
    _upd()
    W = Vector((-0.06, -0.215, 2.22)).lerp(Vector((0.10, -0.205, 2.20)), t)
    S = rig.pose.bones["upper_arm.R"].head.copy()
    E, W = _two_bone(S, W, rig.data.bones["upper_arm.R"].length, rig.data.bones["forearm.R"].length,
                     Vector((-1.0, -0.55, -0.35)))
    _aim(rig, "upper_arm.R", E - S)
    _aim(rig, "forearm.R", W - E)
    fd = (W - E).normalized()
    _aim(rig, "hand.R", (fd + Vector((0, 0, 0.25))).normalized(), z_hint=Vector((0, 1, 0)))
    set_fingers(rig, "R", 30, 15)
    set_fingers(rig, "L", 35, 15)


def pose_overhead_press(rig, t=1.0, half_width=(0.30, 0.46)):
    """Barbell press (ref 52): t 0 = front rack on the shoulders .. 1 = locked out above the head.
    Returns (bar_location_world, bar_rotation_world); bar axis = rig X."""
    pose_stand(rig)
    s_ = t * t * (3 - 2 * t)
    G_ = Vector((0, -0.20, 1.86)).lerp(Vector((0, 0.02, 2.56)), s_)
    hw = half_width[0] + (half_width[1] - half_width[0]) * s_
    _rot(rig, "chest", -5 * s_, (1, 0, 0))
    _rot(rig, "head", 4 * s_, (1, 0, 0))
    for side, sx in (("L", 1), ("R", -1)):
        pole = Vector((sx * 0.4, -1.0, -0.6)).lerp(Vector((sx * 1.0, 0.3, -0.5)), s_)
        yh = Vector((0, 1.0, 0.2)).lerp(Vector((0, 0.95, 0.30)), s_)
        zh = Vector((0, -0.1, 1.0))
        _grip_bar(rig, side, G_ + Vector((sx * hw, 0, 0)), yh, zh, pole, curl=80, thumb=45)
    return _bar_world(rig, G_, (1, 0, 0))


def walk_cycle(d, f0, f1, speed=1.15, direction=None, stride=1.15, move_root=True, phase=0.0, **kw):
    """Strongman walk (ref 35), keyed every frame with planted feet; moves Rival_Root at `speed` m/s along
    `direction` (world (x, y), None = current facing). Returns frames per cycle."""
    rig = d["rig"]
    pose_stand(rig)
    prm = dict(lift=0.07, lean=3.0, head_comp=0.8, arm_swing=14.0, arm_lag=0.05, elbow=4.0, elbow_extra=12.0,
               hip_twist=5.0, chest_twist=6.0, chest_roll=3.0, head_nod=1.0, toe_drag=14.0, heel=10.0, duty=0.6)
    prm.update(kw)
    bones = dict(hips="hips", spine="spine", chest="chest", neck="neck", head="head",
                 thigh=("thigh.L", "thigh.R"), shin=("shin.L", "shin.R"), foot=("foot.L", "foot.R"),
                 upper=("upper_arm.L", "upper_arm.R"), fore=("forearm.L", "forearm.R"))
    return GT.walk(rig, d["root"], f0, f1, bones, speed=speed, stride=stride, direction=direction,
                   move_root=move_root, phase=phase, **prm)