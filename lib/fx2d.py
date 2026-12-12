# fx2d.py - 2D animated overlays (transparent PNG sequences, 1920x1080, 60 fps) for the Training Day short.
# Owned by the PROPS + FX agent. Runs OUTSIDE Blender with the venv python (numpy, scipy, pillow):
#   & "$env:USERPROFILE\lemo-opuscar\.venv\Scripts\python.exe" lib\fx2d.py <cmd> [options]
# cmds: extract | chalk | car | burst | edge | streak | glint | dust | twinkle | smear_arc | smear_line | phone_screen
#       | sheets | all          (see props2_NOTES.md for the API and timings)
# Output: WD\fx\<name>\0001.png ... (straight alpha RGBA). Line art for the chalk strongman is traced once from the
# user's reference video (shot 09) and cached in WD\assets\fx_chalk_strongman.json, so renders do not need the video.
import os, sys, json, math, time, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage as ndi

LIB = os.path.dirname(os.path.abspath(__file__))
WD = os.path.dirname(LIB)
FX = os.path.join(WD, "fx")
ASSETS = os.path.join(WD, "assets")
PREV = os.path.join(WD, "previews")
REF_VIDEO = r"C:\Users\WAHEGURU\Videos\Screen Recordings\Screen Recording 2026-12-09 194055.mp4"
W, H, FPS = 1920, 1080, 60
CHALK = (246, 245, 249)
CREAM = (236, 233, 213)
NAVY = (31, 29, 44)
INKD = (43, 42, 58)


# =========================================================================== small utilities
def smoothstep(a, b, x):
    t = np.clip((np.asarray(x, dtype=float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def ease_io(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def out_dir(name):
    d = os.path.join(FX, name)
    os.makedirs(d, exist_ok=True)
    return d


def save(img, d, i):
    img.save(os.path.join(d, "%04d.png" % (i + 1)), optimize=False, compress_level=3)


def grab_frame(t, video=REF_VIDEO):
    """exact frame of the reference video at t seconds -> float RGB array (H, W, 3) 0..255"""
    cmd = ["ffmpeg", "-v", "error", "-ss", "%.3f" % t, "-i", video, "-frames:v", "1",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(1078, 1918, 3).astype(np.float32)


def vnoise(h, w, cell, rng):
    """smooth value noise 0..1 of shape (h, w), feature size ~cell px"""
    gh, gw = h // cell + 3, w // cell + 3
    g = rng.random((gh, gw)).astype(np.float32)
    z = ndi.zoom(g, cell, order=3)[:h, :w]
    return np.clip(z, 0, 1)


# =========================================================================== line-art tracing (vectorize)
def thin(img):
    """Zhang-Suen thinning (bool array) -> 1 px skeleton"""
    I = np.pad(img.astype(np.uint8), 1)
    changed = True
    while changed:
        changed = False
        for step in (0, 1):
            C = I[1:-1, 1:-1]
            P2, P3, P4 = I[:-2, 1:-1], I[:-2, 2:], I[1:-1, 2:]
            P5, P6, P7 = I[2:, 2:], I[2:, 1:-1], I[2:, :-2]
            P8, P9 = I[1:-1, :-2], I[:-2, :-2]
            B = P2.astype(np.int16) + P3 + P4 + P5 + P6 + P7 + P8 + P9
            seq = (P2, P3, P4, P5, P6, P7, P8, P9, P2)
            A = np.zeros_like(B)
            for k in range(8):
                A += (seq[k] == 0) & (seq[k + 1] == 1)
            if step == 0:
                m = ((P2 & P4 & P6) == 0) & ((P4 & P6 & P8) == 0)
            else:
                m = ((P2 & P4 & P8) == 0) & ((P2 & P6 & P8) == 0)
            D = (C == 1) & (B >= 2) & (B <= 6) & (A == 1) & m
            if D.any():
                C[D] = 0
                changed = True
    return I[1:-1, 1:-1].astype(bool)


_NB = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def trace_skeleton(sk, min_len=6, spur=10):
    """skeleton (bool) -> list of polylines [(n,2) arrays of (x, y)], merged through junctions where collinear"""
    sk = sk.copy()
    Hh, Ww = sk.shape
    deg = ndi.convolve(sk.astype(np.int16), np.ones((3, 3), np.int16), mode="constant") - 1
    deg[~sk] = 0
    junc = sk & (deg >= 3)
    jl, nj = ndi.label(junc, structure=np.ones((3, 3)))
    pix = set(zip(*np.nonzero(sk)))

    def nbrs(p):
        y, x = p
        for dy, dx in _NB:
            q = (y + dy, x + dx)
            if q in pix:
                yield q

    def node_of(p):
        y, x = p
        if jl[y, x]:
            return ("J", int(jl[y, x]))
        if deg[y, x] <= 1:
            return ("E", p)
        return None

    used = set()
    paths = []   # (pts list, node_a, node_b)
    starts = [p for p in pix if node_of(p) is not None]
    for s in starts:
        ns = node_of(s)
        for q in nbrs(s):
            if q in used or (node_of(q) is not None and node_of(q) == ns):
                continue
            path = [s, q]
            prev, cur = s, q
            if node_of(cur) is None:
                used.add(cur)
            while node_of(cur) is None:
                nxt = [r for r in nbrs(cur) if r != prev and r not in used and r not in path[-3:]]
                if not nxt:
                    break
                # prefer node pixels (stop), else orthogonal steps
                nxt.sort(key=lambda r: (node_of(r) is None, abs(r[0] - cur[0]) + abs(r[1] - cur[1])))
                r = nxt[0]
                path.append(r)
                if node_of(r) is None:
                    used.add(r)
                prev, cur = cur, r
            na, nb = ns, node_of(cur)
            if len(path) >= 2:
                paths.append([path, na, nb])
    # pure cycles (no nodes)
    left = [p for p in pix if p not in used and node_of(p) is None]
    lefts = set(left)
    while lefts:
        s = lefts.pop()
        path = [s]
        prev, cur = None, s
        while True:
            nxt = [r for r in nbrs(cur) if r in lefts]
            if not nxt:
                break
            r = nxt[0]
            lefts.discard(r)
            path.append(r)
            prev, cur = cur, r
        if len(path) > 4:
            path.append(path[0])
            paths.append([path, ("C", s), ("C", s)])
    # drop spurs (endpoint <-> junction, short) and dust
    def plen(p):
        a = np.array(p[0], float)
        return float(np.sum(np.hypot(*np.diff(a, axis=0).T))) if len(a) > 1 else 0.0
    keep = []
    for p in paths:
        L = plen(p)
        ea, eb = p[1][0] == "E", p[2][0] == "E"
        if ea and eb and L < min_len * 2:
            continue
        if (ea != eb) and L < spur:
            continue
        keep.append(p)
    paths = keep
    # merge through junctions: pair the two most collinear incident ends repeatedly
    def end_dir(pts, at_start):
        a = np.array(pts, float)
        if not at_start:
            a = a[::-1]
        k = min(len(a) - 1, 8)
        v = a[k] - a[0]
        n = np.hypot(*v)
        return v / n if n > 0 else v
    changed = True
    while changed:
        changed = False
        inc = {}
        for i, p in enumerate(paths):
            for end, node in ((0, p[1]), (1, p[2])):
                if node[0] in ("J",) or node[0] == "E":
                    inc.setdefault(node, []).append((i, end))
        for node, lst in inc.items():
            if node[0] != "J" or len(lst) < 2:
                continue
            best = None
            for a in range(len(lst)):
                for b in range(a + 1, len(lst)):
                    (i, ei), (j, ej) = lst[a], lst[b]
                    if i == j:
                        continue
                    da = end_dir(paths[i][0], ei == 0)
                    db = end_dir(paths[j][0], ej == 0)
                    d = float(np.dot(da, db))
                    lim = -0.55 if len(lst) > 2 else 0.2
                    if d < lim and (best is None or d < best[0]):
                        best = (d, i, ei, j, ej)
            if best is None:
                continue
            _, i, ei, j, ej = best
            pi, pj = paths[i], paths[j]
            a = pi[0] if ei == 1 else pi[0][::-1]
            b = pj[0] if ej == 0 else pj[0][::-1]
            na = pi[1] if ei == 1 else pi[2]
            nb = pj[2] if ej == 0 else pj[1]
            merged = [a + b[1:], na, nb]
            paths = [p for k, p in enumerate(paths) if k not in (i, j)] + [merged]
            changed = True
            break
    out = []
    for p in paths:
        a = np.array(p[0], float)[:, ::-1]   # -> (x, y)
        out.append(a)
    return out


def smooth_resample(P, step=1.5, win=5, closed=False):
    P = np.asarray(P, float)
    if len(P) < 3:
        return P
    if win > 1 and len(P) > win:
        k = np.ones(win) / win
        if closed:
            Q = np.vstack([P[-win:], P, P[:win]])
            S = np.stack([np.convolve(Q[:, i], k, mode="same") for i in range(2)], 1)[win:-win]
        else:
            Q = np.vstack([np.repeat(P[:1], win, 0), P, np.repeat(P[-1:], win, 0)])
            S = np.stack([np.convolve(Q[:, i], k, mode="same") for i in range(2)], 1)[win:-win]
            S[0], S[-1] = P[0], P[-1]
        P = S
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    if d[-1] < step:
        return P
    s = np.linspace(0, d[-1], max(2, int(d[-1] / step) + 1))
    return np.stack([np.interp(s, d, P[:, 0]), np.interp(s, d, P[:, 1])], 1)


def chalk_mask(img, roi, lum_thr=178, sat_thr=0.22):
    x0, y0, x1, y1 = roi
    a = img[y0:y1, x0:x1]
    mx, mn = a.max(2), a.min(2)
    lum = a.mean(2)
    sat = (mx - mn) / np.maximum(mx, 1)
    return (lum > lum_thr) & (sat < sat_thr)


def vectorize_region(img, roi, ss=2, min_area=40, hole=90, lum_thr=178):
    """white line art in roi of a video frame -> (strokes in full-frame px coords, median line width px)"""
    x0, y0, x1, y1 = roi
    a = img[y0:y1, x0:x1]
    big = np.stack([ndi.zoom(a[:, :, c], ss, order=3) for c in range(3)], 2)
    m = chalk_mask(big, (0, 0, big.shape[1], big.shape[0]), lum_thr=lum_thr)
    m = ndi.binary_closing(m, structure=np.ones((3, 3)), iterations=2 * ss)
    d0 = ndi.distance_transform_edt(m)                       # drop thick blobs (clouds, glare): not line art
    thick = ndi.binary_dilation(d0 > 7.5 * ss, iterations=int(8 * ss)) & m
    m = m & ~thick
    lab, n = ndi.label(m, structure=np.ones((3, 3)))
    area = ndi.sum(m, lab, range(1, n + 1))
    keep = np.r_[False, area >= min_area * ss * ss]
    m = keep[lab]
    inv_l, ni = ndi.label(~m)
    ia = ndi.sum(~m, inv_l, range(1, ni + 1))
    small = np.r_[False, ia < hole * ss * ss]
    m = m | small[inv_l]
    m = ndi.binary_opening(m, iterations=1)
    dist = ndi.distance_transform_edt(m)
    sk = thin(m)
    width = float(np.median(dist[sk]) * 2 / ss) if sk.any() else 8.0
    strokes = trace_skeleton(sk, min_len=5 * ss, spur=9 * ss)
    out = []
    for s in strokes:
        closed = np.hypot(*(s[0] - s[-1])) < 2.5 * ss and len(s) > 10
        s = smooth_resample(s, step=1.5 * ss, win=4 * ss + 1, closed=closed)
        s = s / ss + np.array([x0, y0])
        if len(s) >= 2:
            out.append(s)
    return out, width, m


# =========================================================================== chalk strongman: pose extraction
CHALK_JSON = os.path.join(ASSETS, "fx_chalk_strongman.json")
# reference times (s) of the three key drawings in shot 09 and the region that holds the drawing
CHALK_POSES = {"stand": 13.00, "squat": 14.50, "lift": 16.13}
CHALK_ROI = (1088, 90, 1918, 860)


def extract_chalk(save_debug=True):
    os.makedirs(ASSETS, exist_ok=True)
    data = {"poses": {}, "source": "shot 09 of the reference video", "fps_ref": 30}
    dbg = []
    for name, t in CHALK_POSES.items():
        img = grab_frame(t)
        strokes, width, m = vectorize_region(img, CHALK_ROI)
        pts = np.vstack(strokes)
        bb = [float(pts[:, 0].min()), float(pts[:, 1].min()), float(pts[:, 0].max()), float(pts[:, 1].max())]
        data["poses"][name] = {"t": t, "width": width, "bbox": bb,
                               "strokes": [np.round(s, 2).tolist() for s in strokes]}
        print("pose %-6s t=%.2f strokes=%d width=%.1f bbox=%s" % (name, t, len(strokes), width,
                                                                   [round(v) for v in bb]))
        if save_debug:
            dbg.append((img, strokes, name))
    with open(CHALK_JSON, "w") as f:
        json.dump(data, f)
    if save_debug:
        x0, y0, x1, y1 = CHALK_ROI
        tiles = []
        rng = np.random.default_rng(1)
        for img, strokes, name in dbg:
            bg = Image.fromarray(np.uint8(img[y0:y1, x0:x1] * 0.35))
            d = ImageDraw.Draw(bg)
            for s in strokes:
                c = tuple(int(v) for v in rng.integers(90, 255, 3))
                d.line([(p[0] - x0, p[1] - y0) for p in s], fill=c, width=2)
                d.ellipse([s[0][0] - x0 - 3, s[0][1] - y0 - 3, s[0][0] - x0 + 3, s[0][1] - y0 + 3], outline=c)
            tiles.append(bg)
        sheet = Image.new("RGB", (sum(t.width for t in tiles), tiles[0].height))
        x = 0
        for t in tiles:
            sheet.paste(t, (x, 0))
            x += t.width
        sheet.thumbnail((2400, 1200))
        sheet.save(os.path.join(PREV, "fx_chalk_trace_debug.png"))
    return data


# =========================================================================== particles (stateless -> any frame alone)
_PKEYS = ("px", "py", "vx", "vy", "gx", "gy", "t0", "life", "size", "bright", "kind", "ox", "oy", "conv",
          "phase", "tw", "fin", "drag")


class Particles:
    """kind 0 = soft dot, 1 = 4-point star glint, 2 = falling streak (motion smeared dot), 3 = droplet (car)."""

    def __init__(self):
        self.c = {k: [] for k in _PKEYS}
        self.a = None

    def add(self, n, **kw):
        n = int(n)
        if n <= 0:
            return
        dflt = dict(px=0, py=0, vx=0, vy=0, gx=0, gy=0, t0=0, life=0.6, size=1.0, bright=1.0, kind=0, ox=0, oy=0,
                    conv=0, phase=0, tw=0.35, fin=0.04, drag=0)
        for k in _PKEYS:
            v = kw.get(k, dflt[k])
            self.c[k].append(np.broadcast_to(np.asarray(v, dtype=np.float64), (n,)).copy())

    def finalize(self):
        self.a = {k: (np.concatenate(v) if v else np.zeros(0)) for k, v in self.c.items()}
        return self

    def state(self, t):
        a = self.a
        tau = t - a["t0"]
        idx = np.nonzero((tau >= 0) & (tau < a["life"]))[0]
        tau = tau[idx]
        g = lambda k: a[k][idx]
        dr = g("drag")
        # drag: exponential velocity decay  x = v (1 - e^-d tau) / d
        k = np.where(dr > 0, (1 - np.exp(-dr * tau)) / np.maximum(dr, 1e-6), tau)
        x = g("px") + g("vx") * k + 0.5 * g("gx") * tau ** 2
        y = g("py") + g("vy") * k + 0.5 * g("gy") * tau ** 2
        cv = g("conv")
        e = np.where(cv > 0, smoothstep(0, 1, tau / np.maximum(cv, 1e-6)), 1.0)
        x = x + g("ox") * (1 - e)
        y = y + g("oy") * (1 - e)
        life = g("life")
        fin = np.maximum(g("fin"), 1e-4)
        fi = np.clip(tau / fin, 0, 1)
        fo = np.clip((tau - 0.55 * life) / (0.45 * life), 0, 1)
        tw = g("tw")
        al = g("bright") * fi * fi * (3 - 2 * fi) * (1 - fo * fo * (3 - 2 * fo))
        al = al * (1 - tw + tw * (0.5 + 0.5 * np.sin(g("phase") + 31.0 * tau)))
        ev = np.where(dr > 0, np.exp(-dr * tau), 1.0)
        vx = g("vx") * ev + g("gx") * tau
        vy = g("vy") * ev + g("gy") * tau
        return dict(x=x, y=y, a=al, size=g("size"), kind=g("kind"), vx=vx, vy=vy, phase=g("phase"), tau=tau)


def splat(layer, x, y, a):
    Hc, Wc = layer.shape
    ix = np.floor(x).astype(int)
    iy = np.floor(y).astype(int)
    fx, fy = x - ix, y - iy
    for dx, dy, w in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        xx, yy = ix + dx, iy + dy
        ok = (xx >= 0) & (xx < Wc) & (yy >= 0) & (yy < Hc)
        np.add.at(layer, (yy[ok], xx[ok]), (a * w)[ok])


def particle_alpha(st, Wc, Hc, ox, oy, streak_dt=1.0 / 40):
    """soft dots + streaks -> alpha (Hc, Wc) float. coordinates are screen px; (ox, oy) = crop origin."""
    out = np.zeros((Hc, Wc), np.float32)
    if len(st["x"]) == 0:
        return out
    x, y, a, s, k = st["x"] - ox, st["y"] - oy, st["a"], st["size"], st["kind"]
    for lo, hi, sig in ((0, 1.05, 0.6), (1.05, 99, 1.05)):
        m = (s >= lo) & (s < hi) & ((k == 0) | (k == 2))
        if not m.any():
            continue
        L = np.zeros((Hc, Wc), np.float32)
        mk = m & (k == 0)
        splat(L, x[mk], y[mk], a[mk] * s[mk] / max(lo, 0.8) if lo > 0 else a[mk])
        ms = m & (k == 2)
        if ms.any():
            for j, wj in enumerate((1.0, 0.75, 0.5, 0.3, 0.15)):
                f = j / 4.0
                splat(L, x[ms] - st["vx"][ms] * streak_dt * f, y[ms] - st["vy"][ms] * streak_dt * f, a[ms] * wj)
        L = ndi.gaussian_filter(L, sig) * (2 * math.pi * sig * sig)
        out = np.maximum(out, L)
    return np.clip(out, 0, 1)


def draw_stars(dr, st, ss, ox, oy, fill=255, mask=None):
    m = st["kind"] == 1 if mask is None else mask
    for x, y, a, s, ph in zip(st["x"][m], st["y"][m], st["a"][m], st["size"][m], st["phase"][m]):
        if a < 0.03:
            continue
        cx, cy = (x - ox) * ss, (y - oy) * ss
        R = s * ss * (0.7 + 0.3 * a)
        r = R * 0.16
        rot = ph * 0.15
        pts = []
        for j in range(8):
            ang = rot + j * math.pi / 4
            rr = R if j % 2 == 0 else r
            pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
        dr.polygon(pts, fill=int(fill * min(1.0, a)))


def draw_runs(dr, P, vis, w, ss, ox, oy, fill=255):
    """polyline P (n,2) screen px; draw only the visible runs with round caps"""
    if vis is None:
        vis = np.ones(len(P), bool)
    idx = np.nonzero(vis)[0]
    if len(idx) == 0:
        return
    r = w * ss / 2.0
    for run in np.split(idx, np.nonzero(np.diff(idx) > 1)[0] + 1):
        Q = (P[run] - (ox, oy)) * ss
        if len(run) > 1:
            dr.line([tuple(q) for q in Q], fill=fill, width=max(1, int(round(w * ss))), joint="curve")
        for q in ((Q[0], Q[-1]) if len(run) > 1 else (Q[0],)):
            dr.ellipse([q[0] - r, q[1] - r, q[0] + r, q[1] + r], fill=fill)


def arclen(P):
    return np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]


def streak_noise(x, y, seed=3):
    """0..1 noise with vertical streak structure (fast in x, slow in y) for chalk erosion"""
    rng = np.random.default_rng(seed)
    tx = rng.random(4096)
    ty = rng.random((256, 64))
    xi = np.clip((x / 2.2).astype(int), 0, 4095)
    n1 = tx[xi]
    gx = np.clip((x / 30).astype(int), 0, 63)
    gy = np.clip((y / 70).astype(int), 0, 255)
    n2 = ty[gy, gx]
    return np.clip(0.6 * n1 + 0.4 * n2, 0, 1)


def schedule(lengths, order, pens, ta, tb):
    """greedy multi-pen schedule; returns start times and speed (px/s) so the drawing spans [ta, tb]"""
    free = [0.0] * max(1, pens)
    starts = np.zeros(len(lengths))
    for i in order:
        k = int(np.argmin(free))
        starts[i] = free[k]
        free[k] += lengths[i] + 4.0
    M = max(free)
    sp = M / max(1e-6, (tb - ta))
    return ta + starts / sp, sp


def rgba_from_alpha(alpha, color):
    a8 = np.uint8(np.clip(alpha, 0, 1) * 255 + 0.5)
    rgb = np.empty(alpha.shape + (3,), np.uint8)
    rgb[...] = color
    return Image.fromarray(np.dstack([rgb, a8]), "RGBA")


# =========================================================================== (a) chalk strongman (shot 09)
class ChalkStrongman:
    """White chalk line drawing on the stadium wall, shot 09 (ref 12.30-17.43 s -> 308 frames at 60 fps).
    Timeline (overlay seconds; +12.30 = reference time):
      0.00-0.68 sparkle dust converges and the STANDING (arms crossed) pose draws on, legs first
      1.02-1.52 stand erodes to dust; bar, then body (squat), then plates draw on
      1.60-3.20 squat hold, the bar ends droop (plates tilt inward) under the weight
      3.30-3.58 quick redraw into the LIFT pose (standing, bar at the hips)
      4.10-4.75 erosion into falling vertical sparkle streaks; dust gone by ~5.0
    offset/scale/drift place the drawing (default = reference screen position, ground line centre 1465,783)."""

    def __init__(self, dur=5.13, offset=(0.0, 0.0), scale=1.0, drift=(0.0, 0.0), width=None, seed=9,
                 tilt=(-0.25, 1.0)):
        self.dur, self.nf = dur, int(round(dur * FPS))
        self.offset, self.scale, self.drift = np.array(offset, float), scale, np.array(drift, float)
        self.anchor = np.array([1465.0, 783.0])
        self.tilt = tilt
        rng = np.random.default_rng(seed)
        data = json.load(open(CHALK_JSON))
        P = data["poses"]
        self.w = width or 0.5 * (P["stand"]["width"] + P["squat"]["width"]) + 2.2
        self.layers = []
        ps = Particles()
        stand = [np.array(s) for s in P["stand"]["strokes"]]
        squat = [np.array(s) for s in P["squat"]["strokes"]]
        lift = [np.array(s) for s in P["lift"]["strokes"]]
        drop = lambda S: [s for s in S if arclen(s)[-1] > 7]
        stand, squat, lift = drop(stand), drop(squat), drop(lift)
        # ---- classify squat strokes: bar / plates (left, right) / body
        allp = np.vstack(squat)
        cx = 0.5 * (allp[:, 0].min() + allp[:, 0].max())
        groups = []
        for s in squat:
            x0, x1 = s[:, 0].min(), s[:, 0].max()
            y0, y1 = s[:, 1].min(), s[:, 1].max()
            if (x1 - x0) > 120 and (y1 - y0) < 40 and 640 < y0 and y1 < 772:
                groups.append("bar")
            elif x1 < cx - 185 and y0 > 560:
                groups.append("L")
            elif x0 > cx + 175 and y0 > 560:
                groups.append("R")
            else:
                groups.append("body")
        self.sq_groups = groups
        bar_y = np.median(np.vstack([s for s, g in zip(squat, groups) if g == "bar"] or [allp])[:, 1])
        xl = max([s[:, 0].max() for s, g in zip(squat, groups) if g == "L"] or [cx - 200]) + 6
        xr = min([s[:, 0].min() for s, g in zip(squat, groups) if g == "R"] or [cx + 200]) - 6
        self.pivL, self.pivR = np.array([xl, bar_y]), np.array([xr, bar_y])
        # ---- STAND: draw bottom-up
        Ls = [arclen(s)[-1] for s in stand]
        order = sorted(range(len(stand)), key=lambda i: -stand[i][:, 1].max())
        st, sp = schedule(Ls, order, 7, 0.24, 0.68)
        stand = [s if s[0, 1] >= s[-1, 1] else s[::-1] for s in stand]
        self._add_layer(stand, st, sp, ps, rng, dis=(1.03, 0.20, "streak"), converge=True)
        # ---- SQUAT: bar, body top-down, plates inner -> outer
        L2 = [arclen(s)[-1] for s in squat]
        st2 = np.zeros(len(squat))
        sp2 = np.ones(len(squat))
        ib = [i for i, g in enumerate(groups) if g == "bar"]
        io = [i for i, g in enumerate(groups) if g == "body"]
        ip = [i for i, g in enumerate(groups) if g in ("L", "R")]
        for ids, pens, ta, tb, key in ((ib, 2, 1.06, 1.20, lambda i: abs(squat[i][:, 0].mean() - cx)),
                                       (io, 9, 1.12, 1.42, lambda i: squat[i][:, 1].min()),
                                       (ip, 6, 1.26, 1.54, lambda i: abs(squat[i][:, 0].mean() - cx))):
            if not ids:
                continue
            sub_L = [L2[i] for i in ids]
            o = sorted(range(len(ids)), key=lambda j: key(ids[j]))
            s_, v_ = schedule(sub_L, o, pens, ta, tb)
            for j, i in enumerate(ids):
                st2[i], sp2[i] = s_[j], v_
        squat = [s if s[0, 1] <= s[-1, 1] else s[::-1] for s in squat]
        self.sq_index = len(self.layers)
        self._add_layer(squat, st2, sp2, ps, rng, dis=(3.30, 0.13, "streak"))
        # ---- LIFT: quick redraw top-down, then erosion (bottom first + vertical streaks)
        L3 = [arclen(s)[-1] for s in lift]
        order3 = sorted(range(len(lift)), key=lambda i: lift[i][:, 1].min())
        st3, sp3 = schedule(L3, order3, 12, 3.34, 3.58)
        lift = [s if s[0, 1] <= s[-1, 1] else s[::-1] for s in lift]
        self._add_layer(lift, st3, sp3, ps, rng, dis=(4.10, 0.55, "erode"))
        # ---- ambient twinkling specks around the drawing
        n = 110
        ps.add(n, px=rng.uniform(1040, 1900, n), py=rng.uniform(60, 860, n), vx=rng.normal(0, 4, n),
               vy=rng.normal(-3, 4, n), t0=rng.uniform(0.0, 1.2, n), life=rng.uniform(3.4, 4.0, n),
               size=rng.uniform(0.5, 1.3, n), bright=rng.uniform(0.35, 0.9, n), tw=0.6, fin=0.3,
               phase=rng.uniform(0, 6.3, n))
        self.ps = ps.finalize()
        self.grain = None

    def _add_layer(self, strokes, starts, speeds, ps, rng, dis, converge=False):
        speeds = np.broadcast_to(np.asarray(speeds, float), (len(strokes),))
        lay = []
        for s, t0, v in zip(strokes, starts, speeds):
            S = arclen(s)
            ton = t0 + S / v
            # dissolve time per point
            t_d, spread, mode = dis
            nz = streak_noise(s[:, 0], s[:, 1], seed=int(t_d * 100))
            if mode == "erode":
                yn = np.clip((s[:, 1] - 330) / (783 - 330), 0, 1)
                toff = t_d + spread * (0.45 * (1 - yn) + 0.55 * nz)
            else:
                toff = t_d + spread * nz
            lay.append((s, ton, toff))
            n = len(s)
            # pen-tip sparkles while drawing
            dur = S[-1] / v
            k = max(1, int(dur * 110))
            te = t0 + np.sort(rng.uniform(0, dur, k))
            pi = np.clip(np.searchsorted(ton, te), 0, n - 1)
            kind = (rng.random(k) < 0.07).astype(float)
            ps.add(k, px=s[pi, 0] + rng.normal(0, 2.5, k), py=s[pi, 1] + rng.normal(0, 2.5, k),
                   vx=rng.normal(0, 38, k), vy=rng.normal(-12, 34, k), gy=30, drag=1.6, t0=te,
                   life=rng.uniform(0.25, 0.85, k), size=np.where(kind > 0, rng.uniform(3.0, 6.5, k),
                                                                    rng.uniform(0.5, 1.5, k)),
                   bright=rng.uniform(0.55, 1.0, k), kind=kind, phase=rng.uniform(0, 6.3, k), tw=0.45)
            # dust converging onto the line just before it is drawn
            if converge:
                m = max(1, n // 3)
                j = rng.integers(0, n, m)
                tt = ton[j]
                off = np.stack([rng.normal(0, 30, m), rng.normal(-22, 30, m)], 1)
                ps.add(m, px=s[j, 0], py=s[j, 1], ox=off[:, 0], oy=off[:, 1], conv=0.32, t0=np.maximum(0, tt - 0.34),
                       life=np.minimum(tt, 0.34) + 0.05, size=rng.uniform(0.5, 1.3, m), bright=rng.uniform(0.5, 1, m),
                       fin=0.08, tw=0.5, phase=rng.uniform(0, 6.3, m))
            # crumbling dust where the line dissolves
            j = np.arange(0, n, 2)
            m = len(j)
            if mode == "erode":
                ps.add(m, px=s[j, 0] + rng.normal(0, 1.5, m), py=s[j, 1] + rng.normal(0, 1.5, m),
                       vx=rng.normal(0, 7, m), vy=rng.uniform(25, 110, m), gy=70, t0=toff[j],
                       life=rng.uniform(0.3, 0.75, m), size=rng.uniform(0.6, 1.6, m), bright=rng.uniform(0.5, 1, m),
                       kind=2, tw=0.3, phase=rng.uniform(0, 6.3, m), fin=0.02)
            else:
                ps.add(m, px=s[j, 0] + rng.normal(0, 2, m), py=s[j, 1] + rng.normal(0, 2, m),
                       vx=rng.normal(0, 30, m), vy=rng.normal(-5, 30, m), drag=2.0, gy=20, t0=toff[j],
                       life=rng.uniform(0.2, 0.55, m), size=rng.uniform(0.5, 1.4, m), bright=rng.uniform(0.5, 1, m),
                       kind=(rng.random(m) < 0.04).astype(float) * 1, tw=0.4, phase=rng.uniform(0, 6.3, m))
        self.layers.append(lay)

    def _xf(self, P, t):
        return self.anchor + (P - self.anchor) * self.scale + self.offset + self.drift * t

    def _tilt_deform(self, P, t):
        """cartoon bar bend: outer bar ends droop and the plate stacks shear inward (tops lean to the centre),
        as in the reference at 15.4 s. k ramps tilt[0] -> tilt[1] (fraction of the full bend) over 1.6-3.2 s."""
        k0, k1 = self.tilt
        k = k0 + (k1 - k0) * ease_io((t - 1.6) / 1.6)
        out = P.copy()
        for piv, sgn in ((self.pivL, 1.0), (self.pivR, -1.0)):
            d = (piv[0] - P[:, 0]) * sgn                  # distance beyond the pivot, outward
            m = d > 0
            if not m.any():
                continue
            w = smoothstep(0, 60, d[m])
            dd = d[m]
            out[m, 1] = P[m, 1] + k * 58.0 * (dd / 230.0) ** 1.6 * w
            out[m, 0] = P[m, 0] - sgn * k * 0.45 * (P[m, 1] - piv[1]) * w
        return out
    def frame(self, i):
        t = i / FPS
        ox, oy = 960, 0
        Wc, Hc = W - ox, 900
        ss = 2
        canvas = Image.new("L", (Wc * ss, Hc * ss), 0)
        dr = ImageDraw.Draw(canvas)
        for li, lay in enumerate(self.layers):
            for s, ton, toff in lay:
                vis = (ton <= t) & (toff > t)
                if not vis.any():
                    continue
                P = s
                if li == self.sq_index:
                    P = self._tilt_deform(P, t)
                P = self._xf(P, t)
                draw_runs(dr, P, vis, self.w * self.scale, ss, ox, oy)
        M = np.asarray(canvas.reduce(ss), np.float32) / 255.0
        if self.grain is None:
            rng = np.random.default_rng(5)
            self.grain = (vnoise(Hc, Wc, 2, rng), vnoise(Hc, Wc, 3, rng),
                          ndi.gaussian_filter((rng.random((Hc, Wc)) > 0.80).astype(np.float32), 0.6))
        ge, gf, sp = self.grain
        edge = np.clip((M - 0.5) * 1.9 + 0.5 + 0.55 * (ge - 0.5), 0, 1) * np.clip(M * 3, 0, 1)
        A = edge * (0.88 + 0.12 * gf) * (1 - 0.5 * np.clip(sp * 2.2, 0, 1))
        # sparkles
        st = self.ps.state(t)
        st["x"], st["y"] = (self._xf(np.stack([st["x"], st["y"]], 1), t)).T if len(st["x"]) else (st["x"], st["y"])
        A = np.maximum(A, particle_alpha(st, Wc, Hc, ox, oy))
        if (st["kind"] == 1).any():
            sc = Image.new("L", (Wc * ss, Hc * ss), 0)
            draw_stars(ImageDraw.Draw(sc), st, ss, ox, oy)
            A = np.maximum(A, np.asarray(sc.reduce(ss), np.float32) / 255.0)
        full = np.zeros((H, W), np.float32)
        full[oy:oy + Hc, ox:ox + Wc] = A
        return rgba_from_alpha(full, CHALK)


# =========================================================================== (b) car line drawing (shot 26)
# Traced from the reference (shot 26, t = 38.80 s), screen px at 1920x1080. Body path starts at the hero's back
# (sill), runs to the rear wheel arch, rear, roof, hood, nose, front arch and back to the hero.
CAR_SILL = [(966, 736), (982, 742), (999, 745), (1016, 748), (1034, 749), (1054, 760)]
CAR_BODY = [(1074, 768), (1101, 773), (1128, 779), (1155, 785), (1172, 786), (1188, 771), (1203, 748), (1224, 730),
            (1249, 717), (1277, 714), (1304, 719), (1329, 732), (1351, 750), (1368, 772), (1378, 798), (1380, 826),
            (1384, 850), (1410, 859), (1438, 862), (1462, 852), (1479, 829), (1491, 804), (1496, 777), (1496, 749),
            (1489, 722), (1481, 695), (1472, 668), (1460, 643), (1448, 618), (1434, 594), (1415, 573), (1391, 558),
            (1366, 547), (1339, 538), (1313, 527), (1288, 516), (1261, 506), (1234, 498), (1207, 491), (1180, 483),
            (1154, 475), (1127, 468), (1099, 462), (1072, 457), (1044, 451), (1017, 447), (989, 446), (961, 448),
            (933, 454), (906, 460), (879, 467), (853, 477), (827, 489), (802, 500), (775, 508), (747, 511),
            (719, 509), (691, 507), (663, 506), (635, 504), (607, 503), (579, 505), (551, 509), (524, 514),
            (497, 521), (473, 535), (455, 557), (446, 583), (446, 611), (452, 628), (473, 637), (500, 643),
            (528, 647), (541, 625), (558, 602), (580, 585), (604, 572), (631, 565), (659, 565), (685, 575),
            (707, 592), (725, 614), (736, 639), (739, 667), (741, 683), (765, 690), (792, 698), (819, 704),
            (846, 710), (874, 716), (905, 724), (940, 732), (962, 738)]
CAR_WINDOW = [(816, 522), (855, 507), (895, 493), (936, 484), (978, 477), (1020, 477), (1062, 484), (1102, 494),
              (1144, 502), (1184, 513), (1225, 525), (1265, 537), (1305, 552), (1343, 568), (1380, 589),
              (1399, 610), (1412, 635), (1416, 663), (1396, 670), (1355, 662), (1314, 651), (1274, 638),
              (1233, 627), (1193, 616), (1152, 603), (1111, 594), (1070, 586), (1029, 575), (988, 567), (948, 555),
              (907, 544), (866, 535), (827, 524), (816, 522)]
CAR_PILLAR = [(1035, 480), (1025, 509), (1014, 539), (1004, 570), (995, 586), (988, 615), (981, 643), (976, 672),
              (970, 700)]
CAR_LAMP = [(478, 538), (483, 560), (513, 562), (528, 561), (531, 545), (526, 538), (497, 540), (478, 538)]
CAR_DASHES = [[(1061, 615), (1046, 611), (1032, 606)], [(955, 590), (938, 586), (920, 580)],
              [(1468, 746), (1481, 751), (1496, 754)]]
CAR_WHEELS = [((633, 669, 79), (633, 669, 33)), ((1278, 823, 79), (1279, 822, 33))]
CAR_LEAD = [(2010, 1080), (1830, 1010), (1640, 955), (1440, 915), (1240, 880), (1100, 845), (1010, 800), (975, 762),
            (966, 736)]


def catmull2(pts, step=2.0, closed=False):
    P = np.asarray(pts, float)
    if closed:
        P2 = np.vstack([P[-2], P, P[1]]) if np.allclose(P[0], P[-1]) else np.vstack([P[-1], P, P[0], P[1]])
    else:
        P2 = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(len(P2) - 3):
        p0, p1, p2, p3 = P2[i], P2[i + 1], P2[i + 2], P2[i + 3]
        n = max(2, int(np.hypot(*(p2 - p1)) / step))
        for t in np.linspace(0, 1, n, endpoint=False):
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 +
                              (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P2[-2])
    return np.array(out)


def circle_path(cx, cy, r, start=math.pi / 2, step=2.0, ccw=False):
    n = max(24, int(2 * math.pi * r / step))
    a = start + np.linspace(0, 2 * math.pi, n + 1) * (-1 if ccw else 1)
    return np.stack([cx + r * np.cos(a), cy + r * np.sin(a)], 1)


class CarTrace:
    """White liquid-looking line drawing of a sports car around the hero, shot 26 (ref 34.77 s = t 0).
    0.75-2.00 the line flows in from the lower right, starts at the hero's back and traces the body outline
    1.90-2.40 side window; 2.75-3.10 the lead-in tail retracts; 3.00-3.50 wheels, hubs, pillar, lamp, handles
    3.50-4.25 hold (slow liquid wobble, drips); 4.25-4.60 bursts into droplets (ref cuts to the phone at ~39.25 s).
    offset/scale move the car relative to the reference framing (hero head centre ~ (905, 640))."""

    def __init__(self, dur=5.46, offset=(0.0, 0.0), scale=1.0, width=7.0, seed=4, t_dissolve=4.25):
        self.dur, self.nf = dur, int(round(dur * FPS))
        self.offset, self.scale, self.w = np.array(offset, float), scale, width
        self.anchor = np.array([960.0, 680.0])
        self.td = t_dissolve
        rng = np.random.default_rng(seed)
        lead = catmull2(CAR_LEAD, 2.0)
        body = catmull2(CAR_SILL[:-1] + CAR_BODY, 2.0)
        self.main = np.vstack([lead, body[1:]])
        self.S = arclen(self.main)
        self.Llead = arclen(lead)[-1]
        self.details = []   # (P, t_start, t_end)
        self.details.append((catmull2(CAR_WINDOW, 2.0, closed=True), 1.90, 2.40))
        k = 0
        for (o, hb), ta in zip(CAR_WHEELS, (3.00, 3.12)):
            self.details.append((circle_path(*o, start=math.pi * 0.6), ta, ta + 0.30))
            self.details.append((circle_path(*hb, start=math.pi * 1.2), ta + 0.18, ta + 0.36))
        self.details.append((catmull2(CAR_PILLAR, 2.0), 3.05, 3.30))
        self.details.append((catmull2(CAR_LAMP, 1.5, closed=True), 3.20, 3.40))
        for d, ta in zip(CAR_DASHES, (3.30, 3.36, 3.42)):
            self.details.append((catmull2(d, 1.5), ta, ta + 0.08))
        # droplets: occasional drips from the line during the hold + burst at the dissolve
        ps = Particles()
        allP = [self.main[self.S >= self.Llead]] + [d[0] for d in self.details]
        cat = np.vstack(allP)
        n = 26
        j = rng.integers(0, len(cat), n)
        ps.add(n, px=cat[j, 0], py=cat[j, 1] + 4, vx=rng.normal(0, 10, n), vy=rng.uniform(10, 60, n), gy=700,
               t0=rng.uniform(2.3, self.td, n), life=rng.uniform(0.35, 0.6, n), size=rng.uniform(2.2, 3.6, n),
               kind=3, tw=0.0, fin=0.03)
        j = np.arange(0, len(cat), 7)
        m = len(j)
        c = cat.mean(0)
        ps.add(m, px=cat[j, 0] + rng.normal(0, 2, m), py=cat[j, 1] + rng.normal(0, 2, m),
               vx=(cat[j, 0] - c[0]) * 0.25 + rng.normal(0, 60, m), vy=rng.normal(-120, 80, m), gy=900,
               t0=self.td + rng.uniform(0, 0.30, m), life=rng.uniform(0.35, 0.7, m), size=rng.uniform(2.0, 4.6, m),
               kind=3, tw=0.0, fin=0.02)
        # tiny white spray specks
        ps.add(m, px=cat[j, 0], py=cat[j, 1], vx=rng.normal(0, 90, m), vy=rng.normal(-80, 90, m), gy=600,
               t0=self.td + rng.uniform(0, 0.3, m), life=rng.uniform(0.2, 0.5, m), size=rng.uniform(0.6, 1.4, m),
               kind=0, tw=0.2)
        self.ps = ps.finalize()
        self.dis_noise = rng.random(len(self.main) + 10)
        self.det_noise = [rng.random(len(d[0])) for d in self.details]

    def _xf(self, P, t):
        Q = self.anchor + (P - self.anchor) * self.scale + self.offset
        # slow liquid wobble along the normal
        if len(Q) > 3:
            d = np.gradient(Q, axis=0)
            nrm = np.stack([-d[:, 1], d[:, 0]], 1) / np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-6)[:, None]
            S = arclen(Q)
            amp = 2.2 * smoothstep(2.0, 2.6, t)
            Q = Q + nrm * (amp * np.sin(S / 95.0 - t * 3.1))[:, None]
        return Q

    def frame(self, i):
        t = i / FPS
        ss = 2
        ox, oy, Wc, Hc = 300, 300, 1620, 780
        white = Image.new("L", (Wc * ss, Hc * ss), 0)
        dark = Image.new("L", (Wc * ss, Hc * ss), 0)
        dw, dd = ImageDraw.Draw(white), ImageDraw.Draw(dark)
        ow = self.w * self.scale
        # main stroke: head travels 0.75-2.0, lead tail retracts 2.75-3.10
        head = self.S[-1] * ease_io((t - 0.75) / 1.25) ** 0.9
        tail = self.Llead * ease_io((t - 2.75) / 0.35)
        vis = (self.S <= head) & (self.S >= tail)
        dis = t - self.td
        if dis > 0:
            vis &= self.dis_noise[:len(self.S)] > dis / 0.22
        strokes = []
        if vis.any():
            # taper the flowing head of the stream while it is moving
            strokes.append((self._xf(self.main, t), vis))
        for k, (P, ta, tb) in enumerate(self.details):
            if t < ta:
                continue
            S = arclen(P)
            v = S <= S[-1] * ease_io((t - ta) / (tb - ta))
            if dis > 0:
                v &= self.det_noise[k] > dis / 0.22
            strokes.append((self._xf(P, t), v))
        for P, v in strokes:
            draw_runs(dd, P, v, ow + 3.2, ss, ox, oy)
        for P, v in strokes:
            draw_runs(dw, P, v, ow, ss, ox, oy)
        # droplets
        st = self.ps.state(t)
        if len(st["x"]):
            XY = self.anchor + (np.stack([st["x"], st["y"]], 1) - self.anchor) * self.scale + self.offset
            for (x, y), a, s, k, vx, vy in zip(XY, st["a"], st["size"], st["kind"], st["vx"], st["vy"]):
                if k != 3 or a < 0.05:
                    continue
                r = s * self.scale * ss
                sp = math.hypot(vx, vy)
                el = 1.0 + min(0.9, sp / 900.0)
                ang = math.atan2(vy, vx)
                cx, cy = (x - ox) * ss, (y - oy) * ss
                pts = [(cx + math.cos(u) * r * el * math.cos(ang) - math.sin(u) * r * math.sin(ang),
                        cy + math.cos(u) * r * el * math.sin(ang) + math.sin(u) * r * math.cos(ang))
                       for u in np.linspace(0, 2 * math.pi, 14, endpoint=False)]
                dd.polygon(pts, fill=int(255 * a), outline=int(255 * a), width=int(3.2 * ss / 2))
                dw.polygon(pts, fill=int(255 * a))
        Aw = np.asarray(white.reduce(ss), np.float32) / 255.0
        Ad = np.asarray(dark.reduce(ss), np.float32) / 255.0 * 0.62
        sp = particle_alpha(st, Wc, Hc, ox, oy) if len(st["x"]) else 0
        Aw = np.maximum(Aw, sp)
        A = Aw + Ad * (1 - Aw)
        col = np.zeros((Hc, Wc, 3), np.float32)
        wc, dc = np.array((243, 242, 248), np.float32), np.array(INKD, np.float32)
        col[:] = (Aw[..., None] * wc + (Ad * (1 - Aw))[..., None] * dc) / np.maximum(A, 1e-5)[..., None]
        full = np.zeros((H, W, 4), np.uint8)
        full[oy:oy + Hc, ox:ox + Wc, :3] = np.uint8(np.clip(col, 0, 255))
        full[oy:oy + Hc, ox:ox + Wc, 3] = np.uint8(np.clip(A, 0, 1) * 255)
        return Image.fromarray(full, "RGBA")


# =========================================================================== (c) speed lines
class SpeedLines:
    """mode 'burst'  : manga focus burst, cream wedges on dark navy (shot 17 last frame / shot 38 flash),
                       bg_alpha 1 = opaque frame, <1 lets the scene show through.
       mode 'edge'   : transparent; thin white streaks only near the frame edges (shot 17 pencil flight).
       mode 'streak' : transparent; directional white/cream hair-streaks (shot 01 plates flying past).
       center = convergence point (px); for 'streak' it is the vanishing point the streaks flow away from."""

    def __init__(self, mode="burst", dur=1.0, center=(940, 515), seed=11, bg_alpha=1.0, n=None,
                 direction=(-1.0, -0.42), star=True):
        self.mode, self.dur, self.nf = mode, dur, int(round(dur * FPS))
        self.c = np.array(center, float)
        self.bg_alpha, self.star = bg_alpha, star
        rng = np.random.default_rng(seed)
        self.rng = rng
        R = math.hypot(W, H)
        if mode in ("burst", "edge"):
            n = n or (170 if mode == "burst" else 120)
            self.ang = np.sort(rng.uniform(0, 2 * math.pi, n))
            # thickness: many hairlines, some broad wedges (wider on the right like the reference)
            right = np.cos(self.ang) > 0.2
            self.wid = np.where(rng.random(n) < (0.30 if mode == "burst" else 0.1),
                                rng.uniform(0.012, 0.045, n), rng.uniform(0.0015, 0.008, n))
            self.wid *= np.where(right, 1.5, 1.0)
            lo, hi = (0.10, 0.55) if mode == "burst" else (0.55, 0.85)
            self.rin = rng.uniform(lo, hi, n) * R * 0.5
            self.ph = rng.uniform(0, 6.28, n)
            self.om = rng.uniform(14, 34, n)
            self.col = np.where(rng.random(n) < 0.18, 1, 0)   # 1 = slate secondary wedge
            self.jag = rng.uniform(0.2, 0.75, n)
        else:  # streak
            n = n or 340
            d = np.array(direction, float)
            self.dir = d / np.linalg.norm(d)
            self.n = n
            self.t0 = rng.uniform(-0.35, dur, n)
            self.life = rng.uniform(0.14, 0.32, n)
            # start points spread over a band, biased to the upper / left part of the frame
            self.p = np.stack([rng.uniform(-200, W * 0.85, n), rng.beta(1.3, 2.2, n) * H * 1.05 - 60], 1)
            self.len = rng.uniform(260, 820, n)
            self.speed = rng.uniform(1600, 3200, n)
            self.th = rng.uniform(1.3, 3.6, n)
            self.cream = rng.random(n) < 0.22
            self.curv = rng.normal(0, 0.06, n)
            self.a = rng.uniform(0.7, 1.0, n)

    def frame(self, i):
        t = i / FPS
        ss = 2
        if self.mode in ("burst", "edge"):
            R = math.hypot(W, H) * 0.75
            cream = Image.new("L", (W * ss, H * ss), 0)
            slate = Image.new("L", (W * ss, H * ss), 0)
            dc, dsl = ImageDraw.Draw(cream), ImageDraw.Draw(slate)
            rot = 0.05 * t
            cx, cy = self.c * ss
            for a, w, r0, ph, om, cl, jg in zip(self.ang, self.wid, self.rin, self.ph, self.om, self.col, self.jag):
                a = a + rot
                r = r0 * (1 + 0.16 * math.sin(ph + om * t)) * ss
                tip = (cx + r * math.cos(a), cy + r * math.sin(a))
                b1 = (cx + R * ss * math.cos(a - w), cy + R * ss * math.sin(a - w))
                b2 = (cx + R * ss * math.cos(a + w), cy + R * ss * math.sin(a + w))
                pts = [tip, b1, b2]
                if w > 0.01 and self.mode == "burst":   # jagged notch on one edge (reference wedges are torn)
                    rm = r + (R * ss - r) * jg
                    nx = (cx + rm * math.cos(a + w * 0.25), cy + rm * math.sin(a + w * 0.25))
                    pts = [tip, b1, b2, (cx + (rm + 30 * ss) * math.cos(a + w), cy + (rm + 30 * ss) * math.sin(a + w)), nx]
                (dsl if cl else dc).polygon(pts, fill=255)
            C = np.asarray(cream.reduce(ss), np.float32) / 255.0
            Sl = np.asarray(slate.reduce(ss), np.float32) / 255.0
            if self.mode == "burst":
                bg = np.array(NAVY, np.float32)
                col = bg[None, None, :] * np.ones((H, W, 1), np.float32)
                col = col * (1 - Sl[..., None]) + np.array((60, 59, 76), np.float32) * Sl[..., None]
                col = col * (1 - C[..., None]) + np.array(CREAM, np.float32) * C[..., None]
                A = np.maximum(self.bg_alpha, np.maximum(C, Sl * 0.9))
                img = np.dstack([np.uint8(col), np.uint8(np.clip(A, 0, 1) * 255)])
                im = Image.fromarray(img, "RGBA")
                if self.star:
                    sc = Image.new("L", (W * ss, H * ss), 0)
                    st = dict(x=np.array([self.c[0]]), y=np.array([self.c[1]]), a=np.array([1.0]),
                              size=np.array([26.0 + 6 * math.sin(t * 40)]), phase=np.array([0.0]),
                              kind=np.array([1.0]))
                    draw_stars(ImageDraw.Draw(sc), st, ss, 0, 0)
                    sm = np.asarray(sc.reduce(ss), np.float32)
                    arr = np.asarray(im).copy()
                    f = sm[..., None] / 255.0
                    arr[..., :3] = np.uint8(arr[..., :3] * (1 - f) + 255 * f)
                    arr[..., 3] = np.maximum(arr[..., 3], np.uint8(sm))
                    im = Image.fromarray(arr, "RGBA")
                return im
            # edge: white, alpha fades toward the centre
            yy, xx = np.mgrid[0:H, 0:W]
            rr = np.hypot(xx - self.c[0], yy - self.c[1]) / (0.5 * math.hypot(W, H))
            A = C * smoothstep(0.45, 0.8, rr) * 0.95
            return rgba_from_alpha(A, (255, 255, 255))
        # streak
        cw = Image.new("L", (W * ss, H * ss), 0)
        cc = Image.new("L", (W * ss, H * ss), 0)
        dw, dcm = ImageDraw.Draw(cw), ImageDraw.Draw(cc)
        d = self.dir
        nrm = np.array([-d[1], d[0]])
        for k in range(self.n):
            tau = t - self.t0[k]
            if tau < 0 or tau > self.life[k]:
                continue
            u = tau / self.life[k]
            env = math.sin(math.pi * u)
            head = self.p[k] + d * self.speed[k] * tau
            L = self.len[k] * (0.35 + 0.65 * env)
            m = 14
            ts = np.linspace(0, 1, m)
            pts = head[None, :] - d[None, :] * (L * ts)[:, None] + nrm[None, :] * (self.curv[k] * L * ts ** 2)[:, None]
            pts *= ss
            a = self.a[k] * env
            dr = dcm if self.cream[k] else dw
            for j in range(m - 1):
                w = self.th[k] * ss * math.sin(math.pi * (0.15 + 0.85 * (1 - ts[j]))) ** 0.6
                dr.line([tuple(pts[j]), tuple(pts[j + 1])], fill=int(255 * a * (1 - 0.7 * ts[j])),
                        width=max(1, int(round(w))))
        Aw = np.asarray(cw.reduce(ss), np.float32) / 255.0
        Ac = np.asarray(cc.reduce(ss), np.float32) / 255.0
        A = np.maximum(Aw, Ac)
        col = np.zeros((H, W, 3), np.float32)
        col[:] = (255, 255, 255)
        mc = Ac > Aw
        col[mc] = (246, 236, 196)
        return Image.fromarray(np.dstack([np.uint8(col), np.uint8(np.clip(A, 0, 1) * 255)]), "RGBA")


# =========================================================================== (d) sparkles / dust
class Sparkles:
    """mode 'glint'  : gold 4-point star flare with glow + a few satellite sparkles (shot 01 wristband, shot 05)
       mode 'dust'   : dark brown dirt specks burst from a point (shot 08 cuff snap), ballistic with gravity
       mode 'twinkle': ambient white twinkling specks over a region (shots 09, 44), loopable-ish
       center (px), region (x0, y0, x1, y1) for twinkle, color for glint."""

    def __init__(self, mode="glint", dur=1.0, center=(960, 540), region=(200, 100, 1720, 980), seed=21,
                 color=(255, 212, 105), count=None, direction=(-1.0, 0.25)):
        self.mode, self.dur, self.nf = mode, dur, int(round(dur * FPS))
        self.c = np.array(center, float)
        self.color = color
        rng = np.random.default_rng(seed)
        ps = Particles()
        if mode == "glint":
            n = count or 14
            ang = rng.uniform(0, 6.28, n)
            sp = rng.uniform(40, 160, n)
            ps.add(n, px=self.c[0], py=self.c[1], vx=np.cos(ang) * sp, vy=np.sin(ang) * sp, drag=3.0,
                   t0=rng.uniform(0.02, 0.25, n), life=rng.uniform(0.3, 0.7, n), size=rng.uniform(3, 8, n),
                   kind=1, tw=0.3, phase=rng.uniform(0, 6.3, n))
            ps.add(n * 3, px=self.c[0], py=self.c[1], vx=rng.normal(0, 120, n * 3), vy=rng.normal(0, 120, n * 3),
                   drag=2.5, t0=rng.uniform(0.0, 0.3, n * 3), life=rng.uniform(0.25, 0.6, n * 3),
                   size=rng.uniform(0.6, 1.5, n * 3), tw=0.4, phase=rng.uniform(0, 6.3, n * 3))
        elif mode == "dust":
            n = count or 150
            d = np.array(direction, float)
            d /= np.linalg.norm(d)
            base = math.atan2(d[1], d[0])
            ang = base + rng.normal(0, 0.55, n)
            sp = rng.uniform(150, 650, n)
            ps.add(n, px=self.c[0] + rng.normal(0, 6, n), py=self.c[1] + rng.normal(0, 6, n), vx=np.cos(ang) * sp,
                   vy=np.sin(ang) * sp, gy=900, drag=0.8, t0=rng.uniform(0, 0.08, n), life=rng.uniform(0.5, 1.0, n),
                   size=rng.uniform(2.0, 6.0, n), kind=4, tw=0.0, phase=rng.uniform(0, 6.3, n), fin=0.01)
        else:  # twinkle
            n = count or 170
            x0, y0, x1, y1 = region
            ps.add(n, px=rng.uniform(x0, x1, n), py=rng.uniform(y0, y1, n), vx=rng.normal(0, 6, n),
                   vy=rng.normal(-8, 5, n), t0=rng.uniform(-1.0, dur, n), life=rng.uniform(1.0, 2.2, n),
                   size=rng.uniform(1.1, 2.4, n), bright=rng.uniform(0.6, 1.0, n), tw=0.7, fin=0.3,
                   phase=rng.uniform(0, 6.3, n))
            m = max(4, n // 10)
            ps.add(m, px=rng.uniform(x0, x1, m), py=rng.uniform(y0, y1, m), t0=rng.uniform(-0.3, dur, m),
                   life=rng.uniform(0.35, 0.7, m), size=rng.uniform(4, 9, m), kind=1, tw=0.2,
                   phase=rng.uniform(0, 6.3, m))
        self.ps = ps.finalize()
        self.dust_col = np.array([(92, 62, 46), (64, 48, 44), (121, 76, 52), (48, 40, 44)], np.float32)
        self.rng = rng

    def frame(self, i):
        t = i / FPS
        ss = 2
        st = self.ps.state(t)
        if self.mode == "dust":
            img = Image.new("RGBA", (W * ss, H * ss), (0, 0, 0, 0))
            dr = ImageDraw.Draw(img)
            for x, y, a, s, ph, vx, vy in zip(st["x"], st["y"], st["a"], st["size"], st["phase"], st["vx"], st["vy"]):
                col = tuple(int(v) for v in self.dust_col[int(ph * 10) % 4]) + (int(255 * a),)
                r = s * ss
                rot = ph + 6 * t
                pts = [((x + math.cos(rot + q) * s * (0.6 + 0.4 * ((j * 7) % 3) / 2)) * ss,
                        (y + math.sin(rot + q) * s * (0.6 + 0.4 * ((j * 5) % 3) / 2)) * ss)
                       for j, q in enumerate(np.linspace(0, 6.28, 5, endpoint=False))]
                dr.polygon(pts, fill=col)
            return img.reduce(ss)
        A = particle_alpha(st, W, H, 0, 0)
        sc = Image.new("L", (W * ss, H * ss), 0)
        draw_stars(ImageDraw.Draw(sc), st, ss, 0, 0)
        S = np.asarray(sc.reduce(ss), np.float32) / 255.0
        if self.mode == "glint":
            # main flare: grows, spins a little, fades
            u = t / 0.55
            if u < 1:
                env = math.sin(math.pi * min(1, u)) ** 0.7
                st2 = dict(x=self.c[:1], y=self.c[1:], a=np.array([env]), size=np.array([70.0 * env + 8]),
                           phase=np.array([t * 3.0]), kind=np.array([1.0]))
                sc2 = Image.new("L", (W * ss, H * ss), 0)
                draw_stars(ImageDraw.Draw(sc2), st2, ss, 0, 0)
                S = np.maximum(S, np.asarray(sc2.reduce(ss), np.float32) / 255.0)
                yy, xx = np.mgrid[0:H, 0:W]
                g = np.exp(-((xx - self.c[0]) ** 2 + (yy - self.c[1]) ** 2) / (2 * (34 * env + 4) ** 2)) * env
                A = np.maximum(A, g * 0.85)
            Af = np.maximum(A, S)
            col = np.zeros((H, W, 3), np.float32)
            core = np.clip(S * 1.3 + A * 0.4, 0, 1)
            col[:] = np.array(self.color, np.float32)
            col = col * (1 - core[..., None] * 0.75) + 255 * core[..., None] * 0.75
            return Image.fromarray(np.dstack([np.uint8(col), np.uint8(np.clip(Af, 0, 1) * 255)]), "RGBA")
        return rgba_from_alpha(np.maximum(A, S), (255, 255, 252))


# =========================================================================== (e) motion smear streaks
class Smear:
    """mode 'arc' : swoosh arcs trailing an object swinging around a pivot (shot 04 plate swing)
           pivot, radius, angle(t) = a0 + (a1-a0)*ease  (radians, screen space, y down), trail = trailing angle
       mode 'line': parallel speed lines trailing a straight fast object (javelin 44, pencil 17)
           p0 -> p1 over the clip, trail length in px.  Both: white, tapered, alpha fades along the trail."""

    def __init__(self, mode="arc", dur=0.8, pivot=(760, 470), radius=330, a0=-2.6, a1=0.5, trail=1.1,
                 p0=(1500, 120), p1=(700, 900), trail_px=520, lines=4, spacing=9.0, seed=31, width=4.5):
        self.mode, self.dur, self.nf = mode, dur, int(round(dur * FPS))
        self.pivot, self.R, self.a0, self.a1, self.trail = np.array(pivot, float), radius, a0, a1, trail
        self.p0, self.p1, self.tpx, self.lines, self.sp, self.w = np.array(p0, float), np.array(p1, float), \
            trail_px, lines, spacing, width
        rng = np.random.default_rng(seed)
        self.off = rng.normal(0, 1, 8)
        self.len = rng.uniform(0.55, 1.0, 8)

    def obj(self, t):
        u = ease_io(t / self.dur)
        if self.mode == "arc":
            a = self.a0 + (self.a1 - self.a0) * u
            return a
        return self.p0 + (self.p1 - self.p0) * u

    def frame(self, i):
        t = i / FPS
        ss = 2
        img = Image.new("L", (W * ss, H * ss), 0)
        fill = Image.new("L", (W * ss, H * ss), 0)
        dr, df = ImageDraw.Draw(img), ImageDraw.Draw(fill)
        env = math.sin(math.pi * min(1, max(0, t / self.dur))) ** 0.5
        if self.mode == "arc":
            a = self.obj(t)
            da = self.a1 - self.a0
            sgn = 1 if da > 0 else -1
            m = 40
            poly_out, poly_in = [], []
            for k in range(self.lines):
                r = self.R + (k - (self.lines - 1) / 2) * self.sp * 2.2 + self.off[k] * 3
                tl = self.trail * self.len[k] * env
                ts = np.linspace(0, 1, m)
                angs = a - sgn * tl * ts
                pts = np.stack([self.pivot[0] + r * np.cos(angs), self.pivot[1] + r * np.sin(angs)], 1) * ss
                for j in range(m - 1):
                    w = self.w * ss * (1 - ts[j]) ** 0.8 * (1.6 if k == self.lines // 2 else 1)
                    dr.line([tuple(pts[j]), tuple(pts[j + 1])], fill=int(255 * (1 - ts[j]) ** 0.7),
                            width=max(1, int(round(w))))
            # faint smear body between inner and outer radius
            ts = np.linspace(0, 1, m)
            angs = a - sgn * self.trail * 0.8 * env * ts
            r1, r2 = self.R - self.sp * 4, self.R + self.sp * 4
            outer = [(self.pivot[0] + r2 * math.cos(q), self.pivot[1] + r2 * math.sin(q)) for q in angs]
            inner = [(self.pivot[0] + r1 * math.cos(q), self.pivot[1] + r1 * math.sin(q)) for q in angs[::-1]]
            df.polygon([(x * ss, y * ss) for x, y in outer + inner], fill=40)
        else:
            p = self.obj(t)
            d = self.p1 - self.p0
            d /= np.linalg.norm(d)
            nrm = np.array([-d[1], d[0]])
            m = 30
            for k in range(self.lines):
                o = (k - (self.lines - 1) / 2) * self.sp + self.off[k] * 2
                L = self.tpx * self.len[k] * env
                ts = np.linspace(0, 1, m)
                pts = (p[None, :] + nrm[None, :] * o - d[None, :] * (L * ts)[:, None] - d[None, :] * 20) * ss
                for j in range(m - 1):
                    w = self.w * ss * (1 - ts[j]) ** 0.6
                    dr.line([tuple(pts[j]), tuple(pts[j + 1])], fill=int(255 * (1 - ts[j])), width=max(1, int(w)))
        A = np.maximum(np.asarray(img.reduce(ss), np.float32), np.asarray(fill.reduce(ss), np.float32)) / 255.0
        return rgba_from_alpha(A * 0.92, (255, 255, 255))


# =========================================================================== phone screen + clipboard textures
def _emoji(d, cx, cy, r):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(250, 196, 40), outline=(120, 70, 20), width=max(1, r // 9))
    # squeezed laughing eyes ^ ^
    for sx in (-1, 1):
        ex = cx + sx * r * 0.38
        d.line([(ex - r * 0.2, cy - r * 0.18), (ex, cy - r * 0.36), (ex + r * 0.2, cy - r * 0.18)],
               fill=(70, 40, 20), width=max(2, r // 7))
        d.ellipse([ex - r * 0.5 + sx * r * 0.1, cy - r * 0.1, ex - r * 0.1 + sx * r * 0.1, cy + r * 0.25],
                  fill=(90, 190, 255))
    d.chord([cx - r * 0.55, cy - r * 0.15, cx + r * 0.55, cy + r * 0.7], 0, 180, fill=(110, 40, 30))
    d.chord([cx - r * 0.42, cy + r * 0.1, cx + r * 0.42, cy + r * 0.45], 0, 180, fill=(255, 255, 255))


def phone_screen(path=None, view=None, w=1440, h=680, seed=3):
    """camera-app view for the phone prop (shot 23 / 26-end): painted track scene (or `view` image), red REC dot,
    focus brackets, hero with an orange spiral target, laughing emojis. Saved to assets/phone_screen.png."""
    path = path or os.path.join(ASSETS, "phone_screen.png")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if view and os.path.exists(view):
        im = Image.open(view).convert("RGB").resize((w, h), Image.LANCZOS)
    else:
        rng = np.random.default_rng(seed)
        im = Image.new("RGB", (w, h), (92, 178, 70))
        d = ImageDraw.Draw(im)
        for y in range(0, int(h * 0.55), 6):   # grass with mowing stripes
            v = 1.0 + 0.05 * math.sin(y / 30.0)
            d.rectangle([0, y, w, y + 6], fill=(int(96 * v), int(182 * v), int(72 * v)))
        d.line([(0, h * 0.36), (w, h * 0.33)], fill=(240, 240, 228), width=5)
        top = int(h * 0.56)
        d.rectangle([0, top, w, h], fill=(184, 69, 47))
        for k in range(6):
            y = top + 8 + k * (h - top) / 6
            d.line([(0, y), (w, y)], fill=(240, 236, 224), width=4)
        for _ in range(14):   # puddles
            x, y = rng.uniform(0, w), rng.uniform(top + 10, h)
            rw, rh = rng.uniform(60, 220), rng.uniform(10, 30)
            d.ellipse([x - rw, y - rh, x + rw, y + rh], fill=(96, 120, 176))
        # hero (small): legs, yellow tank, white head with a spiral target
        hx, hy = int(w * 0.43), int(h * 0.62)
        d.line([(hx - 10, hy), (hx - 28, hy + 70)], fill=(40, 50, 100), width=16)
        d.line([(hx + 10, hy), (hx + 30, hy + 68)], fill=(40, 50, 100), width=16)
        d.rounded_rectangle([hx - 26, hy - 100, hx + 26, hy + 8], 10, fill=(232, 178, 42), outline=(40, 30, 40), width=3)
        d.ellipse([hx - 36, hy - 178, hx + 36, hy - 106], fill=(228, 226, 240), outline=(30, 28, 44), width=4)
        sx, sy = hx - 72, hy - 150
        d.ellipse([sx - 44, sy - 44, sx + 44, sy + 44], fill=(242, 132, 58), outline=(60, 30, 20), width=3)
        pts = [(sx + 3.2 * a * math.cos(a), sy + 3.2 * a * math.sin(a)) for a in np.linspace(0, 12.5, 120)]
        d.line(pts, fill=(196, 50, 30), width=5)
    d = ImageDraw.Draw(im)
    # UI: REC dot, focus brackets, emojis
    d.ellipse([34, 30, 64, 60], fill=(232, 40, 40))
    bx0, by0, bx1, by1 = int(w * 0.30), int(h * 0.18), int(w * 0.62), int(h * 0.92)
    L = 46
    for (x, y, sx, sy) in ((bx0, by0, 1, 1), (bx1, by0, -1, 1), (bx0, by1, 1, -1), (bx1, by1, -1, -1)):
        d.line([(x, y + sy * L), (x, y), (x + sx * L, y)], fill=(255, 255, 255), width=6)
    for k, (ex, ey, r) in enumerate(((w - 120, h - 250, 46), (w - 70, h - 170, 42), (w - 130, h - 95, 38))):
        _emoji(d, ex, ey, r)
    im.save(path)
    return path


def clipboard_paper(path=None, w=1100, h=1400, seed=8):
    """paper sheet for the clipboard (shot 28): ruled lines, 3 squiggles, tally marks, pull-up icon, empty box.
    The circle drawn in the box is a separate animatable 3D curve (props2.build_clipboard)."""
    path = path or os.path.join(ASSETS, "clipboard_paper.png")
    rng = np.random.default_rng(seed)
    ss = 2
    im = Image.new("RGB", (w * ss, h * ss), (242, 240, 234))
    d = ImageDraw.Draw(im)
    ink = (42, 40, 54)
    for k in range(6):
        y = (250 + k * 175) * ss
        d.line([(60 * ss, y), ((w - 40) * ss, y)], fill=(184, 188, 208), width=3 * ss)
    rows = (18, 23, 16)
    for r, cnt in enumerate(rows):
        y = 330 + r * 175
        pts = [((70 + x) * ss, (y + 18 * math.sin(x / 26.0)) * ss) for x in range(0, 140, 4)]
        d.line(pts, fill=(70, 70, 86), width=5 * ss, joint="curve")
        x = 280
        for k in range(cnt):
            if k % 5 == 4:
                d.line([((x - 106) * ss, (y + 40) * ss), ((x - 14) * ss, (y - 40) * ss)], fill=ink, width=9 * ss)
                x += 52
            else:
                j = rng.normal(0, 3, 4)
                d.line([((x + j[0]) * ss, (y - 48 + j[1]) * ss), ((x + 8 + j[2]) * ss, (y + 46 + j[3]) * ss)],
                       fill=ink, width=9 * ss)
                x += 24
    # pull-up icon: bar + posts + hanging figure (bottom left)
    x0, y0 = 70, 880
    d.line([((x0) * ss, (y0) * ss), ((x0 + 230) * ss, y0 * ss)], fill=ink, width=16 * ss)
    d.line([((x0 + 222) * ss, y0 * ss), ((x0 + 222) * ss, (y0 + 70) * ss)], fill=ink, width=14 * ss)
    d.ellipse([(x0 + 70) * ss, (y0 + 70) * ss, (x0 + 120) * ss, (y0 + 120) * ss], fill=ink)
    d.line([((x0 + 80) * ss, (y0 + 80) * ss), ((x0 + 60) * ss, (y0 + 8) * ss)], fill=ink, width=16 * ss)
    d.line([((x0 + 110) * ss, (y0 + 80) * ss), ((x0 + 130) * ss, (y0 + 8) * ss)], fill=ink, width=16 * ss)
    d.rounded_rectangle([(x0 + 62) * ss, (y0 + 118) * ss, (x0 + 128) * ss, (y0 + 250) * ss], 22 * ss, fill=ink)
    d.line([((x0 + 80) * ss, (y0 + 240) * ss), ((x0 + 72) * ss, (y0 + 340) * ss)], fill=ink, width=22 * ss)
    d.line([((x0 + 110) * ss, (y0 + 240) * ss), ((x0 + 116) * ss, (y0 + 340) * ss)], fill=ink, width=22 * ss)
    # empty rounded box (the circle is drawn into it in 3D)
    d.rounded_rectangle([560 * ss, 860 * ss, 900 * ss, 1200 * ss], 26 * ss, outline=(120, 124, 150), width=6 * ss)
    im = im.resize((w, h), Image.LANCZOS)
    im.save(path)
    return path


# =========================================================================== sequence rendering + contact sheets
_R = None


def _make(spec):
    kind, kw = spec
    cls = {"chalk": ChalkStrongman, "car": CarTrace, "speed": SpeedLines, "spark": Sparkles, "smear": Smear}[kind]
    return cls(**kw)


def _init(spec):
    global _R
    _R = _make(spec)


def _work(args):
    i, d = args
    save(_R.frame(i), d, i)
    return i


SPECS = {
    "chalk": ("chalk", {}),
    "car": ("car", {}),
    "burst": ("speed", dict(mode="burst", dur=0.5)),
    "edge": ("speed", dict(mode="edge", dur=0.55, center=(1010, 470))),
    "streak": ("speed", dict(mode="streak", dur=2.43)),
    "glint": ("spark", dict(mode="glint", dur=0.8, center=(1075, 620))),
    "dust": ("spark", dict(mode="dust", dur=0.8, center=(420, 330), direction=(-0.7, 0.7))),
    "twinkle": ("spark", dict(mode="twinkle", dur=3.0)),
    "smear_arc": ("smear", dict(mode="arc", dur=0.6)),
    "smear_line": ("smear", dict(mode="line", dur=0.6)),
}


def render(name, procs=6, frames=None, spec=None):
    spec = spec or SPECS[name]
    d = out_dir(name)
    r = _make(spec)
    idx = list(range(r.nf)) if frames is None else list(frames)
    t0 = time.time()
    if procs <= 1 or len(idx) < 8:
        global _R
        _R = r
        for i in idx:
            _work((i, d))
    else:
        import multiprocessing as mp
        with mp.Pool(procs, initializer=_init, initargs=(spec,)) as pool:
            for _ in pool.imap_unordered(_work, [(i, d) for i in idx], chunksize=4):
                pass
    print("rendered %s: %d frames in %.1fs -> %s" % (name, len(idx), time.time() - t0, d))
    return d


def contact_sheet(name, bg=None, frames=None, cols=6, tw=320, label="", out=None, crop=None):
    """sheet of an overlay sequence composited over `bg` (path, RGB tuple or None = checker)."""
    d = os.path.join(FX, name)
    files = sorted(f for f in os.listdir(d) if f.endswith(".png"))
    if frames is None:
        n = min(len(files), 24)
        nums = [int(f[:4]) - 1 for f in files]
        frames = [nums[j] for j in np.linspace(0, len(files) - 1, n).astype(int)]
    tiles = []
    if isinstance(bg, str):
        base = Image.open(bg).convert("RGB").resize((W, H))
    elif isinstance(bg, tuple):
        base = Image.new("RGB", (W, H), bg)
    else:
        yy, xx = np.mgrid[0:H, 0:W]
        chk = (((xx // 40) + (yy // 40)) % 2) * 30 + 70
        base = Image.fromarray(np.uint8(np.dstack([chk, chk, chk + 12])))
    for k in frames:
        ov = Image.open(os.path.join(d, "%04d.png" % (k + 1))).convert("RGBA")
        im = base.copy().convert("RGBA")
        im.alpha_composite(ov)
        im = im.convert("RGB")
        if crop:
            im = im.crop(crop)
        th = int(tw * im.height / im.width)
        im = im.resize((tw, th), Image.LANCZOS)
        dr = ImageDraw.Draw(im)
        dr.text((4, 2), "%s f%d t=%.2f" % (label or name, k + 1, k / FPS), fill=(255, 255, 0))
        tiles.append(im)
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * tiles[0].height))
    for j, im in enumerate(tiles):
        sheet.paste(im, ((j % cols) * tw, (j // cols) * im.height))
    out = out or os.path.join(PREV, "fx_%s.png" % name)
    sheet.save(out)
    print("sheet", out)
    return out


def compare_sheet(name, ref_t0, times, bg_t, crop=None, tw=400, out=None):
    """side by side: reference frames (top row) vs overlay over a clean reference plate (bottom row)."""
    bgimg = grab_frame(bg_t)
    base = Image.fromarray(np.uint8(bgimg)).resize((W, H))
    d = os.path.join(FX, name)
    top, bot = [], []
    for t in times:
        r = Image.fromarray(np.uint8(grab_frame(ref_t0 + t))).resize((W, H))
        i = min(int(round(t * FPS)), len(os.listdir(d)) - 1)
        ov = Image.open(os.path.join(d, "%04d.png" % (i + 1))).convert("RGBA")
        im = base.copy().convert("RGBA")
        im.alpha_composite(ov)
        for lst, src, tag in ((top, r, "REF"), (bot, im.convert("RGB"), "OURS")):
            x = src.crop(crop) if crop else src
            x = x.resize((tw, int(tw * x.height / x.width)), Image.LANCZOS)
            ImageDraw.Draw(x).text((4, 2), "%s t=%.2f" % (tag, t), fill=(255, 255, 0))
            lst.append(x)
    th = top[0].height
    sheet = Image.new("RGB", (tw * len(times), th * 2))
    for j in range(len(times)):
        sheet.paste(top[j], (j * tw, 0))
        sheet.paste(bot[j], (j * tw, th))
    out = out or os.path.join(PREV, "fx_%s_vs_ref.png" % name)
    sheet.save(out)
    print("compare", out)
    return out


def main(argv):
    cmd = argv[0] if argv else "all"
    procs = int(os.environ.get("FX_PROCS", "6"))
    if cmd == "extract":
        extract_chalk()
        return
    if cmd == "textures":
        print(phone_screen(), clipboard_paper())
        return
    if cmd == "sheets":
        return sheets(argv[1:])
    names = list(SPECS) if cmd == "all" else cmd.split(",")
    for n in names:
        render(n, procs=procs)
    sheets(names)


def sheets(names=None):
    names = names or list(SPECS)
    for n in names:
        if not os.path.isdir(os.path.join(FX, n)):
            continue
        if n == "chalk":
            contact_sheet(n, bg=(70, 70, 92), crop=(960, 0, 1920, 900), tw=320)
            compare_sheet(n, 12.30, [0.3, 0.55, 0.85, 1.3, 1.5, 2.6, 3.5, 4.0, 4.35, 4.6], bg_t=17.10,
                          crop=(960, 0, 1920, 900), tw=300)
        elif n == "car":
            contact_sheet(n, bg=(48, 48, 66), tw=320)
            compare_sheet(n, 34.77, [0.9, 1.3, 1.6, 2.1, 2.6, 3.1, 3.4, 3.9, 4.3, 4.45], bg_t=34.80, tw=300)
        elif n in ("burst",):
            contact_sheet(n, bg=(120, 140, 170), cols=4, tw=480)
        else:
            contact_sheet(n, bg=(96, 132, 176), cols=6, tw=320)


if __name__ == "__main__":
    main(sys.argv[1:])
