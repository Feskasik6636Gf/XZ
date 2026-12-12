# toonlib_smoke.py - API smoke test for toonlib (frozen signatures). Run before replacing toonlib.py.
#   blender -b --factory-startup --python lib\toonlib_smoke.py -- [dev|main]
import sys, os, math, tempfile
LIB = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, LIB)
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if argv and argv[0] == "dev":
    import toonlib_dev as T
    sys.modules["toonlib"] = T
else:
    import toonlib as T
import bpy
T.reset_scene()
sun = T.preview_rig()
sun = T.preview_rig("#3f78d8", "#a9d6f5", 4.5)
m1 = T.toon("S_A")
m2 = T.toon("S_B", "#dcd8ee", None, T.SHADE, 0.5, True, 0.55, True)
m3 = T.toon("S_C", "#d6402f", shade=T.lin("#a39ed2"), rim=True, hi=True)
def base(nt):
    g, sep = T.pos_sep(nt)
    n = T.noise(nt, 2.0, g.outputs["Position"])
    f = T.math_node(nt, "MULTIPLY", n.outputs["Fac"], 0.5)
    mx = T.mix_rgba(nt, "MIX", 0.5)
    mx.inputs[6].default_value = T.lin("#5cb83e")
    return T.ramp3(nt, f.outputs[0], [(0.0, "#3f9a30"), (0.5, "#5cb83e"), (1.0, "#8fd45e")])
m4 = T.toon("S_D", "#5cb83e", base=base, paint=True)
fl = T.flat("S_F", "#15132a", 1.0)
ol = T.outline_mat("#1a1830"); ol2 = T.outline_mat()
assert T.ink_for(m2) is T.ink_for(m2) and T.ink_for(fl) is T.OUTLINE
print("ink", T.ink_hex("#dcd8ee"))
objs = [T.prim("sphere", "S_Sph", m2, loc=(0, 0, 1), size=(0.3, 0.3, 0.3), outline=0.012),
        T.prim("cube", "S_Cube", m3, loc=(1, 0, 0.5), size=(0.3, 0.3, 0.3), outline=0.01, subsurf=2),
        T.prim("cube", "S_Box", m3, loc=(2, 0, 0.5), outline=0.01),
        T.prim("cyl", "S_Cyl", m3, loc=(-1, 0, 0.5), size=(0.2, 0.2, 0.5), outline=0.01, seg=24),
        T.prim("cone", "S_Cone", m3, loc=(-2, 0, 0.5), r1=0.3, r2=0.1, outline=0.01),
        T.prim("torus", "S_Tor", m3, loc=(0, 1, 0.5), R=0.3, r=0.05, outline=0.005),
        T.prim("grid", "S_Grid", m4, size=(10, 10, 1), xs=8, ys=8),
        T.limb("S_Limb", (0, 0, 0), (0, 0, 1), 0.05, m2, r2=0.04),
        T.limb("S_Limb2", (0, 0, 0), (0, 0.3, 1), 0.05, m2, outline=0.0, subsurf=1)]
T.text("S_Txt", "500 KG", fl, (0, -1, 1), (math.pi / 2, 0, 0), 0.2)
import bmesh
me = bpy.data.meshes.new("S_M"); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bm.to_mesh(me); bm.free()
ob = bpy.data.objects.new("S_M", me); bpy.context.scene.collection.objects.link(ob)
T.finish(ob, "S_Fin", m2, (0, -2, 0.5), (0, 0, 0), 0.01, True, 1, objs[0], shadow=False)
cam = T.preview_camera((0, -6, 1.5), (0, 0, 0.8), 35)
if hasattr(T, "screen_space_outlines"):
    print("drivers", T.screen_space_outlines(cam))
if hasattr(T, "add_lineart"):
    coll = bpy.data.collections.new("S_Coll"); bpy.context.scene.collection.children.link(coll)
    print("lineart", T.add_lineart(coll))
p = os.path.join(tempfile.gettempdir(), "toonlib_smoke.png")
T.render_still(p, res=(320, 180), samples=4)
print("SMOKE_OK", os.path.exists(p))
