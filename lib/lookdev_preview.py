# lookdev_preview.py - look-dev test scene for toonlib + lighting.
#   blender -b --factory-startup --python lib\lookdev_preview.py -- [dev|main] [medium,close,combo,lineart] [tag]
# Renders previews\lookdev_<shot><tag>.png at 960x540 / 16 samples.
import sys, os, math, time, importlib
LIB = os.path.dirname(os.path.abspath(__file__))
WD = os.path.dirname(LIB)
sys.path.insert(0, LIB)
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
which = argv[0] if len(argv) > 0 and argv[0] != "-" else "main"
shots = (argv[1] if len(argv) > 1 and argv[1] != "-" else "medium,close,combo").split(",")
tag = argv[2] if len(argv) > 2 and argv[2] != "-" else ""
if which == "dev":
    import toonlib_dev as T
    sys.modules["toonlib"] = T
else:
    import toonlib as T
import bpy
from mathutils import Vector
import lighting as L

OUT = os.path.join(WD, "previews")
os.makedirs(OUT, exist_ok=True)

def C(name, color, **kw):
    return T.toon("LD_" + name, color, **kw)

# ------------------------------------------------------------------ test set
def build_set():
    # grass with mowing stripes + painterly noise
    def grass_base(nt):
        g, sep = T.pos_sep(nt)
        stripe = T._m(nt, "GREATER_THAN", T._m(nt, "FRACT", T._m(nt, "DIVIDE", sep.outputs[1], 8.0)), 0.5)
        n = T.noise(nt, 0.35, g.outputs["Position"], detail=4.0)
        f = T._m(nt, "ADD", T._m(nt, "MULTIPLY", stripe, 0.18), T._m(nt, "MULTIPLY", n.outputs["Fac"], 0.5))
        return T.ramp3(nt, f, [(0.15, "#4fa636"), (0.55, "#5cb83e"), (0.85, "#79c94f")])
    grass = T.toon("LD_Grass", "#5cb83e", base=grass_base, paint=True, paint_amt=0.03, paint_scale=0.6)
    T.prim("grid", "LD_Ground", grass, loc=(0, 20, 0), size=(120, 120, 1), xs=60, ys=60)
    # field line + track
    line = C("Line", "#f3efe2")
    T.prim("cube", "LD_FieldLine", line, loc=(2.8, 6, 0.004), size=(0.06, 30, 0.004), rot=(0, 0, math.radians(-25)))
    track = C("Track", "#b8452f", paint=True)
    T.prim("cube", "LD_Track", track, loc=(0, 8.0, 0.01), size=(80, 1.6, 0.01))
    # stands: blue seats with noisy crowd dots
    def stands_base(nt):
        g, sep = T.pos_sep(nt)
        v = nt.nodes.new("ShaderNodeTexVoronoi")
        v.inputs["Scale"].default_value = 28.0
        nt.links.new(g.outputs["Position"], v.inputs["Vector"])
        crowd = T.ramp3(nt, v.outputs["Color"] if "Color" in v.outputs else v.outputs[1],
                        [(0.0, "#e85a4a"), (0.33, "#f2d65c"), (0.66, "#ffffff")])
        n = T.noise(nt, 3.0, g.outputs["Position"])
        mx = T.mix_rgba(nt)
        nt.links.new(T._m(nt, "GREATER_THAN", n.outputs["Fac"], 0.47), mx.inputs[0])
        mx.inputs[6].default_value = T.lin("#2d4fae")
        nt.links.new(crowd, mx.inputs[7])
        return mx.outputs[2]
    stands = T.toon("LD_Stands", "#2d4fae", base=stands_base, paint=True)
    T.prim("cube", "LD_Stands", stands, loc=(8, 18, 4.5), size=(30, 4, 5), rot=(math.radians(-30), 0, 0))
    roof = C("StandsRoof", "#e6e1d6", paint=True)
    T.prim("cube", "LD_StandsWall", roof, loc=(8, 14.6, 0.8), size=(30, 0.3, 0.8))
    brick = C("Brick", "#a8473a", paint=True)
    T.prim("cube", "LD_Building", brick, loc=(-28, 50, 9), size=(18, 6, 9))
    roofm = C("Roof", "#5d6273", paint=True)
    T.prim("cube", "LD_BuildingRoof", roofm, loc=(-28, 50, 19), size=(18.5, 6.5, 1.2))
    tree = C("Tree", "#4f9a3e", paint=True, threshold=0.45)
    for i, (x, y, s) in enumerate(((-12, 40, 4), (-6, 44, 5), (-40, 42, 5), (-19, 38, 3.5))):
        T.prim("sphere", "LD_Tree%d" % i, tree, loc=(x, y, s * 1.3), size=(s, s, s * 0.9))
    mount = C("Mount", "#6fae9a", paint=True)
    T.prim("cone", "LD_Mountain", mount, loc=(-8, 160, 25), size=(1, 1, 25), r1=60, r2=2, seg=7)

def build_pip(x=0.7, y=0.0, rotz=math.radians(-20)):
    """round-head test figure (NOT the final hero design)"""
    root = bpy.data.objects.new("LD_PipRoot", None)
    bpy.context.scene.collection.objects.link(root)
    root.location = (x, y, 0)
    root.rotation_euler = (0, 0, rotz)
    skin = C("PipSkin", "#dcd8ee", rim=True, hi=True)
    tank = C("PipTank", "#16a998", rim=True)
    shorts = C("PipShorts", "#26336a", rim=True)
    shoe = C("PipShoe", "#f08a2c", rim=True, hi=True)
    band = C("PipBand", "#d6402f", rim=True)
    black = T.flat("LD_Black", "#15132a")
    white = T.flat("LD_White", "#ffffff")
    o = 0.012
    T.prim("sphere", "LD_PipHead", skin, loc=(0, 0, 1.42), size=(0.3, 0.3, 0.3), outline=o, parent=root, seg=64, rings=32)
    T.prim("torus", "LD_PipBand", band, loc=(0, 0, 1.55), size=(1, 1, 1), rot=(math.radians(-8), 0, 0),
           outline=o * 0.7, parent=root, R=0.268, r=0.035)
    for s in (-1, 1):
        T.prim("sphere", "LD_PipEye%d" % s, black, loc=(0.085 * s, -0.272, 1.45), size=(0.035, 0.03, 0.06), parent=root)
        T.prim("sphere", "LD_PipCatch%d" % s, white, loc=(0.085 * s - 0.012, -0.301, 1.475), size=(0.011, 0.006, 0.013), parent=root)
        T.limb("LD_PipBrow%d" % s, (0.035 * s, -0.27, 1.555 - 0.0), (0.14 * s, -0.245, 1.565 + 0.03 * 0), 0.017, black,
               outline=0.0, parent=root)
    T.limb("LD_PipMouth", (-0.03, -0.295, 1.33), (0.03, -0.295, 1.33), 0.008, black, outline=0.0, parent=root)
    T.limb("LD_PipNeck", (0, 0, 1.0), (0, 0, 1.18), 0.055, skin, outline=o, parent=root)
    T.prim("cyl", "LD_PipTorso", tank, loc=(0, 0, 0.82), size=(0.17, 0.11, 0.22), outline=o, parent=root, subsurf=2)
    T.prim("cyl", "LD_PipHips", shorts, loc=(0, 0, 0.55), size=(0.16, 0.1, 0.1), outline=o, parent=root, subsurf=2)
    for s in (-1, 1):
        T.limb("LD_PipArmU%d" % s, (0.2 * s, 0, 1.0), (0.25 * s, 0.02, 0.72), 0.045, skin, r2=0.038, outline=o, parent=root)
        T.limb("LD_PipArmL%d" % s, (0.25 * s, 0.02, 0.72), (0.27 * s, -0.03, 0.48), 0.038, skin, r2=0.03, outline=o, parent=root)
        T.prim("sphere", "LD_PipHand%d" % s, skin, loc=(0.275 * s, -0.035, 0.43), size=(0.045, 0.04, 0.06), outline=o, parent=root)
        T.limb("LD_PipLeg%d" % s, (0.08 * s, 0, 0.5), (0.085 * s, 0, 0.08), 0.05, skin, r2=0.04, outline=o, parent=root)
        T.prim("sphere", "LD_PipShoe%d" % s, shoe, loc=(0.085 * s, -0.04, 0.05), size=(0.06, 0.11, 0.05), outline=o, parent=root)
    return root

def build_brick(x=-1.1, y=0.3, rotz=math.radians(25)):
    """blocky strongman test figure (NOT the final rival)"""
    root = bpy.data.objects.new("LD_BrickRoot", None)
    bpy.context.scene.collection.objects.link(root)
    root.location = (x, y, 0)
    root.rotation_euler = (0, 0, rotz)
    skin = C("BrickSkin", "#c98858", rim=True, rim_amt=0.65)
    sing = C("BrickSinglet", "#d6402f", rim=True, rim_amt=0.65)
    belt = C("BrickBelt", "#3a2a26", rim=True, rim_amt=0.65)
    hair = C("BrickHair", "#1d1a22", rim=True, rim_amt=0.65)
    o = 0.016
    T.prim("cube", "LD_BrickHead", skin, loc=(0, 0, 2.05), size=(0.15, 0.17, 0.2), outline=o, parent=root, subsurf=2)
    T.prim("cube", "LD_BrickHair", hair, loc=(0, 0.01, 2.24), size=(0.155, 0.175, 0.06), outline=o, parent=root, subsurf=1)
    T.limb("LD_BrickNeck", (0, 0, 1.75), (0, 0, 1.92), 0.12, skin, outline=o, parent=root)
    T.prim("cube", "LD_BrickChest", skin, loc=(0, 0, 1.5), size=(0.42, 0.24, 0.3), outline=o, parent=root, subsurf=2)
    T.prim("cube", "LD_BrickSinglet", sing, loc=(0, 0, 1.2), size=(0.36, 0.22, 0.32), outline=o, parent=root, subsurf=2)
    T.prim("cyl", "LD_BrickBelt", belt, loc=(0, 0, 0.92), size=(0.35, 0.23, 0.07), outline=o, parent=root, subsurf=1)
    T.prim("cube", "LD_BrickLegs", sing, loc=(0, 0, 0.62), size=(0.33, 0.2, 0.25), outline=o, parent=root, subsurf=2)
    for s in (-1, 1):
        T.limb("LD_BrickArmU%d" % s, (0.5 * s, 0, 1.62), (0.55 * s, -0.25, 1.3), 0.12, skin, r2=0.1, outline=o, parent=root)
        T.limb("LD_BrickArmL%d" % s, (0.55 * s, -0.25, 1.3), (0.3 * s, -0.55, 1.28), 0.095, skin, r2=0.075, outline=o, parent=root)
        T.limb("LD_BrickLeg%d" % s, (0.17 * s, 0, 0.45), (0.2 * s, 0, 0.05), 0.12, skin, r2=0.09, outline=o, parent=root)
    return root

def build_barbell(loc=(-1.0, -0.25, 1.28), length=2.6):
    metal = C("Metal", "#c3c6d4", hi=True, rim=True, rim_amt=0.7)
    plate = C("Plate", "#3b3d52", hi=True, rim=True, rim_amt=0.7)
    x, y, z = loc
    T.prim("cyl", "LD_Bar", metal, loc=loc, size=(0.02, 0.02, length / 2), rot=(0, math.radians(90), 0), outline=0.006)
    for s in (-1, 1):
        for i in range(3):
            T.prim("cyl", "LD_Plate%d_%d" % (s, i), plate, loc=(x + s * (length / 2 - 0.15 - i * 0.07), y, z),
                   size=(0.32 - i * 0.03, 0.32 - i * 0.03, 0.03), rot=(0, math.radians(90), 0), outline=0.01, seg=48)

def cam(name, loc, target, lens, fstop=None, focus=None):
    c = T.preview_camera(loc, target, lens)
    c.name = name
    if fstop:
        c.data.dof.use_dof = True
        c.data.dof.aperture_fstop = fstop
        c.data.dof.focus_distance = focus if focus else (Vector(target) - Vector(loc)).length
    return c

def render(path):
    t0 = time.time()
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("RENDERED", path, "%.1fs" % (time.time() - t0))

def test_scene(shot):
    T.reset_scene()
    sc = bpy.context.scene
    sc.frame_start = sc.frame_end = 1
    build_set()
    pip = build_pip()
    build_brick()
    build_barbell()
    L.setup_lighting(sc)
    L.render_settings(sc, "preview")
    for kv in os.environ.get("LD_VAR", "").split(";"):   # experiment overrides: "light.attr=val;eevee.attr=val"
        if "=" in kv:
            k, v = kv.split("=")
            tgt, attr = k.split(".")
            obj = {"light": bpy.data.lights.get("Light_Sun"), "eevee": sc.eevee}[tgt]
            cur = getattr(obj, attr)
            setattr(obj, attr, type(cur)(eval(v)) if not isinstance(cur, str) else v)
            print("LD_VAR", k, getattr(obj, attr))
    if shot == "medium":   # like ref 05: two characters, stands behind, sun glow top
        c = cam("LD_CamMed", (0.2, -5.6, 1.45), (-0.2, 0, 1.25), 32, fstop=4.0)
    else:                  # like ref 07: face close-up, 85 mm, shallow DOF
        c = cam("LD_CamClose", (0.62, -2.9, 1.43), (0.72, 0, 1.40), 85, fstop=2.0, focus=2.62)
    if "lineart" in shots:
        coll = bpy.data.collections.new("LD_Chars")
        sc.collection.children.link(coll)
        for o in list(sc.objects):
            if o.name.startswith(("LD_Pip", "LD_Brick")) and o.type == "MESH":
                coll.objects.link(o)
        T.add_lineart(coll, thickness=0.003)
    L.setup_compositor(sc, c)
    sc.frame_set(1)
    hd = bpy.data.objects.get("LD_PipHead")
    if hd:
        fc = hd.animation_data.drivers[0] if hd.animation_data and hd.animation_data.drivers else None
        print("OUTLINE_DBG thickness=%.5f base=%s simple=%s valid=%s expr=%s" % (
            hd.modifiers["Outline"].thickness, hd.get("outline_base"),
            fc.driver.is_simple_expression if fc else None, fc.driver.is_valid if fc else None,
            fc.driver.expression if fc else None))
    render(os.path.join(OUT, "lookdev_%s%s.png" % (shot, tag)))

def combo_scene(shot="combo"):
    """combined test with the other agents' modules, if they import cleanly"""
    mods = {}
    for m in ("hero", "rival", "props", "stadium", "sky"):
        if not os.path.exists(os.path.join(LIB, m + ".py")):
            continue
        try:
            mods[m] = importlib.import_module(m)
        except Exception as ex:
            print("COMBO skip", m, ex)
    print("COMBO modules:", list(mods))
    if not mods:
        return
    T.reset_scene()
    sc = bpy.context.scene
    sc.frame_start = sc.frame_end = 1
    if os.environ.get("LD_SOFT"):
        T.SOFT_GRAD = float(os.environ["LD_SOFT"])
    built = []
    calls = {
        "sky": lambda m: m.build_sky(),
        "stadium": lambda m: m.build_stadium(),
        "hero": lambda m: m.build_hero(location=(0.7, 0.0, 0.0), rotation_z=math.radians(-20)),
        "rival": lambda m: m.build_rival(location=(-1.2, 0.3, 0.0), rotation_z=math.radians(25)),
        "props": lambda m: m.build_barbell(location=(-3.2, -0.6, 0.23), rotation=(0, 0, math.radians(10))),
    }
    for m in ("sky", "stadium", "hero", "rival", "props"):
        if m not in mods:
            continue
        try:
            t0 = time.time(); calls[m](mods[m]); built.append(m)
            print("COMBO built", m, "%.1fs" % (time.time() - t0))
        except Exception as ex:
            import traceback; traceback.print_exc()
            print("COMBO build fail", m, ex)
    if "stadium" not in built:
        build_set()
    L.setup_lighting(sc)
    L.render_settings(sc, "preview")
    if shot == "combo":
        c = cam("LD_CamCombo", (0.1, -6.2, 1.55), (-0.25, 0, 1.35), 30, fstop=5.6)
    else:
        hd = bpy.data.objects.get("Hero_Head")
        tgt = hd.matrix_world.translation.copy() if hd else Vector((0.7, 0, 1.42))
        print("COMBO head at", tgt)
        c = cam("LD_CamComboClose", tgt + Vector((-0.25, -2.9, 0.02)), tgt, 85, fstop=2.0)
    sun = bpy.data.objects.get("Sky_Sun")
    grade = os.environ.get("LD_GRADE", "default")
    kw = {"premium": getattr(L, "PREMIUM", {}), "v5": dict(haze=0.14, haze_start=25.0, haze_end=230.0, glow=0.32,
          rays=0.9, bloom=0.18, bloom_threshold=1.0, saturation=1.22, lift=0.015, warm=0.3, vignette=0.15,
          contrast=9.0, outline_strength=0.72)}.get(grade, {})
    L.setup_compositor(sc, c, sun_object=sun, **kw)
    lines = os.environ.get("LD_LINES", "")
    if lines in ("hull", "freestyle"):
        print("character_lines", lines, T.character_lines(("Hero", "Rival"), px_medium=4.5, camera=c, method=lines))
    render(os.path.join(OUT, "lookdev_%s%s.png" % (shot, tag)))

for s in shots:
    if s in ("medium", "close"):
        test_scene(s)
    elif s in ("combo", "comboclose"):
        combo_scene(s)
print("LOOKDEV_DONE")
