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
S = (0.262, 0.015, 1.345)   # shoulder
E = (0.322, 0.040, 1.050)   # elbow
W = (0.342, 0.012, 0.810)  # wrist
HP = (0.100, 0.000, 0.830)  # hip
K = (0.125, -0.015, 0.470)  # knee
AN = (0.125, 0.030, 0.090)  # ankle
BELT_Z = 0.955
HEAD_DZ = -0.17
BUCKLE_Y = -0.19  # recomputed in main


def torso_parts(p):
    m = mir(p)
    return {
        "chest": ell(p, (0, 0.005, 1.225), (0.205, 0.148, 0.17)),
        "pec": ell(m, (0.09, -0.072, 1.255), (0.10, 0.066, 0.08)),
        "belly": ell(p, (0, -0.015, 1.06), (0.182, 0.152, 0.15)),
        "pelvis": ell(p, (0, 0.012, 0.90), (0.178, 0.128, 0.115)),
        "glute": ell(m, (0.077, 0.058, 0.85), (0.098, 0.082, 0.10)),
        "lat": ell(m, (0.115, 0.045, 1.225), (0.125, 0.092, 0.15)),
        "trap": rcone(m, (0.0, 0.035, 1.49), (0.20, 0.03, 1.385), 0.085, 0.078),
        "neck": rcone(p, (0, 0.012, 1.36), (0, 0.006, 1.56), 0.083, 0.078),
    }


def arm_parts(p):
    m = mir(p)
    ew = (V(W) - V(E))
    return {
        "delt": ell(m, (0.262, 0.005, 1.35), (0.100, 0.104, 0.118)),
        "upper": rcone(m, S, E, 0.088, 0.066),
        "bicep": ell(m, lerp(S, E, 0.55) + V((0, -0.028, 0)), (0.062, 0.058, 0.10)),
        "tricep": ell(m, lerp(S, E, 0.40) + V((0.012, 0.034, 0)), (0.068, 0.062, 0.12)),
        "fore": rcone(m, E, W, 0.058, 0.039),
        "foremus": ell(m, lerp(E, W, 0.22) + V((0.01, -0.01, 0)), (0.060, 0.055, 0.095)),
    }


def hand_parts(p):
    m = mir(p)
    hc = V(W) + V((0.006, -0.004, -0.072))
    return {
        "palm": rbox(m, hc + V((0, 0, 0.008)), (0.024, 0.044, 0.042), 0.022),
        "thumb": rcone(m, V(W) + V((-0.022, -0.03, -0.03)), V(W) + V((-0.034, -0.05, -0.078)), 0.017, 0.013),
        **{f"f{i}": U(0.006,
                      rcone(m, hc + V((0.002, yi, -0.028)), hc + V((-0.006, yi * 1.05, -0.075 + li)), 0.0135, 0.012),
                      rcone(m, hc + V((-0.006, yi * 1.05, -0.075 + li)), hc + V((-0.028, yi * 1.05, -0.088 + li)), 0.012, 0.0105))
           for i, (yi, li) in enumerate(((-0.033, 0.006), (-0.011, 0.0), (0.011, 0.002), (0.032, 0.012)))},
    }


def leg_parts(p):
    m = mir(p)
    return {
        "thigh": rcone(m, HP, K, 0.115, 0.07),
        "quad": ell(m, lerp(HP, K, 0.5) + V((0.012, -0.03, 0)), (0.078, 0.064, 0.15)),
        "calf": ell(m, (0.136, 0.05, 0.34), (0.066, 0.074, 0.11)),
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
        "cran": rbox(p, (0, 0.006, 1.815), (0.085, 0.098, 0.085), 0.045),
        "jaw": rbox(p, (0, -0.010, 1.715), (0.088, 0.086, 0.046), 0.036),
        "cheek": ell(m, (0.055, -0.066, 1.772), (0.04, 0.034, 0.034)),
        "brow": rcone(p, (-0.056, -0.092, 1.833), (0.056, -0.092, 1.833), 0.017, 0.017),
        "ear": ell(m, (0.103, 0.014, 1.79), (0.022, 0.034, 0.046)),
    }


def nose_sdf(p):
    return smin(rcone(p, (0, -0.101, 1.818), (0, -0.115, 1.776), 0.009, 0.015),
                sph(p, (0, -0.112, 1.772), 0.017), 0.008)


def head_sdf(p):
    hp = head_parts(p)
    d = U(0.022, hp["cran"], hp["jaw"], hp["cheek"], hp["brow"])
    d = smin(d, hp["ear"], 0.006)
    d = smin(d, nose_sdf(p), 0.012)
    # ear hollow
    m = mir(p)
    d = np.maximum(d, -ell(m, (0.12, 0.01, 1.79), (0.008, 0.022, 0.032)))
    return d


def mouth_sdf(p):
    # D-shaped opening: flat top (teeth line), round bottom
    return np.maximum(ell(p, (0, -0.11, 1.716), (0.044, 0.06, 0.03)), p[:, 2] - 1.727)


def head_core(p):
    hp = head_parts(p)
    d = U(0.022, hp["cran"], hp["jaw"], hp["cheek"], hp["brow"])
    return smin(d, nose_sdf(p), 0.012)


def beard_sdf(p):
    x = np.abs(p[:, 0]); y = p[:, 1]; z = p[:, 2]
    top = 1.742 + 0.85 * np.maximum(0, x - 0.045) + 0.2 * np.maximum(0, y + 0.03)
    # thickness tapers to nothing at the upper edge so it blends into the cheek
    thick = 0.009 * np.clip((top - z) / 0.02, 0.12, 1.0)
    d = head_core(p) - thick
    # fuller, rounded chin
    d = smin(d, ell(p, (0, -0.05, 1.672), (0.066, 0.058, 0.042)), 0.025)
    d = np.maximum(d, z - top)
    d = np.maximum(d, y - 0.035)          # nothing behind the ears
    # neck beard: fade down the throat
    d = np.maximum(d, 1.635 - z + 0.4 * np.maximum(0, y + 0.02))
    d = np.maximum(d, -mouth_sdf(p))
    # stop at the nose
    d = np.maximum(d, -(rcone(p, (0, -0.101, 1.818), (0, -0.115, 1.776), 0.017, 0.024)))
    return d


def hair_sdf(p):
    x = p[:, 0]; y = p[:, 1]; z = p[:, 2]
    saw = np.abs(((x * 48 + 0.35 * np.sin(y * 55)) % 1.0) - 0.5) * 2
    saw2 = np.abs(((y * 37 + 0.3 * np.sin(x * 70)) % 1.0) - 0.5) * 2
    top = 1.936 + 0.007 * saw + 0.006 * saw2
    box = rbox(p, (0, 0.012, 1.875), (0.093, 0.104, 0.085), 0.03)
    box = np.maximum(box, z - top)
    box = np.maximum(box, 1.835 - z)
    side = np.maximum(head_core(p) - 0.006, np.maximum(1.775 - z, y - 0.09))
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
    base = U(0.05, t["pelvis"], t["glute"], t["belly"], l["thigh"], l["quad"])
    flare = 0.014 + 0.032 * np.clip((0.74 - z) / 0.13, 0, 1)
    d = base - flare
    hem = 0.60 + 0.045 * np.clip((0.11 - x) / 0.08, 0, 1)
    d = np.maximum(d, hem - z)
    d = np.maximum(d, z - 0.94)
    return d


def belt_sdf(p):
    z = p[:, 2]
    t = torso_parts(p)
    base = U(0.05, t["belly"], t["pelvis"], t["glute"])
    return np.maximum(base - 0.024, np.abs(z - BELT_Z) - 0.054)


def buckle_sdf(p):
    q = p - V((0, BUCKLE_Y, BELT_Z), F32)
    outer = rbox(q, (0, 0, 0), (0.032, 0.006, 0.036), 0.024)
    inner = rbox(q, (0, 0, 0), (0.022, 0.02, 0.026), 0.016)
    ring = np.maximum(outer, -inner)
    bar = rbox(q, (0, 0, 0), (0.026, 0.005, 0.0045), 0.003)
    return np.minimum(ring, bar)


def tape_sdf(p):
    m = mir(p)
    d_arm = rcone(m, E, W, 0.058, 0.039) - 0.007
    ax = V(W, F32) - V(E, F32); L = np.linalg.norm(ax); ax /= L
    s = (m - V(W, F32)) @ ax  # 0 at wrist, negative toward elbow
    return np.maximum(d_arm, np.abs(s + 0.028) - 0.024)


def shoe_sdf(p):
    m = mir(p)
    a = rbox(m, (0.132, 0.008, 0.078), (0.052, 0.078, 0.06), 0.045)
    b = ell(m, (0.134, -0.098, 0.06), (0.06, 0.09, 0.052))
    d = smin(a, b, 0.03)
    return np.maximum(d, 0.016 - p[:, 2])


def sole_sdf(p):
    m = mir(p)
    a = rbox(m, (0.133, -0.035, 0.0095), (0.057, 0.132, 0.0095), 0.008)
    return a


# ---------------------------------------------------------------- face bits (small objects)
def eye_white_sdf(p):
    m = mir(p)
    return ell(m, (0.037, -0.093, 1.803), (0.0155, 0.008, 0.0062))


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
    neck_front = 1.265 + 0.20 * np.clip(x / 0.095, 0, 1.4) ** 2.6
    neck_back = 1.34 + 0.14 * np.clip(x / 0.095, 0, 1.4) ** 2.6
    neck_z = np.where(front, neck_front, neck_back)
    arm_front = 0.162 + 0.075 * np.clip((1.31 - z) / 0.15, 0, 1) ** 0.55
    # racer back: straps converge between the shoulder blades
    arm_back = np.interp(z, [1.0, 1.10, 1.22, 1.30, 1.37, 1.6], [0.24, 0.20, 0.085, 0.09, 0.14, 0.14])
    bf = np.clip((y + 0.01) / 0.06, 0, 1)
    arm_x = arm_front * (1 - bf) + arm_back * bf
    tank = np.minimum.reduce([neck_z - z, arm_x - x, z - 0.93])
    # continuous mask: positive where torso dominates arms / legs / hands (avoids jagged label edges)
    near_t = np.minimum(lab["torso"], lab["neck"])
    tank = np.minimum.reduce([tank, lab["arm"] - near_t + 0.004, lab["leg"] - near_t + 0.01,
                              lab["hand"] - near_t])
    tank = np.where(z > 1.54, -1.0, tank)
    # white side stripe on the tank
    stripe = ((np.abs(y + 0.012) < 0.0045) & (x > 0.14) & (z > 0.97) & (z < 1.17)).astype(F32)
    # --- chalk on forearms & hands
    ew = V(W, F32) - V(E, F32); Lw = np.linalg.norm(ew)
    tt = ((mir(v) - V(E, F32)) @ (ew / Lw)) / Lw  # 0 elbow .. 1 wrist
    rng = np.random.default_rng(3)
    nz = (np.sin(v[:, 2] * 90 + v[:, 1] * 60) * 0.5 + np.sin(v[:, 2] * 211 + v[:, 0] * 150) * 0.35
          + np.sin(v[:, 1] * 300 + v[:, 2] * 40) * 0.25)
    sw = V(W, F32) - V(S, F32); Ls = np.linalg.norm(sw)
    ts = ((mir(v) - V(S, F32)) @ (sw / Ls)) / Ls  # 0 shoulder .. 1 wrist
    chalk = np.where(is_arm, ts + 0.16 * nz - 0.62, -1.0)
    chalk = np.where(is_hand, 1.0, chalk)
    # dusty spots on upper arm
    sock = (0.215 - z)
    return {"tank": tank.astype(F32), "stripe": stripe, "chalk": chalk.astype(F32),
            "sock": sock.astype(F32), "label": label.astype(F32)}


def main():
    parts = {}
    print("body...")
    v, f = mesh(body_sdf, (-0.48, -0.25, 0.0), (0.48, 0.21, 1.58), 0.003)
    parts["body"] = (v, f, body_attrs(v))
    print("body", len(v))
    print("head...")
    v, f = mesh(head_sdf, (-0.14, -0.17, 1.60), (0.14, 0.14, 1.93), 0.0018)
    v[:, 2] += HEAD_DZ
    parts["head"] = (v, f, {})
    print("beard...")
    v, f = mesh(beard_sdf, (-0.14, -0.17, 1.58), (0.14, 0.08, 1.85), 0.0016)
    battr = {"bz": (v[:, 2] - 1.70).astype(F32), "bx": np.abs(v[:, 0]).astype(F32)}
    v[:, 2] += HEAD_DZ
    parts["beard"] = (v, f, battr)
    print("hair...")
    v, f = mesh(hair_sdf, (-0.14, -0.13, 1.76), (0.14, 0.15, 1.97), 0.0018)
    hattr = {"hz": (v[:, 2] - 1.80).astype(F32)}
    v[:, 2] += HEAD_DZ
    parts["hair"] = (v, f, hattr)
    print("clothes...")
    global BUCKLE_Y
    ys = np.linspace(-0.30, 0.0, 3001, dtype=F32)
    P = np.stack([np.zeros_like(ys), ys, np.full_like(ys, BELT_Z)], -1)
    BUCKLE_Y = float(ys[np.argmax(belt_sdf(P) < 0)]) - 0.002
    print("buckle y", BUCKLE_Y)
    v, f = mesh(shorts_sdf, (-0.34, -0.25, 0.54), (0.34, 0.24, 0.96), 0.003)
    z = v[:, 2]
    x = np.abs(v[:, 0])
    hem = 0.60 + 0.045 * np.clip((0.11 - x) / 0.08, 0, 1)
    parts["shorts"] = (v, f, {"hem": (z - hem).astype(F32),
                              "side": (np.abs(v[:, 1] - 0.0)).astype(F32), "x": x.astype(F32)})
    v, f = mesh(belt_sdf, (-0.27, -0.25, 0.88), (0.27, 0.22, 1.03), 0.003)
    parts["belt"] = (v, f, {})
    v, f = mesh(buckle_sdf, (-0.06, BUCKLE_Y - 0.03, BELT_Z - 0.06), (0.06, BUCKLE_Y + 0.03, BELT_Z + 0.06), 0.0012)
    parts["buckle"] = (v, f, {})
    v, f = mesh(tape_sdf, (-0.42, -0.08, 0.76), (0.42, 0.1, 0.9), 0.0018)
    parts["tape"] = (v, f, {})
    v, f = mesh(shoe_sdf, (-0.22, -0.22, 0.0), (0.22, 0.14, 0.17), 0.003)
    parts["shoes"] = (v, f, {"y": v[:, 1].astype(F32), "z": v[:, 2].astype(F32), "x": np.abs(v[:, 0]).astype(F32)})
    v, f = mesh(sole_sdf, (-0.22, -0.20, -0.01), (0.22, 0.14, 0.04), 0.003)
    parts["soles"] = (v, f, {})
    v, f = mesh(eye_white_sdf, (-0.07, -0.11, 1.78), (0.07, -0.07, 1.83), 0.0007)
    v[:, 2] += HEAD_DZ
    parts["eyes"] = (v, f, {})

    out = {}
    for name, (v, f, at) in parts.items():
        out[name + "__v"] = v
        out[name + "__f"] = f
        for k, a in at.items():
            out[name + "__a__" + k] = a
    np.savez_compressed(os.path.join(OUT, "parts.npz"), **out)
    print("saved", {k: len(v[0]) for k, v in parts.items()})


if __name__ == "__main__":
    main()
