"""Generates the strongman character meshes from signed distance fields.

Output: character/build/parts.npz with verts/faces/attributes per part.
Run with system python (numpy + scikit-image).
"""
import os
import numpy as np
from skimage.measure import marching_cubes

OUT = os.path.join(os.path.dirname(__file__), "build")
os.makedirs(OUT, exist_ok=True)

V = np.array
F32 = np.float32


# ---------------------------------------------------------------- primitives
def norm(v):
    return np.sqrt((v * v).sum(-1))


def ell(p, c, r):
    r = V(r, F32)
    q = (p - V(c, F32)) / r
    k0 = norm(q)
    k1 = norm(q / r)
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)


def sph(p, c, r):
    return norm(p - V(c, F32)) - r


def rcone(p, a, b, ra, rb):
    a = V(a, F32); b = V(b, F32)
    pa = p - a; ba = b - a
    h = np.clip((pa @ ba) / (ba @ ba), 0, 1)
    return norm(pa - h[:, None] * ba) - (ra + (rb - ra) * h)


def rbox(p, c, half, r):
    q = np.abs(p - V(c, F32)) - V(half, F32) + r
    return norm(np.maximum(q, 0)) + np.minimum(q.max(-1), 0) - r


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def U(k, *ds):
    d = ds[0]
    for e in ds[1:]:
        d = smin(d, e, k)
    return d


def mir(p):
    q = p.copy()
    q[:, 0] = np.abs(q[:, 0])
    return q


def lerp(a, b, t):
    return V(a, F32) + (V(b, F32) - V(a, F32)) * t


# ---------------------------------------------------------------- skeleton
S = (0.28, 0.015, 1.345)   # shoulder
E = (0.33, 0.040, 1.050)   # elbow
W = (0.345, 0.012, 0.810)  # wrist
HP = (0.100, 0.000, 0.830)  # hip
K = (0.125, -0.015, 0.470)  # knee
AN = (0.125, 0.030, 0.090)  # ankle
BELT_Z = 0.955
HEAD_DZ = -0.12
HEAD_DY = -0.038
BUCKLE_Y = -0.19  # recomputed in main


def torso_parts(p):
    m = mir(p)
    return {
        "chest": ell(p, (0, 0.012, 1.225), (0.205, 0.172, 0.17)),
        "pec": ell(m, (0.09, -0.072, 1.255), (0.10, 0.066, 0.08)),
        "belly": ell(p, (0, -0.002, 1.06), (0.182, 0.135, 0.15)),
        "pelvis": ell(p, (0, 0.012, 0.90), (0.178, 0.128, 0.115)),
        "glute": ell(m, (0.077, 0.058, 0.85), (0.098, 0.082, 0.10)),
        "lat": ell(m, (0.125, 0.045, 1.23), (0.135, 0.095, 0.15)),
        "trap": rcone(m, (0.0, 0.035, 1.535), (0.21, 0.03, 1.39), 0.09, 0.08),
        "upback": ell(p, (0, 0.07, 1.39), (0.15, 0.085, 0.15)),
        "neck": rcone(p, (0, 0.03, 1.36), (0, -0.012, 1.64), 0.108, 0.094),
    }


def arm_parts(p):
    m = mir(p)
    ew = (V(W) - V(E))
    return {
        "delt": ell(m, (0.282, 0.005, 1.35), (0.11, 0.104, 0.118)),
        "upper": rcone(m, S, E, 0.076, 0.058),
        "bicep": ell(m, lerp(S, E, 0.52) + V((0, -0.03, 0)), (0.054, 0.052, 0.08)),
        "tricep": ell(m, lerp(S, E, 0.40) + V((0.012, 0.034, 0)), (0.058, 0.054, 0.11)),
        "fore": rcone(m, E, W, 0.058, 0.032),
        "foremus": ell(m, lerp(E, W, 0.22) + V((0.01, -0.01, 0)), (0.060, 0.055, 0.095)),
    }


def hand_parts(p):
    m = mir(p)
    m = V(W, F32) + (m - V(W, F32)) / 1.2
    hc = V(W) + V((0.006, -0.004, -0.072))
    return {k: d * 1.2 for k, d in {
        "palm": rbox(m, hc + V((0, 0, 0.0)), (0.022, 0.041, 0.038), 0.02),
        "thumb": rcone(m, V(W) + V((-0.022, -0.03, -0.03)), V(W) + V((-0.034, -0.05, -0.078)), 0.017, 0.013),
        **{f"f{i}": U(0.006,
                      rcone(m, hc + V((0.002, yi, -0.028)), hc + V((-0.006, yi * 1.05, -0.084 + li)), 0.0118, 0.0105),
                      rcone(m, hc + V((-0.006, yi * 1.05, -0.084 + li)), hc + V((-0.026, yi * 1.05, -0.098 + li)), 0.0105, 0.009))
           for i, (yi, li) in enumerate(((-0.033, 0.006), (-0.011, 0.0), (0.011, 0.002), (0.032, 0.012)))},
    }.items()}


def leg_parts(p):
    m = mir(p)
    return {
        "thigh": rcone(m, HP, K, 0.13, 0.075),
        "quad": ell(m, lerp(HP, K, 0.5) + V((0.012, -0.03, 0)), (0.088, 0.072, 0.15)),
        "calf": ell(m, (0.136, 0.05, 0.34), (0.072, 0.081, 0.115)),
        "shin": rcone(m, K, AN, 0.058, 0.040),
        "foot": rcone(m, AN, (0.13, -0.10, 0.04), 0.042, 0.035),
    }


def body_sdf(p, with_labels=False):
    t = torso_parts(p); a = arm_parts(p); h = hand_parts(p); l = leg_parts(p)
    dt = U(0.05, *t.values())
    da = U(0.03, *a.values())
    dh = U(0.012, *h.values())
    dl = U(0.04, *l.values())
    d = smin(dt, da, 0.04)
    d = smin(d, dh, 0.015)
    d = smin(d, dl, 0.05)
    if with_labels:
        return d, {"torso": dt, "neck": t["neck"], "arm": da, "hand": dh, "leg": dl}
    return d


# ---------------------------------------------------------------- head
def head_parts(p):
    m = mir(p)
    return {
        "cran": rbox(p, (0, 0.0, 1.815), (0.079, 0.090, 0.085), 0.04),
        "jaw": rbox(p, (0, -0.02, 1.70), (0.072, 0.076, 0.052), 0.034),
        "cheek": ell(m, (0.05, -0.07, 1.775), (0.032, 0.026, 0.028)),
        "brow": rcone(p, (-0.052, -0.099, 1.834), (0.052, -0.099, 1.834), 0.018, 0.018),
        "ear": ell(m, (0.100, 0.014, 1.795), (0.022, 0.030, 0.034)),
    }


def nose_sdf(p):
    m = mir(p)
    n = smin(rcone(p, (0, -0.103, 1.82), (0, -0.127, 1.772), 0.008, 0.0125),
             sph(p, (0, -0.119, 1.771), 0.0128), 0.008)
    return smin(n, ell(m, (0.012, -0.115, 1.767), (0.01, 0.009, 0.008)), 0.005)


def head_sdf(p):
    hp = head_parts(p)
    d = U(0.022, hp["cran"], hp["jaw"], hp["cheek"], hp["brow"])
    d = smin(d, hp["ear"], 0.006)
    d = smin(d, nose_sdf(p), 0.012)
    # ear hollow
    m = mir(p)
    d = np.maximum(d, -ell(m, (0.118, 0.010, 1.795), (0.006, 0.018, 0.023)))
    return d


def mouth_sdf(p):
    # D-shaped opening: flat top (teeth line), round bottom
    # wide crescent grin: corners curve up
    x = p[:, 0]
    ztop = 1.729 + 0.014 * (x / 0.052) ** 2
    return np.maximum(ell(p, (0, -0.11, 1.726), (0.052, 0.06, 0.047)), p[:, 2] - ztop)


def teeth_sdf(p):
    x = p[:, 0]; y = p[:, 1]; z = p[:, 2]
    ztop = 1.729 + 0.014 * (x / 0.052) ** 2
    d = mouth_sdf(p) + 0.0015
    d = np.maximum(d, (ztop - 0.018) - z)
    d = np.maximum(d, np.abs(y + 0.102) - 0.0045)
    return d


def head_core(p):
    hp = head_parts(p)
    d = U(0.022, hp["cran"], hp["jaw"], hp["cheek"], hp["brow"])
    return smin(d, nose_sdf(p), 0.012)


def beard_sdf(p):
    x = np.abs(p[:, 0]); y = p[:, 1]; z = p[:, 2]
    top = 1.748 + 0.75 * np.maximum(0, x - 0.04) + 0.25 * np.maximum(0, y + 0.03)
    # thickness tapers to nothing at the upper edge so it blends into the cheek
    thick = 0.009 * np.clip((top - z) / 0.02, 0.12, 1.0)
    d = head_core(p) - thick
    # rounded U-shaped chin
    d = smin(d, ell(p, (0, -0.056, 1.668), (0.055, 0.058, 0.034)), 0.02)
    d = np.maximum(d, z - top)
    d = np.maximum(d, y - (-0.006 + 0.5 * np.clip(1.785 - z, 0, None)))   # back edge: ear -> jaw corner
    # neck beard: fade down the throat
    d = np.maximum(d, 1.655 - z + 0.4 * np.maximum(0, y + 0.02))
    # rounded bottom outline seen from the front (U, not a square block)
    u = (np.sqrt((x / 0.083) ** 2 + ((z - 1.735) / 0.098) ** 2) - 1.0) * 0.05
    d = np.maximum(d, np.where(z < 1.735, u, -1.0))
    return d


def hair_sdf(p):
    x = p[:, 0]; y = p[:, 1]; z = p[:, 2]
    saw = np.abs(((x * 48 + 0.35 * np.sin(y * 55)) % 1.0) - 0.5) * 2
    saw2 = np.abs(((y * 37 + 0.3 * np.sin(x * 70)) % 1.0) - 0.5) * 2
    rough = (0.5 * np.sin(x * 330 + 2.0 * np.sin(y * 90)) + 0.35 * np.sin(y * 410 + x * 120)
             + 0.3 * np.sin(x * 170 - y * 260 + 1.7))
    rough2 = (0.6 * np.sin(x * 190 + 1.5 * np.sin(y * 70) + 0.7) * np.sin(y * 150 + x * 40)
              + 0.4 * np.sin(x * 95 - y * 120 + 2.1))
    top = 1.912 + 0.009 * np.clip(rough2 + 0.2, 0, None)
    q = p.copy()
    q[:, 1] = q[:, 1] + 0.22 * np.clip(z - 1.84, 0, None)   # top juts forward over the forehead
    q[:, 0] = q[:, 0] / (1.0 + 1.6 * np.clip(z - 1.835, 0, None))  # flares wider toward the top
    box = rbox(q, (0, 0.004, 1.875), (0.085, 0.096, 0.085), 0.04)
    box = np.maximum(box, z - top)
    box = np.maximum(box, 1.835 - z)
    zlim = 1.775 - 0.085 * np.clip((y - 0.0) / 0.06, 0, 1)
    side = np.maximum(head_core(p) - 0.006, np.maximum(zlim - z, y - 0.12))
    d = smin(box, side, 0.01)
    # forehead / hairline cut
    cut = rbox(p, (0, -0.15, 1.80), (0.2, 0.085, 0.062), 0.012)
    d = np.maximum(d, -cut)
    # ear clearance
    d = np.maximum(d, -ell(mir(p), (0.11, 0.012, 1.78), (0.03, 0.04, 0.05)))
    return d


# ---------------------------------------------------------------- clothing
def shorts_sdf(p):
    z = p[:, 2]; x = np.abs(p[:, 0])
    t = torso_parts(p); l = leg_parts(p)
    legs = U(0.02, l["thigh"], l["quad"])
    base = smin(U(0.05, t["pelvis"], t["glute"], t["belly"]), legs, 0.03)
    flare = 0.013 + 0.024 * np.clip((0.76 - z) / 0.12, 0, 1)
    d = base - flare
    # inseam gap / crotch V
    gap = 0.004 + 0.6 * np.maximum(0, 0.668 - z)
    d = np.maximum(d, -(np.maximum(x - gap, z - 0.668)))
    hem = 0.615 + 0.025 * np.clip((0.11 - x) / 0.08, 0, 1)
    d = np.maximum(d, hem - z)
    d = np.maximum(d, z - 0.94)
    return d


def belt_sdf(p):
    z = p[:, 2]
    t = torso_parts(p)
    base = U(0.05, t["belly"], t["pelvis"], t["glute"])
    return np.maximum(base - 0.024, np.abs(z - BELT_Z) - 0.054)


def rrect2(x, z, hx, hz, r):
    qx = np.abs(x) - hx + r; qz = np.abs(z) - hz + r
    return np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qz, 0) ** 2) + np.minimum(np.maximum(qx, qz), 0) - r


def buckle_sdf(p):
    q = p - V((0, BUCKLE_Y - 0.010, BELT_Z), F32)
    x = q[:, 0]; y = q[:, 1]; z = q[:, 2]
    ring = np.maximum(rrect2(x, z, 0.028, 0.025, 0.021), -rrect2(x, z, 0.0195, 0.0165, 0.0145))
    bar = rrect2(x, z, 0.021, 0.0038, 0.003)
    d2 = np.minimum(ring, bar)
    return np.maximum(d2, np.abs(y) - 0.006)


def tape_sdf(p):
    m = mir(p)
    d_arm = rcone(m, E, W, 0.058, 0.032) - 0.007
    ax = V(W, F32) - V(E, F32); L = np.linalg.norm(ax); ax /= L
    s = (m - V(W, F32)) @ ax  # 0 at wrist, negative toward elbow
    return np.maximum(d_arm, np.abs(s + 0.024) - 0.017)


def shoe_sdf(p):
    m = mir(p)
    a = rbox(m, (0.132, 0.012, 0.066), (0.052, 0.085, 0.05), 0.04)
    b = ell(m, (0.134, -0.115, 0.04), (0.054, 0.1, 0.036))
    d = smin(a, b, 0.03)
    return np.maximum(d, 0.0 - p[:, 2])


def sole_sdf(p):
    m = mir(p)
    a = rbox(m, (0.133, -0.03, 0.0045), (0.05, 0.115, 0.0045), 0.004)
    return a


# ---------------------------------------------------------------- face bits (small objects)
def eye_white_sdf(p):
    m = mir(p)
    return ell(m, (0.036, -0.092, 1.8035), (0.017, 0.008, 0.0045))


# ---------------------------------------------------------------- meshing
def mesh(fn, lo, hi, step):
    lo = V(lo, F32); hi = V(hi, F32)
    n = np.ceil((hi - lo) / step).astype(int) + 1
    xs = [lo[i] + np.arange(n[i], dtype=F32) * step for i in range(3)]
    X, Y, Z = np.meshgrid(*xs, indexing="ij")
    P = np.stack([X.ravel(), Y.ravel(), Z.ravel()], -1)
    d = np.empty(len(P), F32)
    CH = 2_000_000
    for i in range(0, len(P), CH):
        d[i:i + CH] = fn(P[i:i + CH])
    d = d.reshape(n)
    v, f, _, _ = marching_cubes(d, 0.0, spacing=(step, step, step))
    v = v + lo
    return v.astype(F32), f.astype(np.int32)


def taubin(v, f, iters=12, lam=0.5, mu=-0.53):
    import scipy.sparse as sp
    n = len(v)
    i = np.concatenate([f[:, 0], f[:, 1], f[:, 2], f[:, 1], f[:, 2], f[:, 0]])
    j = np.concatenate([f[:, 1], f[:, 2], f[:, 0], f[:, 0], f[:, 1], f[:, 2]])
    A = sp.csr_matrix((np.ones(len(i), F32), (i, j)), shape=(n, n))
    A.data[:] = 1.0
    deg = np.asarray(A.sum(1)).ravel()
    Dinv = sp.diags(1.0 / np.maximum(deg, 1))
    L = Dinv @ A
    v = v.astype(np.float64)
    for _ in range(iters):
        v = v + lam * (L @ v - v)
        v = v + mu * (L @ v - v)
    return v.astype(F32)


def body_attrs(v):
    d, lab = body_sdf(v, True)
    names = list(lab.keys())
    L = np.stack([lab[k] for k in names], -1)
    label = np.argmin(L, -1)
    x = np.abs(v[:, 0]); y = v[:, 1]; z = v[:, 2]
    is_torso = (label == names.index("torso"))
    is_arm = (label == names.index("arm"))
    is_hand = (label == names.index("hand"))
    # --- tank top signed distance (+ inside)
    front = y < 0.0
    neck_front = 1.27 + 0.21 * np.clip(x / 0.105, 0, 1.5) ** 3.0
    neck_back = 1.34 + 0.14 * np.clip(x / 0.095, 0, 1.4) ** 2.6
    neck_z = np.where(front, neck_front, neck_back)
    arm_front = np.interp(z, [0.96, 1.0, 1.04, 1.12, 1.24, 1.34, 1.42, 1.6], [0.30, 0.25, 0.178, 0.16, 0.152, 0.16, 0.168, 0.168])
    # racer back: straps converge between the shoulder blades
    arm_back = np.interp(z, [1.0, 1.06, 1.12, 1.2, 1.3, 1.4, 1.6], [0.30, 0.24, 0.15, 0.115, 0.10, 0.11, 0.12])
    bf = np.clip((y + 0.01) / 0.06, 0, 1)
    arm_x = arm_front * (1 - bf) + arm_back * bf
    tank = np.minimum.reduce([neck_z - z, arm_x - x, z - 0.93])
    # continuous mask: positive where torso dominates arms / legs / hands (avoids jagged label edges)
    near_t = np.minimum(lab["torso"], lab["neck"])
    tank = np.minimum.reduce([tank, lab["arm"] - near_t + 0.004, lab["leg"] - near_t + 0.01,
                              lab["hand"] - near_t])
    tank = np.where(z > 1.54, -1.0, tank)
    # white side stripe on the tank
    stripe = ((arm_x - x < 0.009) & (arm_x - x > 0) & (z < 1.2) & (z > 0.97) & front).astype(F32)
    # --- chalk on forearms & hands
    ew = V(W, F32) - V(E, F32); Lw = np.linalg.norm(ew)
    tt = ((mir(v) - V(E, F32)) @ (ew / Lw)) / Lw  # 0 elbow .. 1 wrist
    rng = np.random.default_rng(3)
    nz = (np.sin(v[:, 2] * 90 + v[:, 1] * 60) * 0.5 + np.sin(v[:, 2] * 211 + v[:, 0] * 150) * 0.35
          + np.sin(v[:, 1] * 300 + v[:, 2] * 40) * 0.25)
    sw = V(W, F32) - V(S, F32); Ls = np.linalg.norm(sw)
    ts = ((mir(v) - V(S, F32)) @ (sw / Ls)) / Ls  # 0 shoulder .. 1 wrist
    nz2 = (np.sin(v[:, 2] * 140 + np.sin(v[:, 1] * 90) * 2) * 0.5 + np.sin(v[:, 0] * 180 + v[:, 2] * 70) * 0.5
           + np.sin(v[:, 1] * 230 - v[:, 2] * 120) * 0.4)
    chalk = np.where(is_arm, tt + 0.16 * nz2 - 0.2, -1.0)
    # scattered chalk dots on upper arm and shoulder
    rng2 = np.random.default_rng(7)
    up = np.where(is_arm & (z > 1.02))[0]
    if len(up):
        cen = v[rng2.choice(up, 9, replace=False)]
        dmin = np.full(len(v), 1.0, F32)
        for c in cen:
            dmin = np.minimum(dmin, norm(v - c))
        chalk = np.where(is_arm & (dmin < 0.004), 1.0, chalk)
    chalk = np.where(is_hand, 1.0, chalk)
    # dusty spots on upper arm
    sock = (0.165 - z)
    return {"tank": tank.astype(F32), "stripe": stripe, "chalk": chalk.astype(F32),
            "sock": sock.astype(F32), "label": label.astype(F32)}


# ================================================================ rig data
HEAD_PIVOT = V((0, -0.04 + HEAD_DY, 1.625 + HEAD_DZ), F32)
HEAD_SCALE = 1.15
TOE = (0.132, -0.20, 0.035)


def to_head_space(v):
    """move head-modelled verts into the final (lowered, enlarged) head position"""
    v = v.copy()
    v[:, 2] += HEAD_DZ
    v[:, 1] += HEAD_DY
    return HEAD_PIVOT + (v - HEAD_PIVOT) * HEAD_SCALE


def bones():
    """rest skeleton (Blender armature space, character faces -Y). name -> (head, tail, parent)"""
    S_, E_, W_, HP_, K_, AN_ = map(np.array, (S, E, W, HP, K, AN))
    b = {
        "root": ((0, 0, 0), (0, 0.25, 0), None),
        "hips": ((0, 0.0, 0.93), (0, 0.0, 1.02), "root"),
        "spine": ((0, 0.0, 1.02), (0, 0.005, 1.18), "hips"),
        "chest": ((0, 0.005, 1.18), (0, 0.01, 1.42), "spine"),
        "neck": ((0, 0.01, 1.42), (0, -0.02, 1.52), "chest"),
        "head": ((0, -0.02, 1.52), (0, -0.02, 1.78), "neck"),
    }
    for sx, sd in ((1, "L"), (-1, "R")):
        f = np.array((sx, 1, 1))
        b[f"shoulder.{sd}"] = (tuple((0.05, 0.03, 1.40) * f), tuple(S_ * f), "chest")
        b[f"upper_arm.{sd}"] = (tuple(S_ * f), tuple(E_ * f), f"shoulder.{sd}")
        b[f"forearm.{sd}"] = (tuple(E_ * f), tuple(W_ * f), f"upper_arm.{sd}")
        b[f"hand.{sd}"] = (tuple(W_ * f), tuple((W_ + (0.004, -0.004, -0.078)) * f), f"forearm.{sd}")
        b[f"fingers.{sd}"] = (tuple((W_ + (0.004, -0.004, -0.078)) * f), tuple((W_ + (-0.02, -0.01, -0.175)) * f), f"hand.{sd}")
        b[f"thigh.{sd}"] = (tuple(HP_ * f), tuple(K_ * f), "hips")
        b[f"shin.{sd}"] = (tuple(K_ * f), tuple(AN_ * f), f"thigh.{sd}")
        b[f"foot.{sd}"] = (tuple(AN_ * f), tuple(np.array(TOE) * f), f"shin.{sd}")
    return b


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def seg_t(p, a, b):
    a = V(a, F32); b = V(b, F32); ab = b - a
    return ((p - a) @ ab) / (ab @ ab)


def body_weights(v):
    """smooth skin weights from the SDF part fields. returns dict bone -> weight array"""
    _, lab = body_sdf(v, True)
    names = ["torso", "arm", "hand", "leg"]
    D = np.stack([np.minimum(lab["torso"], lab["neck"]), lab["arm"], lab["hand"], lab["leg"]], -1)
    D = D - D.min(1, keepdims=True)
    M = np.exp(-D / np.array([0.012, 0.012, 0.006, 0.02], F32))
    M /= M.sum(1, keepdims=True)
    mt, ma, mh, ml = M.T
    m = mir(v)
    x, z = v[:, 0], v[:, 2]
    W8 = {}

    def add(name, w):
        W8[name] = W8.get(name, 0) + w

    # torso split by height
    h_sp = sstep(0.95, 1.05, z)
    h_ch = sstep(1.12, 1.24, z)
    h_nk = sstep(1.44, 1.52, z) * sstep(0.13, 0.07, np.abs(x))
    h_hd = sstep(1.53, 1.60, z)
    add("hips", mt * (1 - h_sp))
    add("spine", mt * h_sp * (1 - h_ch))
    tchest = mt * h_ch * (1 - h_nk)
    tneck = mt * h_ch * h_nk
    add("chest", tchest)
    add("neck", tneck * (1 - h_hd))
    add("head", tneck * h_hd)
    for sx, sd in ((1, "L"), (-1, "R")):
        side = sstep(-0.01, 0.01, sx * x)
        # arm: shoulder / upper / forearm
        te = seg_t(m, S, E)                      # 0 shoulder .. 1 elbow
        sh_blend = sstep(-0.05, 0.25, te)       # near the shoulder -> shoulder bone
        el = sstep(0.88, 1.12, te)               # elbow blend
        wa = ma * side
        add(f"shoulder.{sd}", wa * (1 - sh_blend) * 0.7)
        add("chest", wa * (1 - sh_blend) * 0.3)
        add(f"upper_arm.{sd}", wa * sh_blend * (1 - el))
        tw = seg_t(m, E, W)                      # 0 elbow .. 1 wrist
        wr = sstep(0.93, 1.07, tw)
        add(f"forearm.{sd}", wa * sh_blend * el * (1 - wr))
        add(f"hand.{sd}", wa * sh_blend * el * wr)
        # hand / fingers
        wh = mh * side
        fz = W[2] - z
        fing = sstep(0.07, 0.095, fz)
        add(f"hand.{sd}", wh * (1 - fing))
        add(f"fingers.{sd}", wh * fing)
        # leg
        wl = ml * side
        tk = seg_t(m, HP, K)
        hipb = sstep(-0.12, 0.12, tk)
        kn = sstep(0.9, 1.1, tk)
        tan = seg_t(m, K, AN)
        an = sstep(0.92, 1.03, tan)
        add("hips", wl * (1 - hipb))
        add(f"thigh.{sd}", wl * hipb * (1 - kn))
        add(f"shin.{sd}", wl * hipb * kn * (1 - an))
        add(f"foot.{sd}", wl * hipb * kn * an)
    tot = sum(W8.values())
    return {k: (w / np.maximum(tot, 1e-6)).astype(F32) for k, w in W8.items()}


def main(step_body=0.003):
    parts = {}
    print("body...", flush=True)
    v, f = mesh(body_sdf, (-0.48, -0.25, 0.0), (0.48, 0.21, 1.58), step_body)
    v = taubin(v, f, 14)
    at = body_attrs(v)
    for k, w in body_weights(v).items():
        at["w_" + k] = w
    parts["body"] = (v, f, at)
    print("body", len(v), flush=True)
    v, f = mesh(head_sdf, (-0.14, -0.17, 1.60), (0.14, 0.14, 1.93), 0.0018)
    parts["head"] = (to_head_space(v), f, {})
    v, f = mesh(beard_sdf, (-0.14, -0.17, 1.58), (0.14, 0.08, 1.85), 0.0016)
    bxx = np.abs(v[:, 0])
    btop = 1.748 + 0.75 * np.maximum(0, bxx - 0.04) + 0.25 * np.maximum(0, v[:, 1] + 0.03)
    battr = {"bz": (v[:, 2] - 1.70).astype(F32), "bx": bxx.astype(F32), "btop": (btop - v[:, 2]).astype(F32)}
    parts["beard"] = (to_head_space(v), f, battr)
    v, f = mesh(hair_sdf, (-0.14, -0.13, 1.76), (0.14, 0.15, 1.97), 0.0018)
    parts["hair"] = (to_head_space(v), f, {"hz": (v[:, 2] - 1.80).astype(F32)})
    global BUCKLE_Y
    ys = np.linspace(-0.30, 0.0, 3001, dtype=F32)
    P = np.stack([np.zeros_like(ys), ys, np.full_like(ys, BELT_Z)], -1)
    BUCKLE_Y = float(ys[np.argmax(belt_sdf(P) < 0)]) - 0.002
    v, f = mesh(shorts_sdf, (-0.34, -0.25, 0.54), (0.34, 0.24, 0.96), 0.003)
    z = v[:, 2]; x = np.abs(v[:, 0])
    hem = 0.615 + 0.025 * np.clip((0.11 - x) / 0.08, 0, 1)
    v = taubin(v, f, 8)
    parts["shorts"] = (v, f, {"hem": (z - hem).astype(F32), "side": (np.abs(v[:, 1])).astype(F32), "x": x.astype(F32)})
    v, f = mesh(belt_sdf, (-0.27, -0.25, 0.88), (0.27, 0.22, 1.03), 0.003)
    parts["belt"] = (v, f, {"bz": (v[:, 2] - BELT_Z).astype(F32)})
    v, f = mesh(buckle_sdf, (-0.06, BUCKLE_Y - 0.03, BELT_Z - 0.06), (0.06, BUCKLE_Y + 0.03, BELT_Z + 0.06), 0.0012)
    parts["buckle"] = (v, f, {})
    v, f = mesh(tape_sdf, (-0.42, -0.08, 0.74), (0.42, 0.1, 0.92), 0.0018)
    mm = mir(v); ax = V(W, F32) - V(E, F32); ax /= np.linalg.norm(ax)
    parts["tape"] = (v, f, {"s": ((mm - V(W, F32)) @ ax).astype(F32)})
    v, f = mesh(shoe_sdf, (-0.22, -0.22, 0.0), (0.22, 0.14, 0.17), 0.003)
    parts["shoes"] = (v, f, {"y": v[:, 1].astype(F32), "z": v[:, 2].astype(F32), "x": np.abs(v[:, 0]).astype(F32)})

    out = {}
    for name, (v, f, at) in parts.items():
        out[name + "__v"] = v.astype(F32)
        out[name + "__f"] = f
        for k, a in at.items():
            out[name + "__a__" + k] = np.asarray(a, F32)
    import json
    out["__bones"] = np.frombuffer(json.dumps(bones()).encode(), np.uint8)
    np.savez_compressed(os.path.join(OUT, "parts.npz"), **out)
    print("saved", {k: len(v[0]) for k, v in parts.items()})


if __name__ == "__main__":
    import sys
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 0.003)
