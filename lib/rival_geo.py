# rival_geo.py - geometry helpers used by rival.py and props.py (owned by the RIVAL + PROPS agent).
# Pure helpers: build meshes from numpy arrays, superellipsoids, tubes, ribbons, lathes, field cuts, smoothing.
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
from mathutils import geometry as mgeo


def smoothstep(e0, e1, x):
    t = np.clip((np.asarray(x, dtype=float) - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def new_coll(name):
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


def mesh_obj(name, verts, faces, coll, mats=(), smooth=True, mat_idx=None):
    me = bpy.data.meshes.new(name)
    verts = np.asarray(verts, dtype=float).reshape(-1, 3)
    me.from_pydata(verts.tolist(), [], [list(map(int, f)) for f in faces])
    me.validate(clean_customdata=False)
    me.update()
    for m in mats:
        me.materials.append(m)
    if mat_idx is not None and len(me.polygons):
        me.polygons.foreach_set("material_index", [int(i) for i in mat_idx])
    if len(me.polygons):
        me.polygons.foreach_set("use_smooth", [smooth] * len(me.polygons))
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def coords(me):
    a = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


def set_coords(me, V):
    me.vertices.foreach_set("co", np.asarray(V, dtype=float).ravel())
    me.update()


def edges_np(me):
    a = np.empty(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", a)
    return a.reshape(-1, 2)


def laplace(V, E, iters=1, lam=0.5, mu=None):
    V = np.array(V, dtype=float)
    n = len(V)
    deg = np.bincount(E.ravel(), minlength=n).astype(float)
    deg = np.maximum(deg, 1)
    shape = (n,) + V.shape[1:]
    for _ in range(iters):
        for f in ((lam,) if mu is None else (lam, mu)):
            acc = np.zeros(shape)
            np.add.at(acc, E[:, 0], V[E[:, 1]])
            np.add.at(acc, E[:, 1], V[E[:, 0]])
            avg = acc / deg.reshape((-1,) + (1,) * (V.ndim - 1))
            V = V + f * (avg - V)
    return V


def outline(ob, th, mats=None):
    """Inverted-hull outline (toonlib style) for every material slot already on ob."""
    import toonlib as T
    mats = list(ob.data.materials) if mats is None else mats
    sol = ob.modifiers.new("Outline", "SOLIDIFY")
    sol.thickness = th
    sol.offset = 1.0
    sol.use_flip_normals = True
    sol.use_rim = False
    sol.material_offset = len(ob.data.materials)
    for m in mats:
        ob.data.materials.append(T.ink_for(m))
    return sol


# ----------------------------------------------------------------- primitives as arrays
def uvsphere(seg=48, rings=24):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1.0)
    V = np.array([v.co[:] for v in bm.verts])
    F = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    n = np.linalg.norm(V, axis=1, keepdims=True)
    return V / np.maximum(n, 1e-9), F


def superellipsoid(axes, p=2.0, seg=48, rings=24, D=None, F=None):
    if D is None:
        D, F = uvsphere(seg, rings)
    a = np.asarray(axes, dtype=float)
    p = np.asarray(p, dtype=float)
    s = (np.abs(D[:, 0] / a[0]) ** p + np.abs(D[:, 1] / a[1]) ** p + np.abs(D[:, 2] / a[2]) ** p)
    r = s ** (-1.0 / p)
    return D * r[:, None], F


def xform(V, M):
    """apply 4x4 mathutils Matrix to (n,3) array"""
    A = np.array(M)
    return V @ A[:3, :3].T + A[:3, 3]


def frame_from(z, y_hint):
    z = Vector(z).normalized()
    y = Vector(y_hint)
    y = (y - z * y.dot(z))
    if y.length < 1e-6:
        y = z.orthogonal()
    y.normalize()
    x = y.cross(z)
    return Matrix((x, y, z)).transposed()   # columns x,y,z


def catmull(pts, n=40):
    P = np.asarray(pts, dtype=float)
    if len(P) == 2:
        t = np.linspace(0, 1, n)[:, None]
        return P[0] * (1 - t) + P[1] * t
    P2 = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    segs = len(P) - 1
    per = max(2, n // segs)
    for i in range(segs):
        p0, p1, p2, p3 = P2[i], P2[i + 1], P2[i + 2], P2[i + 3]
        for t in np.linspace(0, 1, per, endpoint=(i == segs - 1)):
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    return np.array(out)


def tube(path, radius, sides=10, closed=False, caps=True):
    """sweep a circle along path (n,3). radius scalar or (n,). returns verts, faces"""
    P = np.asarray(path, dtype=float)
    n = len(P)
    R = np.full(n, radius) if np.isscalar(radius) else np.asarray(radius, dtype=float)
    T_ = np.zeros_like(P)
    if closed:
        T_ = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    else:
        T_[1:-1] = P[2:] - P[:-2]
        T_[0] = P[1] - P[0]
        T_[-1] = P[-1] - P[-2]
    T_ /= np.maximum(np.linalg.norm(T_, axis=1, keepdims=True), 1e-9)
    # parallel transport
    t0 = Vector(T_[0])
    nrm = t0.orthogonal().normalized()
    verts, faces = [], []
    ang = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    for i in range(n):
        t = Vector(T_[i])
        if i > 0:
            tp = Vector(T_[i - 1])
            q = tp.rotation_difference(t)
            nrm = (q @ nrm)
            nrm = (nrm - t * nrm.dot(t)).normalized()
        b = t.cross(nrm)
        for a in ang:
            verts.append(P[i] + R[i] * (math.cos(a) * np.array(nrm) + math.sin(a) * np.array(b)))
    rows = n if closed else n - 1
    for i in range(rows):
        i2 = (i + 1) % n
        for j in range(sides):
            j2 = (j + 1) % sides
            faces.append([i * sides + j, i * sides + j2, i2 * sides + j2, i2 * sides + j])
    if caps and not closed:
        c0 = len(verts)
        verts.append(P[0])
        c1 = len(verts)
        verts.append(P[-1])
        for j in range(sides):
            j2 = (j + 1) % sides
            faces.append([c0, j2, j])
            faces.append([c1, (n - 1) * sides + j, (n - 1) * sides + j2])
    return np.array(verts), faces


def lathe(profile, seg=64, axis="X", closed_profile=True):
    """profile: list of (a, r) with a along axis, r radius. revolve. returns verts, faces"""
    prof = np.asarray(profile, dtype=float)
    m = len(prof)
    verts, faces = [], []
    for k in range(seg):
        th = 2 * np.pi * k / seg
        c, s = math.cos(th), math.sin(th)
        for a, r in prof:
            if axis == "X":
                verts.append((a, r * c, r * s))
            elif axis == "Z":
                verts.append((r * c, r * s, a))
            else:
                verts.append((r * s, a, r * c))
    pm = m if closed_profile else m - 1
    for k in range(seg):
        k2 = (k + 1) % seg
        for i in range(pm):
            i2 = (i + 1) % m
            faces.append([k * m + i, k * m + i2, k2 * m + i2, k2 * m + i])
    return np.array(verts), faces


def ribbon(P, N, widths, off=0.0015):
    P = np.asarray(P, dtype=float)
    N = np.asarray(N, dtype=float)
    n = len(P)
    W = np.full(n, widths) if np.isscalar(widths) else np.asarray(widths, dtype=float)
    T_ = np.zeros_like(P)
    T_[1:-1] = P[2:] - P[:-2]
    T_[0] = P[1] - P[0]
    T_[-1] = P[-1] - P[-2]
    T_ /= np.maximum(np.linalg.norm(T_, axis=1, keepdims=True), 1e-9)
    S = np.cross(T_, N)
    S /= np.maximum(np.linalg.norm(S, axis=1, keepdims=True), 1e-9)
    base = P + N * off
    V = np.empty((2 * n, 3))
    V[0::2] = base + S * (W[:, None] / 2)
    V[1::2] = base - S * (W[:, None] / 2)
    F = [[2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2] for i in range(n - 1)]
    return V, F


def taper(n, w, start=0.15, end=0.15, power=0.7, min_frac=0.08):
    t = np.linspace(0, 1, n)
    a = np.clip(t / max(start, 1e-6), 0, 1) if start > 0 else np.ones(n)
    b = np.clip((1 - t) / max(end, 1e-6), 0, 1) if end > 0 else np.ones(n)
    prof = np.minimum(a, b)
    prof = np.sin(prof * np.pi / 2) ** power
    return w * np.maximum(prof, min_frac)


def fill2d(poly, levels=2):
    """triangulate 2D polygon (list of (x,y)), subdivide; returns pts2 (m,2), tris"""
    loop = [Vector((p[0], p[1], 0.0)) for p in poly]
    tris = mgeo.tessellate_polygon([loop])
    pts = {}
    out_t = []

    def key(p):
        k = (round(p[0], 7), round(p[1], 7))
        if k not in pts:
            pts[k] = len(pts)
        return pts[k]

    def sub(a, b, c, lev):
        if lev == 0:
            out_t.append((key(a), key(b), key(c)))
            return
        ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
        sub(a, ab, ca, lev - 1)
        sub(ab, b, bc, lev - 1)
        sub(ca, bc, c, lev - 1)
        sub(ab, bc, ca, lev - 1)

    P = np.array([(p[0], p[1]) for p in poly], dtype=float)
    for t in tris:
        sub(P[t[0]], P[t[1]], P[t[2]], levels)
    arr = np.zeros((len(pts), 2))
    for k, i in pts.items():
        arr[i] = k
    return arr, out_t


def clip_poly(subject, clip):
    """Sutherland-Hodgman: clip subject polygon by convex clip polygon (2D lists)"""
    def area(p):
        return 0.5 * sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))
    clip = list(clip)
    if area(clip) < 0:
        clip = clip[::-1]

    def inside(p, a, b):
        return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) >= 0

    def inter(p1, p2, a, b):
        x1, y1 = p1; x2, y2 = p2; x3, y3 = a; x4, y4 = b
        den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
        if abs(den) < 1e-12:
            return p2
        t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / den
        return (x1 + t * (x2 - x1), y1 + t * (y2 - y1))
    out = list(subject)
    for i in range(len(clip)):
        a, b = clip[i], clip[(i + 1) % len(clip)]
        inp = out
        out = []
        if not inp:
            break
        s = inp[-1]
        for e in inp:
            if inside(e, a, b):
                if not inside(s, a, b):
                    out.append(inter(s, e, a, b))
                out.append(e)
            elif inside(s, a, b):
                out.append(inter(s, e, a, b))
            s = e
    return out


def circle2d(c, r, n=32):
    return [(c[0] + r * math.cos(2 * math.pi * i / n), c[1] + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


# ----------------------------------------------------------------- projection onto a surface
class Surface:
    def __init__(self, V, F):
        self.V = np.asarray(V, dtype=float)
        self.bvh = BVHTree.FromPolygons([Vector(v) for v in self.V], [list(f) for f in F])

    def ray(self, o, d, fallback=None):
        loc, nrm, idx, dist = self.bvh.ray_cast(Vector(o), Vector(d).normalized(), 2.0)
        if loc is None:
            return fallback
        return np.array(loc), np.array(nrm)

    def project_dir(self, pts, d, back=0.5):
        """project 3D pts along direction d (start back along -d)."""
        d = np.asarray(d, dtype=float)
        d = d / np.linalg.norm(d)
        P, N = [], []
        for p in pts:
            r = self.ray(np.asarray(p) - d * back, d)
            if r is None:
                continue
            P.append(r[0])
            n = r[1]
            if np.dot(n, d) > 0:
                n = -n
            N.append(n)
        return np.array(P), np.array(N)

    def nearest(self, pts):
        P, N = [], []
        for p in pts:
            loc, nrm, idx, dist = self.bvh.find_nearest(Vector(p))
            P.append(np.array(loc))
            N.append(np.array(nrm))
        return np.array(P), np.array(N)


# ----------------------------------------------------------------- bmesh cut by scalar field
def bm_cut(bm, fvals):
    """Insert edges along the zero iso-line of per-vertex scalar fvals (index order of bm.verts).
    Returns float layer holding the field (new verts = 0). Faces with positive sum are 'inside'."""
    bm.verts.ensure_lookup_table()
    lay = bm.verts.layers.float.new("_cutf")
    for v, val in zip(bm.verts, fvals):
        val = float(val)
        if abs(val) < 1e-7:
            val = 1e-7
        v[lay] = val
    cross = [e for e in bm.edges if (e.verts[0][lay] > 0) != (e.verts[1][lay] > 0)]
    newv = set()
    for e in cross:
        a, b = e.verts
        fa, fb = a[lay], b[lay]
        t = min(max(fa / (fa - fb), 0.02), 0.98)
        pa, pb = a.co.copy(), b.co.copy()
        ne, nv = bmesh.utils.edge_split(e, a, t)
        nv.co = pa.lerp(pb, t)
        nv[lay] = 0.0
        newv.add(nv)
    for fc in list({f for v in newv for f in v.link_faces}):
        vs = [v for v in fc.verts if v in newv]
        if len(vs) == 2:
            try:
                bmesh.ops.connect_verts(bm, verts=vs)
            except Exception:
                pass
    return lay


def bm_inside_faces(bm, lay):
    return [f for f in bm.faces if sum(v[lay] for v in f.verts) > 0]


def boundary_loops(bm):
    """return list of vertex-coordinate loops (np arrays) along boundary edges"""
    bedges = [e for e in bm.edges if e.is_boundary]
    adj = {}
    for e in bedges:
        a, b = e.verts
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
    seen = set()
    loops = []
    for start in adj:
        if start in seen:
            continue
        loop = [start]
        seen.add(start)
        prev, cur = None, start
        while True:
            nxt = [v for v in adj[cur] if v is not prev and v not in seen]
            if not nxt:
                break
            prev, cur = cur, nxt[0]
            seen.add(cur)
            loop.append(cur)
        if len(loop) > 4:
            loops.append(np.array([v.co[:] for v in loop]))
    return loops


def resample(P, step, closed=True):
    P = np.asarray(P, dtype=float)
    if closed:
        P = np.vstack([P, P[:1]])
    d = np.linalg.norm(np.diff(P, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(d)])
    n = max(4, int(s[-1] / step))
    t = np.linspace(0, s[-1], n, endpoint=not closed)
    return np.stack([np.interp(t, s, P[:, k]) for k in range(3)], 1)


def smooth_path(P, iters=3, closed=True):
    P = np.array(P, dtype=float)
    for _ in range(iters):
        if closed:
            P = 0.25 * np.roll(P, 1, 0) + 0.5 * P + 0.25 * np.roll(P, -1, 0)
        else:
            P[1:-1] = 0.25 * P[:-2] + 0.5 * P[1:-1] + 0.25 * P[2:]
    return P


# ----------------------------------------------------------------- weights
class WeightSource:
    """dense weight table W (N,B) for points V; copy to other meshes via nearest neighbours"""
    def __init__(self, V, W, names):
        self.V, self.W, self.names = np.asarray(V), np.asarray(W), list(names)
        self.kd = KDTree(len(self.V))
        for i, v in enumerate(self.V):
            self.kd.insert(Vector(v), i)
        self.kd.balance()

    def sample(self, pts, k=4):
        out = np.zeros((len(pts), self.W.shape[1]))
        for i, p in enumerate(pts):
            res = self.kd.find_n(Vector(p), k)
            ws = np.array([1.0 / (r[2] + 1e-4) for r in res])
            idx = [r[1] for r in res]
            out[i] = (self.W[idx] * ws[:, None]).sum(0) / ws.sum()
        return out


def assign_weights(ob, W, names, thresh=0.01):
    """W (N,B) dense; writes vertex groups via bmesh deform layer"""
    groups = {}
    for nm in names:
        g = ob.vertex_groups.get(nm) or ob.vertex_groups.new(name=nm)
        groups[nm] = g.index
    col = [groups[nm] for nm in names]
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    dl = bm.verts.layers.deform.verify()
    bm.verts.ensure_lookup_table()
    for i, v in enumerate(bm.verts):
        row = W[i]
        s = row.sum()
        if s <= 0:
            continue
        for j in np.nonzero(row > thresh * s)[0]:
            v[dl][col[j]] = float(row[j] / s)
    bm.to_mesh(ob.data)
    bm.free()


def rigid(ob, bone):
    g = ob.vertex_groups.new(name=bone)
    g.add(list(range(len(ob.data.vertices))), 1.0, "REPLACE")


def armature_mod(ob, rig):
    ob.parent = rig
    m = ob.modifiers.new("Armature", "ARMATURE")
    m.object = rig
    # keep the armature first in the stack
    idx = ob.modifiers.find("Armature")
    if idx > 0:
        ob.modifiers.move(idx, 0)
    return m
