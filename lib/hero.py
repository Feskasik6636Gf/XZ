# hero.py - original hero "Pip" (CHARACTER agent).
#   import hero as H
#   h = H.build_hero(location=(0, 0, 0), rotation_z=0.0)
#   H.set_expression(h, "angry", frame=None)      # neutral | angry (=determined) | surprised | strained
#   H.set_blink(h, 1.0); H.set_look(h, -1.0)      # blink 0..1, look -1 (screen left) .. +1 (screen right)
#   H.fist(h, "L", 1.0); H.pose_preset(h, "flex")  # finger curl / quick poses
# Builds into the CURRENT scene (no reset, no lights/camera/world). All names prefixed "Hero_".
import bpy, bmesh, math, os, sys
import numpy as np
from mathutils import Vector, Matrix, Quaternion
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree

_LIB = os.path.dirname(os.path.abspath(__file__))
if _LIB not in sys.path:
    sys.path.insert(0, _LIB)
import toonlib as T

# ------------------------------------------------------------------ palette
SKIN, SKIN_SH = "#dcd8ee", "#aca3d0"
TEAL, NAVY, STRIPE = "#16a998", "#26336a", "#f4f2fb"
ORANGE, SOLE, SOCK = "#f2862a", "#f3f0e8", "#eeecf6"
RED, CUFF, CUFF_TXT = "#d8393a", "#3a3d52", "#d9dbe8"
PATCH = "#f2b458"
INK, SKIN_LINE = "#1a1830", "#5f5596"
# v6 outfit (matches the user's reference hero, ref 04/05/08)
MUSTARD, MUSTARD_SH, TANK_PATCH, TANK_STITCH = "#d9a640", "#b07f2c", "#ecc874", "#7d5418"
SASH, SASH_DARK = "#8b2e3c", "#561a26"
PANTS, PANTS_PATCH, PANTS_STITCH = "#2a3966", "#3d4f86", "#9aa6d2"
SLATE, SLATE_DK, SLATE_LT, SCRATCH_LT = "#3c435f", "#2c3149", "#535b7c", "#8b94b8"
RUST, RUST_DK = "#a85530", "#7a3a22"
LETTER, LETTER_SH = "#aab2cf", "#14151f"
SHOE_DARK, SHOE_SOLE = "#2d2b3a", "#46445a"
MOUTH_IN, TEETH = "#2a1c3a", "#f8f6ff"

R_HEAD = 0.30
HEAD_C = Vector((0.0, 0.0, 1.42))
EXPRESSIONS = ("angry", "surprised", "strained",   # neutral = all zero; "determined" is an alias of angry
               "tired", "exhausted", "one_eye_half", "effort")   # v7 (SHOTLIST2 21/22, 47, 20, 27)

# outline widths (inverted hull, metres)
OL_HEAD, OL_BODY, OL_CLOTH, OL_HAND, OL_SMALL = 0.013, 0.0062, 0.0055, 0.0045, 0.0040


# ================================================================== small helpers
def _lin3(h):
    return T.lin(h)[:3]

def _shade_for(base, target):
    b, t = T.lin(base), T.lin(target)
    return tuple(min(1.0, t[i] / max(b[i], 1e-4)) for i in range(3)) + (1.0,)

def _link(ob, col):
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    col.objects.link(ob)
    return ob

def _mesh_obj(name, bm, col, smooth=True):
    me = bpy.data.meshes.new(name)
    if smooth:
        for f in bm.faces:
            f.smooth = True
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob

def _cr_path(points, n):
    """Catmull-Rom through points, resampled to n points by arc length."""
    P = [Vector(p) for p in points]
    if len(P) == 2:
        return [P[0].lerp(P[1], i / (n - 1)) for i in range(n)], (P[1] - P[0]).length
    ext = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    dense = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for k in range(24):
            t = k / 24
            dense.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                                + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    dense.append(P[-1])
    L = [0.0]
    for i in range(1, len(dense)):
        L.append(L[-1] + (dense[i] - dense[i - 1]).length)
    out, j = [], 0
    for i in range(n):
        s = L[-1] * i / (n - 1)
        while j < len(L) - 2 and L[j + 1] < s:
            j += 1
        seg = L[j + 1] - L[j]
        f = (s - L[j]) / seg if seg > 1e-12 else 0.0
        out.append(dense[j].lerp(dense[j + 1], f))
    return out, L[-1]

def _hermite(keys, x):
    """Monotone-ish cubic interpolation of tuples keys [(x, v0, v1, ...)] (Catmull-Rom tangents)."""
    if x <= keys[0][0]:
        return keys[0][1:]
    if x >= keys[-1][0]:
        return keys[-1][1:]
    for i in range(len(keys) - 1):
        a, b = keys[i], keys[i + 1]
        if x <= b[0]:
            h = b[0] - a[0]
            t = (x - a[0]) / h
            pa = keys[i - 1] if i > 0 else a
            pb = keys[i + 2] if i + 2 < len(keys) else b
            out = []
            for k in range(1, len(a)):
                ma = (b[k] - pa[k]) / max(b[0] - pa[0], 1e-9) * h
                mb = (pb[k] - a[k]) / max(pb[0] - a[0], 1e-9) * h
                t2, t3 = t * t, t * t * t
                out.append((2 * t3 - 3 * t2 + 1) * a[k] + (t3 - 2 * t2 + t) * ma
                           + (-2 * t3 + 3 * t2) * b[k] + (t3 - t2) * mb)
            return tuple(out)
    return keys[-1][1:]

def loft(bm, path, keys, n=40, segs=32, hint=(1, 0, 0), expo=2.0, bulges=(), round_start=0.0,
         round_end=0.0, cap=True):
    """Tube along a smooth path. keys: [(s_metres_from_start, rx, ry[, ox, oy])]; rx along the frame X
    (hint projected), ry along T x X.  bulges: (s, width, world_dir, amount). Returns created verts."""
    C, L = _cr_path(path, n)
    hint = Vector(hint)
    X = None
    rings, made = [], []
    ex = 2.0 / expo
    for i, c in enumerate(C):
        Tn = (C[min(i + 1, n - 1)] - C[max(i - 1, 0)]).normalized()
        base = hint if X is None else X
        X = (base - base.dot(Tn) * Tn).normalized()
        Y = Tn.cross(X)
        s = L * i / (n - 1)
        v = _hermite(keys, s)
        rx, ry = v[0], v[1]
        ox = v[2] if len(v) > 2 else 0.0
        oy = v[3] if len(v) > 3 else 0.0
        sc = 1.0
        if round_start > 0 and s < round_start:
            sc = math.sqrt(max(0.0, 1 - ((round_start - s) / round_start) ** 2))
        if round_end > 0 and (L - s) < round_end:
            sc = min(sc, math.sqrt(max(0.0, 1 - ((round_end - (L - s)) / round_end) ** 2)))
        sc = max(sc, 0.12)
        ring = []
        for k in range(segs):
            th = 2 * math.pi * k / segs
            ca, sa = math.cos(th), math.sin(th)
            px = math.copysign(abs(ca) ** ex, ca)
            py = math.copysign(abs(sa) ** ex, sa)
            dn = X * ca + Y * sa
            m = 1.0
            for (bs, bw, bdir, amt) in bulges:
                g = math.exp(-((s - bs) / bw) ** 2)
                lobe = max(0.0, dn.dot(Vector(bdir).normalized())) ** 2
                m += amt * g * lobe
            p = c + X * (px * rx * m * sc + ox) + Y * (py * ry * m * sc + oy)
            vv = bm.verts.new(p)
            ring.append(vv)
            made.append(vv)
        rings.append(ring)
    for A, B in zip(rings, rings[1:]):
        for k in range(segs):
            bm.faces.new((A[k], A[(k + 1) % segs], B[(k + 1) % segs], B[k]))
    if cap:
        for ring, rev in ((rings[0], True), (rings[-1], False)):
            ctr = sum((v.co for v in ring), Vector()) / len(ring)
            cv = bm.verts.new(ctr)
            made.append(cv)
            for k in range(segs):
                a, b = ring[k], ring[(k + 1) % segs]
                bm.faces.new((cv, b, a) if rev else (cv, a, b))
    return made

def tube(bm, pts, radii, segs=6, closed=False):
    pts = [Vector(p) for p in pts]
    n = len(pts)
    if n < 2:
        return
    rings, X = [], None
    for i, p in enumerate(pts):
        if closed:
            a, b = pts[i - 1], pts[(i + 1) % n]
        else:
            a, b = pts[max(i - 1, 0)], pts[min(i + 1, n - 1)]
        Tn = (b - a)
        if Tn.length < 1e-9:
            Tn = Vector((0, 0, 1))
        Tn.normalize()
        if X is None:
            h = Vector((0, 0, 1)) if abs(Tn.z) < 0.9 else Vector((1, 0, 0))
            X = (h - h.dot(Tn) * Tn).normalized()
        else:
            X = (X - X.dot(Tn) * Tn).normalized()
        Y = Tn.cross(X)
        r = radii[i] if hasattr(radii, "__len__") else radii
        rings.append([bm.verts.new(p + (X * math.cos(2 * math.pi * k / segs) +
                                        Y * math.sin(2 * math.pi * k / segs)) * r) for k in range(segs)])
    pairs = list(zip(rings, rings[1:]))
    if closed:
        pairs.append((rings[-1], rings[0]))
    for A, B in pairs:
        for k in range(segs):
            try:
                bm.faces.new((A[k], A[(k + 1) % segs], B[(k + 1) % segs], B[k]))
            except ValueError:
                pass

def taper(n, r, r0=0.25, power=0.6):
    return [r * (r0 + (1 - r0) * max(0.0, math.sin(math.pi * i / max(n - 1, 1))) ** power) for i in range(n)]

def resample(pts, n):
    out, _ = _cr_path(pts, n)
    return out

def cut_field(bm, f, eps=1e-7, merge=0.0015):
    """Cut the mesh along the iso-line f(co, vert)=0 and delete the f<0 side (smooth clean borders)."""
    bm.normal_update()
    vals = {}
    for v in bm.verts:
        x = f(v.co, v)
        if abs(x) < eps:
            x = eps
        vals[v] = x
    for e in list(bm.edges):
        a, b = e.verts
        fa, fb = vals[a], vals[b]
        if (fa > 0) != (fb > 0):
            t = fa / (fa - fb)
            ne, nv = bmesh.utils.edge_split(e, a, t)
            vals[nv] = 0.0
    zero = {v for v, x in vals.items() if x == 0.0}
    for face in list(bm.faces):
        zs = [v for v in face.verts if v in zero]
        if len(zs) == 2:
            try:
                bmesh.utils.face_split(face, zs[0], zs[1])
            except Exception:
                pass
    bmesh.ops.delete(bm, geom=[v for v, x in vals.items() if x < 0 and v.is_valid], context="VERTS")
    # collapse sliver edges created near existing vertices (they spike with even-offset solidify)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=merge)
    bmesh.ops.dissolve_degenerate(bm, dist=merge * 0.5, edges=list(bm.edges))
    # remove tiny islands / loose verts
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")

def boundary_loops(bm):
    bedges = [e for e in bm.edges if e.is_boundary]
    adj = {}
    for e in bedges:
        for v in e.verts:
            adj.setdefault(v, []).append(e)
    used, loops = set(), []
    for e0 in bedges:
        if e0 in used:
            continue
        start = e0.verts[0]
        loop, cur, e = [start], start, e0
        closed = False
        while True:
            used.add(e)
            nv = e.other_vert(cur)
            if nv == start:
                closed = True
                break
            loop.append(nv)
            cur = nv
            nxt = [x for x in adj[cur] if x not in used]
            if not nxt:
                break
            e = nxt[0]
        if len(loop) > 4:
            loops.append(([v.co.copy() for v in loop], closed))
    return loops

def smooth_loop(pts, it=2, closed=True):
    P = [p.copy() for p in pts]
    n = len(P)
    for _ in range(it):
        Q = []
        for i in range(n):
            if not closed and (i == 0 or i == n - 1):
                Q.append(P[i])
                continue
            Q.append(P[i] * 0.5 + (P[i - 1] + P[(i + 1) % n]) * 0.25)
        P = Q
    return P

def offset_verts(bm, amount_fn):
    bm.normal_update()
    nrm = {v: v.normal.copy() for v in bm.verts}
    for v in bm.verts:
        v.co += nrm[v] * amount_fn(v.co)


# ================================================================== rig
def _bone_table():
    B = [  # name, head, tail, parent, deform, roll-align (bone Z axis)
        ("root", (0, 0, 0), (0, 0.3, 0), None, False, None),
        ("hips", (0, 0, 0.66), (0, 0, 0.76), "root", True, None),
        ("spine", (0, 0, 0.76), (0, 0, 0.88), "hips", True, None),
        ("chest", (0, 0, 0.88), (0, 0, 1.04), "spine", True, None),
        ("neck", (0, 0.005, 1.04), (0, 0, 1.15), "chest", True, None),
        ("head", (0, 0, 1.15), (0, 0, 1.75), "neck", True, None),
        # antenna curl on top of the head (rigid child; rotate to wiggle)
        ("curl", (0, 0, HEAD_C.z + R_HEAD - 0.01), (0.012, 0, HEAD_C.z + R_HEAD + 0.10), "head", False, (0, -1, 0)),
    ]
    for s, sx in (("L", 1), ("R", -1)):
        W = _wrist(sx)
        F = _hand_frame(sx)[2]
        B += [
            ("shoulder." + s, (sx * 0.03, 0.0, 1.035), (sx * 0.175, 0.01, 1.0), "chest", True, None),
            ("upper_arm." + s, (sx * 0.19, 0.012, 0.985), (sx * 0.228, 0.025, 0.76), "shoulder." + s, True, (0, -1, 0)),
            ("forearm." + s, (sx * 0.228, 0.025, 0.76), tuple(W), "upper_arm." + s, True, (0, -1, 0)),
            ("hand." + s, tuple(W), tuple(W + F * 0.075 * HAND_SCALE), "forearm." + s, True, (-sx, 0, 0)),
            ("thigh." + s, (sx * 0.085, 0, 0.66), (sx * 0.093, -0.012, 0.345), "hips", True, (0, -1, 0)),
            ("shin." + s, (sx * 0.093, -0.012, 0.345), (sx * 0.102, 0.012, 0.075), "thigh." + s, True, (0, -1, 0)),
            ("foot." + s, (sx * 0.102, 0.012, 0.075), (sx * 0.108, -0.115, 0.03), "shin." + s, True, (0, 0, 1)),
        ]
        hand = _hand_geo(sx)
        for fname, (pts, r) in hand["fingers"].items():
            k, m, tip = pts[1], pts[2], pts[-1]
            par = "hand." + s
            zal = tuple(hand["N"]) if fname != "thumb" else tuple((hand["N"] - hand["A"]).normalized())
            B.append(("f_%s_1.%s" % (fname, s), tuple(k), tuple(m), par, True, zal))
            B.append(("f_%s_2.%s" % (fname, s), tuple(m), tuple(tip), "f_%s_1.%s" % (fname, s), True, zal))
    return B

def build_rig(col):
    arm = bpy.data.armatures.new("Hero_RigData")
    rig = bpy.data.objects.new("Hero_Rig", arm)
    col.objects.link(rig)
    arm.display_type = "STICK"
    vl = bpy.context.view_layer
    prev = vl.objects.active
    for o in vl.objects:
        if o.select_get():
            o.select_set(False)
    vl.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for name, h, t, par, deform, zal in _bone_table():
        eb = arm.edit_bones.new(name)
        eb.head, eb.tail = Vector(h), Vector(t)
        if par:
            eb.parent = arm.edit_bones[par]
        eb.use_connect = False
        eb.use_deform = deform
        if zal is not None:
            eb.align_roll(Vector(zal))
    bpy.ops.object.mode_set(mode="OBJECT")
    rig.select_set(False)
    vl.objects.active = prev
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return rig

def bone_parent(ob, rig, bone):
    """Rigid child of a bone, keeping the current world transform (rig must be in rest pose)."""
    bpy.context.view_layer.update()
    mw = ob.matrix_world.copy()
    b = rig.data.bones[bone]
    ob.parent = rig
    ob.parent_type = "BONE"
    ob.parent_bone = bone
    ob.matrix_parent_inverse = (rig.matrix_world @ b.matrix_local @
                                Matrix.Translation((0, b.length, 0))).inverted()
    ob.matrix_basis = mw

def _open_shell_outline(ob):
    """Open cloth shells: even-offset solidify spikes at border vertices -> plain offset."""
    for m in ob.modifiers:
        if m.type == "SOLIDIFY" and m.name == "Outline":
            m.use_even_offset = False

def deform_with(ob, rig):
    ob.parent = rig
    m = ob.modifiers.new("Armature", "ARMATURE")
    m.object = rig
    return m


# ================================================================== skin weights
_INFL = {"hips": (0.13, 0.09, 0.10), "spine": (0.12, 0.085, 0.10), "chest": (0.145, 0.09, 0.12),
         "neck": (0.05, 0.05, 0.06), "head": (0.3, 0.3, 0.3), "shoulder": (0.05, 0.05, 0.05),
         "upper_arm": (0.045,) * 3, "forearm": (0.035,) * 3, "hand": (0.03,) * 3, "thigh": (0.075,) * 3,
         "shin": (0.05,) * 3, "foot": (0.04,) * 3}

def _seg_dist(P, a, b, rad):
    a, b = np.array(a), np.array(b)
    ab = b - a
    t = np.clip(((P - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
    D = (P - (a + t[:, None] * ab)) / np.array(rad)
    return np.sqrt((D * D).sum(1))

def _mesh_arrays(me):
    P = np.zeros(len(me.vertices) * 3)
    me.vertices.foreach_get("co", P)
    E = np.zeros(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", E)
    return P.reshape(-1, 3), E.reshape(-1, 2)

def compute_weights(P, E, bones, power=8.0, smooth_iter=5):
    """bones: list of (name, head, tail, radius3). Returns (names, W[V,B])."""
    D = np.stack([_seg_dist(P, h, t, r) for (_, h, t, r) in bones], 1)
    W = 1.0 / np.maximum(D, 0.05) ** power
    W /= W.sum(1, keepdims=True)
    if E is not None and len(E) and smooth_iter:
        deg = np.zeros(len(P))
        np.add.at(deg, E[:, 0], 1)
        np.add.at(deg, E[:, 1], 1)
        deg = np.maximum(deg, 1)[:, None]
        for _ in range(smooth_iter):
            S = np.zeros_like(W)
            np.add.at(S, E[:, 0], W[E[:, 1]])
            np.add.at(S, E[:, 1], W[E[:, 0]])
            W = 0.5 * W + 0.5 * S / deg
    W[W < 0.02] = 0
    if W.shape[1] > 4:
        idx = np.argsort(W, 1)[:, :-4]
        np.put_along_axis(W, idx, 0, 1)
    W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
    return [b[0] for b in bones], W

def apply_weights(ob, names, W, idx_offset=0):
    for j, nm in enumerate(names):
        vg = ob.vertex_groups.get(nm) or ob.vertex_groups.new(name=nm)
        col = W[:, j]
        nz = np.nonzero(col > 0)[0]
        if not len(nz):
            continue
        q = np.round(col[nz] * 50) / 50
        for val in np.unique(q):
            if val <= 0:
                continue
            sel = (nz[q == val] + idx_offset).tolist()
            vg.add(sel, float(val), "REPLACE")

def make_src(ob):
    """Weight source (KD-tree + dense weight matrix) from an object's vertex groups."""
    me = ob.data
    names = [g.name for g in ob.vertex_groups]
    W = np.zeros((len(me.vertices), len(names)))
    kd = KDTree(len(me.vertices))
    for v in me.vertices:
        kd.insert(v.co, v.index)
        for g in v.groups:
            W[v.index, g.group] = g.weight
    kd.balance()
    return {"kd": kd, "names": names, "W": W}

def transfer_weights(ob, src, pull=0.0):
    """Copy skin weights from the nearest vertices of src (KD-tree, 3-NN average).
    pull: query at co - normal*pull (cloth shells: look up the body point they were offset from)."""
    kd, names, W = src["kd"], src["names"], src["W"]
    me = ob.data
    out = np.zeros((len(me.vertices), len(names)))
    for i, v in enumerate(me.vertices):
        acc, tot = 0, 0.0
        q = v.co - v.normal * pull if pull else v.co
        for (co, j, d) in kd.find_n(q, 3):
            w = 1.0 / max(d, 1e-4)
            acc = acc + W[j] * w
            tot += w
        out[i] = acc / tot
    apply_weights(ob, names, out)

def _body_bones(rig_table):
    out = []
    for name, h, t, par, deform, zal in rig_table:
        base = name.split(".")[0]
        if base in _INFL and not name.startswith("hand"):
            out.append((name, h, t, _INFL[base]))
    return out


# ================================================================== body geometry
def _wrist(sx):
    return Vector((sx * 0.25, 0.0, 0.535))

HAND_SCALE = 1.22

def _hand_frame(sx):
    A = Vector((0.0, -1.0, 0.0))                # across the palm, toward the thumb (front)
    N = Vector((-sx, 0.0, 0.0))                 # palm normal (faces the thigh)
    F = Vector((sx * 0.06, 0.0, -1.0)).normalized()  # finger direction
    return A, N, F

def _hand_geo(sx):
    A, N, F = _hand_frame(sx)
    W = _wrist(sx)
    P = lambda a, n, f: W + (A * a + N * n + F * f) * HAND_SCALE
    fingers = {}
    spec = {"index": (0.025, 0.056, 0.0075), "middle": (0.0085, 0.062, 0.0025),
            "ring": (-0.0085, 0.058, -0.003), "pinky": (-0.0245, 0.047, -0.008)}
    for fname, (a, ln, spread) in spec.items():
        k = 0.074
        curl = {"index": 0.012, "middle": 0.016, "ring": 0.019, "pinky": 0.021}[fname]
        pts = [P(a * 0.9, -0.002, 0.050), P(a, -0.001, k),
               P(a + spread * 0.5, curl * 0.5, k + ln * 0.52),
               P(a + spread, curl * 1.5, k + ln * 0.97)]
        fingers[fname] = (pts, (0.0098 if fname != "pinky" else 0.0088) * HAND_SCALE)
    fingers["thumb"] = ([P(0.016, 0.006, 0.012), P(0.036, 0.013, 0.036), P(0.047, 0.019, 0.060),
                         P(0.050, 0.024, 0.080)], 0.0115 * HAND_SCALE)
    return {"A": A, "N": N, "F": F, "W": W, "P": P, "fingers": fingers}

def _body_bm():
    bm = bmesh.new()
    # torso + neck (crotch -> inside the head)
    z0 = 0.55
    tk = [(0.55, 0.085, 0.07, 0, 0.0), (0.60, 0.122, 0.085, 0, 0.0), (0.66, 0.134, 0.09, 0, 0.0),
          (0.73, 0.122, 0.082, 0, 0.0), (0.785, 0.114, 0.079, 0, 0.0), (0.85, 0.126, 0.085, 0, -0.003),
          (0.92, 0.141, 0.091, 0, -0.006), (0.975, 0.146, 0.088, 0, -0.004), (1.01, 0.132, 0.078, 0, 0.0),
          (1.04, 0.098, 0.066, 0, 0.003), (1.07, 0.06, 0.054, 0, 0.004), (1.10, 0.052, 0.050, 0, 0.002),
          (1.16, 0.048, 0.048, 0, 0.0), (1.25, 0.048, 0.048, 0, 0.0)]
    keys = [(z - z0, rx, ry, ox, oy) for (z, rx, ry, ox, oy) in tk]
    loft(bm, [(0, 0, 0.55), (0, 0, 0.8), (0, 0, 1.0), (0, 0, 1.25)], keys, n=60, segs=40, expo=2.25,
         bulges=[(0.92 - z0, 0.05, (0, -1, 0.2), 0.05), (0.66 - z0, 0.05, (0, 1, 0), 0.06)])
    for sx in (1, -1):
        # trapezius / clavicle bridge
        loft(bm, [(sx * 0.02, 0.006, 1.075), (sx * 0.09, 0.008, 1.05), (sx * 0.165, 0.008, 1.012)],
             [(0, 0.04, 0.038), (0.08, 0.036, 0.04), (0.16, 0.044, 0.044)], n=20, segs=20, hint=(0, 0, 1))
        # arm: shoulder -> wrist
        W = _wrist(sx)
        path = [(sx * 0.14, 0.006, 1.0), (sx * 0.19, 0.012, 0.975), (sx * 0.214, 0.02, 0.87),
                (sx * 0.228, 0.025, 0.76), (sx * 0.24, 0.016, 0.65), tuple(W + Vector((0, 0, -0.01)))]
        ak = [(0.0, 0.046, 0.046), (0.045, 0.054, 0.052), (0.095, 0.047, 0.045), (0.16, 0.039, 0.040),
              (0.22, 0.035, 0.036), (0.258, 0.031, 0.032), (0.30, 0.036, 0.034), (0.36, 0.033, 0.030),
              (0.44, 0.027, 0.024), (0.50, 0.024, 0.021)]
        loft(bm, path, ak, n=56, segs=28, hint=(1, 0, 0), expo=2.0,
             bulges=[(0.16, 0.045, (0, -1, 0), 0.20), (0.13, 0.05, (0, 1, 0), 0.08),
                     (0.31, 0.04, (sx, -0.6, 0), 0.12), (0.05, 0.04, (sx, 0, 0.5), 0.06)])
        # leg: hip -> ankle
        lp = [(sx * 0.075, 0.0, 0.70), (sx * 0.085, -0.004, 0.55), (sx * 0.093, -0.012, 0.345),
              (sx * 0.099, 0.0, 0.19), (sx * 0.102, 0.012, 0.05)]
        lk = [(0.0, 0.080, 0.080), (0.10, 0.078, 0.080), (0.20, 0.066, 0.068), (0.30, 0.052, 0.054),
              (0.36, 0.046, 0.047), (0.42, 0.045, 0.047), (0.50, 0.045, 0.050), (0.58, 0.036, 0.036),
              (0.67, 0.030, 0.031)]
        loft(bm, lp, lk, n=56, segs=28, hint=(1, 0, 0),
             bulges=[(0.48, 0.05, (0, 1, 0), 0.18), (0.18, 0.06, (0, -1, 0), 0.06),
                     (0.355, 0.02, (0, -1, 0), 0.10), (0.47, 0.05, (-sx, 0.4, 0), 0.08)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

def _remesh(ob, voxel=0.0058, smooth_it=4):
    r = ob.modifiers.new("Remesh", "REMESH")
    r.mode = "VOXEL"
    r.voxel_size = voxel
    r.adaptivity = 0.0
    s = ob.modifiers.new("Smooth", "LAPLACIANSMOOTH")
    s.iterations = smooth_it
    s.lambda_factor = 0.6
    s.use_volume_preserve = True
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    bpy.data.meshes.remove(old)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    return ob


# ================================================================== clothes fields
def _sstep(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)

def _tank_field(co, v):
    x, y, z = abs(co.x), co.y, co.z
    f_hem = z - TANK_HEM
    f_arm = 0.172 - x
    f_hole = math.sqrt(((x - 0.20) / 0.088) ** 2 + ((z - 0.99) / 0.125) ** 2) - 1.0
    dz = 0.118 + (0.06 - 0.118) * _sstep(-0.03, 0.03, y)
    f_neck = math.sqrt((x / 0.07) ** 2 + ((z - 1.078) / dz) ** 2) - 1.0
    f_top = 1.075 - z
    return min(f_hem, f_arm, f_hole * 0.1, f_neck * 0.1, f_top)

TANK_HEM, PANTS_TOP, SASH_Z = 0.625, 0.68, (0.632, 0.692)

def _pants_field(co, v):
    x, z = abs(co.x), co.z
    return min(PANTS_TOP - z, z - 0.085, 0.18 - x)

def _sash_field(co, v):
    x, z = abs(co.x), co.z
    return min(z - SASH_Z[0], SASH_Z[1] - z, 0.18 - x)


# ================================================================== face
def _proj(u, v, off):
    tu, tv = u / R_HEAD, v / R_HEAD
    d = Vector((math.sin(tu) * math.cos(tv), -math.cos(tu) * math.cos(tv), math.sin(tv)))
    return d * (R_HEAD + off)

def _polar_topo(segs=48, rings=4):
    faces = []
    for k in range(segs):
        faces.append((0, 1 + k, 1 + (k + 1) % segs))
    for r in range(rings - 1):
        a0, b0 = 1 + r * segs, 1 + (r + 1) * segs
        for k in range(segs):
            faces.append((a0 + k, b0 + k, b0 + (k + 1) % segs, a0 + (k + 1) % segs))
    return faces

def _polar_pts(center, rfunc, side=1, segs=48, rings=4, warp=None):
    cu, cv = center
    pts = [(cu, cv)]
    for r in range(rings):
        fr = (r + 1) / rings
        for k in range(segs):
            th = 2 * math.pi * k / segs
            rr = rfunc(th) * fr
            u, v = cu + side * math.cos(th) * rr, cv + math.sin(th) * rr
            if warp:
                u, v = warp(u, v)
            pts.append((u, v))
    return pts

def _ribbon_topo(n):
    return [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(n - 1)]

def _ribbon_pts(center_pts, widths):
    n = len(center_pts)
    out = []
    for i in range(n):
        a = center_pts[max(i - 1, 0)]
        b = center_pts[min(i + 1, n - 1)]
        tx, ty = b[0] - a[0], b[1] - a[1]
        l = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / l, tx / l
        w = widths[i] * 0.5
        out.append((center_pts[i][0] + nx * w, center_pts[i][1] + ny * w))
        out.append((center_pts[i][0] - nx * w, center_pts[i][1] - ny * w))
    return out

def _capw(n, W, inner_boost=0.0):
    out = []
    for i in range(n):
        t = i / (n - 1)
        cap = max(0.0, 1 - abs(2 * t - 1) ** 5) ** 0.5
        out.append(W * (1 + inner_boost * (1 - t)) * cap + 0.0006)
    return out

def _face_obj(name, base_pts, faces, keys, off, mat, head, col):
    me = bpy.data.meshes.new(name)
    me.from_pydata([_proj(u, v, off) for (u, v) in base_pts], [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    me.materials.append(mat)
    ob.parent = head
    ob.visible_shadow = False
    if keys:
        ob.shape_key_add(name="Basis", from_mix=False)
        for kname, pts in keys.items():
            kb = ob.shape_key_add(name=kname, from_mix=False)
            kb.value = 0.0          # Blender 5 creates new keys at 1.0
            kb.slider_min = 0.0
            flat = []
            for (u, v) in pts:
                flat.extend(_proj(u, v, off))
            kb.data.foreach_set("co", flat)
    return ob

def _ell_r(hw, hh, top=None, bot=None, n=2.0):
    def r(th):
        c, s = math.cos(th), math.sin(th)
        re = (abs(c / hw) ** n + abs(s / hh) ** n) ** (-1.0 / n)
        if top:
            v0, k = top
            d = s - k * c
            if d > 1e-6:
                re = min(re, v0 / d)
        if bot:
            v0, k = bot
            d = s - k * c
            if d < -1e-6:
                re = min(re, v0 / d)
        return max(re, 1e-5)
    return r

EYE_U, EYE_V = 0.097, 0.034

def _eye_states():
    return {
        "basis": dict(r=_ell_r(0.031, 0.044)),
        "angry": dict(r=_ell_r(0.034, 0.045, top=(ANGRY_CUT, ANGRY_SLOPE))),
        "surprised": dict(r=_ell_r(0.029, 0.047)),
        "strained": dict(r=_ell_r(0.035, 0.044, top=(0.005, 0.25), bot=(-0.010, 0.05))),
        "blink": dict(r=_ell_r(0.034, 0.044, top=(0.0028, 0.0), bot=(-0.0028, 0.0))),
    }

ANGRY_CUT, ANGRY_SLOPE = 0.017, 0.45      # ref 07: flat lid cut, inner side lower

def _lid_line(state):
    """centreline in eye-local coords (u' outward, v' up) + width"""
    n = 20
    if state in ("basis", "surprised"):
        hw, hh, add, a0, a1, W = ((0.031, 0.044, 0.005, 0.12, 2.75, 0.0045) if state == "basis"
                                  else (0.029, 0.047, 0.012, 0.55, 2.55, 0.0036))
        pts = []
        for i in range(n):
            th = a0 + (a1 - a0) * i / (n - 1)
            pts.append(((hw + add) * math.cos(th), (hh + add) * math.sin(th)))
        return pts, W
    if state == "angry":
        return [(u, ANGRY_CUT + ANGRY_SLOPE * u + 0.003) for u in np.linspace(-0.034, 0.046, n)], 0.0095
    if state == "strained":
        return [(u, 0.005 + 0.25 * u + 0.002) for u in np.linspace(-0.037, 0.044, n)], 0.0095
    # blink
    return [(u, -0.0045 * (1 - (u / 0.038) ** 2) + 0.001) for u in np.linspace(-0.038, 0.040, n)], 0.007

def _brow_line(state):
    n = 24
    S = {"basis": ((0.045, 0.110), (0.152, 0.118), 0.010, 0.0180),
         "angry": ((0.040, 0.076), (0.160, 0.140), 0.003, 0.0185),
         "surprised": ((0.048, 0.142), (0.150, 0.148), 0.016, 0.0165),
         "strained": ((0.034, 0.070), (0.162, 0.124), -0.006, 0.0215)}[state]
    (u0, v0), (u1, v1), arch, W = S
    pts = []
    for i in range(n):
        t = i / (n - 1)
        pts.append((u0 + (u1 - u0) * t, v0 + (v1 - v0) * t + arch * math.sin(math.pi * t)))
    return pts, W

def build_face(head, col, mats):
    face = {}
    ink, white, mouth_m, teeth_m = mats["ink"], mats["white"], mats["mouth"], mats["teeth"]
    st = _eye_states()
    look = 0.013
    for side, sx in (("L", 1), ("R", -1)):
        ec = (sx * EYE_U, EYE_V)
        # --- eye
        topo = _polar_topo(48, 4)
        base = _polar_pts(ec, st["basis"]["r"], sx)
        keys = {k: _polar_pts(ec, st[k]["r"], sx) for k in ("angry", "surprised", "strained", "blink")}
        keys["look_l"] = _polar_pts((ec[0] - look, ec[1]), st["basis"]["r"], sx)
        keys["look_r"] = _polar_pts((ec[0] + look, ec[1]), st["basis"]["r"], sx)
        face["eye_" + side] = _face_obj("Hero_Eye." + side, base, topo, keys, 0.0030, ink, head, col)
        # --- catchlight (same screen side for both eyes)
        cdat = {"basis": (-0.011, 0.019, 0.0085), "angry": (-0.011, 0.0035, 0.0062),
                "surprised": (-0.010, 0.024, 0.0095), "strained": (0.0, 0.0, 0.00001),
                "blink": (0.0, -0.002, 0.00001)}
        ctopo = _polar_topo(24, 2)
        def cpts(k, du=0.0):
            cu, cv, cr = cdat[k]
            return _polar_pts((ec[0] + cu + du, ec[1] + cv), lambda th: cr, 1, 24, 2)
        ckeys = {k: cpts(k) for k in ("angry", "surprised", "strained", "blink")}
        ckeys["look_l"], ckeys["look_r"] = cpts("basis", -look), cpts("basis", look)
        face["catch_" + side] = _face_obj("Hero_Catch." + side, cpts("basis"), ctopo, ckeys, 0.0046, white, head, col)
        # --- upper lid line
        def lpts(k, du=0.0):
            c, W = _lid_line(k)
            pts = [(ec[0] + sx * u + du, ec[1] + v) for (u, v) in c]
            return _ribbon_pts(pts, _capw(len(pts), W))
        lkeys = {k: lpts(k) for k in ("angry", "surprised", "strained", "blink")}
        lkeys["look_l"], lkeys["look_r"] = lpts("basis", -look), lpts("basis", look)
        face["lid_" + side] = _face_obj("Hero_Lid." + side, lpts("basis"), _ribbon_topo(20), lkeys, 0.0040, ink, head, col)
        # --- brow
        def bpts(k):
            c, W = _brow_line(k)
            pts = [(sx * u, v) for (u, v) in c]
            return _ribbon_pts(pts, _capw(len(pts), W, inner_boost=0.06))
        bkeys = {k: bpts(k) for k in ("angry", "surprised", "strained")}
        face["brow_" + side] = _face_obj("Hero_Brow." + side, bpts("basis"), _ribbon_topo(24), bkeys, 0.0042, ink, head, col)
    # --- mouth (one morphing shape)
    mc = (0.0, -0.084)
    def mpts(hw, hh, n, bend=0.0, dv=0.0, scale=1.0):
        r = _ell_r(hw * scale, hh * scale, n=n)
        return _polar_pts((mc[0], mc[1] + dv), r, 1, 48, 3, warp=lambda u, v: (u, v + bend * u * u))
    mtopo = _polar_topo(48, 3)
    # ref 07: small flat rounded dash
    mkeys = {"angry": mpts(0.034, 0.0068, 3), "surprised": mpts(0.024, 0.031, 2, dv=-0.008),
             "strained": mpts(0.051, 0.0215, 5)}
    face["mouth"] = _face_obj("Hero_Mouth", mpts(0.029, 0.0062, 3), mtopo, mkeys, 0.0030, mouth_m, head, col)
    face["teeth"] = _face_obj("Hero_Teeth", mpts(0.03, 0.01, 5, scale=0.001), mtopo,
                              {"strained": mpts(0.0465, 0.0175, 5)}, 0.0037, teeth_m, head, col)
    # tooth separation lines
    segsL = []
    for u in (-0.032, -0.016, 0.0, 0.016, 0.032):
        hh = 0.0175 * max(0.0, 1 - (abs(u) / 0.0465) ** 5) ** 0.2
        segsL.append([(u, mc[1] - hh + 0.001 * i / 5 * 0) for i in range(1)] and
                     [(u, mc[1] - hh + 2 * hh * i / 5) for i in range(6)])
    segsL.append([(u, mc[1]) for u in np.linspace(-0.045, 0.045, 12)])
    pts_full, topo_t = [], []
    for sgm in segsL:
        o = len(pts_full)
        pts_full += _ribbon_pts(sgm, [0.0024] * len(sgm))
        topo_t += [tuple(i + o for i in f) for f in _ribbon_topo(len(sgm))]
    collapsed = [mc] * len(pts_full)
    face["tooth_lines"] = _face_obj("Hero_ToothLines", collapsed, topo_t, {"strained": pts_full}, 0.0044, ink, head, col)
    # effort wrinkles between the brows
    wl, wt = [], []
    for sx in (1, -1):
        c = [(sx * (0.016 - 0.0045 * math.sin(math.pi * t) - 0.003 * t), 0.082 + 0.03 * t) for t in np.linspace(0, 1, 8)]
        o = len(wl)
        wl += _ribbon_pts(c, _capw(8, 0.0032))
        wt += [tuple(i + o for i in f) for f in _ribbon_topo(8)]
    face["wrinkle"] = _face_obj("Hero_Wrinkle", [(0.0, 0.095)] * len(wl), wt, {"strained": wl}, 0.0042, ink, head, col)
    return face


# ================================================================== props: headband, cuffs, shoes
def _rounded_box(bm, hx, hy, hz, bev, M=Matrix()):
    geom = bmesh.ops.create_cube(bm, size=1.0)
    vs = geom["verts"]
    for v in vs:
        v.co = Vector((v.co.x * 2 * hx, v.co.y * 2 * hy, v.co.z * 2 * hz))
    edges = list({e for v in vs for e in v.link_edges})
    bmesh.ops.bevel(bm, geom=vs + edges, offset=bev, segments=4, profile=0.5, affect="EDGES", clamp_overlap=True)
    vs2 = list({v for f in bm.faces for v in f.verts})
    bmesh.ops.transform(bm, matrix=M, verts=[v for v in bm.verts])
    return vs2

def build_antenna(rig, col, mats):
    """Single black curl on a short stem on top of the head (ref 04), rigid on bone 'curl'."""
    top = HEAD_C + Vector((0, 0, R_HEAD - 0.012))
    c = top + Vector((0.030, 0, 0.098))          # spiral centre
    r0, sweep = 0.034, 2.25 * math.pi
    stem = [top, top + Vector((-0.003, 0, 0.035)), top + Vector((-0.004, 0, 0.07))]
    spiral = []
    for i in range(70):
        t = i / 69
        th = math.pi - sweep * t                  # start on the left of the circle, go up/over to the right
        r = r0 * (1 - 0.72 * t)
        spiral.append(c + Vector((r * math.cos(th), 0, r * math.sin(th))))
    pts = resample(stem + spiral, 90)
    rad = [0.0068 * (1 - 0.35 * (i / 89) ** 1.5) for i in range(90)]
    rad[-1] *= 0.8
    bm = bmesh.new()
    tube(bm, pts, rad, 12)
    ob = _mesh_obj("Hero_Antenna", bm, col)
    ob.data.materials.append(mats["ink"])
    bone_parent(ob, rig, "curl")
    return ob

# ---------------------------------------------------------------- hand-painted worn iron (ref 08)
def _srgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])

def _value_noise(rng, size, cells):
    g = rng.random((cells + 1, cells + 1))
    x = np.linspace(0, cells, size, endpoint=False)
    i = x.astype(int)
    f = x - i
    f = f * f * (3 - 2 * f)
    a = g[np.ix_(i, i)] * (1 - f)[None, :] + g[np.ix_(i, i + 1)] * f[None, :]
    b = g[np.ix_(i + 1, i)] * (1 - f)[None, :] + g[np.ix_(i + 1, i + 1)] * f[None, :]
    return a * (1 - f)[:, None] + b * f[:, None]

def _disc(img, cx, cy, r, col):
    S = img.shape[0]
    x0, x1 = int(max(0, cx - r - 1)), int(min(S, cx + r + 2))
    y0, y1 = int(max(0, cy - r - 1)), int(min(S, cy + r + 2))
    if x0 >= x1 or y0 >= y1:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1]
    m = (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r
    img[y0:y1, x0:x1][m] = col

def _stroke(img, pts, r, col):
    for (a, b) in zip(pts, pts[1:]):
        n = int(max(abs(b[0] - a[0]), abs(b[1] - a[1]))) + 1
        for t in np.linspace(0, 1, n):
            _disc(img, a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, r, col)

def cuff_paint_image(size=1024, seed=7):
    """Posterised mottled slate + scratches (light edge over dark groove) + clustered rust specks."""
    name = "Hero_CuffPaint"
    if name in bpy.data.images:
        return bpy.data.images[name]
    rng = np.random.default_rng(seed)
    n = (_value_noise(rng, size, 6) * 0.55 + _value_noise(rng, size, 14) * 0.3 + _value_noise(rng, size, 40) * 0.15)
    n = (n - n.min()) / (n.max() - n.min())
    img = np.empty((size, size, 3))
    img[:] = _srgb(SLATE)
    img[n < 0.36] = _srgb(SLATE_DK)
    img[n > 0.66] = _srgb(SLATE_LT)
    # faint mid-dark blotches inside the base (painted look)
    img[(n > 0.47) & (n < 0.50)] = _srgb(SLATE) * 0.9 + _srgb(SLATE_DK) * 0.1
    groove, edge = _srgb("#1e2236"), _srgb(SCRATCH_LT)
    for _ in range(46):                                     # scratches
        x, y = rng.random(2) * size
        ang = rng.normal(0.5, 0.7)
        ln = rng.uniform(40, 190)
        bend = rng.normal(0, 0.15)
        pts = []
        for t in np.linspace(0, 1, 8):
            a = ang + bend * t
            pts.append((x + math.cos(a) * ln * t, y + math.sin(a) * ln * t))
        w = rng.uniform(1.6, 3.0)
        nx, ny = -math.sin(ang), math.cos(ang)
        _stroke(img, [(p[0] + nx * w * 1.2, p[1] + ny * w * 1.2) for p in pts], w * 0.8, edge)
        _stroke(img, pts, w, groove)
    rust, rust_dk = _srgb(RUST), _srgb(RUST_DK)
    for _ in range(16):                                     # rust clusters
        cx, cy = rng.random(2) * size
        spread = rng.uniform(12, 45)
        for _k in range(int(rng.uniform(12, 45))):
            px, py = rng.normal(cx, spread), rng.normal(cy, spread * 0.8)
            r = abs(rng.normal(3.0, 2.2)) + 1.0
            _disc(img, px % size, py % size, r, rust_dk if rng.random() < 0.35 else rust)
            if r > 3.5:
                _disc(img, px % size + r * 0.25, py % size + r * 0.25, r * 0.45, rust_dk)
    im = bpy.data.images.new(name, size, size, alpha=False)
    rgba = np.concatenate([img, np.ones((size, size, 1))], 2)
    im.pixels.foreach_set(rgba.astype(np.float32).ravel())
    im.pack()
    return im

def cuff_material(name="Hero_Cuff", scale=7.0, offset=(0, 0, 0)):
    img = cuff_paint_image()
    def base(nt):
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (scale, scale, scale)
        mp.inputs["Location"].default_value = offset
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        tx = nt.nodes.new("ShaderNodeTexImage")
        tx.image = img
        tx.projection = "BOX"
        tx.projection_blend = 0.18
        nt.links.new(mp.outputs["Vector"], tx.inputs["Vector"])
        return tx.outputs["Color"]
    return T.toon(name, SLATE, base=base, rim=True, hi=False)

def _text_mesh(name, body, size, col, extrude=0.0028, bevel=0.0007):
    tob = T.text(name + "_tmp", body, bpy.data.materials.get("Hero_FaceInk"), (0, 0, 0), (0, 0, 0), size,
                 extrude=extrude)
    tob.data.bevel_depth = bevel
    tob.data.bevel_resolution = 1
    tob.data.space_character = 1.06
    tob.data.align_y = "CENTER"
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tob.evaluated_get(dg))
    bpy.data.objects.remove(tob, do_unlink=True)
    me.materials.clear()
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob

def _cuff_frame(sx, kind):
    if kind == "wrist":
        A, N, F = _hand_frame(sx)
        ctr = _wrist(sx) - F * 0.036
        bone = "forearm." + ("L" if sx > 0 else "R")
        ext = (0.068, 0.062, 0.050)          # across (front face), palm-normal, along limb
    else:
        A, N, F = Vector((0, -1, 0)), Vector((-sx, 0, 0)), Vector((0, 0, -1))
        ctr = Vector((sx * 0.102, 0.008, 0.112))
        bone = "shin." + ("L" if sx > 0 else "R")
        ext = (0.070, 0.064, 0.046)
    return A, N, F, ctr, bone, ext

def build_cuff(sx, rig, col, mats, kind="wrist"):
    A, N, F, ctr, bone, (CX, CY, CZ) = _cuff_frame(sx, kind)
    s = "L" if sx > 0 else "R"
    tag = "" if kind == "wrist" else "Ankle"
    M3 = Matrix((A, N, F)).transposed()        # columns = A, N, F
    if M3.determinant() < 0:                   # keep it a proper rotation for the mirrored side
        M3 = Matrix((A, -N, F)).transposed()
    M = M3.to_4x4()
    inv = Matrix.Translation(ctr).inverted()
    objs = []
    def child(o):
        o.parent = ob
        o.matrix_parent_inverse = inv
        objs.append(o)
    bm = bmesh.new()
    _rounded_box(bm, CX, CY, CZ, 0.021, M)
    ob = _mesh_obj("Hero_%sCuff.%s" % (tag, s), bm, col)
    key = "cuff_%s_%s" % (kind, s)
    if key not in mats:
        off = (0.13 * (1 if sx > 0 else 2) + (0.4 if kind == "ankle" else 0), 0.27 * (1 if sx > 0 else 3), 0.11)
        mats[key] = cuff_material("Hero_Cuff_%s%s" % (kind.capitalize(), s), 7.0, off)
    T.finish(ob, ob.name, mats[key], ctr, (0, 0, 0), OL_SMALL * 1.35, True, 0, None)
    bone_parent(ob, rig, bone)
    objs.append(ob)
    # chunky strap ring at the limb-root end + clasp/buckle plate on the outer side
    bm = bmesh.new()
    _rounded_box(bm, CX + 0.003, CY + 0.003, 0.0105, 0.012, Matrix.Translation(-F * (CZ - 0.017)) @ M)
    strap = _mesh_obj(ob.name.replace("Cuff", "CuffStrap"), bm, col)
    T.finish(strap, strap.name, mats["strap"], ctr, (0, 0, 0), OL_SMALL, True, 0, None)
    child(strap)
    lat = -N                                    # outer side of the limb
    bm = bmesh.new()
    Mc = Matrix.Translation(lat * (CY + 0.006) - F * (CZ - 0.017)) @ M
    _rounded_box(bm, 0.021, 0.0055, 0.019, 0.004, Mc)
    clasp = _mesh_obj(ob.name.replace("Cuff", "CuffClasp"), bm, col)
    T.finish(clasp, clasp.name, mats["clasp"], ctr, (0, 0, 0), OL_SMALL * 0.8, True, 0, None)
    child(clasp)
    bm = bmesh.new()                            # hinge pin + two knuckles
    for da in (-0.016, 0.016):
        p0 = lat * (CY + 0.009) - F * (CZ - 0.017) + A * da      # relative to ctr (object origin)
        tube(bm, [p0 - F * 0.013, p0 + F * 0.013], 0.0042, 10)
    pin = _mesh_obj(ob.name.replace("Cuff", "CuffHinge"), bm, col)
    T.finish(pin, pin.name, mats["clasp"], ctr, (0, 0, 0), OL_SMALL * 0.7, True, 0, None)
    child(pin)
    # embossed "1000 LB": lighter raised letters with a dark drop shadow, on the front face (A)
    up = -F
    out = A
    rx = up.cross(out).normalized()
    up = out.cross(rx).normalized()
    R = Matrix((rx, up, out)).transposed().to_4x4()
    size = 0.0235
    for nm, mat, d_up, d_rx, d_out, ol in (("CuffTextShadow", mats["letter_sh"], -0.0022, 0.0016, 0.0006, 0.0),
                                           ("CuffText", mats["letter"], 0.0, 0.0, 0.0017, 0.0011)):
        t = _text_mesh(ob.name.replace("Cuff", nm), "1000 LB", size, col)
        t.data.transform(R)
        T.finish(t, t.name, mat, ctr + out * (CX + d_out) + up * (0.004 + d_up) + rx * d_rx, (0, 0, 0),
                 ol, False, 0, None)
        _open_shell_outline(t)
        t.visible_shadow = False
        child(t)
    return objs

def build_shoe(sx, rig, col, mats):
    s = "L" if sx > 0 else "R"
    x = sx * 0.106
    objs = []
    path = [(x, 0.075, 0.075), (x, 0.0, 0.074), (sx * 0.108, -0.08, 0.06), (sx * 0.11, -0.150, 0.052)]
    keys = [(0.0, 0.050, 0.040, -0.004), (0.035, 0.056, 0.046, 0.0), (0.09, 0.054, 0.049, -0.004),
            (0.15, 0.040, 0.052, -0.012), (0.20, 0.031, 0.050, -0.017), (0.235, 0.028, 0.046, -0.019)]
    bm = bmesh.new()
    loft(bm, path, keys, n=36, segs=32, hint=(0, 0, 1), expo=2.4, round_start=0.03, round_end=0.035)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    up = _mesh_obj("Hero_Shoe." + s, bm, col)
    T.finish(up, up.name, mats["shoe"], (0, 0, 0), (0, 0, 0), OL_SMALL * 1.1, True, 0, None)
    objs.append(up)
    # sole
    bm = bmesh.new()
    sp = [(x, 0.088, 0.017), (x, 0.0, 0.017), (sx * 0.108, -0.09, 0.017), (sx * 0.11, -0.168, 0.017)]
    sk = [(0.0, 0.016, 0.042), (0.05, 0.016, 0.050), (0.13, 0.016, 0.052), (0.2, 0.016, 0.053), (0.26, 0.016, 0.048)]
    loft(bm, sp, sk, n=30, segs=28, hint=(0, 0, 1), expo=4.0, round_start=0.04, round_end=0.045)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    so = _mesh_obj("Hero_ShoeSole." + s, bm, col)
    T.finish(so, so.name, mats["shoe_sole"], (0, 0, 0), (0, 0, 0), OL_SMALL, True, 0, None)
    objs.append(so)
    # v6: simple dark shoes (ankle cuffs + grass hide the top), no socks/laces
    for o in objs:
        bone_parent(o, rig, "foot." + s)
    return objs


# ================================================================== hands
def build_hand(sx, rig, col, mats):
    s = "L" if sx > 0 else "R"
    g = _hand_geo(sx)
    A, N, F, W, P = g["A"], g["N"], g["F"], g["W"], g["P"]
    bm = bmesh.new()
    parts = []
    # palm
    n0 = len(bm.verts)
    hs = HAND_SCALE
    loft(bm, [P(0, 0, 0.0), P(0.002, 0.001, 0.04), P(0.0, 0.0, 0.082)],
         [(s_ * hs, a_ * hs, b_ * hs) for (s_, a_, b_) in
          [(0.0, 0.026, 0.019), (0.03, 0.034, 0.020), (0.06, 0.037, 0.019), (0.082, 0.036, 0.016)]],
         n=18, segs=28, hint=A, expo=2.6, round_end=0.014 * hs)
    parts.append(("palm", n0, len(bm.verts)))
    for fname, (pts, r) in g["fingers"].items():
        n0 = len(bm.verts)
        if fname == "thumb":
            keys = [(0.0, r * 1.25, r * 1.1), (0.03 * hs, r * 1.05, r), (0.08 * hs, r * 0.95, r * 0.9)]
        else:
            keys = [(0.0, r, r * 0.95), (0.05 * hs, r * 0.98, r * 0.92), (0.09 * hs, r * 0.92, r * 0.88)]
        loft(bm, pts, keys, n=22, segs=16, hint=A, round_end=r * 0.95, round_start=0.004)
        parts.append((fname, n0, len(bm.verts)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _mesh_obj("Hero_Hand." + s, bm, col)
    # weights per part
    Pm, _ = _mesh_arrays(ob.data)
    tab = {b[0]: b for b in _bone_table()}
    for pname, a0, a1 in parts:
        if pname == "palm":
            apply_weights(ob, ["hand." + s], np.ones((a1 - a0, 1)), a0)
            continue
        bl = []
        for bn, rr in (("hand." + s, 0.03), ("f_%s_1.%s" % (pname, s), 0.012), ("f_%s_2.%s" % (pname, s), 0.012)):
            _, h, t, *_ = tab[bn]
            bl.append((bn, h, t, (rr,) * 3))
        names, Wt = compute_weights(Pm[a0:a1], None, bl, power=8, smooth_iter=0)
        apply_weights(ob, names, Wt, a0)
    deform_with(ob, rig)
    T.finish(ob, ob.name, mats["skin"], (0, 0, 0), (0, 0, 0), OL_HAND, True, 0, rig)
    _open_shell_outline(ob)
    return ob


# ================================================================== inner muscle lines
def _line_defs(sx):
    s = sx
    L = [
        [(s * 0.045, -0.02, 1.15), (s * 0.033, -0.04, 1.10), (s * 0.014, -0.05, 1.058)],          # neck tendon
        [(s * 0.016, -0.065, 1.036), (s * 0.06, -0.07, 1.042), (s * 0.10, -0.062, 1.044), (s * 0.13, -0.045, 1.032)],  # collarbone
        [(s * 0.168, -0.05, 1.0), (s * 0.196, -0.05, 0.95), (s * 0.212, -0.04, 0.905)],          # deltoid front
        [(s * 0.236, 0.012, 0.975), (s * 0.248, 0.02, 0.93), (s * 0.245, 0.025, 0.885)],         # deltoid back
        [(s * 0.198, -0.035, 0.865), (s * 0.204, -0.045, 0.815)],                               # biceps
        [(s * 0.205, -0.025, 0.778), (s * 0.222, -0.035, 0.77), (s * 0.24, -0.028, 0.776)],      # elbow crease
        [(s * 0.255, -0.015, 0.735), (s * 0.262, -0.02, 0.68), (s * 0.26, -0.016, 0.62)],        # forearm
        [(s * 0.024, -0.06, 1.06), (s * 0.012, -0.066, 1.03), (s * 0.004, -0.07, 1.0)],          # sternum V (ref 04)
    ]
    return L

def build_lines(body_bm, col, mats):
    bvh = BVHTree.FromBMesh(body_bm)
    bm = bmesh.new()
    for sx in (1, -1):
        for pts in _line_defs(sx):
            P = resample(pts, 10)
            Q = []
            for p in P:
                loc, nrm, i, d = bvh.find_nearest(p)
                Q.append(loc + nrm * 0.0006)
            tube(bm, Q, taper(10, 0.0019, 0.15, 0.7), 6)
    ob = _mesh_obj("Hero_SkinLines", bm, col)
    ob.data.materials.append(mats["skin_line"])
    ob.visible_shadow = False
    return ob


# ================================================================== clothes
def _shell(body_bm, name, field, off_fn, col):
    bm = body_bm.copy()
    cut_field(bm, field)
    offset_verts(bm, off_fn)
    loops = boundary_loops(bm)
    ob = _mesh_obj(name, bm, col)
    return ob, loops

def _edge_lines(loops, name, col, mat, r=0.0021):
    bm = bmesh.new()
    for pts, closed in loops:
        P = smooth_loop(pts, 2, closed)
        if len(P) > 400:
            P = P[::2]
        tube(bm, P, r, 6, closed)
    ob = _mesh_obj(name, bm, col)
    ob.data.materials.append(mat)
    ob.visible_shadow = False
    return ob

def _stitched_patch(shell, name, pc, hw, hh, ang_deg, col, stitch_mat, rough=0.0):
    """Patch mesh projected on a cloth shell + border line + dashed stitches. Returns (patch, stitch)."""
    tb = bmesh.new()
    tb.from_mesh(shell.data)
    bvh = BVHTree.FromBMesh(tb)
    loc, nrm, i, d = bvh.find_nearest(pc)
    nrm = Vector((nrm.x, nrm.y, 0)).normalized()
    tu = Vector((0, 0, 1)).cross(nrm).normalized()
    tv = nrm.cross(tu).normalized()
    ang = math.radians(ang_deg)
    cu, cv = math.cos(ang), math.sin(ang)
    tu, tv = tu * cu + tv * cv, -tu * cv + tv * cu
    def onsurf(a, b, off):
        l2, n2, _, _ = bvh.find_nearest(loc + tu * a + tv * b)
        return l2 + n2 * off
    base_r = _ell_r(hw, hh, n=8)
    r_rect = (lambda th: base_r(th) * (1 + rough * math.sin(th * 7 + 1.3) * math.sin(th * 3))) if rough else base_r
    ring_pts = _polar_pts((0, 0), r_rect, 1, 64, 4)
    pb = bmesh.new()
    vs = [pb.verts.new(onsurf(a, b, 0.0016)) for (a, b) in ring_pts]
    for f in _polar_topo(64, 4):
        pb.faces.new([vs[k] for k in f])
    patch = _mesh_obj(name, pb, col)
    sb = bmesh.new()
    tube(sb, [onsurf(a, b, 0.0018) for (a, b) in ring_pts[-64:]], 0.0018, 6, True)
    r_in = (lambda th: r_rect(th) - 0.0055)
    inner = _polar_pts((0, 0), r_in, 1, 140, 1)[1:]
    for k in range(0, 140, 4):          # dashed stitch line
        tube(sb, [onsurf(*inner[(k + j) % 140], 0.0020) for j in range(3)], 0.00115, 5)
    st = _mesh_obj(name.replace("Patch", "Stitch"), sb, col)
    st.data.materials.append(stitch_mat)
    tb.free()
    return patch, st

def _surface_lines(shell, name, lines, col, mat, r=0.0017, off=0.0008):
    tbm = bmesh.new()
    tbm.from_mesh(shell.data)
    bvh = BVHTree.FromBMesh(tbm)
    fb = bmesh.new()
    for pts in lines:
        Q = []
        for p in resample(pts, 10):
            l2, n2, _, _ = bvh.find_nearest(Vector(p))
            Q.append(l2 + n2 * off)
        tube(fb, Q, taper(10, r, 0.1), 6)
    tbm.free()
    ob = _mesh_obj(name, fb, col)
    ob.data.materials.append(mat)
    ob.visible_shadow = False
    return ob

def build_clothes(body_bm, col, mats):
    out = {}
    # mustard tank top, loose, hem down at the sash (ref 04)
    tank, tl = _shell(body_bm, "Hero_Tank", _tank_field,
                      lambda co: 0.013 + 0.011 * max(0.0, 1 - (co.z - TANK_HEM) / 0.09), col)
    out["tank"] = tank
    out["tank_lines"] = _edge_lines(tl, "Hero_TankEdge", col, mats["tank_ink"])
    # long navy pants
    pants, pl = _shell(body_bm, "Hero_Pants", _pants_field,
                       lambda co: 0.0095 + 0.006 * _sstep(0.45, 0.15, co.z), col)
    out["pants"] = pants
    out["pants_lines"] = _edge_lines(pl, "Hero_PantsEdge", col, mats["pants_ink"])
    # stitched patches: light square low on the belly (hero's left), knee patch (hero's right)
    out["patch"], out["stitch"] = _stitched_patch(tank, "Hero_TankPatch", Vector((0.055, -0.2, 0.70)),
                                                  0.034, 0.033, -4, col, mats["patch_ink"])
    out["knee_patch"], out["knee_stitch"] = _stitched_patch(pants, "Hero_KneePatch", Vector((-0.093, -0.2, 0.36)),
                                                            0.03, 0.04, 6, col, mats["pants_stitch"], rough=0.05)
    out["folds"] = _surface_lines(tank, "Hero_TankFolds", [
        [(0.10, -0.1, 0.93), (0.085, -0.1, 0.89), (0.09, -0.1, 0.85)],
        [(-0.11, -0.1, 0.70), (-0.085, -0.1, 0.665), (-0.06, -0.1, 0.645)],
        [(0.128, -0.06, 0.78), (0.115, -0.08, 0.74)],
        [(-0.06, -0.1, 0.90), (-0.075, -0.1, 0.84)]], col, mats["tank_ink"])
    out["pants_folds"] = _surface_lines(pants, "Hero_PantsFolds", [
        [(0.07, -0.1, 0.62), (0.085, -0.1, 0.56), (0.08, -0.1, 0.50)],
        [(-0.11, -0.1, 0.58), (-0.12, -0.08, 0.52)],
        [(0.085, -0.1, 0.25), (0.09, -0.1, 0.19)],
        [(-0.10, -0.1, 0.22), (-0.095, -0.1, 0.15)]], col, mats["pants_ink"], r=0.0015)
    # maroon sash band around the waist (over the tank hem)
    sash, sl = _shell(body_bm, "Hero_Sash", _sash_field, lambda co: 0.031, col)
    out["sash"] = sash
    out["sash_lines"] = _edge_lines(sl, "Hero_SashEdge", col, mats["sash_ink"], r=0.0019)
    out["sash_folds"] = _surface_lines(sash, "Hero_SashFolds", [
        [(-0.13, -0.05, 0.645), (-0.06, -0.12, 0.66), (0.02, -0.13, 0.675)],
        [(-0.12, -0.06, 0.675), (-0.05, -0.125, 0.668)],
        [(0.03, -0.13, 0.648), (0.07, -0.12, 0.655)]], col, mats["sash_ink"], r=0.0016)
    return out

def build_sash_knot(rig, col, mats):
    """Knot at the front of the hero's left hip + two hanging ends (rigid on 'hips')."""
    objs = []
    kc = Vector((0.092, -0.106, 0.655))
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=14, radius=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * 0.032, v.co.y * 0.020, v.co.z * 0.028)) + kc
    knot = _mesh_obj("Hero_SashKnot", bm, col)
    T.finish(knot, knot.name, mats["sash"], (0, 0, 0), (0, 0, 0), OL_CLOTH, True, 0, None)
    objs.append(knot)
    ends = (("Long", [kc + Vector((0.004, -0.004, -0.02)), kc + Vector((0.012, 0.0, -0.12)),
                      kc + Vector((0.016, 0.006, -0.24)), kc + Vector((0.012, 0.01, -0.36))], 0.034, 0.028),
            ("Short", [kc + Vector((-0.006, -0.004, -0.018)), kc + Vector((-0.02, 0.002, -0.09)),
                       kc + Vector((-0.03, 0.008, -0.17))], 0.026, 0.022))
    for nm, path, w0, w1 in ends:
        C = resample(path, 18)
        bm = bmesh.new()
        rows = []
        for i, c in enumerate(C):
            t = i / 17
            Tn = (C[min(i + 1, 17)] - C[max(i - 1, 0)]).normalized()
            wv = Tn.cross(Vector((0, -1, 0))).normalized()
            w = w0 + (w1 - w0) * t + 0.002 * math.sin(t * 8)
            rows.append((bm.verts.new(c + wv * w), bm.verts.new(c - wv * w)))
        for a, b in zip(rows, rows[1:]):
            bm.faces.new((a[0], b[0], b[1], a[1]))
        ob = _mesh_obj("Hero_SashEnd" + nm, bm, col)
        so = ob.modifiers.new("Thick", "SOLIDIFY")
        so.thickness, so.offset, so.use_rim = 0.006, 0.0, True
        T.finish(ob, ob.name, mats["sash"], (0, 0, 0), (0, 0, 0), OL_CLOTH, True, 0, None)
        objs.append(ob)
        # darker fold lines along the hanging end
        fb = bmesh.new()
        for k in (-0.45, 0.35):
            Q = []
            for i, c in enumerate(C[2:], 2):
                t = i / 17
                Tn = (C[min(i + 1, 17)] - C[max(i - 1, 0)]).normalized()
                wv = Tn.cross(Vector((0, -1, 0))).normalized()
                Q.append(c + wv * (w0 + (w1 - w0) * t) * k + Vector((0, -0.0045, 0)))
            tube(fb, Q[: int(len(Q) * (0.9 if k < 0 else 0.6))], taper(len(Q[: int(len(Q) * (0.9 if k < 0 else 0.6))]), 0.0016, 0.1), 5)
        fo = _mesh_obj("Hero_SashEndFolds" + nm, fb, col)
        fo.data.materials.append(mats["sash_ink"])
        objs.append(fo)
    for o in objs:
        bone_parent(o, rig, "hips")
    return objs


# ================================================================== materials
def make_materials():
    sh = _shade_for(SKIN, SKIN_SH)
    m = {
        "skin": T.toon("Hero_Skin", SKIN, shade=sh, rim=True, hi=False),   # v5: no glossy spot on the head (ref has none)
        "tank": T.toon("Hero_Tank", MUSTARD, shade=_shade_for(MUSTARD, MUSTARD_SH), rim=True, hi=False),
        "pants": T.toon("Hero_Pants", PANTS, rim=True, hi=False),
        "pants_patch": T.toon("Hero_KneePatch", PANTS_PATCH, rim=True, hi=False),
        "patch": T.toon("Hero_Patch", TANK_PATCH, shade=_shade_for(MUSTARD, MUSTARD_SH), rim=True, hi=False),
        "sash": T.toon("Hero_Sash", SASH, shade=_shade_for(SASH, SASH_DARK), rim=True, hi=False),
        "shoe": T.toon("Hero_Shoe", SHOE_DARK, rim=True, hi=False),
        "shoe_sole": T.toon("Hero_ShoeSole", SHOE_SOLE, rim=True, hi=False),
        "strap": T.toon("Hero_CuffStrap", "#262a3e", rim=True, hi=False),
        "clasp": T.toon("Hero_CuffClasp", "#68708f", rim=True, hi=True),
        "letter": T.toon("Hero_CuffLetter", LETTER, rim=True, hi=False),
        "letter_sh": T.flat("Hero_CuffLetterShadow", LETTER_SH),
        "ink": T.flat("Hero_FaceInk", INK),
        "white": T.flat("Hero_FaceWhite", "#ffffff"),
        "mouth": T.flat("Hero_MouthIn", MOUTH_IN),
        "teeth": T.flat("Hero_Teeth", TEETH),
        "skin_line": T.flat("Hero_SkinLine", SKIN_LINE),
        "tank_ink": T.flat("Hero_TankInk", "#5e3f12"),
        "pants_ink": T.flat("Hero_PantsInk", "#121a3c"),
        "pants_stitch": T.flat("Hero_PantsStitch", PANTS_STITCH),
        "patch_ink": T.flat("Hero_PatchInk", TANK_STITCH),
        "sash_ink": T.flat("Hero_SashInk", "#3a0f18"),
    }
    m["patch"]["fill"] = TANK_PATCH
    return m


# ================================================================== main build
def build_hero(location=(0, 0, 0), rotation_z=0.0, name="Hero"):
    sc = bpy.context.scene
    col = bpy.data.collections.new(name)
    sc.collection.children.link(col)
    mats = make_materials()
    root = bpy.data.objects.new("Hero_Root", None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.4
    col.objects.link(root)
    rig = build_rig(col)
    rig.parent = root
    table = _bone_table()

    # ---- body (one continuous mesh: torso, neck, arms, legs)
    bm = _body_bm()
    body = _mesh_obj("Hero_Body", bm, col)
    _remesh(body)
    P, E = _mesh_arrays(body.data)
    names, W = compute_weights(P, E, _body_bones(table), power=8, smooth_iter=6)
    apply_weights(body, names, W)
    kd = KDTree(len(P))
    for i, p in enumerate(P):
        kd.insert(p, i)
    kd.balance()
    src = {"kd": kd, "names": names, "W": W}
    body_bm = bmesh.new()
    body_bm.from_mesh(body.data)
    deform_with(body, rig)
    T.finish(body, "Hero_Body", mats["skin"], (0, 0, 0), (0, 0, 0), OL_BODY, True, 0, rig)
    _open_shell_outline(body)      # even-offset hulls spike where elbows/armpits fold when posed

    deformers = []
    lines = build_lines(body_bm, col, mats)
    deformers.append(lines)
    clothes = build_clothes(body_bm, col, mats)
    body_bm.free()
    cloth_mat = {"tank": (mats["tank"], OL_CLOTH), "pants": (mats["pants"], OL_CLOTH),
                 "sash": (mats["sash"], OL_CLOTH), "patch": (mats["patch"], 0.0),
                 "knee_patch": (mats["pants_patch"], 0.0)}
    transfer_weights(clothes["tank"], src, pull=0.016)
    transfer_weights(clothes["pants"], src, pull=0.011)
    transfer_weights(clothes["sash"], src, pull=0.031)
    tsrc, psrc, ssrc = make_src(clothes["tank"]), make_src(clothes["pants"]), make_src(clothes["sash"])
    for k in ("tank_lines", "patch", "stitch", "folds"):
        transfer_weights(clothes[k], tsrc)
    for k in ("pants_lines", "knee_patch", "knee_stitch", "pants_folds"):
        transfer_weights(clothes[k], psrc)
    for k in ("sash_lines", "sash_folds"):
        transfer_weights(clothes[k], ssrc)
    for k, ob in clothes.items():
        deform_with(ob, rig)
        if k in cloth_mat:
            mt, ol = cloth_mat[k]
            T.finish(ob, ob.name, mt, (0, 0, 0), (0, 0, 0), ol, True, 0, rig)
            _open_shell_outline(ob)
    transfer_weights(lines, src)
    deform_with(lines, rig)

    # ---- hands, cuffs, shoes
    hands = {s: build_hand(sx, rig, col, mats) for s, sx in (("L", 1), ("R", -1))}
    cuffs = {s: build_cuff(sx, rig, col, mats) for s, sx in (("L", 1), ("R", -1))}
    ankle_cuffs = {s: build_cuff(sx, rig, col, mats, "ankle") for s, sx in (("L", 1), ("R", -1))}
    shoes = {s: build_shoe(sx, rig, col, mats) for s, sx in (("L", 1), ("R", -1))}
    sash_knot = build_sash_knot(rig, col, mats)

    # ---- head (rigid on the head bone) + face + headband
    hbm = bmesh.new()
    bmesh.ops.create_uvsphere(hbm, u_segments=72, v_segments=40, radius=R_HEAD)
    head = _mesh_obj("Hero_Head", hbm, col)
    T.finish(head, "Hero_Head", mats["skin"], HEAD_C, (0, 0, 0), OL_HEAD, True, 0, None)
    bone_parent(head, rig, "head")
    face = build_face(head, col, mats)
    antenna = build_antenna(rig, col, mats)

    root.location = Vector(location)
    root.rotation_euler = (0, 0, rotation_z)
    bpy.context.view_layer.update()
    # v6: headband removed -> "headband"/"tails" kept (empty) for API compatibility; wiggle bone = "curl"
    hero = {"root": root, "rig": rig, "head": head, "body": body, "face": face, "hands": hands,
            "cuffs": cuffs, "ankle_cuffs": ankle_cuffs, "shoes": shoes, "clothes": clothes,
            "sash_knot": sash_knot, "antenna": antenna, "headband": [], "tails": {},
            "lines": lines, "collection": col, "materials": mats, "expressions": ("neutral",) + EXPRESSIONS}
    hero["set_expression"] = lambda nm, frame=None, amount=1.0: set_expression(hero, nm, frame, amount)
    hero["set_blink"] = lambda v, frame=None: set_blink(hero, v, frame)
    hero["set_look"] = lambda v, frame=None: set_look(hero, v, frame)
    hero["fist"] = lambda side, amt=1.0, frame=None: fist(hero, side, amt, frame)
    _build_v7(hero)        # v7: tired/exhausted/effort faces, blush, sweat, talk mouths, eye ECU detail
    return hero


# ================================================================== animation helpers
def _keys(ob):
    return ob.data.shape_keys.key_blocks if ob.data.shape_keys else []

def set_expression(hero, name, frame=None, amount=1.0):
    """name: neutral | angry | determined | surprised | strained. Optional keyframe at `frame`."""
    if name == "determined":
        name = "angry"
    for ob in list(hero["face"].values()) + list(hero.get("detail_objs", [])):
        for kb in _keys(ob):
            if kb.name in EXPRESSIONS:
                kb.value = amount if kb.name == name else 0.0
                if frame is not None:
                    kb.keyframe_insert("value", frame=frame)

def set_blink(hero, value, frame=None):
    obs = [hero["face"][k] for k in ("eye_L", "eye_R", "lid_L", "lid_R", "catch_L", "catch_R")]
    obs += list(hero.get("eye_detail", {}).get("lids", {}).values())        # v7 ECU lids
    for ob in obs:
        for kb in _keys(ob):
            if kb.name == "blink":
                kb.value = value
                if frame is not None:
                    kb.keyframe_insert("value", frame=frame)

def set_look(hero, value, frame=None):
    """-1 = look to screen-left (hero's right), +1 = screen-right."""
    obs = [hero["face"][k] for k in ("eye_L", "eye_R", "lid_L", "lid_R", "catch_L", "catch_R")]
    obs += list(hero.get("eye_detail", {}).get("eyes", {}).values())        # v7 ECU irises
    for ob in obs:
        for kb in _keys(ob):
            if kb.name in ("look_l", "look_r"):
                kb.value = max(0.0, -value) if kb.name == "look_l" else max(0.0, value)
                if frame is not None:
                    kb.keyframe_insert("value", frame=frame)

FINGERS = ("index", "middle", "ring", "pinky")

def fist(hero, side, amount=1.0, frame=None):
    rig = hero["rig"] if isinstance(hero, dict) else hero
    for f in FINGERS:
        for seg, ang in ((1, 88), (2, 100)):
            pb = rig.pose.bones["f_%s_%d.%s" % (f, seg, side)]
            pb.rotation_quaternion = Quaternion((1, 0, 0), math.radians(ang * amount))
            if frame is not None:
                pb.keyframe_insert("rotation_quaternion", frame=frame)
    for seg, ang in ((1, 35), (2, 55)):
        pb = rig.pose.bones["f_thumb_%d.%s" % (seg, side)]
        pb.rotation_quaternion = Quaternion((1, 0, 0), math.radians(ang * amount))
        if frame is not None:
            pb.keyframe_insert("rotation_quaternion", frame=frame)

def aim_bone(rig, bname, direction, frame=None):
    """Rotate pose bone so its Y axis points along `direction` (world space), minimal rotation."""
    bpy.context.view_layer.update()
    pb = rig.pose.bones[bname]
    M = pb.matrix.copy()
    cur = (M.to_3x3() @ Vector((0, 1, 0))).normalized()
    d = (rig.matrix_world.to_3x3().inverted() @ Vector(direction)).normalized()
    q = cur.rotation_difference(d)
    head = M.translation.copy()
    pb.matrix = Matrix.Translation(head) @ q.to_matrix().to_4x4() @ Matrix.Translation(-head) @ M
    bpy.context.view_layer.update()
    if frame is not None:
        pb.keyframe_insert("rotation_quaternion", frame=frame)

def reset_pose(hero):
    for pb in hero["rig"].pose.bones:
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)
        pb.scale = (1, 1, 1)
    bpy.context.view_layer.update()

def pose_preset(hero, name, frame=None, **kw):
    """'rest' | 'flex' (double-biceps, fists up) | 'guard' (fists up in front of the chin).
    v7: 'pullup' | 'bent_over' | 'cuff_strap' (see POSES_V7; extra keyword args are passed through)."""
    rig = hero["rig"]
    if name in POSES_V7:
        return POSES_V7[name](hero, frame=frame, **kw)
    reset_pose(hero)
    if name == "rest":
        return
    R = rig.matrix_world.to_3x3()
    for s, sx in (("L", 1), ("R", -1)):
        if name == "flex":
            aim_bone(rig, "shoulder." + s, R @ Vector((sx, 0.05, 0.12)), frame)
            aim_bone(rig, "upper_arm." + s, R @ Vector((sx, 0.12, 0.22)), frame)
            aim_bone(rig, "forearm." + s, R @ Vector((-sx * 0.28, 0.05, 1.0)), frame)
            aim_bone(rig, "hand." + s, R @ Vector((-sx * 0.35, 0.1, 1.0)), frame)
        elif name == "guard":
            aim_bone(rig, "upper_arm." + s, R @ Vector((sx * 0.35, -0.6, -0.72)), frame)
            aim_bone(rig, "forearm." + s, R @ Vector((-sx * 0.3, -0.35, 0.9)), frame)
            aim_bone(rig, "hand." + s, R @ Vector((-sx * 0.2, -0.2, 1.0)), frame)
        fist(hero, s, 1.0, frame)


# ##################################################################################################
# v7 additions (HERO + STRONGMAN agent, SHOTLIST2): face extras, eye ECU detail, POV hand, poses, walk
# ##################################################################################################
import gait as GT

FACE_OFF = {"eye": 0.0030, "catch": 0.0046, "lid": 0.0040, "brow": 0.0042, "mouth": 0.0030,
            "teeth": 0.0037, "tooth_lines": 0.0044, "wrinkle": 0.0042}
GRIT_CY = -0.074                     # gritted-teeth mouth centre (refs 21, 27)
TALK_SHAPES = ("talk_a", "talk_o", "talk_e")
SIDES = (("L", 1), ("R", -1))


def _add_key(ob, kname, pts, off):
    """extra shape key on an existing head decal; pts = [(u, v)] (one per vertex) or [(u, v, off)]."""
    if not ob.data.shape_keys:
        ob.shape_key_add(name="Basis", from_mix=False)
    kb = ob.shape_key_add(name=kname, from_mix=False)
    kb.value = 0.0
    kb.slider_min = 0.0
    flat = []
    for p in pts:
        flat.extend(_proj(p[0], p[1], p[2] if len(p) > 2 else off))
    kb.data.foreach_set("co", flat)
    return kb


def _decal(name, layers, keys, mats, head, col, uv_layer=None):
    """multi-layer head decal. layers = [(pts_uv, faces, mat_index, offset)], keys = {name: [pts per layer|None]}.
    uv_layer = (layer_index, fn(u, v) -> (s, t)) adds UVs for that layer (iris image)."""
    verts, faces, mi, rng = [], [], [], []
    for (pts, fl, m, off) in layers:
        o = len(verts)
        rng.append((o, len(pts)))
        verts += [_proj(u, v, off) for (u, v) in pts]
        faces += [tuple(i + o for i in f) for f in fl]
        mi += [m] * len(fl)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", mi)
    if uv_layer is not None:
        li, fn = uv_layer
        o, n = rng[li]
        pts = layers[li][0]
        uvv = {}
        for i in range(n):
            uvv[o + i] = fn(*pts[i])
        uvl = me.uv_layers.new(name="UVMap")
        for loop in me.loops:
            uvl.data[loop.index].uv = uvv.get(loop.vertex_index, (0.0, 0.0))
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    ob.parent = head
    ob.visible_shadow = False
    if keys:
        ob.shape_key_add(name="Basis", from_mix=False)
        for kname, lay in keys.items():
            kb = ob.shape_key_add(name=kname, from_mix=False)
            kb.value = 0.0
            kb.slider_min = 0.0
            flat = []
            for li, (pts, fl, m, off) in enumerate(layers):
                P = lay[li] if (lay is not None and lay[li] is not None) else pts
                for (u, v) in P:
                    flat.extend(_proj(u, v, off))
            kb.data.foreach_set("co", flat)
    return ob


def _fan_pts(center, boundary, rings):
    """polar-topology points (centre first, then rings) for any star-shaped boundary."""
    cu, cv = center
    pts = [(cu, cv)]
    for r in range(rings):
        fr = (r + 1) / rings
        pts += [(cu + (bu - cu) * fr, cv + (bv - cv) * fr) for (bu, bv) in boundary]
    return pts


def _collapse(pts):
    c = pts[0]
    return [c] * len(pts)


def _ray_ell(px, py, c, s, a, b):
    A = (c / a) ** 2 + (s / b) ** 2
    Bq = 2 * (px * c / a ** 2 + py * s / b ** 2)
    C = (px / a) ** 2 + (py / b) ** 2 - 1
    return (-Bq + math.sqrt(max(Bq * Bq - 4 * A * C, 0.0))) / (2 * A)


# ---------------------------------------------------------------- key point generators (same topology as build_face)
def _eye_kp(sx, r):
    return _polar_pts((sx * EYE_U, EYE_V), r, sx)

def _catch_kp(sx, cu, cv, cr):
    return _polar_pts((sx * EYE_U + cu, EYE_V + cv), lambda th: cr, 1, 24, 2)

def _lid_kp(sx, centre, W):
    pts = [(sx * EYE_U + sx * u, EYE_V + v) for (u, v) in centre]
    return _ribbon_pts(pts, _capw(len(pts), W))

def _brow_kp(sx, a, b, arch, W):
    (u0, v0), (u1, v1) = a, b
    c = [(u0 + (u1 - u0) * t, v0 + (v1 - v0) * t + arch * math.sin(math.pi * t)) for t in np.linspace(0, 1, 24)]
    return _ribbon_pts([(sx * u, v) for (u, v) in c], _capw(24, W, inner_boost=0.06))

def _mouth_kp(hw, hh, n, cy=-0.084, bend=0.0):
    r = _ell_r(hw, hh, n=n)
    return _polar_pts((0.0, cy), r, 1, 48, 3, warp=lambda u, v: (u, v + bend * u * u))

def _grid_lines_kp(cy, hi=0.0107, xs=0.0106, hw=0.029, w=0.0052):
    pts = []
    for i in range(5):
        if i in (1, 3):
            x = -xs if i == 1 else xs
            sg = [(x, cy - hi + 2 * hi * k / 5) for k in range(6)]
        else:
            sg = [(0.0, cy)] * 6
        pts += _ribbon_pts(sg, [w] * 6)
    pts += _ribbon_pts([(u, cy) for u in np.linspace(-hw, hw, 12)], [w] * 12)
    return pts


def _expr_keys_existing(face):
    """add the v7 expression / talk / half-lid keys to the existing face decals."""
    O = FACE_OFF
    half_r = _ell_r(0.034, 0.044, top=(0.002, 0.0))
    half_lid = [(u, 0.005) for u in np.linspace(-0.040, 0.043, 20)]
    for s, sx in SIDES:
        e, c, l, b = face["eye_" + s], face["catch_" + s], face["lid_" + s], face["brow_" + s]
        _add_key(e, "tired", _eye_kp(sx, _ell_r(0.037, 0.040, top=(0.0035, 0.0))), O["eye"])
        _add_key(e, "exhausted", _eye_kp(sx, _ell_r(0.031, 0.036, top=(-0.006, 0.0))), O["eye"])
        _add_key(e, "effort", _eye_kp(sx, _ell_r(0.034, 0.045, top=(ANGRY_CUT, ANGRY_SLOPE))), O["eye"])
        _add_key(e, "lid_half", _eye_kp(sx, half_r), O["eye"])
        _add_key(c, "tired", _catch_kp(sx, 0.0, 0.0, 0.00001), O["catch"])
        _add_key(c, "exhausted", _catch_kp(sx, 0.0, -0.01, 0.00001), O["catch"])
        _add_key(c, "effort", _catch_kp(sx, -0.011, 0.0035, 0.0062), O["catch"])
        _add_key(c, "lid_half", _catch_kp(sx, -0.010, -0.014, 0.0055), O["catch"])
        _add_key(l, "tired", _lid_kp(sx, [(u, 0.0075) for u in np.linspace(-0.047, 0.051, 20)], 0.0115), O["lid"])
        _add_key(l, "exhausted", _lid_kp(sx, [(u, -0.0032 + 0.003 * (1 - (u / 0.04) ** 2))
                                              for u in np.linspace(-0.039, 0.041, 20)], 0.0068), O["lid"])
        _add_key(l, "effort", _lid_kp(sx, [(u, ANGRY_CUT + ANGRY_SLOPE * u + 0.003)
                                           for u in np.linspace(-0.034, 0.046, 20)], 0.0095), O["lid"])
        _add_key(l, "lid_half", _lid_kp(sx, half_lid, 0.0092), O["lid"])
        if s == "R":      # ref 20/22: the hero's right eye (screen-left) droops half closed
            _add_key(e, "one_eye_half", _eye_kp(sx, half_r), O["eye"])
            _add_key(c, "one_eye_half", _catch_kp(sx, -0.010, -0.014, 0.0055), O["catch"])
            _add_key(l, "one_eye_half", _lid_kp(sx, half_lid, 0.0092), O["lid"])
            _add_key(b, "one_eye_half", _brow_kp(sx, (0.040, 0.090), (0.155, 0.108), 0.004, 0.0185), O["brow"])
        else:
            _add_key(b, "one_eye_half", _brow_kp(sx, (0.045, 0.115), (0.152, 0.130), 0.012, 0.018), O["brow"])
        _add_key(b, "tired", _brow_kp(sx, (0.040, 0.094), (0.150, 0.114), 0.005, 0.0180), O["brow"])
        _add_key(b, "exhausted", _brow_kp(sx, (0.040, 0.112), (0.150, 0.092), 0.007, 0.0165), O["brow"])
        _add_key(b, "effort", _brow_kp(sx, (0.036, 0.072), (0.160, 0.142), 0.002, 0.0195), O["brow"])
    m, t, tl = face["mouth"], face["teeth"], face["tooth_lines"]
    grit_o, grit_i = _mouth_kp(0.036, 0.0187, 3.5, GRIT_CY), _mouth_kp(0.0282, 0.0107, 3.5, GRIT_CY)
    for k in ("tired", "effort"):
        _add_key(m, k, grit_o, O["mouth"])
        _add_key(t, k, grit_i, O["teeth"])
        _add_key(tl, k, _grid_lines_kp(GRIT_CY), O["tooth_lines"])
    _add_key(m, "exhausted", _mouth_kp(0.016, 0.019, 2.0, -0.086), O["mouth"])
    _add_key(m, "talk_a", _mouth_kp(0.024, 0.017, 2.2, -0.090), O["mouth"])
    _add_key(m, "talk_o", _mouth_kp(0.014, 0.015, 2.0, -0.089), O["mouth"])
    _add_key(m, "talk_e", _mouth_kp(0.031, 0.009, 2.6, -0.087), O["mouth"])
    # stress marks between the brows (refs 18-20): two short vertical arcs right of centre
    wl = []
    for x0 in (0.006, 0.017):
        c = [(x0 + 0.003 * math.sin(math.pi * t_), 0.090 + 0.030 * t_) for t_ in np.linspace(0, 1, 8)]
        wl += _ribbon_pts(c, _capw(8, 0.0030))
    _add_key(face["wrinkle"], "stress", wl, O["wrinkle"])


def _teardrop(cu, cv, R, n=40):
    return [(cu + R * math.sin(t) * math.sin(t / 2), cv + R * math.cos(t)) for t in np.linspace(0, 2 * math.pi, n, endpoint=False)]


def _new_face_objects(head, col, mats):
    out = {}
    # ---- blush: soft halo + core ellipse on each cheek (ref 21)
    layers = []
    for sx in (1, -1):
        c = (sx * 0.140, -0.035)
        layers.append((_polar_pts(c, _ell_r(0.040, 0.021), 1, 32, 2), _polar_topo(32, 2), 0, 0.0034))
        layers.append((_polar_pts(c, _ell_r(0.034, 0.017), 1, 32, 3), _polar_topo(32, 3), 1, 0.0036))
    base = [(_collapse(p), f, m, o) for (p, f, m, o) in layers]
    full = [p for (p, f, m, o) in layers]
    out["blush"] = _decal("Hero_Blush", base, {k: full for k in ("tired", "exhausted", "effort", "blush")},
                          [mats["blush_halo"], mats["blush"]], head, col)
    # ---- sweat drops: outline, fill, highlight (refs 21, 22, 27, 47)
    drops = {"A": (0.110, 0.135, 0.016), "B": (-0.200, 0.100, 0.0145), "C": (0.170, -0.030, 0.0135),
             "D": (-0.030, 0.190, 0.012)}
    layers, owner = [], []
    for k, (u, v, R) in drops.items():
        ctr = (u, v - 0.35 * R)
        outl = [(ctr[0] + (a - ctr[0]) * 1.28, ctr[1] + (b - ctr[1]) * 1.22) for (a, b) in _teardrop(u, v, R)]
        layers.append((_fan_pts(ctr, outl, 2), _polar_topo(40, 2), 0, 0.0050))
        layers.append((_fan_pts(ctr, _teardrop(u, v, R), 3), _polar_topo(40, 3), 1, 0.0053))
        layers.append((_polar_pts((u - 0.30 * R, v - 0.45 * R), _ell_r(0.17 * R, 0.27 * R), 1, 16, 1),
                       _polar_topo(16, 1), 2, 0.0056))
        owner += [k] * 3
    base = [(_collapse(p), f, m, o) for (p, f, m, o) in layers]
    def subset(keys):
        return [p if owner[i] in keys else None for i, (p, f, m, o) in enumerate(layers)]
    out["sweat"] = _decal("Hero_Sweat", base, {"tired": subset("ABC"), "exhausted": subset("AD"),
                                              "effort": subset("ABC"), "sweat": subset("ABCD")},
                          [mats["sweat_ink"], mats["sweat"], mats["white"]], head, col)
    # ---- anger mark (ref 27): four curved ticks, red
    layers = []
    cu, cv = 0.088, 0.168
    for k in range(4):
        a = math.radians(45 + 90 * k)
        ac = (cu + math.cos(a) * 0.0125, cv + math.sin(a) * 0.0125)
        arc = [(ac[0] + 0.0085 * math.cos(a + math.pi + d), ac[1] + 0.0085 * math.sin(a + math.pi + d))
               for d in np.linspace(-0.85, 0.85, 8)]
        layers.append((_ribbon_pts(arc, _capw(8, 0.0034)), _ribbon_topo(8), 0, 0.0050))
    base = [(_collapse(p), f, m, o) for (p, f, m, o) in layers]
    out["anger"] = _decal("Hero_AngerMark", base, {"effort": [p for (p, f, m, o) in layers]},
                          [mats["anger"]], head, col)
    # ---- tongue (exhausted open mouth, talk_a)
    tp = _polar_pts((0.0, -0.097), _ell_r(0.0105, 0.0072), 1, 24, 2)
    tp2 = _polar_pts((0.0, -0.100), _ell_r(0.012, 0.0055), 1, 24, 2)
    out["tongue"] = _decal("Hero_Tongue", [(_collapse(tp), _polar_topo(24, 2), 0, 0.0034)],
                           {"exhausted": [tp], "talk_a": [tp2]},
                           [mats["tongue"]], head, col)
    # ---- close-up mouth detail (ref 19): lower-lip arc + corner ticks; shown by set_eye_detail()
    arc = [(u, -0.0975 - 0.0025 * (1 - (u / 0.015) ** 2)) for u in np.linspace(-0.015, 0.015, 10)]
    tL = [(-0.0345, -0.0815), (-0.0350, -0.0840), (-0.0345, -0.0868), (-0.0335, -0.0885)]
    tR = [(-u, v) for (u, v) in tL]
    lay = [(_ribbon_pts(arc, _capw(10, 0.0016)), _ribbon_topo(10), 0, 0.0034),
           (_ribbon_pts(tL, _capw(4, 0.0022)), _ribbon_topo(4), 1, 0.0034),
           (_ribbon_pts(tR, _capw(4, 0.0022)), _ribbon_topo(4), 1, 0.0034)]
    cen = [(0.0, -0.0985), (-0.034, -0.084), (0.034, -0.084)]
    base = [([cen[i]] * len(p), f, m, o) for i, (p, f, m, o) in enumerate(lay)]
    detail = [p for (p, f, m, o) in lay]
    keys = {"detail": detail}
    for tk, drop in (("talk_a", 0.012), ("talk_o", 0.010), ("talk_e", 0.004)):
        # relative key = basis + (target - detail): when detail=1 and a talk key is on, the arc drops, ticks vanish
        tgt = [[(u, v - drop) for (u, v) in detail[0]], [cen[1]] * len(detail[1]), [cen[2]] * len(detail[2])]
        keys[tk] = [[(b_[0] + t_[0] - d_[0], b_[1] + t_[1] - d_[1]) for b_, t_, d_ in zip(base[i][0], tgt[i], detail[i])]
                    for i in range(3)]
    out["mouth_detail"] = _decal("Hero_MouthDetail", base, keys, [mats["eye_line"], mats["ink"]], head, col)
    return out


# ---------------------------------------------------------------- eye ECU detail (refs 18, 19, 20)
def _hex01(h):
    return _srgb(h)

def _sm(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)

def _iris_image(mode="navy"):
    name = "Hero_Iris_" + mode
    if name in bpy.data.images:
        return bpy.data.images[name]
    S = 256 if mode == "navy" else 512
    y, x = np.mgrid[-1:1:S * 1j, -1:1:S * 1j]          # row 0 = bottom (Blender pixel order), y up
    r = np.sqrt(x * x + y * y)
    img = np.zeros((S, S, 3))
    lerp = lambda a, b, t: a * (1 - t)[..., None] + b * t[..., None]
    rng = np.random.default_rng(3)
    if mode == "navy":
        img[:] = lerp(_hex01("#5c52a6"), _hex01("#221d4b"), _sm(-0.8, 0.6, y))
        ring = np.clip(1 - np.abs(r - 0.66) / 0.055, 0, 1)
        img = lerp(img, np.broadcast_to(_hex01("#8c82cc"), img.shape), 0.75 * ring * _sm(0.9, -0.2, y))
        pr = np.sqrt((x / 0.37) ** 2 + (y / 0.43) ** 2)
        img = lerp(img, np.broadcast_to(_hex01("#0c0a1c"), img.shape), _sm(1.03, 0.97, pr))
    else:
        if mode == "stadium":
            sky = lerp(_hex01("#bfe0f6"), _hex01("#6aa8e6"), _sm(0.45, 1.0, y))
            img[:] = sky
            bld = (y > 0.04) & (y < 0.47)
            img[bld] = _hex01("#9b4a3d")
            win = bld & (np.mod(x * 9, 1) < 0.45) & (np.mod(y * 11, 1) < 0.45) & (y < 0.42)
            img[win] = _hex01("#e2d4bb")
            img[(y > 0.43) & (y < 0.47)] = _hex01("#6c3a33")
            img[(np.abs(x) < 0.26) & (y > 0.17) & (y < 0.36)] = _hex01("#e4c04c")
            g = y <= 0.04
            grass = lerp(_hex01("#3a8128"), _hex01("#73b84c"), _sm(-1.0, 0.04, y))
            stripe = (np.mod(x / (0.25 + (0.04 - y) * 0.9) + 50, 2) < 1)
            grass = grass * np.where(stripe, 1.0, 0.92)[..., None]
            img[g] = grass[g]
            # tiny runner seen from behind (ref 18)
            img[(np.abs(x) < 0.055) & (y > -0.30) & (y < -0.06)] = _hex01("#f2efe8")
            img[(np.abs(x) < 0.06) & (y > -0.13) & (y < -0.05)] = _hex01("#c83a3a")
            img[(np.abs(x) < 0.045) & (y > -0.56) & (y < -0.30) & (np.abs(x) > 0.006)] = _hex01("#2b2a3c")
            img[(x * x + (y + 0.0) ** 2) < 0.05 ** 2] = _hex01("#d9b27c")
        else:  # crowd (ref 20)
            img[:] = _hex01("#9cc9ef")
            st = y < 0.55
            img[st] = _hex01("#3d5fb6")
            cols = [_hex01(h) for h in ("#e05a4a", "#f2c84b", "#5bb15a", "#f4f1ea", "#2f3b7a", "#e98fb4", "#7a4a2f")]
            for row in np.linspace(-0.9, 0.45, 9):
                for cx in np.arange(-1.0, 1.0, 0.11) + rng.uniform(-0.02, 0.02):
                    cc = cols[rng.integers(len(cols))]
                    m = (np.abs(x - cx) < 0.032) & (y > row) & (y < row + 0.09)
                    img[m] = cc
                    img[((x - cx) ** 2 + (y - row - 0.12) ** 2) < 0.028 ** 2] = _hex01("#e2b48a")
        img *= (1 - 0.6 * _sm(0.55, 1.0, r))[..., None]
        ang = np.arctan2(y, x)
        cres = (r > 0.80) & (r < 0.86) & (np.abs(ang) < 0.85)
        img[cres] = _hex01("#f3e2a2")
    img = lerp(img, np.broadcast_to(_hex01("#15122c"), img.shape), _sm(0.86, 0.95, r))
    img *= (1 - 0.5 * _sm(0.30, 0.95, y))[..., None]           # upper-lash shadow across the iris top
    im = bpy.data.images.new(name, S, S, alpha=False)
    rgba = np.concatenate([np.clip(img, 0, 1), np.ones((S, S, 1))], 2)
    im.pixels.foreach_set(rgba.astype(np.float32).ravel())
    im.pack()
    return im


def _img_mat(name, img):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = img
    tx.extension = "EXTEND"
    nt.links.new(tx.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    m.diffuse_color = (0.1, 0.1, 0.2, 1)
    return m


IRIS_SLOT = 3
ECU = dict(base=(0.034, 0.047, -0.001), sclera=(0.0300, 0.0410, -0.0035), iris=(0.0284, 0.0392, -0.0040))


def _detail_eye(sx, head, col, mats, side):
    ecu, ecv = sx * EYE_U, EYE_V
    bhw, bhh, bdy = ECU["base"]
    shw, shh, sdy = ECU["sclera"]
    ihw, ihh, idy = ECU["iris"]

    def iris_pts(du):
        icu, icv = ecu + du, ecv + idy
        px, py = icu - ecu, icv - (ecv + sdy)
        er = _ell_r(ihw, ihh)
        return _polar_pts((icu, icv), lambda th: min(er(th), _ray_ell(px, py, math.cos(th), math.sin(th), shw, shh) - 0.0005), 1, 48, 4)

    def catch_pts(du, big=(0.009, 0.015)):
        icu, icv = ecu + du, ecv + idy
        return (_polar_pts((icu + big[0], icv + big[1]), lambda th: 0.0058, 1, 20, 2),
                _polar_pts((icu - 0.010, icv - 0.017), lambda th: 0.0026, 1, 20, 2))

    def loc(u, v):                           # eye-local (u outward) -> head uv
        return (ecu + sx * u, ecv + v)

    lash = [loc(bhw * 0.985 * math.cos(t), bdy + bhh * 0.985 * math.sin(t)) for t in np.linspace(math.radians(165), math.radians(18), 18)]
    lash += [loc(0.041, 0.016), loc(0.048, 0.021)]
    lw = [0.0016 + 0.0068 * math.sin(math.pi * min(1.0, i / 17.0 * 0.92)) ** 0.5 for i in range(18)] + [0.0035, 0.0006]
    crease = [loc(0.037 * math.cos(t), 0.004 + 0.052 * math.sin(t)) for t in np.linspace(math.radians(150), math.radians(38), 14)]
    ticks = [[loc(0.0375, -0.004 + 0.008 * k), loc(0.048, -0.003 + 0.011 * k)] for k in range(3)]
    lower = [loc(u, bdy - bhh * math.sqrt(max(0.0, 1 - (u / 0.037) ** 2)) - 0.0045) for u in np.linspace(-0.020, 0.027, 12)]
    c_big, c_small = catch_pts(0.0)
    layers = [
        (_polar_pts((ecu + sx * 0.003, ecv + 0.014), _ell_r(0.046, 0.058), 1, 48, 3), _polar_topo(48, 3), 0, 0.0021),
        (_polar_pts((ecu, ecv + bdy), _ell_r(bhw, bhh), 1, 48, 3), _polar_topo(48, 3), 1, 0.0030),
        (_polar_pts((ecu, ecv + sdy), _ell_r(shw, shh), 1, 48, 3), _polar_topo(48, 3), 2, 0.0034),
        (iris_pts(0.0), _polar_topo(48, 4), IRIS_SLOT, 0.0038),
        (c_big, _polar_topo(20, 2), 4, 0.0050),
        (c_small, _polar_topo(20, 2), 4, 0.0050),
        (_ribbon_pts(lash, lw), _ribbon_topo(20), 1, 0.0052),
        (_ribbon_pts(crease, _capw(14, 0.0013)), _ribbon_topo(14), 1, 0.0058),
        (_ribbon_pts(lower, _capw(12, 0.0014)), _ribbon_topo(12), 5, 0.0058),
    ]
    for tk in ticks:
        layers.append((_ribbon_pts(tk, [0.0011, 0.0004]), _ribbon_topo(2), 1, 0.0058))
    n = len(layers)
    keys = {}
    for kname, du in (("look_l", -0.006), ("look_r", 0.006)):
        lay = [None] * n
        lay[3] = iris_pts(du)
        lay[4], lay[5] = catch_pts(du)
        keys[kname] = lay
    if side == "R":
        lay = [None] * n
        lay[4], lay[5] = catch_pts(0.0, big=(0.007, -0.014))
        keys["one_eye_half"] = lay
    icu0, icv0 = ecu, ecv + idy
    uvfn = lambda u, v: (0.5 + (u - icu0) / (2 * ihw), 0.5 + (v - icv0) / (2 * ihh))
    ob = _decal("Hero_EyeDetail." + side, layers, keys,
                [mats["socket"], mats["ink"], mats["sclera"], mats["iris_navy"], mats["white"], mats["eye_line"]],
                head, col, uv_layer=(3, uvfn))
    # ---- half-close / blink lid: lavender lid skin + moving lash edge + pink lower rim (ref 20)
    NC, NR = 17, 5
    hwL, cy = 0.0365, bdy
    us = np.linspace(-hwL, hwL, NC)
    top = lambda u: cy + (bhh + 0.0045) * math.sqrt(max(0.0, 1 - (u / hwL) ** 2))
    bot = lambda u: cy - (bhh + 0.0015) * math.sqrt(max(0.0, 1 - (u / hwL) ** 2))
    lines = {"basis": top, "blink": lambda u: cy - 0.040 * math.sqrt(max(0.0, 1 - (u / hwL) ** 2)),
             "lid_half": lambda u: min(top(u), max(bot(u), cy + 0.004))}
    grid_f = [(c * NR + r, (c + 1) * NR + r, (c + 1) * NR + r + 1, c * NR + r + 1) for c in range(NC - 1) for r in range(NR - 1)]
    def lid_layers(state):
        ln = lines[state]
        g = [loc(u, top(u) + (ln(u) - top(u)) * r / (NR - 1)) for u in us for r in range(NR)]
        edge_c = [loc(u, ln(u)) for u in us] + [loc(hwL + 0.007, cy + 0.006)]
        w = 0.00008 if state == "basis" else 1.0
        ew = [w * (0.0016 + 0.0042 * math.sin(math.pi * min(1.0, i / 16.0 * 0.9)) ** 0.5) for i in range(17)] + [w * 0.0008]
        pw = 0.0032 if state == "lid_half" else 0.00005
        rim_c = [loc(u, bot(u) + 0.0032) for u in np.linspace(-0.024, 0.024, 12)]
        return [g, _ribbon_pts(edge_c, ew), _ribbon_pts(rim_c, [pw * math.sin(math.pi * (0.04 + 0.92 * i / 11)) ** 0.5 for i in range(12)])]
    b = lid_layers("basis")
    lay_def = [(b[0], grid_f, 0, 0.0054), (b[1], _ribbon_topo(18), 1, 0.0058), (b[2], _ribbon_topo(12), 2, 0.0056)]
    lk = {"blink": lid_layers("blink"), "lid_half": lid_layers("lid_half")}
    if side == "R":
        lk["one_eye_half"] = lk["lid_half"]
    lid = _decal("Hero_EyeDetailLid." + side, lay_def, lk, [mats["lid_skin"], mats["ink"], mats["rim_pink"]], head, col)
    return ob, lid


def _v7_materials(mats):
    sh = _shade_for(SKIN, SKIN_SH)
    new = {"blush": T.flat("Hero_Blush", "#f3a9bf"), "blush_halo": T.flat("Hero_BlushHalo", "#edc3d5"),
           "sweat": T.flat("Hero_Sweat", "#a9d7f2"), "sweat_ink": T.flat("Hero_SweatInk", "#2c3f7c"),
           "anger": T.flat("Hero_Anger", "#e23d55"), "tongue": T.flat("Hero_Tongue", "#df6b80"),
           "socket": T.flat("Hero_EyeSocket", "#c2bbde"), "sclera": T.flat("Hero_Sclera", "#d2cce8"),
           "eye_line": T.flat("Hero_EyeLine", "#857eaf"), "lid_skin": T.flat("Hero_LidSkin", "#bcb4d6"),
           "rim_pink": T.flat("Hero_RimPink", "#f0b3c6")}
    for mode in ("navy", "stadium", "crowd"):
        new["iris_" + mode] = _img_mat("Hero_Iris_" + mode, _iris_image(mode))
    mats.update(new)
    return mats


def _build_v7(hero):
    col, mats, head, face = hero["collection"], hero["materials"], hero["head"], hero["face"]
    _v7_materials(mats)
    _expr_keys_existing(face)
    extra = _new_face_objects(head, col, mats)
    face.update(extra)                                   # blush, sweat, anger, tongue, mouth_detail
    eyes, lids = {}, {}
    for s, sx in SIDES:
        eyes[s], lids[s] = _detail_eye(sx, head, col, mats, s)
    hero["eye_detail"] = {"eyes": eyes, "lids": lids, "on": False, "iris": "navy"}
    hero["detail_objs"] = list(eyes.values()) + list(lids.values())
    for o in hero["detail_objs"]:
        o.hide_render = o.hide_viewport = True
    face["mouth_detail"].hide_render = face["mouth_detail"].hide_viewport = True
    # pull-up arm stretch: children must not inherit the (non-uniform) parent bone scale
    for s in ("L", "R"):
        for bn in ("forearm.", "hand."):
            hero["rig"].data.bones[bn + s].inherit_scale = "NONE"
    hero["set_eye_detail"] = lambda on=True, iris="navy", frame=None: set_eye_detail(hero, on, iris, frame)
    hero["set_talk"] = lambda shape=None, amount=1.0, frame=None: set_talk(hero, shape, amount, frame)
    hero["walk_cycle"] = lambda f0, f1, **kw: walk_cycle(hero, f0, f1, **kw)
    hero["expressions"] = ("neutral",) + EXPRESSIONS


# ---------------------------------------------------------------- face controls
def _set_key(obs, kname, value, frame=None):
    for ob in obs:
        for kb in _keys(ob):
            if kb.name == kname:
                kb.value = value
                if frame is not None:
                    kb.keyframe_insert("value", frame=frame)


def set_eye_detail(hero, on=True, iris="navy", frame=None):
    """ECU eyes (refs 18-20): swap the simple black eyes for iris/pupil/catchlights/lashes/socket + lower-lip detail.
    iris: 'navy' (ref 19/20 right eye) | 'stadium' (ref 18 green reflection) | 'crowd' (ref 20 half-closed eye)."""
    ed = hero["eye_detail"]
    simple = [hero["face"][k] for k in ("eye_L", "eye_R", "catch_L", "catch_R", "lid_L", "lid_R")]
    detail = hero["detail_objs"] + [hero["face"]["mouth_detail"]]
    for ob in simple:
        ob.hide_render = ob.hide_viewport = bool(on)
    for ob in detail:
        ob.hide_render = ob.hide_viewport = not on
    if frame is not None:
        for ob in simple + detail:
            ob.keyframe_insert("hide_render", frame=frame)
            ob.keyframe_insert("hide_viewport", frame=frame)
    _set_key([hero["face"]["mouth_detail"]], "detail", 1.0 if on else 0.0, frame)
    m = hero["materials"]["iris_" + iris]
    for ob in ed["eyes"].values():
        ob.data.materials[IRIS_SLOT] = m
    ed["on"], ed["iris"] = bool(on), iris


def set_eye_half(hero, side, amount=1.0, frame=None):
    """droop one upper lid (works for the simple eyes and the ECU eyes). side 'L' | 'R' (hero's side)."""
    obs = [hero["face"]["eye_" + side], hero["face"]["catch_" + side], hero["face"]["lid_" + side],
           hero["eye_detail"]["lids"][side]]
    _set_key(obs, "lid_half", amount, frame)


def set_blush(hero, value=1.0, frame=None):
    _set_key([hero["face"]["blush"]], "blush", value, frame)

def set_sweat(hero, value=1.0, frame=None):
    _set_key([hero["face"]["sweat"]], "sweat", value, frame)

def set_stress(hero, value=1.0, frame=None):
    """the two little stress marks between the brows (refs 18-20)."""
    _set_key([hero["face"]["wrinkle"]], "stress", value, frame)


def set_talk(hero, shape=None, amount=1.0, frame=None):
    """mouth shape for dialogue (ref 19): 'talk_a' | 'talk_o' | 'talk_e' | None (closed). Additive on top of
    the current expression (use with neutral/angry)."""
    if shape is not None and not shape.startswith("talk_"):
        shape = "talk_" + shape
    obs = [hero["face"][k] for k in ("mouth", "tongue", "mouth_detail")]
    for tk in TALK_SHAPES:
        _set_key(obs, tk, amount if tk == shape else 0.0, frame)


def talk(hero, f0, f1, rate=7.0, seed=1, frame_step=None):
    """random lip-flap between f0..f1 (syllables per second = rate), keyed with closed gaps."""
    import random
    rnd = random.Random(seed)
    sc = bpy.context.scene
    fps = sc.render.fps / sc.render.fps_base
    step = frame_step or max(3, int(round(fps / rate)))
    set_talk(hero, None, frame=f0)
    f = f0 + step // 2
    while f < f1 - step // 2:
        set_talk(hero, rnd.choice(TALK_SHAPES), rnd.uniform(0.6, 1.0), frame=f)
        if rnd.random() < 0.3:
            set_talk(hero, None, frame=f + step // 2)
        f += step
    set_talk(hero, None, frame=f1)


# ---------------------------------------------------------------- posing helpers (rig space)
def _upd():
    bpy.context.view_layer.update()

def _two_bone(S, target, L1, L2, pole):
    d = target - S
    dist = min(d.length, (L1 + L2) * 0.999)
    n = d.normalized()
    a = math.acos(max(-1, min(1, (L1 * L1 + dist * dist - L2 * L2) / (2 * L1 * dist))))
    q = (pole - n * pole.dot(n)).normalized()
    return S + n * (L1 * math.cos(a)) + q * (L1 * math.sin(a)), S + n * dist

def _aim_rs(rig, bname, d):
    aim_bone(rig, bname, rig.matrix_world.to_3x3() @ Vector(d))

def _orient(rig, bname, ydir, zdir):
    """point the bone's Y along ydir and its Z (hero hands: palm normal) toward zdir (rig space)."""
    _upd()
    pb = rig.pose.bones[bname]
    y = Vector(ydir).normalized()
    z = Vector(zdir)
    z = (z - y * z.dot(y)).normalized()
    x = y.cross(z)
    M = Matrix((x, y, z)).transposed().to_4x4()
    M.translation = pb.matrix.translation.copy()
    pb.matrix = M
    _upd()

def _arm_ik(rig, side, wrist, pole):
    _upd()
    pbu, pbf = rig.pose.bones["upper_arm." + side], rig.pose.bones["forearm." + side]
    S = pbu.head.copy()
    L1 = rig.data.bones["upper_arm." + side].length * pbu.scale.y
    L2 = rig.data.bones["forearm." + side].length * pbf.scale.y
    E, W = _two_bone(S, Vector(wrist), L1, L2, Vector(pole))
    _aim_rs(rig, "upper_arm." + side, E - S)
    _aim_rs(rig, "forearm." + side, W - E)
    return E, W

def _qx(rig, bname, deg, axis=(1, 0, 0)):
    return GT.q_about(rig, bname, axis, math.radians(deg))

def key_pose(hero, frame):
    """keyframe rotation/location/scale of every hero bone at `frame` (after any pose call)."""
    for pb in hero["rig"].pose.bones:
        pb.keyframe_insert("rotation_quaternion", frame=frame)
        pb.keyframe_insert("location", frame=frame)
        pb.keyframe_insert("scale", frame=frame)

def _key_if(hero, frame):
    if frame is not None:
        key_pose(hero, frame)

def _leg_ik_sagittal(rig, side, hip_off, ankle, psi_hips=0.0, toe=0.0):
    """2-bone leg IK in the Y/Z plane; hip_off = (dy, dz) of the hips bone; angles in radians."""
    B = rig.data.bones
    th, sh, ft = "thigh." + side, "shin." + side, "foot." + side
    h0, k0, a0 = B[th].head_local, B[sh].head_local, B[sh].tail_local
    pr_t, pr_s = GT.fwd_angle(k0.y - h0.y, k0.z - h0.z), GT.fwd_angle(a0.y - k0.y, a0.z - k0.z)
    H = (h0.y + hip_off[0], h0.z + hip_off[1])
    pt, ps = GT.leg_ik_2d(H, ankle, (k0 - h0).length, (a0 - k0).length)
    psi_t, psi_s = pr_t - pt, pr_s - ps
    rig.pose.bones[th].rotation_quaternion = GT.q_about(rig, th, (1, 0, 0), psi_t - psi_hips)
    rig.pose.bones[sh].rotation_quaternion = GT.q_about(rig, sh, (1, 0, 0), psi_s - psi_t)
    rig.pose.bones[ft].rotation_quaternion = GT.q_about(rig, ft, (1, 0, 0), toe - psi_s)


def grip_point(hero, side=None):
    """world-space point inside the fist (bar position). side None = midpoint of both hands."""
    _upd()
    rig = hero["rig"]
    pts = []
    for s in (("L", "R") if side is None else (side,)):
        pb = rig.pose.bones["hand." + s]
        M = pb.matrix
        p = M.translation + M.col[1].to_3d() * (0.060 * HAND_SCALE) + M.col[2].to_3d() * 0.018
        pts.append(rig.matrix_world @ p)
    return sum(pts, Vector()) / len(pts)


def pose_pullup(hero, frame=None, lift=1.0, stretch=(1.55, 1.15), grip_x=0.36):
    """Hang from a bar (ref 27). lift 0 = dead hang (straight arms) .. 1 = pulled up, head just under the bar.
    The body moves (root bone), the hands stay put: returns the world bar centre (bar axis = rig X).
    Cartoon arm stretch (`stretch` = upper/forearm scale) lets the short arms reach over the big head."""
    rig = hero["rig"]
    reset_pose(hero)
    pbs = rig.pose.bones
    for s, sx in SIDES:
        _aim_rs(rig, "shoulder." + s, (sx * 0.145, 0.01, 0.07))           # shrug (scapulae up in a hang)
        pbs["upper_arm." + s].scale = (1, stretch[0], 1)
        pbs["forearm." + s].scale = (1, stretch[1], 1)
        _leg = "thigh." + s
        pbs[_leg].rotation_quaternion = _qx(rig, _leg, -5)
        pbs["shin." + s].rotation_quaternion = _qx(rig, "shin." + s, 12)
        pbs["foot." + s].rotation_quaternion = _qx(rig, "foot." + s, 38)
    pbs["head"].location = GT.loc_local(rig, "head", (0, 0, -0.05))
    pbs["head"].rotation_quaternion = _qx(rig, "head", -4)
    _upd()
    wr = {}
    for s, sx in SIDES:
        S = pbs["upper_arm." + s].head.copy()
        L = rig.data.bones["upper_arm." + s].length * stretch[0] + rig.data.bones["forearm." + s].length * stretch[1]
        def wrist_at(u):
            d = L * 0.995 - 0.11 * u
            a = math.asin(max(-1, min(1, (grip_x - abs(S.x)) / d)))
            return Vector((sx * grip_x, S.y - 0.02, S.z + d * math.cos(a)))
        wr[s] = (wrist_at(lift), wrist_at(0.0))
    dz = wr["L"][1].z - wr["L"][0].z                      # raise the body so the grip stays fixed
    pbs["root"].location = GT.loc_local(rig, "root", (0, 0, dz))
    _upd()
    for s, sx in SIDES:
        W = wr[s][0] + Vector((0, 0, dz))
        _arm_ik(rig, s, W, (sx * 1.0, 0.25, -0.35))
        _orient(rig, "hand." + s, (-sx * 0.10, 0.0, 1.0), (0, -1, 0))     # overhand, palms forward
        fist(hero, s, 0.85)
    _key_if(hero, frame)
    return grip_point(hero)


def pose_bent_over(hero, frame=None, lean=64.0, drop=0.08, back=0.07, tilt=7.0):
    """Exhausted, bent over with the hands on the knees (ref 47)."""
    rig = hero["rig"]
    reset_pose(hero)
    pbs = rig.pose.bones
    lh = lean * 0.40
    pbs["hips"].rotation_quaternion = _qx(rig, "hips", lh)
    pbs["hips"].location = GT.loc_local(rig, "hips", (0, back, -drop))
    pbs["spine"].rotation_quaternion = _qx(rig, "spine", lean * 0.32)
    pbs["chest"].rotation_quaternion = _qx(rig, "chest", lean * 0.28)
    pbs["neck"].rotation_quaternion = _qx(rig, "neck", -lean * 0.35)
    pbs["head"].rotation_quaternion = _qx(rig, "head", -lean * 0.35) @ _qx(rig, "head", -tilt, (0, 1, 0))
    for s, sx in SIDES:
        a0 = rig.data.bones["shin." + s].tail_local
        _leg_ik_sagittal(rig, s, (back, -drop), (a0.y, a0.z), math.radians(lh))
        _aim_rs(rig, "shoulder." + s, (sx * 0.145, -0.03, -0.06))          # shoulders hang
    _upd()
    for s, sx in SIDES:
        K = pbs["shin." + s].head.copy()
        W = K + Vector((sx * 0.03, -0.075, 0.075))
        E, W = _arm_ik(rig, s, W, (sx * 0.6, 0.5, 0.2))
        _orient(rig, "hand." + s, (-sx * 0.15, -0.45, -1.0), (-sx * 0.25, 0.35, -0.9))
        fist(hero, s, 0.25)
    _key_if(hero, frame)


def pose_cuff_strap(hero, frame=None, amount=0.5):
    """Close-up arms for strapping the cuff onto the left wrist (ref 07): the left forearm is held forward,
    the right hand wraps over the cuff. amount 0..1 slides the right hand around the cuff (strap motion)."""
    rig = hero["rig"]
    reset_pose(hero)
    _aim_rs(rig, "upper_arm.L", (0.22, -0.55, -0.80))
    _aim_rs(rig, "forearm.L", (-0.35, -0.93, 0.10))
    _orient(rig, "hand.L", (-0.35, -0.93, 0.02), (0.0, 0.0, -1.0))
    fist(hero, "L", 0.35)
    _upd()
    inv = rig.matrix_world.inverted()
    C = inv @ hero["cuffs"]["L"][0].matrix_world.translation
    fd = rig.pose.bones["forearm.L"].matrix.col[1].to_3d().normalized()
    up = Vector((0, 0, 1))
    up = (up - fd * up.dot(fd)).normalized()
    phi = math.radians(-70 + 140 * amount)               # medial-top -> top -> lateral
    nrm = Quaternion(fd, phi) @ up
    contact = C + nrm * 0.062
    z = -nrm                                             # palm toward the cuff
    y = fd.cross(z)
    if y.x < 0:
        y = -y
    W = contact - y * 0.050 - z * 0.022
    _arm_ik(rig, "R", W, (-1.0, 0.2, -0.6))
    _orient(rig, "hand.R", y, z)
    fist(hero, "R", 0.45)
    _key_if(hero, frame)


POSES_V7 = {"pullup": pose_pullup, "bent_over": pose_bent_over, "cuff_strap": pose_cuff_strap}


def walk_cycle(hero, f0, f1, speed=0.55, direction=None, stride=0.62, heavy=True, move_root=True, phase=0.0, **kw):
    """Key a walk every frame f0..f1 (60 fps-smooth, planted feet). heavy=True: 1000 LB-cuff trudge
    (slumped shoulders, forward lean, low feet, short heavy arm swing; refs 22-24). direction = world (x, y)
    or None (current facing). Moves Hero_Root at `speed` m/s unless move_root=False. Returns frames per cycle."""
    rig = hero["rig"]
    reset_pose(hero)
    pbs = rig.pose.bones
    for s, sx in SIDES:
        if heavy:
            pbs["shoulder." + s].rotation_quaternion = (_qx(rig, "shoulder." + s, sx * 6, (0, 1, 0))
                                                        @ _qx(rig, "shoulder." + s, -sx * 6, (0, 0, 1)))
        pbs["upper_arm." + s].rotation_quaternion = _qx(rig, "upper_arm." + s, -sx * 4, (0, 1, 0))
    prm = dict(lift=0.035, lean=12.0, head_comp=0.55, arm_swing=8.0, arm_lag=0.08, elbow=5.0, elbow_extra=6.0,
               hip_twist=3.0, chest_twist=3.0, chest_roll=3.0, head_nod=2.0, toe_drag=10.0, heel=6.0, duty=0.62) if heavy else \
        dict(lift=0.06, lean=4.0, head_comp=0.8, arm_swing=18.0, arm_lag=0.04, elbow=10.0, elbow_extra=14.0,
             hip_twist=5.0, chest_twist=5.0, chest_roll=1.5, head_nod=1.2, toe_drag=16.0, heel=9.0, duty=0.58)
    prm.update(kw)
    bones = dict(hips="hips", spine="spine", chest="chest", neck="neck", head="head",
                 thigh=("thigh.L", "thigh.R"), shin=("shin.L", "shin.R"), foot=("foot.L", "foot.R"),
                 upper=("upper_arm.L", "upper_arm.R"), fore=("forearm.L", "forearm.R"))
    return GT.walk(rig, hero["root"], f0, f1, bones, speed=speed, stride=stride, direction=direction,
                   move_root=move_root, phase=phase, **prm)


# ---------------------------------------------------------------- POV hand (shots 12, 13, 16)
POV_SKIN, POV_SHADE = "#eeecf6", "#aea6d3"
POV_FINGERS = ("index", "middle", "ring", "pinky")


def _pov_geo(t):
    F = {}
    spec = {"index": (0.0340, 0.084, 3.0, (0.037, 0.023, 0.020), 0.0102),
            "middle": (0.0110, 0.087, 0.0, (0.041, 0.026, 0.021), 0.0105),
            "ring": (-0.0125, 0.084, -3.5, (0.039, 0.024, 0.020), 0.0099),
            "pinky": (-0.0350, 0.077, -8.0, (0.031, 0.019, 0.017), 0.0088)}
    for n, (x, y, a, L, r) in spec.items():
        ar = math.radians(a)
        d = Vector((t * math.sin(ar), math.cos(ar), 0.0))
        J = [Vector((t * x, y, 0.002))]
        for l in L:
            J.append(J[-1] + d * l)
        F[n] = dict(J=J, d=d, r=r)
    c = Vector((t * 0.024, 0.016, -0.010))
    d1 = Vector((t * 0.62, 0.75, 0.05)).normalized()
    d2 = Vector((t * 0.33, 0.94, 0.06)).normalized()
    J = [c, c + d1 * 0.040]
    J.append(J[1] + d2 * 0.031)
    J.append(J[2] + d2 * 0.026)
    F["thumb"] = dict(J=J, d=d2, r=0.0105)
    return F


def _pov_bones(t, F):
    B = [("forearm", (0, -0.30, 0.0), (0, 0.0, 0.0), None, (0, 0, -1)),
         ("hand", (0, 0.0, 0.0), (0, 0.082, 0.0015), "forearm", (0, 0, -1))]
    for n in POV_FINGERS + ("thumb",):
        J = F[n]["J"]
        zal = (0, 0, -1) if n != "thumb" else (-t * 0.7, 0.0, -0.7)
        for k in range(3):
            B.append(("%s_%d" % (n, k + 1), tuple(J[k]), tuple(J[k + 1]), "hand" if k == 0 else "%s_%d" % (n, k), zal))
    return B


def build_pov_hand(side="R", location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0, outline=0.0016, skin=POV_SKIN,
                   shade=POV_SHADE, name=None):
    """Big detailed first-person hand + forearm (refs 12, 13, 16). Local frame: forearm runs from the elbow at
    y=-0.30 to the wrist at the origin, fingers point +Y, palm faces -Z (back of the hand +Z); side 'R' has the
    thumb at -X, 'L' at +X. Put the camera behind/above the forearm looking +Y. Own rig with
    forearm, hand, <finger>_1..3, thumb_1..3 (+X local = curl). Returns a dict (see pov_hand_pose)."""
    t = 1 if side == "L" else -1
    nm = name or ("Hero_POV" + side)
    sc = bpy.context.scene
    col = bpy.data.collections.new(nm)
    sc.collection.children.link(col)
    F = _pov_geo(t)
    root = bpy.data.objects.new(nm + "_Root", None)
    root.empty_display_size = 0.1
    col.objects.link(root)
    # ---- rig
    arm = bpy.data.armatures.new(nm + "_RigData")
    rig = bpy.data.objects.new(nm + "_Rig", arm)
    col.objects.link(rig)
    vl = bpy.context.view_layer
    prev = vl.objects.active
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    vl.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    btab = _pov_bones(t, F)
    for bn, h, tl, par, zal in btab:
        eb = arm.edit_bones.new(bn)
        eb.head, eb.tail = Vector(h), Vector(tl)
        eb.align_roll(Vector(zal))
        if par:
            eb.parent = arm.edit_bones[par]
    bpy.ops.object.mode_set(mode="OBJECT")
    vl.objects.active = prev
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    rig.parent = root
    # ---- skin volume: forearm + palm + thenar + fingers -> voxel union
    bm = bmesh.new()
    loft(bm, [(0, -0.31, 0.0), (0, -0.16, 0.002), (0, -0.03, 0.0), (0, 0.012, 0.0)],
         [(0.0, 0.040, 0.033), (0.07, 0.044, 0.035), (0.19, 0.036, 0.026), (0.30, 0.031, 0.020), (0.322, 0.031, 0.019)],
         n=40, segs=40, hint=(1, 0, 0), expo=2.1)
    loft(bm, [(0, -0.012, -0.001), (0, 0.04, 0.0), (0, 0.088, 0.0015)],
         [(0.0, 0.034, 0.020), (0.03, 0.044, 0.018), (0.06, 0.0495, 0.0145), (0.10, 0.049, 0.013)],
         n=26, segs=36, hint=(1, 0, 0), expo=2.7, round_end=0.012)
    geo = bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=14, radius=1.0)
    for v in geo["verts"]:
        v.co = Vector((v.co.x * 0.017 + t * 0.021, v.co.y * 0.026 + 0.030, v.co.z * 0.012 - 0.008))
    for n in POV_FINGERS + ("thumb",):
        J, d, r = F[n]["J"], F[n]["d"], F[n]["r"]
        path = [J[0] - (J[1] - J[0]).normalized() * 0.012] + list(J)
        Lt = sum((J[k + 1] - J[k]).length for k in range(3)) + 0.012
        if n == "thumb":
            keys = [(0.0, 0.0140, 0.0125), (0.03, 0.0125, 0.0112), (0.06, 0.0108, 0.0098), (Lt, 0.0096, 0.0088)]
        else:
            keys = [(0.0, r * 1.05, r * 0.95), (0.012, r, r * 0.93), (Lt * 0.6, r * 0.93, r * 0.88), (Lt, r * 0.85, r * 0.80)]
        loft(bm, path, keys, n=34, segs=18, hint=(1, 0, 0), round_end=r * 0.9)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _mesh_obj(nm + "_Skin", bm, col)
    _remesh(ob, voxel=0.0013, smooth_it=6)
    # ---- weights
    P, E = _mesh_arrays(ob.data)
    rad = {"forearm": 0.04, "hand": 0.03}
    blist = []
    for bn, h, tl, par, zal in btab:
        r = rad.get(bn, 0.016 if bn == "thumb_1" else 0.011)
        blist.append((bn, h, tl, (r, r, r)))
    names, W = compute_weights(P, E, blist, power=9, smooth_iter=3)
    apply_weights(ob, names, W)
    src = {"kd": None, "names": names, "W": W}
    kd = KDTree(len(P))
    for i, p in enumerate(P):
        kd.insert(p, i)
    kd.balance()
    src["kd"] = kd
    # ---- surface details snapped to the skin: knuckle/joint lines, wrist creases, tendons, nails
    sbm = bmesh.new()
    sbm.from_mesh(ob.data)
    bvh = BVHTree.FromBMesh(sbm)
    def snap(p, off):
        loc, nrm, i, dd = bvh.find_nearest(Vector(p))
        return loc + nrm * off
    lines = {0: [], 1: [], 2: []}                    # 0 knuckle ink, 1 crease lavender, 2 tendon faint
    up = Vector((0, 0, 1))
    for n in POV_FINGERS:
        J, d, r = F[n]["J"], F[n]["d"], F[n]["r"]
        sd = d.cross(up).normalized()
        lines[0].append([J[0] + sd * (r * k) + up * 0.03 + d * (0.004 - 0.004 * k * k) for k in np.linspace(-0.7, 0.7, 7)])
        for dy in (-0.0028, 0.0025):
            lines[0].append([J[1] + d * (dy + 0.0015 * (1 - k * k)) + sd * (r * 0.6 * k) + up * 0.03 for k in np.linspace(-1, 1, 6)])
        lines[0].append([J[2] + d * (0.0015 * (1 - k * k)) + sd * (r * 0.5 * k) + up * 0.03 for k in np.linspace(-1, 1, 5)])
        if n != "pinky":
            lines[2].append([Vector((J[0].x * 0.55, 0.014, 0.03)), Vector((J[0].x * 0.85, 0.045, 0.03)),
                             Vector((J[0].x, J[0].y - 0.013, 0.03))])
    J = F["thumb"]["J"]
    sdT = F["thumb"]["d"].cross(up).normalized()
    lines[0].append([J[2] + sdT * (0.006 * k) + up * 0.03 for k in np.linspace(-1, 1, 6)])
    for k, yy in enumerate((-0.012, -0.018, -0.024)):
        a0, a1 = math.radians(18), math.radians(95 - 10 * k)
        lines[1].append([Vector((t * 0.05 * math.cos(a), yy - 0.001 * math.sin(3 * a), 0.05 * math.sin(a))) for a in np.linspace(a0, a1, 9)])
    lb = bmesh.new()
    seg_mat = []
    for li, rr in ((0, 0.00055), (1, 0.00050), (2, 0.00040)):
        for pts in lines[li]:
            Q = [snap(p, 0.00035) for p in resample(pts, 10)]
            f0_ = len(lb.faces)
            tube(lb, Q, taper(10, rr, 0.2, 0.6), 6)
            seg_mat += [li] * (len(lb.faces) - f0_)
    lob = _mesh_obj(nm + "_Lines", lb, col)
    for m_ in (T.flat(nm + "_KnuckleInk", "#4a4468"), T.flat(nm + "_Crease", "#8d86b6"), T.flat(nm + "_Tendon", "#c9c4e0")):
        lob.data.materials.append(m_)
    lob.data.polygons.foreach_set("material_index", seg_mat)
    lob.visible_shadow = False
    # nails: rounded patch on the dorsal tip of each distal phalanx + ink border
    nb, nbd = bmesh.new(), bmesh.new()
    for n in POV_FINGERS + ("thumb",):
        J, r = F[n]["J"], F[n]["r"]
        a, b = J[2], J[3]
        ax = (b - a).normalized()
        upv = (up - ax * up.dot(ax)).normalized()
        if n == "thumb":
            upv = (Quaternion(ax, -t * 0.5) @ upv)
        sv = ax.cross(upv)
        L3 = (b - a).length
        rr_ = r * (0.95 if n == "thumb" else 0.9)
        NU, NW = 8, 7
        grid = []
        for i in range(NU):
            u = i / (NU - 1)
            wl = (1 - abs(2 * u - 1) ** 4) ** 0.25 if u > 0.5 else 1.0
            row = []
            for j in range(NW):
                w = (2 * j / (NW - 1) - 1) * wl * math.radians(52)
                p = a + ax * (L3 * (0.25 + 0.70 * u)) + (upv * math.cos(w) + sv * math.sin(w)) * (rr_ + 0.004)
                row.append(nb.verts.new(snap(p, 0.0005)))
            grid.append(row)
        for i in range(NU - 1):
            for j in range(NW - 1):
                nb.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))
        loop = [grid[0][j].co for j in range(NW)] + [grid[i][-1].co for i in range(1, NU)] + \
               [grid[-1][j].co for j in range(NW - 2, -1, -1)] + [grid[i][0].co for i in range(NU - 2, 0, -1)]
        tube(nbd, [snap(p, 0.0007) for p in smooth_loop([Vector(p) for p in loop], 2)], 0.00042, 5, closed=True)
    nails = _mesh_obj(nm + "_Nails", nb, col)
    nails.data.materials.append(T.toon(nm + "_Nail", "#dcd8e5", shade=_shade_for("#dcd8e5", "#b9b2d6"), rim=False))
    nails.visible_shadow = False
    nbo = _mesh_obj(nm + "_NailRims", nbd, col)
    nbo.data.materials.append(T.flat(nm + "_NailInk", "#3e3a56"))
    nbo.visible_shadow = False
    sbm.free()
    for o in (lob, nails, nbo):
        transfer_weights(o, src)
        deform_with(o, rig)
    # ---- skin material: soft cel (wider AA band) + soft lavender gradient toward the silhouette
    def base(nt):
        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.42
        mx = T.mix_rgba(nt)
        nt.links.new(lw.outputs["Facing"], mx.inputs[0])
        mx.inputs[6].default_value = T.lin(skin)
        mx.inputs[7].default_value = T.lin("#d3cee9")
        return mx.outputs[2]
    mat = T.toon(nm + "_SkinMat", skin, base=base, shade=_shade_for(skin, shade), rim=False, soft=0.06)
    deform_with(ob, rig)
    T.finish(ob, ob.name, mat, (0, 0, 0), (0, 0, 0), outline, True, 0, rig)
    _open_shell_outline(ob)
    root.location = Vector(location)
    root.rotation_euler = rotation
    root.scale = (scale, scale, scale)
    _upd()
    ph = {"root": root, "rig": rig, "skin": ob, "lines": lob, "nails": nails, "nail_rims": nbo,
          "collection": col, "side": side, "t": t, "material": mat}
    ph["pose"] = lambda nm_, frame=None, **kw: pov_hand_pose(ph, nm_, frame, **kw)
    return ph


POV_POSES = {   # curl (mcp, pip, dip) deg, spread deg, thumb (cmc, mcp, ip) curl deg, thumb abduction, wrist (flex, dev)
    "relaxed": dict(curl=(12, 18, 10), spread=4, thumb=(8, 10, 8), thumb_abd=0, wrist=(5, 0)),
    "reach": dict(curl=(26, 55, 35), spread=9, thumb=(12, 18, 22), thumb_abd=8, wrist=(30, 0)),
    "swipe": dict(curl=(0, 4, 2), spread=0, thumb=(28, 10, 5), thumb_abd=-14, wrist=(-8, 0)),
    "open": dict(curl=(-4, 3, 2), spread=12, thumb=(0, 0, 5), thumb_abd=12, wrist=(-10, 0)),
    "fist": dict(curl=(86, 100, 62), spread=-2, thumb=(38, 45, 42), thumb_abd=-10, wrist=(8, 0)),
}


def pov_fingers(ph, curl=(10, 15, 8), spread=4.0, thumb=(8, 10, 8), thumb_abd=0.0, wrist=(0, 0), twist=0.0,
                frame=None, per_finger=None):
    """Free control of the POV hand (degrees). per_finger = {'index': (mcp, pip, dip), ...} overrides curl."""
    rig, t = ph["rig"], ph["t"]
    pbs = rig.pose.bones
    sp = {"index": t * spread, "middle": 0.0, "ring": -t * 0.6 * spread, "pinky": -t * 1.25 * spread}
    for n in POV_FINGERS:
        c = (per_finger or {}).get(n, curl)
        for k in range(3):
            q = Quaternion((1, 0, 0), math.radians(c[k]))
            if k == 0:
                q = q @ Quaternion((0, 0, 1), math.radians(sp[n]))
            pbs["%s_%d" % (n, k + 1)].rotation_quaternion = q
    for k in range(3):
        q = Quaternion((1, 0, 0), math.radians(thumb[k]))
        if k == 0:
            q = q @ Quaternion((0, 0, 1), math.radians(-thumb_abd))
        pbs["thumb_%d" % (k + 1)].rotation_quaternion = q
    pbs["hand"].rotation_quaternion = Quaternion((1, 0, 0), math.radians(wrist[0])) @ Quaternion((0, 0, 1), math.radians(wrist[1]))
    pbs["forearm"].rotation_quaternion = Quaternion((0, 1, 0), math.radians(twist))
    if frame is not None:
        for pb in pbs:
            pb.keyframe_insert("rotation_quaternion", frame=frame)


def pov_hand_pose(ph, name="relaxed", frame=None, amount=1.0, **kw):
    """named POV poses: relaxed | reach (ref 12) | swipe (ref 13) | open (ref 16) | fist. amount blends from relaxed."""
    a, b = POV_POSES["relaxed"], POV_POSES[name]
    mix = lambda x, y: tuple(x[i] + (y[i] - x[i]) * amount for i in range(len(x))) if isinstance(x, tuple) else x + (y - x) * amount
    args = {k: mix(a[k], b[k]) for k in b}
    args.update(kw)
    pov_fingers(ph, frame=frame, **args)
