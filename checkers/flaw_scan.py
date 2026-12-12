"""Scan a rendered short for local flicker and sudden pops, the kind whole-frame checks miss.

  flicker: a small region goes up then back down (or down then up) within 1-2 frames while the frame around it is steady
  pop:     a small region jumps and stays (something appears or vanishes in one frame) while the frame around it is steady

The video is analysed as 216x384 greyscale in 12x12 blocks (18x32 blocks; made for vertical 9:16 video).
Writes OUTDIR/flaws.json and OUTDIR/flaw_XX.jpg sheets for the worst events (crops of frames t-1, t, t+1, t+2 around
each event at full resolution, the block boxed in magenta). Look at every sheet: some events are intended motion.

--meta JSON (optional) marks frames where a sudden change is expected, so they are skipped:
  {"shots":   [{"a": 0}, {"a": 95}, ...],      cut frames (skips a-2 .. a+2)
   "xfade":   [[310, 322], ...],               cross-fades  (skips a-2 .. b+2)
   "planned": [[540, 548], ...]}               intended pops/flashes (skips a-2 .. b+2)

Exit code: 0 = PASS (no event), 1 = FAIL (events found, see the sheets).
"""
import argparse
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw

W, H, BS = 216, 384, 12


def probe_size(src):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                        "-of", "csv=p=0:s=x", src], capture_output=True, text=True)
    try:
        w, h = r.stdout.strip().split("x")[:2]
        return int(w), int(h)
    except ValueError:
        raise SystemExit(f"ffprobe could not read the video size of {src}")


def main():
    ap = argparse.ArgumentParser(
        description="Detect local flicker and one-frame pops in a rendered video.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__ + """
examples:
  python flaw_scan.py out/final_en.mp4 qa/flaws
  python flaw_scan.py out/final_en.mp4 qa/flaws --meta qa/shots.json --sheets 12

requires: ffmpeg and ffprobe on the PATH; pip install numpy pillow""")
    ap.add_argument("video", help="rendered video (mp4 or anything ffmpeg reads)")
    ap.add_argument("outdir", help="folder for flaws.json and the flaw_XX.jpg sheets")
    ap.add_argument("--meta", help="JSON with cuts / cross-fades / planned pops to skip (format above)")
    ap.add_argument("--sheets", type=int, default=24, help="how many of the worst events get a sheet (default 24)")
    ap.add_argument("--print", dest="nprint", type=int, default=30, help="how many events to print (default 30)")
    a = ap.parse_args()

    src, out = a.video, a.outdir
    meta = {}
    if a.meta:
        with open(a.meta, encoding="utf-8") as fh:
            meta = json.load(fh)
    os.makedirs(out, exist_ok=True)
    vw, vh = probe_size(src)

    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-vf", f"scale={W}:{H},format=gray", "-f", "rawvideo", "-"],
                         capture_output=True, check=True).stdout
    F = np.frombuffer(raw, np.uint8).reshape(-1, H, W)
    N = len(F)
    B = F.reshape(N, H // BS, BS, W // BS, BS).astype(np.float32).mean(axis=(2, 4)) / 255.0  # block means (N, 32, 18)
    D = np.diff(B, axis=0)                                                                   # D[t] = B[t+1] - B[t]
    G = np.median(np.abs(D).reshape(len(D), -1), axis=1)                                    # how much the whole frame moves

    skip = set()
    for s in meta.get("shots", []):
        skip.update(range(s["a"] - 2, s["a"] + 3))
    for x0, x1 in meta.get("xfade", []) + meta.get("planned", []):
        skip.update(range(x0 - 2, x1 + 3))

    ev = []
    for t in range(2, N - 3):
        if t in skip:
            continue
        g = max(G[t - 1], G[t], G[t - 2] if t >= 2 else 0)
        da, db, dc = D[t - 1], D[t], D[t + 1]                  # into t, out of t, out of t+1
        # one-frame spike at t, or two-frame spike t..t+1
        m1 = np.minimum(np.abs(da), np.abs(db))
        flick1 = (da * db < 0) & (m1 > 0.05) & (np.abs(da + db) < 0.4 * m1)
        m2 = np.minimum(np.abs(da), np.abs(dc))
        flick2 = (da * dc < 0) & (m2 > 0.06) & (np.abs(db) < 0.3 * m2) & (np.abs(da + db + dc) < 0.4 * m2)
        pop = (np.abs(da) > 0.14) & (np.abs(D[t - 2]) < 0.02) & (np.abs(db) < 0.02)
        for kind, m in (("flicker", flick1 | flick2), ("pop", pop)):
            n = int(m.sum())
            if n == 0 or n > 40:                             # >40 blocks = a whole-area change, not a local fault
                continue
            if g > 0.035:                                    # the frame itself is moving fast (whip pan, shake)
                continue
            ys, xs = np.nonzero(m)
            sev = float(np.abs(da)[m].mean()) * (1 + 0.15 * n) / (1 + 20 * g)
            ev.append({"f": t, "kind": kind, "blocks": n, "sev": round(float(sev), 4),
                       "box": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]})

    # merge events on neighbouring frames in the same place
    ev.sort(key=lambda e: e["f"])
    merged = []
    for e in ev:
        if (merged and e["f"] - merged[-1]["f"] <= 3 and e["kind"] == merged[-1]["kind"]
                and abs(e["box"][0] - merged[-1]["box"][0]) <= 3 and abs(e["box"][1] - merged[-1]["box"][1]) <= 3):
            merged[-1]["sev"] = max(merged[-1]["sev"], e["sev"])
            merged[-1]["n"] = merged[-1].get("n", 1) + 1
            continue
        merged.append(dict(e))
    merged.sort(key=lambda e: -e["sev"])
    with open(os.path.join(out, "flaws.json"), "w", encoding="utf-8") as fh:
        json.dump({"frames": N, "events": merged}, fh, indent=0)
    nf = sum(e["kind"] == "flicker" for e in merged)
    print(f"{N} frames, {len(merged)} events ({nf} flicker, {len(merged) - nf} pop)")
    for e in merged[: a.nprint]:
        print(f"  f{e['f']} {e['kind']} blocks={e['blocks']} sev={e['sev']} box={e['box']}")

    # sheets of the worst events: full-res crops around the box at t-1, t, t+1, t+2
    def frame(i):
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-vf", f"select=eq(n\\,{i})", "-frames:v", "1",
                            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
        return Image.frombytes("RGB", (vw, vh), r)

    kx, ky = vw / W, vh / H
    for j, e in enumerate(merged[: a.sheets]):
        x0, y0, x1, y1 = e["box"]
        cx, cy = (x0 + x1 + 1) / 2 * BS * kx, (y0 + y1 + 1) / 2 * BS * ky
        half = min(max(160, (max(x1 - x0, y1 - y0) + 3) * BS * max(kx, ky) / 2), min(vw, vh) / 2)
        L = int(max(0, min(vw - 2 * half, cx - half)))
        T = int(max(0, min(vh - 2 * half, cy - half)))
        tiles = []
        for i in (e["f"] - 1, e["f"], e["f"] + 1, e["f"] + 2):
            im = frame(i).crop((L, T, L + int(2 * half), T + int(2 * half))).resize((320, 320))
            d = ImageDraw.Draw(im)
            s = 320 / (2 * half)
            d.rectangle([(x0 * BS * kx - L) * s, (y0 * BS * ky - T) * s, ((x1 + 1) * BS * kx - L) * s,
                         ((y1 + 1) * BS * ky - T) * s], outline=(255, 0, 255), width=2)
            d.text((4, 4), f"{i}", fill=(255, 255, 0))
            tiles.append(im)
        sheet = Image.new("RGB", (4 * 324, 340), (30, 30, 30))
        for q, im in enumerate(tiles):
            sheet.paste(im, (q * 324, 20))
        ImageDraw.Draw(sheet).text((4, 3), f"#{j} f{e['f']} {e['kind']} blocks={e['blocks']} sev={e['sev']}",
                                   fill=(255, 255, 255))
        sheet.save(os.path.join(out, f"flaw_{j:02d}.jpg"), quality=85)

    if merged:
        print(f"FAIL {len(merged)} flicker/pop event(s): look at {os.path.join(out, 'flaw_XX.jpg')} "
              "(mark intended ones as 'planned' in --meta)")
        sys.exit(1)
    print("PASS no local flicker or pop")


if __name__ == "__main__":
    main()
