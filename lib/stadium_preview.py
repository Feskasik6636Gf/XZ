# stadium_preview.py - headless preview of lib/stadium.py
# blender -b --factory-startup --python lib\stadium_preview.py [-- a b c]
import bpy, sys, os, time, math
LIB = os.path.dirname(os.path.abspath(__file__))
WD = os.path.dirname(LIB)
sys.path.insert(0, LIB)
import toonlib as T
import stadium as S

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
which = [a for a in argv if a in ("a", "b", "c")] or ["a", "b", "c"]

T.reset_scene()
T.preview_rig()
t0 = time.time()
parts = S.build_stadium(detail=1.0)
S.set_scoreboard("21 DAYS")
print("STADIUM BUILD %.1fs" % (time.time() - t0))

# hero-sized stand-in capsule at origin
skin = T.toon("Prev_Capsule", "#dcd8ee", rim=True, hi=True)
T.prim("cyl", "Prev_Body", skin, loc=(0, 0, 0.62), size=(0.2, 0.16, 0.5), outline=0.012)
T.prim("sphere", "Prev_Head", skin, loc=(0, 0, 1.42), size=(0.3, 0.3, 0.3), outline=0.014)
T.prim("cyl", "Prev_LegL", skin, loc=(-0.09, 0, 0.12), size=(0.07, 0.07, 0.12), outline=0.01)
T.prim("cyl", "Prev_LegR", skin, loc=(0.09, 0, 0.12), size=(0.07, 0.07, 0.12), outline=0.01)

out = os.path.join(WD, "previews")
os.makedirs(out, exist_ok=True)
shots = {
    "a": dict(loc=(0.5, -5, 1.4), tgt=(0, 10, 2.5), lens=35, name="stadium_a_medium.png"),
    "b": dict(loc=(-6, -12, 2.5), tgt=(5, 10, 3.0), lens=24, name="stadium_b_wide.png"),
    "c": dict(loc=(0.7, -2.5, 0.34), tgt=(-0.05, 0.8, 0.3), lens=50, name="stadium_c_grass.png", dof=(1.4, 2.8)),
}
for k in which:
    s = shots[k]
    cam = T.preview_camera(s["loc"], s["tgt"], s["lens"])
    if s.get("dof"):
        cam.data.dof.use_dof = True
        cam.data.dof.focus_distance = s["dof"][0]
        cam.data.dof.aperture_fstop = s["dof"][1]
    t1 = time.time()
    T.render_still(os.path.join(out, s["name"]))
    print("RENDER %s %.1fs" % (k, time.time() - t1))
