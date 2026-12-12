"""Parametric character generator: config -> meshes (parts.npz).

Every character is assembled from the same parts (body, head, hair, clothes, accessories).
Shapes are signed distance fields written once in a canonical adult space (the proportions
of the six drawn characters); the config only moves joints and changes radii. After meshing,
body-space parts are scaled to the requested height and the head is placed on the neck.

    python -I body.py config.json out_dir [step]
"""
import os, sys, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from strongman.gen import (V, F32, ell, sph, rcone, rbox, smin, U, mir, lerp, mesh, taubin, sstep, seg_t)
from engine.config import params

PIV0 = np.array((0.0, -0.04, 1.625), F32)     # head model pivot (below the jaw)
CROWN = 0.197                                  # crown height above the pivot in model units


class Gen:
    def __init__(self, P):
        self.P = P
        mus, fat, thin, fem = P["mus"], P["fat"], P["thin"], P["fem"]
        lf, af, sh = P["leg"], P["arm"], P["sh"]
        Hz = 0.92 * lf
        self.Hz = Hz
        self.Sz = Sz = Hz + 0.53
        self.HP = V((0.085 + 0.032 * fat - 0.004 * thin, 0.0, Hz))
        self.K = V((0.094 + 0.026 * fat, -0.012, 0.505 * lf))
        self.AN = V((0.092 + 0.014 * fat, 0.025, 0.085 * (0.5 + 0.5 * lf)))
        self.TOE = V((self.AN[0] + 0.004, -0.16, 0.03))
        self.S = V((0.180 * sh * (1 - 0.06 * thin) + 0.012 * fat, 0.015, Sz))
        ex = 0.028 * mus + 0.045 * fat
        self.E = self.S + V((0.032 + ex - 0.008 * fem, 0.02, -0.275 * af))
        self.W = self.E + V((0.016 + 0.8 * ex + 0.006 * fem, -0.025, -0.235 * af))
        self.HAND = (0.95 - 0.03 * fem) * (1 + 0.12 * mus + 0.08 * fat)
        self.ka = 1 + 0.45 * mus + 0.50 * fat - 0.25 * thin - 0.15 * fem
        self.kf = 1 + 0.30 * mus + 0.40 * fat - 0.20 * thin - 0.12 * fem
        self.kl = 1 + 0.25 * mus + 0.55 * fat - 0.22 * thin - 0.06 * fem
        self.kl2 = 1 + 0.20 * mus + 0.40 * fat - 0.18 * thin - 0.08 * fem
        self.kt = 1 + 0.10 * mus + 0.30 * fat - 0.12 * thin - 0.06 * fem
        self.kd = 1 + 0.10 * mus + 0.48 * fat - 0.10 * thin
        self.rn = (0.042 - 0.007 * fem) * (1 + 0.25 * mus + 0.25 * fat - 0.10 * thin)
        self.zpiv = Sz + 0.115 + 0.03 * fem - 0.02 * mus - 0.02 * fat
        hs = P["hs"]
        self.zf = (P["H"] - CROWN * hs) / self.zpiv
        self.scale = np.array((P["wf"], P["df"], self.zf), F32)
        self.PIV = np.array((0.0, -0.04, self.zpiv * self.zf), F32)

    def L(self, t):
        return self.Hz + t * (self.Sz - self.Hz)

    # ------------------------------------------------------------ body
    def torso_parts(self, p, clothes=False):
        P = self.P; m = mir(p); kt, kd = self.kt, self.kd
        fem, mus, fat = P["fem"], P["mus"], P["fat"]
        d = {
            "chest": ell(p, (0, 0.012, self.L(0.775)), (0.148 * kt * (0.5 + 0.5 * P["sh"]), 0.100 * kd, 0.15)),
            "waist": ell(p, (0, 0.008, self.L(0.34)), (0.105 * kt - 0.014 * fem, 0.072 * kd, 0.15)),
            "pelvis": ell(p, (0, 0.012, self.Hz + 0.01), (0.122 * kt + 0.014 * fem, 0.084 * kd, 0.095)),
            "glute": ell(m, (0.054 + 0.006 * fem, 0.040 + 0.012 * fat, self.Hz - 0.03),
                         (0.064 + 0.008 * fem + 0.02 * fat, 0.056 + 0.015 * fat, 0.072)),
            "trap": rcone(m, (0.0, 0.028, self.Sz + 0.03), (self.S[0] - 0.03, 0.02, self.Sz - 0.005),
                          0.040 * (1 + 0.5 * mus), 0.034 * (1 + 0.3 * mus)),
        }
        if fem < 0.5 and mus > 0.1:
            k = 0.45 + 0.6 * mus
            d["pec"] = ell(m, (0.058 * P["sh"], -0.040, self.L(0.81)), (0.060 * k, 0.036 * k, 0.05 * k))
        if fem > 0.5 and P["child"] < 0.5:
            k = (0.8 if P["age"] == "teen" else 1.0) * (1 + 0.3 * fat)
            d["bust"] = ell(m, (0.050, -0.046, self.L(0.69)), (0.046 * k, 0.040 * k, 0.040 * k))
        if fat > 0.05:
            k = 0.6 + 0.4 * fat
            d["belly"] = ell(p, (0, -0.02 - 0.035 * fat, self.L(0.27)), ((0.12 + 0.03 * fat) * k, (0.10 + 0.05 * fat) * k, 0.16 * k))
        if clothes:   # clothes also cover the top of the thighs, which bulge past the pelvis
            rt = min(0.078 * self.kl, self.HP[0] - 0.008)
            d["hipthigh"] = rbox(p, (0, 0.004, self.Hz - 0.035), (self.HP[0] + rt + 0.004, 0.080 * kd + 0.015 * fat, 0.115), 0.06)
        if not clothes:
            d["neck"] = rcone(p, (0, 0.018, self.Sz - 0.07), (0, 0.0, self.zpiv + 0.02), self.rn, self.rn * 0.9)
            if fem < 0.5 and P["child"] < 0.5 and P["age"] != "teen":
                d["apple"] = sph(p, (0, -self.rn * 0.72, self.zpiv - 0.06), 0.009)
        return d

    def arm_parts(self, p):
        P = self.P; m = mir(p); S, E, W = self.S, self.E, self.W
        mus, fat, thin, fem = P["mus"], P["fat"], P["thin"], P["fem"]
        kd = 1 + 0.5 * mus + 0.25 * fat - 0.2 * thin - 0.1 * fem
        d = {
            "delt": ell(m, S + V((0.008, 0.0, 0.012)), (0.042 * kd, 0.040 * kd, 0.048 * kd)),
            "upper": rcone(m, S, E, 0.042 * self.ka, 0.035 * self.ka),
            "fore": rcone(m, E, W, 0.036 * self.kf, 0.025 * self.kf),
            "foremus": ell(m, lerp(E, W, 0.25), (0.037 * self.kf, 0.034 * self.kf, 0.06)),
        }
        if mus > 0.3:
            k = 0.5 + 0.6 * mus
            d["bic"] = ell(m, lerp(S, E, 0.5) + V((0, -0.022, 0)), (0.040 * k, 0.040 * k, 0.075 * k))
            d["tri"] = ell(m, lerp(S, E, 0.42) + V((0.006, 0.026, 0)), (0.038 * k, 0.038 * k, 0.08 * k))
        return d

    def hand_parts(self, p):
        sc = self.HAND; W = self.W
        m = mir(p)
        m = W.astype(F32) + (m - W.astype(F32)) / sc
        hc = W + V((0.006, -0.004, -0.072))
        return {k: d * sc for k, d in {
            "palm": rbox(m, hc, (0.017, 0.038, 0.040), 0.017),
            "thumb": rcone(m, W + V((-0.018, -0.03, -0.03)), W + V((-0.029, -0.048, -0.080)), 0.0125, 0.0095),
            **{f"f{i}": U(0.005,
                          rcone(m, hc + V((0.002, yi, -0.028)), hc + V((-0.004, yi * 1.05, -0.093 + li)), 0.0095, 0.0082),
                          rcone(m, hc + V((-0.004, yi * 1.05, -0.093 + li)), hc + V((-0.018, yi * 1.05, -0.112 + li)), 0.0082, 0.0070))
               for i, (yi, li) in enumerate(((-0.029, 0.008), (-0.0095, 0.0), (0.0095, 0.002), (0.027, 0.014)))},
        }.items()}

    def leg_parts(self, p):
        m = mir(p); HP, K, AN = self.HP, self.K, self.AN
        kl, kl2 = self.kl, self.kl2
        return {
            "thigh": rcone(m, HP, K, min(0.078 * kl, HP[0] - 0.008), 0.050 * kl),
            "calf": ell(m, (K[0] - 0.003, 0.03, lerp(K, AN, 0.38)[2]), (0.042 * kl2, 0.044 * kl2, 0.085)),
            "shin": rcone(m, K, AN, 0.043 * kl2, 0.030 * (0.9 * kl2 + 0.1)),
            "foot": rcone(m, AN, (AN[0] + 0.004, -0.11, 0.03), 0.032, 0.026),
        }

    def body_sdf(self, p, with_labels=False):
        t = self.torso_parts(p); a = self.arm_parts(p); h = self.hand_parts(p); l = self.leg_parts(p)
        dt = U(0.04, *[v for k, v in t.items() if k not in ("neck", "apple")])
        dn = t["neck"] if "apple" not in t else smin(t["neck"], t["apple"], 0.012)
        dt = smin(dt, dn, 0.03)
        da = U(0.022, *a.values())
        dh = U(0.010, *h.values())
        dl = U(0.03, *l.values())
        # arms blend into the torso only at the shoulder; lower down (hand by the hip) no skin web
        dtu = np.maximum(dt, self.L(0.62) - p[:, 2])
        d = np.minimum(np.minimum(smin(smin(dtu, da, 0.025), dh, 0.010), smin(dt, dl, 0.04)), np.minimum(da, dh))
        if with_labels:
            return d, {"torso": dt, "arm": da, "hand": dh, "leg": dl}
        return d

    # ------------------------------------------------------------ head (model space)
    def head_parts(self, p):
        P = self.P; m = mir(p); shp = P["shape"]
        male = 1 - P["fem"]; ch = P["child"]; fat = P["fat"]
        cz, chz = (1.756, 0.080) if shp == "long" else (1.750, 0.072)
        cr = 1 + 0.05 * ch
        jw = 0.050 + 0.006 * male + (0.008 if shp == "square" else 0) + 0.008 * fat
        jz, jhz = {"long": (1.648, 0.054), "round": (1.660, 0.044)}.get(shp, (1.656, 0.047))
        if ch:
            jz, jhz = jz + 0.006, jhz - 0.006
        tp = {"oval": 0.55, "round": 0.75, "square": 0.85, "long": 0.55}.get(shp, 0.55) + 0.1 * fat
        q = p.copy()
        q[:, 2] = (q[:, 2] - cz) / cr + cz
        q[:, 0] /= cr; q[:, 1] = (q[:, 1] - 0.008) / cr + 0.008
        tq = p.copy()
        tq[:, 0] = tq[:, 0] / (tp + (1 - tp) * np.clip((p[:, 2] - 1.598) / 0.085, 0, 1))
        cw = 0.019 + 0.004 * male + (0.008 if shp == "square" else 0)
        d = {
            "cran": rbox(q, (0, 0.008, cz), (0.066, 0.084, chz), 0.045) * cr,
            "jaw": rbox(tq, (0, -0.014, jz), (jw, 0.060, jhz), 0.028),
            "chin": ell(p, (0, -0.050, jz - 0.049), (cw, 0.022 + 0.002 * male, 0.019 * (1 - 0.15 * ch))),
            "cheek": ell(m, (0.046, -0.058, 1.702), V((0.024, 0.022, 0.022)) * (1 + 0.45 * fat + 0.2 * ch)),
            "brow": rcone(p, (-0.046, -0.080, 1.742), (0.046, -0.080, 1.742), 0.013 + 0.003 * male, 0.013 + 0.003 * male),
            "ear": ell(m, (0.066, 0.014, 1.692), (0.009, 0.018, 0.027)),
        }
        if fat > 0.45:
            d["dchin"] = ell(p, (0, -0.032, 1.612), (0.046 * fat, 0.040 * fat, 0.026))
        return d

    def nose_sdf(self, p):
        P = self.P; kind = P["nose"]
        s = 0.80 if P["child"] else (0.92 if P["fem"] else 1.0)
        c = V((0.0, -0.085, 1.700), F32)
        q = c + (p - c) / s
        m = mir(q)
        br = ((0, -0.086, 1.735), (0, -0.107, 1.666), 0.0065, 0.010)
        tip = ((0, -0.100, 1.661), 0.0115)
        nos = ((0.0105, -0.091, 1.658), (0.009, 0.008, 0.007))
        extra = None
        if kind == "small":
            br = ((0, -0.086, 1.735), (0, -0.099, 1.672), 0.0055, 0.008); tip = ((0, -0.096, 1.668), 0.0095)
            nos = ((0.009, -0.089, 1.664), (0.0075, 0.007, 0.006))
        elif kind == "long":
            br = ((0, -0.086, 1.735), (0, -0.113, 1.656), 0.0065, 0.010); tip = ((0, -0.105, 1.651), 0.012)
            nos = ((0.011, -0.092, 1.650), (0.009, 0.008, 0.007))
        elif kind == "bulb":
            tip = ((0, -0.101, 1.660), 0.0165); nos = ((0.0135, -0.090, 1.656), (0.011, 0.010, 0.009))
        elif kind == "hook":
            br = ((0, -0.086, 1.735), (0, -0.110, 1.664), 0.0065, 0.010); tip = ((0, -0.102, 1.655), 0.011)
            extra = sph(q, (0, -0.096, 1.708), 0.0095)
        elif kind == "wide":
            tip = ((0, -0.100, 1.661), 0.0125); nos = ((0.016, -0.088, 1.657), (0.012, 0.009, 0.008))
        n = smin(rcone(q, *br), sph(q, *tip), 0.008)
        if extra is not None:
            n = smin(n, extra, 0.010)
        n = smin(n, ell(m, *nos), 0.005)
        return n * s

    def head_core(self, p):
        q = p.copy(); q[:, 0] = q[:, 0] / (1.10 * self.P["face_w"] * {"round": 1.05, "square": 1.03, "long": 0.95}.get(self.P["shape"], 1.0))
        hp = self.head_parts(q)
        d = U(0.02, *[v for k, v in hp.items() if k != "ear"])
        return smin(d, self.nose_sdf(p), 0.010)

    def head_sdf(self, p):
        q = p.copy(); q[:, 0] = q[:, 0] / (1.10 * self.P["face_w"] * {"round": 1.05, "square": 1.03, "long": 0.95}.get(self.P["shape"], 1.0))
        d = smin(self.head_core(p), self.head_parts(q)["ear"], 0.006)
        return np.maximum(d, -ell(mir(p), (0.075, 0.012, 1.692), (0.0035, 0.010, 0.018)))

    def hairline(self, p, front=1.790):
        x = np.abs(p[:, 0]); y = p[:, 1]; z = p[:, 2]
        hl = front - 0.25 * np.clip(x, 0, 0.2) - 0.20 * np.clip(y + 0.02, 0, 0.3)
        hl = np.where(y > 0.035, 1.60, hl)
        d = hl - z
        return np.maximum(d, np.where(y < 0.02, (z < 1.700) * 1.0 - 0.5, -1.0))

    HAIR_TH = {"short": 0.011, "quiff": 0.011, "curly": 0.024, "ponytail": 0.010, "bun": 0.010,
               "long": 0.012, "bob": 0.014, "buzz": 0.004, "bald": 0.0}

    def hair_sdf(self, p):
        st = self.P["hair"]; th = self.HAIR_TH[st]
        core = self.head_core(p)
        m = mir(p); z = p[:, 2]; y = p[:, 1]
        if st == "curly":
            cap = core - th - 0.0065 * np.sin(p[:, 0] * 160) * np.sin(y * 160) * np.sin(z * 160)
            return np.maximum(cap, self.hairline(p, 1.795))
        cap = np.maximum(core - th, self.hairline(p))
        if st in ("short", "quiff"):
            top = ell(p, (0, -0.002, 1.808), (0.070, 0.086, 0.044))
            d = smin(cap, np.maximum(top, self.hairline(p) - 0.004), 0.012)
            if st == "quiff":
                d = smin(d, ell(p, (0, -0.062, 1.828), (0.050, 0.036, 0.030)), 0.02)
            return d
        if st == "ponytail":
            strands = U(0.006, rcone(m, (0.058, -0.050, 1.772), (0.074, -0.030, 1.700), 0.016, 0.014),
                        rcone(m, (0.074, -0.030, 1.700), (0.066, -0.018, 1.590), 0.014, 0.006))
            knot = ell(p, (0, 0.092, 1.672), (0.030, 0.026, 0.030))
            tail = U(0.01, rcone(p, (0, 0.100, 1.660), (0, 0.118, 1.560), 0.024, 0.020),
                     rcone(p, (0, 0.118, 1.560), (0, 0.112, 1.440), 0.020, 0.008))
            return U(0.010, cap, strands, knot, tail)
        if st == "bun":
            return U(0.012, cap, ell(p, (0, 0.050, 1.838), (0.042, 0.038, 0.036)))
        if st == "long":
            back = rbox(p, (0, 0.096, 1.560), (0.074, 0.030, 0.150), 0.028)
            sides = rcone(m, (0.066, -0.010, 1.750), (0.082, 0.030, 1.470), 0.020, 0.024)
            d = U(0.02, cap, np.maximum(back, -(z - 1.42)), sides)
            return np.maximum(d, 1.42 - z)
        if st == "bob":
            vol = core - 0.022
            face = np.maximum(y + 0.03, z - 1.745)
            d = np.maximum(vol, -face)
            return np.maximum(d, 1.635 - z)
        return cap

    def beard_sdf(self, p):
        """volume beard (full) in model space"""
        core = self.head_core(p)
        x = np.abs(p[:, 0]); y = p[:, 1]; z = p[:, 2]
        d = core - 0.010
        top = 1.650 + 0.032 * np.clip((x - 0.022) / 0.045, 0, 1) - 0.25 * np.maximum(y + 0.0, 0)
        region = np.maximum(z - top, y - 0.035)
        mouth = ell(p, (0, -0.090, 1.634), (0.030, 0.06, 0.016))
        d = np.maximum(d, region)
        d = np.maximum(d, -mouth)
        d = smin(d, ell(p, (0, -0.066, 1.600), (0.034, 0.030, 0.024)), 0.012)
        return np.maximum(d, np.where(x < 0.0, 1.0, -1.0))

    def moustache_sdf(self, p):
        m = mir(p)
        return U(0.004, rcone(m, (0.0, -0.104, 1.650), (0.020, -0.096, 1.646), 0.0065, 0.0060),
                 rcone(m, (0.020, -0.096, 1.646), (0.032, -0.083, 1.636), 0.0060, 0.0040))

    def hat_sdf(self, p, kind):
        th = self.HAIR_TH.get(self.P["hair"], 0.01) + (0.0065 if self.P["hair"] == "curly" else 0)
        core = self.head_core(p); y = p[:, 1]; z = p[:, 2]
        if kind == "beanie":
            d = core - (th + 0.012)
            d = np.maximum(d, 1.732 - z - 0.06 * np.clip(y, 0, 1))
            return smin(d, sph(p, (0, 0.0, 1.860 + th), 0.018), 0.01)
        dome = np.maximum(core - (th + 0.008), 1.762 - z - 0.05 * np.clip(y, 0, 1))
        visor = rbox(p, (0, -0.105, 1.766), (0.072, 0.055, 0.0035), 0.003)
        visor = np.maximum(visor, ell(p, (0, -0.060, 1.766), (0.080, 0.105, 0.05)))
        return np.minimum(dome, visor)

    def glasses_sdf(self, p):
        m = mir(p)
        x = m[:, 0]; y = p[:, 1]; z = p[:, 2]
        q = np.stack([(x - 0.041) / 1.0, (z - 1.708)], -1)
        hx_, hz_ = 0.024, 0.017
        dx = np.abs(q[:, 0]) - hx_ + 0.008; dz = np.abs(q[:, 1]) - hz_ + 0.008
        rr = np.sqrt(np.maximum(dx, 0) ** 2 + np.maximum(dz, 0) ** 2) + np.minimum(np.maximum(dx, dz), 0) - 0.008
        ring = np.maximum(np.abs(rr) - 0.0022, np.abs(y + 0.101 + 0.04 * (x - 0.04) ** 2 * 10) - 0.0025)
        bridge = rcone(p, (-0.017, -0.104, 1.714), (0.017, -0.104, 1.714), 0.0021, 0.0021)
        temple = rcone(m, (0.064, -0.098, 1.716), (0.078, 0.025, 1.712), 0.0022, 0.0022)
        return np.minimum(np.minimum(ring, bridge), temple)

    # ------------------------------------------------------------ clothes (canonical body space)
    def shell(self, p, off):
        t = self.torso_parts(p, clothes=True)
        return U(0.04, *t.values()) - off

    def sleeve(self, p, off, upto):
        """upto: 0..1 short sleeve fraction of the upper arm, >1 reaches the forearm"""
        m = mir(p); S, E, W = self.S, self.E, self.W
        ru = 0.042 * self.ka; re = 0.035 * self.ka; rw = 0.025 * self.kf
        kd = 1 + 0.5 * self.P["mus"] + 0.25 * self.P["fat"]
        d = smin(rcone(m, S + V((-0.012, 0, 0.004)), lerp(S, E, min(upto, 1.0)), ru + off,
                       lerp(V((ru,)), V((re,)), min(upto, 1.0))[0] + off),
                 ell(m, S + V((0.008, 0, 0.012)), (0.042 * kd + 0.6 * off, 0.040 * kd + 0.6 * off, 0.048 * kd + 0.6 * off)), 0.02)
        if upto > 1.0:
            d = smin(d, rcone(m, E, lerp(E, W, upto - 1.0), re * 1.0 + off, rw * 1.1 + off), 0.01)
        return d

    def neck_cut(self, p, kind):
        m = mir(p); S, Sz = self.S, self.Sz
        if kind == "tank":
            neck_f = ell(p, (0, -0.07, Sz + 0.005), (0.060 * self.P["sh"], 0.085, 0.105))
            neck_b = ell(p, (0, 0.06, Sz + 0.052), (0.055, 0.050, 0.045))
            arm = ell(m, (S[0], 0.010, Sz - 0.025), (0.062, 0.110, 0.115))
            return np.minimum(np.minimum(neck_f, neck_b), np.minimum(arm, Sz + 0.062 - p[:, 2]))
        return np.minimum(ell(p, (0, -0.012, Sz + 0.075), (self.rn + 0.024, self.rn + 0.030, 0.050)),
                          Sz + 0.10 - p[:, 2])

    def drape(self, p, z0, z1, ab0, ab1, yc=0.012):
        """elliptic cone between heights z0 (top) and z1 (bottom), semi-axes lerped"""
        z = p[:, 2]
        t = np.clip((z0 - z) / max(z0 - z1, 1e-6), 0, 1)
        a = ab0[0] + (ab1[0] - ab0[0]) * t; b = ab0[1] + (ab1[1] - ab0[1]) * t
        r = np.sqrt((p[:, 0] / a) ** 2 + ((p[:, 1] - yc) / b) ** 2)
        side = (r - 1.0) * np.minimum(a, b)
        return np.maximum(side, np.maximum(z - z0, z1 - z))

    def top_sdf(self, p):
        kind = self.P["top"]
        off = {"tank": 0.007, "tshirt": 0.010, "longsleeve": 0.010, "jacket": 0.016, "uniform": 0.013, "dress": 0.008}[kind]
        d = self.shell(p, off)
        hem = self.Hz - {"tank": 0.08, "tshirt": 0.07, "longsleeve": 0.07, "jacket": 0.05, "uniform": 0.06, "dress": 0.0}[kind]
        if kind in ("tank", "dress"):
            px = p.copy(); px[:, 0] /= 1.25
            loose = rcone(px, (0, 0.010, self.L(0.55)), (0, 0.012, hem), 0.095 * self.kt, 0.120 * self.kt + 0.02 * self.P["fem"])
            d = smin(d, loose, 0.05)
        # the top always covers the waistband of the bottom: its lower part is
        # strictly outside the bottom's hip shell (0.018), so nothing pokes through
        t = self.torso_parts(p, clothes=True)
        lower = U(0.04, t["pelvis"], t["glute"], t["waist"], t["hipthigh"], *([t["belly"]] if "belly" in t else [])) - 0.028
        d = smin(d, np.maximum(lower, p[:, 2] - (self.Hz + 0.16)), 0.02)
        # cloth hangs straight from the chest to the hem (no hip "wings")
        Wh = self.HP[0] + min(0.078 * self.kl, self.HP[0] - 0.008) + 0.004 + 0.036
        Dh = 0.080 * self.kd + 0.015 * self.P["fat"] + 0.050
        z0, z1 = self.L(0.66), self.Hz - 0.10
        d = smin(d, self.drape(p, z0, z1, (0.62 * Wh, 0.80 * Dh), (Wh, Dh)), 0.03)
        if kind == "tshirt":
            d = smin(d, self.sleeve(p, off, 0.45), 0.02)
        if kind == "dress":
            d = smin(d, self.sleeve(p, off, 0.22), 0.02)
        if kind in ("longsleeve", "jacket", "uniform"):
            d = smin(d, self.sleeve(p, off, 1.86), 0.02)
        if kind in ("jacket", "uniform"):
            col = rcone(p, (0, 0.012, self.Sz + 0.03), (0, 0.004, self.Sz + 0.10), self.rn + 0.022, self.rn + 0.018)
            col = np.maximum(col, -rcone(p, (0, 0.012, self.Sz + 0.0), (0, 0.004, self.Sz + 0.12), self.rn + 0.006, self.rn + 0.004))
            d = np.minimum(np.maximum(d, -self.neck_cut(p, "crew")), col)
        else:
            d = np.maximum(d, -self.neck_cut(p, "tank" if kind in ("tank",) else "crew"))
        if kind == "dress":
            px = p.copy(); px[:, 0] /= 1.30
            r1 = max(0.165 * self.kt, (self.HP[0] + min(0.078 * self.kl, self.HP[0] - 0.008) + 0.03) / 1.30)
            skirt = rcone(px, (0, 0.012, self.L(0.36)), (0, 0.022, self.K[2] + 0.035), 0.090 * self.kt, r1)
            d = smin(d, skirt, 0.03)
            d = np.minimum(d, self.drape(p, self.Hz - 0.09, self.K[2] + 0.035, (Wh, Dh), (max(Wh, 1.30 * r1), Dh + 0.03)))
            hem = self.K[2] + 0.035
        return np.maximum(d, hem - p[:, 2])

    def bottom_sdf(self, p):
        kind = self.P["bottom"]
        m = mir(p); z = p[:, 2]; x = np.abs(p[:, 0])
        t = self.torso_parts(p, clothes=True)
        top = self.Hz + 0.075
        hips = U(0.04, t["pelvis"], t["glute"], t["waist"], t["hipthigh"], *([t["belly"]] if "belly" in t else [])) - 0.018
        HP, K, AN = self.HP, self.K, self.AN
        if kind == "skirt":
            px = p.copy(); px[:, 0] /= 1.25
            r0 = max(0.105 * self.kt, (HP[0] + min(0.078 * self.kl, HP[0] - 0.008) + 0.014) / 1.25)
            sk = rcone(px, (0, 0.012, self.Hz + 0.06), (0, 0.022, K[2] + 0.05), r0, r0 + 0.055)
            d = smin(hips, sk, 0.03)
            return np.maximum(np.maximum(d, z - top), K[2] + 0.05 - z)
        rt = min(0.078 * self.kl, HP[0] - 0.008); rk = 0.050 * self.kl; ra = 0.030 * self.kl2
        bot = {"pants": AN[2] + 0.035, "capri": lerp(K, AN, 0.45)[2], "shorts": K[2] + 0.075}[kind]
        leg = rcone(m, V((HP[0] - 0.004, 0.004, self.Hz - 0.10)), V((K[0] + 0.004, 0.008, K[2])), rt + 0.012, rk + 0.034)
        leg = smin(leg, rcone(m, V((K[0] + 0.004, 0.008, K[2])), V((AN[0] + 0.004, 0.022, AN[2])), rk + 0.034, ra + 0.030), 0.02)
        d = smin(hips, leg, 0.03)
        crotch = self.Hz - 0.08
        gap = 0.004 + 0.02 * np.maximum(0, crotch - z)
        d = np.maximum(d, -(np.maximum(x - gap, z - crotch)))
        d = np.maximum(d, bot - z)
        return np.maximum(d, z - top)

    def shoe_sdf(self, p):
        kind = self.P["shoes"]; m = mir(p); AN = self.AN; ax = AN[0] + 0.004
        if kind == "slides":
            sole = rbox(m, (ax, -0.040, 0.008), (0.034, 0.088, 0.008), 0.006)
            strap = np.maximum(rcone(m, (ax, -0.075, 0.012), (ax, -0.075, 0.034), 0.034, 0.026), np.abs(m[:, 1] + 0.075) - 0.028)
            strap = np.maximum(strap, -rcone(m, (ax, -0.075, 0.000), (ax, -0.072, 0.034), 0.024, 0.016))
            return np.maximum(np.minimum(sole, strap), -p[:, 2])
        up = rbox(m, (ax, -0.045, 0.046), (0.040, 0.100, 0.046), 0.032)
        col = 0.090 + 0.05 * np.clip((m[:, 1] - AN[1] + 0.03) / 0.06, 0, 1)
        up = np.maximum(up, m[:, 2] - col)
        if kind == "boots":
            shaft = rcone(m, (AN[0], AN[1] - 0.004, 0.04), (AN[0], AN[1] - 0.006, AN[2] + 0.12), 0.046, 0.042)
            up = smin(rbox(m, (ax, -0.045, 0.048), (0.042, 0.102, 0.048), 0.034), shaft, 0.02)
            up = np.maximum(up, m[:, 2] - (AN[2] + 0.12))
        sole = rbox(m, (ax, -0.046, 0.012), (0.044, 0.106, 0.012), 0.008)
        return np.maximum(np.minimum(up, sole), -p[:, 2])

    def belt_sdf(self, p):
        t = self.torso_parts(p, clothes=True)
        over = 0.040 + (0.010 if self.P["top"] in ("uniform", "jacket", "longsleeve", "tshirt") else 0.0)
        hips = U(0.04, t["pelvis"], t["glute"], t["waist"], t["hipthigh"], *([t["belly"]] if "belly" in t else [])) - over
        return np.maximum(hips, np.abs(p[:, 2] - (self.Hz + 0.055)) - 0.018)

    def bracelet_sdf(self, p):
        m = mir(p); E, W = self.E, self.W
        rw = 0.025 * self.kf
        a, b = lerp(E, W, 0.82), lerp(E, W, 0.89)
        outer = rcone(m, a, b, rw + 0.017, rw + 0.017)
        inner = rcone(m, lerp(E, W, 0.70), lerp(E, W, 1.0), rw + 0.008, rw + 0.006)
        return np.maximum(outer, -inner)

    # ------------------------------------------------------------ rig data (canonical)
    def bones(self):
        S, E, W, HP, K, AN, TOE = self.S, self.E, self.W, self.HP, self.K, self.AN, self.TOE
        Hz, Sz, zp = self.Hz, self.Sz, self.zpiv
        b = {
            "root": ((0, 0, 0), (0, 0.25, 0), None),
            "hips": ((0, 0.0, Hz + 0.02), (0, 0.0, Hz + 0.10), "root"),
            "spine": ((0, 0.0, Hz + 0.10), (0, 0.005, self.L(0.51)), "hips"),
            "chest": ((0, 0.005, self.L(0.51)), (0, 0.012, Sz - 0.01), "spine"),
            "neck": ((0, 0.014, Sz - 0.01), (0, 0.004, zp - 0.03), "chest"),
            "head": ((0, 0.004, zp - 0.03), (0, 0.004, zp + 0.195), "neck"),
        }
        hd = V((0.004, -0.004, -0.078 * self.HAND)); fd = V((-0.02 * self.HAND, -0.01, -0.18 * self.HAND))
        for sx, sd in ((1, "L"), (-1, "R")):
            f = V((sx, 1, 1))
            b[f"shoulder.{sd}"] = (V((0.030, 0.02, Sz - 0.05)) * f, S * f, "chest")
            b[f"upper_arm.{sd}"] = (S * f, E * f, f"shoulder.{sd}")
            b[f"forearm.{sd}"] = (E * f, W * f, f"upper_arm.{sd}")
            b[f"hand.{sd}"] = (W * f, (W + hd) * f, f"forearm.{sd}")
            b[f"fingers.{sd}"] = ((W + hd) * f, (W + fd) * f, f"hand.{sd}")
            b[f"thigh.{sd}"] = (HP * f, K * f, "hips")
            b[f"shin.{sd}"] = (K * f, AN * f, f"thigh.{sd}")
            b[f"foot.{sd}"] = (AN * f, TOE * f, f"shin.{sd}")
        return b

    def body_weights(self, v, strict=False):
        _, lab = self.body_sdf(v, True)
        D = np.stack([lab["torso"], lab["arm"], lab["hand"], lab["leg"]], -1)
        D = D - D.min(1, keepdims=True)
        M = np.exp(-D / np.array([0.010, 0.010, 0.006, 0.016], F32))
        armd = np.minimum(lab["arm"], lab["hand"]); bodyd = np.minimum(lab["torso"], lab["leg"])
        low = v[:, 2] < self.L(0.62)
        if strict:
            near_leg = 1 - sstep(0.002, 0.008, lab["leg"]) * 1.0
            M[:, 1] *= 1 - near_leg; M[:, 2] *= 1 - near_leg
        # below the chest a point belongs either to the arm or to the trunk/legs, never both:
        # the hanging hand must not drag hip skin or cloth, the hips must not drag the hand
        own = low & (armd + 0.004 < bodyd)
        M[own, 0] = 0; M[own, 3] = 0
        oth = low & (bodyd + 0.001 < armd)
        M[oth, 1] = 0; M[oth, 2] = 0
        M += 1e-9
        M /= M.sum(1, keepdims=True)
        mt, ma, mh, ml = M.T
        m = mir(v); x, z = v[:, 0], v[:, 2]
        W8 = {}

        def add(n, w):
            W8[n] = W8.get(n, 0) + w
        Hz, Sz = self.Hz, self.Sz
        h_sp = sstep(Hz + 0.06, Hz + 0.14, z); h_ch = sstep(self.L(0.43), self.L(0.60), z)
        h_nk = sstep(Sz - 0.01, Sz + 0.03, z) * sstep(0.08, 0.05, np.abs(x))
        h_hd = sstep(self.zpiv - 0.03, self.zpiv, z)
        add("hips", mt * (1 - h_sp)); add("spine", mt * h_sp * (1 - h_ch))
        add("chest", mt * h_ch * (1 - h_nk))
        add("neck", mt * h_ch * h_nk * (1 - h_hd)); add("head", mt * h_ch * h_nk * h_hd)
        S, E, W, HP, K, AN = self.S, self.E, self.W, self.HP, self.K, self.AN
        for sx, sd in ((1, "L"), (-1, "R")):
            side = sstep(-0.01, 0.01, sx * x)
            te = seg_t(m, S, E); sh_b = sstep(-0.05, 0.25, te); el = sstep(0.88, 1.12, te)
            wa = ma * side
            add(f"shoulder.{sd}", wa * (1 - sh_b) * 0.7); add("chest", wa * (1 - sh_b) * 0.3)
            add(f"upper_arm.{sd}", wa * sh_b * (1 - el))
            tw = seg_t(m, E, W); wr = sstep(0.93, 1.07, tw)
            add(f"forearm.{sd}", wa * sh_b * el * (1 - wr)); add(f"hand.{sd}", wa * sh_b * el * wr)
            wh = mh * side; fing = sstep(0.08, 0.11, W[2] - z)
            add(f"hand.{sd}", wh * (1 - fing)); add(f"fingers.{sd}", wh * fing)
            wl = ml * side
            tk = seg_t(m, HP, K); hipb = sstep(-0.12, 0.12, tk); kn = sstep(0.9, 1.1, tk)
            an = sstep(0.92, 1.03, seg_t(m, K, AN))
            add("hips", wl * (1 - hipb)); add(f"thigh.{sd}", wl * hipb * (1 - kn))
            add(f"shin.{sd}", wl * hipb * kn * (1 - an)); add(f"foot.{sd}", wl * hipb * kn * an)
        tot = sum(W8.values())
        return {k: (w / np.maximum(tot, 1e-6)).astype(F32) for k, w in W8.items()}

    def cloth_weights(self, v, mode, arm_from=None):
        w = self.body_weights(v)
        armg = [k for k in w if k.split(".")[0] in ("upper_arm", "forearm", "hand", "fingers", "shoulder")]
        if mode == "keep" and armg:
            # sleeves follow the arm; cloth that lies on the trunk (armpit, sides) does not
            _, lab = self.body_sdf(v, True)
            armd = np.minimum(lab["arm"], lab["hand"]); bodyd = np.minimum(lab["torso"], lab["leg"])
            own = sstep(-0.006, 0.010, bodyd - armd)
            if arm_from is not None:     # short sleeves: nothing below the sleeve follows the arm
                own = own * sstep(arm_from - 0.03, arm_from + 0.03, v[:, 2])
            moved = 0
            for k in armg:
                moved = moved + w[k] * (1 - own); w[k] = w[k] * own
            w["chest"] = w.get("chest", 0) + moved
        if mode in ("noarms", "lower", "skirt", "trunk"):
            moved = sum(w[k] for k in armg) if armg else 0
            for k in armg:
                w[k] = np.zeros_like(w[k])
            if mode == "noarms":
                w["chest"] = w.get("chest", 0) + moved
        if mode in ("lower", "skirt", "trunk"):
            for n in ("spine", "chest", "neck", "head"):
                if n in w:
                    w["hips"] = w.get("hips", 0) + w[n]; w[n] = np.zeros_like(w[n])
        if mode == "skirt":
            for sd in ("L", "R"):
                s = sum(w.get(f"{b}.{sd}", 0) for b in ("thigh", "shin", "foot"))
                for b in ("thigh", "shin", "foot"):
                    w[f"{b}.{sd}"] = np.zeros(len(v), F32)
                w[f"thigh.{sd}"] = 0.5 * s
                w["hips"] = w["hips"] + 0.5 * s
        if mode == "trunk":
            tot = sum(w.values()); w = {k: np.zeros(len(v), F32) for k in w}; w["hips"] = tot
        if mode == "fore":
            w = {k: np.zeros(len(v), F32) for k in w}
            w["forearm.L"] = (v[:, 0] > 0).astype(F32); w["forearm.R"] = (v[:, 0] <= 0).astype(F32)
        tot = sum(w.values())
        return {k: (np.asarray(x, F32) / np.maximum(tot, 1e-6)).astype(F32) for k, x in w.items()}


def band(d, w):
    """signed band value: > 0 inside a stripe of half-width w around d == 0"""
    return (w - np.abs(d)).astype(F32)


def seg_dist2(x, z, a, b):
    a = np.array(a, F32); b = np.array(b, F32)
    pa = np.stack([x - a[0], z - a[1]], -1); ba = b - a
    t = np.clip((pa @ ba) / (ba @ ba), 0, 1)
    q = pa - t[:, None] * ba
    return np.sqrt((q * q).sum(-1))


def build(cfg, out_dir, step=0.004):
    P = params(cfg)
    G = Gen(P)
    hstep = 0.0022
    parts = {}
    sc = G.scale

    def body_space(name, v, f, at, mode=None):
        if mode:
            at = {**{"w_" + k: w for k, w in G.cloth_weights(v, mode).items()}, **at}
        at.setdefault("z", v[:, 2].astype(F32))
        parts[name] = (v * sc, f, at)

    def head_space(name, v, f, at):
        parts[name] = (G.PIV + (v - PIV0) * P["hs"], f, at)

    xr = G.W[0] + 0.10; zt = G.zpiv + 0.06
    v, f = mesh(G.body_sdf, (-xr, -0.27, 0.0), (xr, 0.25, zt), step)
    v = taubin(v, f, 20)
    body_space("body", v, f, {"w_" + k: w for k, w in G.body_weights(v, True).items()})

    # head + face paint (buzz cut, beard, stubble, scar, wrinkles)
    v, f = mesh(G.head_sdf, (-0.13, -0.15, 1.55), (0.13, 0.12, 1.85), hstep)
    v = taubin(v, f, 6)
    x = v[:, 0]; y = v[:, 1]; z = v[:, 2]; ax = np.abs(x)
    at = {}
    if P["hair"] == "buzz":
        hl = 1.778 + 0.012 * np.clip(ax / 0.07, 0, 1) ** 2 - 0.10 * np.clip((y + 0.02) / 0.09, 0, 1)
        hl = np.where((ax > 0.060) & (y > -0.02) & (y < 0.03), np.maximum(hl, 1.735), hl)
        at["L_hair"] = (z - hl).astype(F32)
    if P["beard"] in ("short", "stubble", "goatee"):
        jaw = np.where((y < 0.03) & (z < 1.668 - 0.25 * np.maximum(y + 0.03, 0)), 1.0, -1.0)
        lips = np.where((ax < 0.026) & (z > 1.620) & (z < 1.650) & (y < -0.04), -1.0, 1.0)
        bd = np.minimum(jaw, lips)
        if P["beard"] == "goatee":
            bd = np.where((ax < 0.030) & (z < 1.628) & (y < -0.02), 1.0, -1.0)
        at["L_beard" if P["beard"] != "stubble" else "L_stubble"] = bd.astype(F32)
    if P["scar"] in ("cheek", "brow"):
        a, b = ((0.054, 1.700), (0.036, 1.664)) if P["scar"] == "cheek" else ((-0.060, 1.768), (-0.036, 1.722))
        d = seg_dist2(x, z, a, b)
        at["L_scar"] = np.where(y < -0.02, 0.0024 - d, -1.0).astype(F32)
    if P["wrinkles"]:
        segs = [((-0.034, 1.770), (0.034, 1.770)), ((-0.028, 1.781), (0.028, 1.781)),
                ((0.019, 1.672), (0.033, 1.640)), ((-0.019, 1.672), (-0.033, 1.640)),
                ((0.066, 1.716), (0.076, 1.722)), ((0.066, 1.706), (0.075, 1.700)),
                ((-0.066, 1.716), (-0.076, 1.722)), ((-0.066, 1.706), (-0.075, 1.700)),
                ((0.026, 1.694), (0.050, 1.692)), ((-0.026, 1.694), (-0.050, 1.692))]
        wd = np.min(np.stack([seg_dist2(x, z, a, b) for a, b in segs]), 0)
        at["N_wrinkle"] = np.where(y < -0.02, 0.0008 - wd, -1.0).astype(F32)
    head_space("head", v, f, at)

    if P["hair"] not in ("bald", "buzz"):
        v, f = mesh(G.hair_sdf, (-0.14, -0.14, 1.40), (0.14, 0.17, 1.90), hstep)
        if len(v):
            v = taubin(v, f, 6)
            x = v[:, 0]; y = v[:, 1]; z = v[:, 2]
            at = {}
            if P["hair"] in ("ponytail", "long", "bob", "bun"):
                at["N_part"] = np.where((y < 0.06) & (z > 1.76), 0.0015 - np.abs(x), -1.0).astype(F32)
            if P["hair"] == "ponytail":
                tie = np.abs(z - (1.650 - 0.10 * (y - 0.095))) - 0.010
                at["L_tie"] = np.where(y > 0.07, -tie, -1.0).astype(F32)
            comb = np.abs(((np.arctan2(x, y + 0.02) / 0.10) % 1.0) - 0.5)
            at["N_comb"] = np.where((np.abs(x) > 0.002) & (z > 1.70) & (P["hair"] != "curly"), 0.035 - comb, -1.0).astype(F32)
            head_space("hair", v, f, at)

    if P["beard"] == "full":
        v, f = mesh(G.beard_sdf, (-0.13, -0.15, 1.55), (0.13, 0.08, 1.72), hstep)
        v = taubin(v, f, 6)
        head_space("beard", v, f, {})
    if P["moustache"] or P["beard"] == "full":
        v, f = mesh(G.moustache_sdf, (-0.06, -0.13, 1.61), (0.06, -0.06, 1.68), 0.0012)
        head_space("moustache", v, f, {})
    for kind in ("cap", "beanie"):
        if kind in P["acc"]:
            v, f = mesh(lambda q: G.hat_sdf(q, kind), (-0.15, -0.20, 1.68), (0.15, 0.16, 1.92), hstep)
            v = taubin(v, f, 4)
            at = {}
            if kind == "beanie":
                at["L_band"] = (1.765 + 0.06 * np.clip(v[:, 1], 0, 1) - v[:, 2]).astype(F32)
            else:
                at["L_band"] = np.where((v[:, 1] < -0.088) & (v[:, 2] < 1.775), 1.0, -1.0).astype(F32)
            head_space("hat", v, f, at)
            break
    if "glasses" in P["acc"]:
        v, f = mesh(G.glasses_sdf, (-0.09, -0.12, 1.68), (0.09, 0.04, 1.74), 0.0009)
        head_space("glasses", v, f, {})

    # clothes
    if P["top"] != "none":
        v, f = mesh(G.top_sdf, (-xr, -0.27, G.K[2] - 0.05 if P["top"] == "dress" else G.Hz - 0.12),
                    (xr, 0.25, G.Sz + 0.14), min(step, 0.0035))
        v = taubin(v, f, 16)
        x = v[:, 0]; y = v[:, 1]; z = v[:, 2]
        kind = P["top"]
        at = {}
        if kind == "tank":
            at["L_trim"] = band(G.neck_cut(v, "tank"), 0.007)
        if kind in ("tshirt", "dress"):
            at["L_trim"] = band(G.neck_cut(v, "crew"), 0.006)
        if kind in ("jacket", "uniform"):
            at["L_collar"] = (z - (G.Sz + 0.035) + 0.02 * (np.abs(x) > 0.08)).astype(F32)
            if kind == "jacket":
                at["N_zip"] = np.where(y < 0, 0.0016 - np.abs(x), -1.0).astype(F32)
                hem = G.Hz - 0.05
                at["L_rib"] = np.maximum((hem + 0.03) - z, 0.0).astype(F32) - 0.0001
                tw = seg_t(mir(v), G.E, G.W)
                at["L_rib"] = np.maximum(at["L_rib"], np.where(np.abs(x) > G.S[0] * 0.8, (tw - 0.78) * 0.1, -1.0)).astype(F32)
            else:
                zz = (z - G.Hz) / 0.075
                bt = np.sqrt(x ** 2 + ((zz - np.round(zz)) * 0.075) ** 2)
                at["L_button"] = np.where((y < 0) & (z > G.Hz) & (z < G.Sz - 0.02), 0.0065 - bt, -1.0).astype(F32)
                at["N_zip"] = np.where(y < 0, 0.0012 - np.abs(x - 0.0), -1.0).astype(F32)
        mode = "noarms" if kind == "tank" else None
        af = {"tshirt": lerp(G.S, G.E, 0.65)[2], "dress": lerp(G.S, G.E, 0.45)[2]}.get(kind)
        w = G.cloth_weights(v, "noarms" if kind in ("tank",) else "keep", af)
        if kind == "dress":
            ws = G.cloth_weights(v, "skirt")
            t = sstep(G.Hz + 0.02, G.Hz - 0.08, z)
            w = {k: (w.get(k, 0) * (1 - t) + ws.get(k, 0) * t).astype(F32) for k in set(w) | set(ws)}
        body_space("top", v, f, {**{"w_" + k: a for k, a in w.items()}, **at})
    if P["top"] != "dress":
        v, f = mesh(G.bottom_sdf, (-0.26, -0.26, 0.05), (0.26, 0.24, G.Hz + 0.12), step)
        v = taubin(v, f, 14)
        at = {}
        if P["bottom"] != "skirt" and P["c_accent"] and P["cfg"]["outfit"]["colors"].get("accent") != "none":
            st = np.abs(np.arctan2(v[:, 1] - 0.004, np.abs(v[:, 0]) - 0.09))
            at["L_stripe"] = np.where(v[:, 2] < G.Hz - 0.05, 0.10 - st, -1.0).astype(F32)
        body_space("bottom", v, f, at, "skirt" if P["bottom"] == "skirt" else "lower")
    if P["shoes"] != "none":
        v, f = mesh(G.shoe_sdf, (-0.20, -0.19, -0.005), (0.20, 0.10, G.AN[2] + 0.16), 0.002)
        at = {"L_sole": (0.022 - v[:, 2]).astype(F32)}
        if P["shoes"] == "sneakers":
            at["L_band"] = band(v[:, 1] + 0.105 + 0.02 * np.clip(v[:, 2] - 0.02, 0, 1), 0.012)
            at["L_band"] = np.where(v[:, 2] > 0.024, at["L_band"], -1.0).astype(F32)
        body_space("shoes", v, f, at, "keep")
    if "belt" in P["acc"] or P["top"] == "uniform":
        v, f = mesh(G.belt_sdf, (-0.26, -0.27, G.Hz + 0.01), (0.26, 0.25, G.Hz + 0.10), 0.0025)
        at = {"L_buckle": np.where(v[:, 1] < 0, 0.024 - np.abs(v[:, 0]), -1.0).astype(F32)}
        body_space("belt", v, f, at, "trunk")
    if "bracelets" in P["acc"]:
        v, f = mesh(G.bracelet_sdf, (-xr, -0.12, G.W[2] - 0.02), (xr, 0.12, G.E[2]), 0.0018)
        body_space("bracelets", v, f, {}, "fore")

    # bones (final space); head bones follow the placed head
    bn = {}
    for k, (h, t, par) in G.bones().items():
        bn[k] = (tuple(float(a) for a in V(h) * sc), tuple(float(a) for a in V(t) * sc), par)
    pz = float(G.PIV[2]); hs = P["hs"]
    bn["neck"] = (bn["neck"][0], (0.0, 0.004, pz - 0.03 * hs), "chest")
    bn["head"] = ((0.0, 0.004, pz - 0.03 * hs), (0.0, 0.004, pz + 0.195 * hs), "neck")
    meta = {"H": P["H"], "hs": hs, "zf": float(G.zf), "piv": [float(a) for a in G.PIV],
            "wf": P["wf"], "Hz": float(G.Hz * G.zf), "Kz": float(G.K[2] * G.zf), "Sz": float(G.Sz * G.zf)}
    out = {}
    for name, (v, f, at) in parts.items():
        out[name + "__v"] = np.asarray(v, F32); out[name + "__f"] = np.asarray(f, np.int32)
        for k, a in at.items():
            out[name + "__a__" + k] = np.asarray(a, F32)
    out["__bones"] = np.frombuffer(json.dumps(bn).encode(), np.uint8)
    out["__meta"] = np.frombuffer(json.dumps(meta).encode(), np.uint8)
    os.makedirs(out_dir, exist_ok=True)
    np.savez_compressed(os.path.join(out_dir, "parts.npz"), **out)
    return {k: len(v[0]) for k, v in parts.items()}


if __name__ == "__main__":
    cfg = json.load(open(sys.argv[1]))
    print("parts", build(cfg, sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 0.004), flush=True)
