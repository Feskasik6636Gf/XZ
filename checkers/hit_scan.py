"""Sum up the HIT warnings of a debug render log (a set piece inside a character's body column) and group them into
frame runs per character + piece. With a camera dump (cam_dump.cjs) only hits on characters SEEN by the lens are kept
(inside the frame, 0.3..16 m in front of the camera), reported in video frames.

Expected log lines (anything else in the log is ignored), one per character, piece and frame, e.g. printed with
console.warn by the render in debug/check mode:
  HIT f<frame> <who> @<x>,<y>,<z> <- <piece tag> [<minx>,<miny>,<minz>]..[<maxx>,<maxy>,<maxz>]
    frame   = the world (story) frame the scene was staged at: round(world_time_s * fps)
    x,y,z   = the character's feet position in metres (the body centre is taken 0.9 m above it)
    [..]..[..] = the piece's world-space bounding box
  e.g.  HIT f412 farmer @1.20,0.00,-3.40 <- fence_07 [0.80,0.00,-3.60]..[1.90,1.10,-3.30]

--cam: the JSON written by cam_dump.cjs, one object per video frame:
  {"f": video frame, "sf": world frame, "pos": [x,y,z], "fw": [..], "rt": [..], "up": [..],
   "tv": tan(vertical fov / 2), "th": tan(horizontal fov / 2)}

Exit code: 0 = PASS (no run of hits as long as --min-run), 1 = FAIL.
"""
import argparse
import json
import re
import sys
from collections import defaultdict

PAT = re.compile(r"HIT f(-?\d+) (\S+) @(-?[\d.]+),(-?[\d.]+),(-?[\d.]+) <- (\S+) "
                 r"\[(-?[\d.]+),(-?[\d.]+),(-?[\d.]+)\]\.\.\[(-?[\d.]+),(-?[\d.]+),(-?[\d.]+)\]")


def main():
    ap = argparse.ArgumentParser(
        description="Group collision (HIT) warnings from a debug render log into runs, optionally only what the camera sees.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__ + """
examples:
  python hit_scan.py out/check_en.log
  python hit_scan.py out/check_en.log --cam out/cam.json --min-run 3
  python hit_scan.py out/check_en.log --cam out/cam.json --drop-local-space

requires: Python 3 only (no pip packages)""")
    ap.add_argument("log", help="render log containing HIT lines")
    ap.add_argument("--min-run", type=int, default=3, help="report only runs of at least this many frames (default 3)")
    ap.add_argument("--cam", help="camera dump from cam_dump.cjs: keep only hits seen by the lens")
    ap.add_argument("--drop-local-space", action="store_true",
                    help="drop boxes centred on x = 0 near the origin (pieces logged in a parent's local space "
                         "instead of world space: |x0+x1| < 0.1, z0 > -1.5, z1 < 8, |x0| < 9)")
    ap.add_argument("--max-rows", type=int, default=400, help="max runs to print (default 400)")
    a = ap.parse_args()

    bysf = defaultdict(list)
    if a.cam:
        with open(a.cam, encoding="utf-8") as fh:
            for c in json.load(fh):
                bysf[c["sf"]].append(c)

    def seen(sf, x, y, z):
        out = []
        for c in bysf.get(sf, []):
            d = [x - c["pos"][0], y + 0.9 - c["pos"][1], z - c["pos"][2]]
            zf = sum(p * q for p, q in zip(d, c["fw"]))
            if not 0.3 < zf < 16:
                continue
            sx = sum(p * q for p, q in zip(d, c["rt"])) / zf / c["th"]
            sy = sum(p * q for p, q in zip(d, c["up"])) / zf / c["tv"]
            if abs(sx) < 1.0 and abs(sy) < 1.05:
                out.append(c["f"])
        return out

    runs = defaultdict(set)
    kept = dropped = 0
    with open(a.log, encoding="utf8", errors="ignore") as fh:
        for line in fh:
            m = PAT.search(line)
            if not m:
                continue
            f, who = int(m[1]), m[2]
            x0, y0, z0, x1, y1, z1 = map(float, m.groups()[6:12])
            if a.drop_local_space and abs(x0 + x1) < 0.1 and -1.5 < z0 and z1 < 8 and abs(x0) < 9:
                dropped += 1
                continue
            fs = seen(f, float(m[3]), float(m[4]), float(m[5])) if a.cam else [f]
            if not fs:
                dropped += 1
                continue
            kept += 1
            runs[(who, m[6], f"[{x0:.1f},{y0:.1f},{z0:.1f}]..[{x1:.1f},{y1:.1f},{z1:.1f}]")].update(fs)
    print(f"kept {kept}, dropped {dropped} (" + ("local-space or " if a.drop_local_space else "") + "unseen)")

    rows = []
    for key, fs in runs.items():
        fs = sorted(fs)
        start = prev = fs[0]
        for f in fs[1:] + [None]:
            if f is not None and f - prev <= 2:
                prev = f
                continue
            if prev - start + 1 >= a.min_run:
                rows.append((key, start, prev))
            if f is not None:
                start = prev = f
    rows.sort(key=lambda r: r[1])
    by_who = defaultdict(int)
    for (who, _tag, _bb), _s, _e in rows:
        by_who[who] += 1
    print(f"{len(rows)} runs >= {a.min_run} f;", dict(sorted(by_who.items(), key=lambda kv: -kv[1])[:20]))
    for (who, tag, bb), s, e in rows[: a.max_rows]:
        print(f"f{s}-{e} {who} <- {tag} {bb}")
    if rows:
        print(f"FAIL {len(rows)} collision run(s) of {a.min_run}+ frames" + (" seen by the camera" if a.cam else ""))
        sys.exit(1)
    print("PASS no collision run" + (" seen by the camera" if a.cam else ""))


if __name__ == "__main__":
    main()
