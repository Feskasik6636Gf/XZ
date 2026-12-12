# sky_preview.py - preview renders for sky.py
# blender -b --factory-startup --python lib\sky_preview.py [-- a b c]
import bpy, sys, os, time
LIB = os.path.dirname(os.path.abspath(__file__))
WD = os.path.dirname(LIB)
sys.path.insert(0, LIB)
import toonlib as T
import sky

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
shots = [a for a in argv if a in ("a", "b", "c")] or ["a", "b", "c"]

T.reset_scene()
T.preview_rig()
sky.setup_world_sky()
# simple green ground plane around the origin (stand-in for the stadium module)
g = T.prim("grid", "Prev_Ground", T.toon("Prev_GroundMat", "#5cb83e"), loc=(0, 0, 0), size=(60, 30, 1),
           xs=4, ys=4)
g.location = (0, -2, 0)
t0 = time.time()
res = sky.build_sky(detail=1.0)
print("SKY BUILD %.1fs, objects=%d" % (time.time() - t0, len([o for o in bpy.data.objects if o.name.startswith("Sky_")])))

CAMS = {
    "a": ((6, -6, 1.6), (-12, 40, 6), 30),
    "b": ((0, -4, 1.2), (-3, 40, 12), 24),
    "c": ((-27, 9, 2.2), (-43, 36, 6.5), 50),
}
os.makedirs(os.path.join(WD, "previews"), exist_ok=True)
for s in shots:
    loc, tgt, lens = CAMS[s]
    cam = T.preview_camera(loc, tgt, lens)
    cam.data.clip_end = 3000
    t1 = time.time()
    T.render_still(os.path.join(WD, "previews", "sky_%s.png" % s))
    print("RENDER %s %.1fs" % (s, time.time() - t1))
