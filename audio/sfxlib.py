"""Find and load sound effects from YOUR OWN CC0 sound library.

The kit ships no sounds. Use your own CC0 sounds, e.g. from freesound.org filtered by CC0, or Kenney/OpenGameArt CC0
packs. Put them in one folder with one subfolder per category, then build the index once:

    my_sfx/
      impact/      wood_hit_heavy_01.wav  metal_clang.ogg ...
      whoosh/      swish_fast.wav ...
      footsteps/   step_dirt_01.wav ...

    python sfxlib.py build-index my_sfx          -> writes my_sfx/index.json

index.json is a list of entries {"id", "cat", "file", "dur", "tags"}:
    id   = "<category>__<file name>" (unique), cat = first subfolder, file = path relative to the library root,
    dur  = seconds, tags = words from the subfolders and the file name.

The library root is given with --lib or the SFX_LIB environment variable.

Use from Python (e.g. in your own mixing script):
    import sfxlib
    lib = sfxlib.Library("my_sfx")               # or sfxlib.default() to use $SFX_LIB
    lib.find("wood hit heavy")                   # entries whose category + id + tags contain every word
    x = lib.load("impact__wood_hit_heavy_01")    # float64 mono at 48 kHz, peak -1 dBFS
    x = lib.pick("whoosh", seed=3)               # one matching sound, seeded (a re-run gives the same one)
    x = sfxlib.vary(x, rate=0.94, gain_db=-3)    # pitch/speed variant so repeats never sound identical
"""
import argparse
import json
import os
import re
import sys

import numpy as np
from scipy.signal import resample_poly

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from loudness import SR, audio_duration, read_audio  # noqa: E402

AUDIO_EXT = (".wav", ".wave", ".ogg", ".flac", ".mp3", ".m4a", ".aif", ".aiff", ".opus")


class Library:
    def __init__(self, root):
        self.root = os.path.abspath(root)
        idx = os.path.join(self.root, "index.json")
        if not os.path.isfile(idx):
            raise SystemExit(f"no index.json in {self.root}: run  python sfxlib.py build-index {root}")
        with open(idx, encoding="utf-8") as fh:
            self.index = json.load(fh)
        self.by_id = {e["id"]: e for e in self.index}

    def find(self, query="", cat=None, max_dur=None):
        words = query.lower().split()
        out = []
        for e in self.index:
            if cat and e["cat"] != cat:
                continue
            if max_dur and e["dur"] > max_dur:
                continue
            hay = " ".join([e["cat"], e["id"], *e.get("tags", [])]).lower()
            if all(w in hay for w in words):
                out.append(e)
        return out

    def load(self, entry_or_id, sr=SR):
        """mono float64 at sr, peak normalised to -1 dBFS"""
        e = self.by_id[entry_or_id] if isinstance(entry_or_id, str) else entry_or_id
        x, _ = read_audio(os.path.join(self.root, e["file"]), sr)
        x = x.mean(axis=0)
        pk = np.abs(x).max()
        return x * (10 ** (-1 / 20) / pk) if pk > 0 else x

    def pick(self, query="", seed=0, cat=None, max_dur=None, sr=SR):
        found = self.find(query, cat, max_dur)
        if not found:
            raise KeyError(f"no sound matches '{query}' (cat={cat}) in {self.root}")
        return self.load(found[np.random.default_rng(seed).integers(len(found))], sr)

    def get(self, id_or_query, seed=0, sr=SR):
        """an exact id if it exists, otherwise a seeded pick among the matches of the words"""
        if id_or_query in self.by_id:
            return self.load(id_or_query, sr)
        return self.pick(id_or_query, seed=seed, sr=sr)


def vary(x, rate=1.0, gain_db=0.0):
    """rate < 1 = lower and longer (a bigger object), > 1 = higher and shorter; done by resampling"""
    if rate != 1.0:
        n = 1000
        x = resample_poly(x, n, int(round(n * rate)), axis=-1)
    return x * 10 ** (gain_db / 20)


_DEFAULT = None


def default():
    """the library at $SFX_LIB"""
    global _DEFAULT
    if _DEFAULT is None:
        root = os.environ.get("SFX_LIB")
        if not root:
            raise SystemExit("set the SFX_LIB environment variable to your sound library folder (or pass --lib)")
        _DEFAULT = Library(root)
    return _DEFAULT


def _words(s):
    return [w for w in re.split(r"[^a-z]+", s.lower()) if len(w) > 1]


def _slug(s):
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_") or "x"


def build_index(root, out=None):
    root = os.path.abspath(root)
    entries, seen, skipped = [], set(), 0
    for dirpath, dirnames, files in os.walk(root):
        dirnames.sort()
        rel_dir = os.path.relpath(dirpath, root)
        parts = [] if rel_dir == "." else rel_dir.replace("\\", "/").split("/")
        cat = parts[0] if parts else "misc"
        for name in sorted(files):
            stem, ext = os.path.splitext(name)
            if ext.lower() not in AUDIO_EXT:
                continue
            path = os.path.join(dirpath, name)
            try:
                dur = audio_duration(path)
            except (SystemExit, Exception) as err:  # unreadable file: report and go on
                print(f"skip {os.path.relpath(path, root)}: {err}")
                skipped += 1
                continue
            base = f"{_slug(cat)}__{_slug(stem)}"
            uid, k = base, 2
            while uid in seen:
                uid, k = f"{base}_{k}", k + 1
            seen.add(uid)
            tags = sorted(set(sum((_words(p) for p in parts[1:]), []) + _words(stem)))
            entries.append({"id": uid, "cat": cat, "file": os.path.relpath(path, root).replace("\\", "/"),
                            "dur": round(dur, 3), "tags": tags})
    out = out or os.path.join(root, "index.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(entries, fh, indent=1, ensure_ascii=False)
    cats = {}
    for e in entries:
        cats[e["cat"]] = cats.get(e["cat"], 0) + 1
    print(f"indexed {len(entries)} sounds in {len(cats)} categories ({skipped} skipped) -> {out}")
    for c, n in sorted(cats.items()):
        print(f"  {c:20s} {n}")


def main():
    ap = argparse.ArgumentParser(
        description="Sound-effect library helper: build an index of your own CC0 sounds and search it.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""No sounds are included in the kit: use your own CC0 sounds, e.g. from freesound.org filtered by CC0,
or Kenney/OpenGameArt CC0 packs. One subfolder per category (impact/, whoosh/, footsteps/, ...).

examples:
  python sfxlib.py build-index my_sfx
  python sfxlib.py find wood hit --lib my_sfx
  SFX_LIB=my_sfx python sfxlib.py find whoosh --max-dur 0.6

required pip packages: numpy scipy   (optional: soundfile, to read ogg/flac/mp3 without ffmpeg)""")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build-index", help="scan a folder (subfolders = categories) and write index.json")
    b.add_argument("folder", help="root folder of your sound library")
    b.add_argument("--out", help="where to write the index (default: <folder>/index.json)")
    f = sub.add_parser("find", help="list sounds whose category + id + tags contain every word")
    f.add_argument("words", nargs="*", help="search words (all must match)")
    f.add_argument("--lib", help="library root (default: $SFX_LIB)")
    f.add_argument("--cat", help="only this category")
    f.add_argument("--max-dur", type=float, help="only sounds shorter than this (seconds)")
    f.add_argument("--limit", type=int, default=60, help="max rows to print (default 60)")
    a = ap.parse_args()
    if a.cmd == "build-index":
        build_index(a.folder, a.out)
    else:
        lib = Library(a.lib) if a.lib else default()
        rows = lib.find(" ".join(a.words), a.cat, a.max_dur)
        for e in rows[: a.limit]:
            print(f"{e['cat']:18s} {e['dur']:6.2f}s  {e['id']}")
        print(f"{len(rows)} match(es)")


if __name__ == "__main__":
    main()
