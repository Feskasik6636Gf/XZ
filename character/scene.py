"""Builds the toon strongman in Blender from build/parts.npz and renders views.

blender -b --python scene.py -- --views front,three_q --out renders --res 1080
"""
import os
import sys
import math
import argparse
import numpy as np
import bpy
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--views", default="all")
ap.add_argument("--out", default=os.path.join(HERE, "renders"))
ap.add_argument("--res", type=int, default=1080)
ap.add_argument("--save-blend", default="")
args = ap.parse_args(argv)


def hexc(h, a=1.0):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    # sRGB -> linear
    c = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return (*c, a)


PAL = {
    "skin": ("#e0a983", "#b8775a"),
    "skin_face": ("#d99f78", "#a8644c"),
    "tank": ("#2c52a0", "#1b2f7a"),
    "shorts": ("#2b4a95", "#1a2c72"),
    "white": ("#f3ece2", "#c9bdb6"),
    "chalk": ("#ede2d6", "#cbb8aa"),
    "chalk_light": ("#eec3a6", "#c49078"),
    "belt": ("#5a3a28", "#432a1e"),
    "buckle": ("#e4e6ea", "#9a9ca6"),
    "hair": ("#a8381f", "#7a2618"),
    "beard": ("#8a3222", "#5a1a18"),
    "beard_top": ("#a8432c", "#73281f"),
    "brow": ("#a6402b", "#7a2a22"),
    "tape": ("#e2b437", "#a77a22"),
    "tape_line": ("#8a5f17", "#5e3f10"),
    "belt_stitch": ("#8a5a44", "#5c3a2d"),
    "sole": ("#5b5c66", "#3a3a44"),
    "eye": ("#f4efe9", "#cfc6c4"),
    "iris": ("#5a6b78", "#3d4a55"),
    "pupil": ("#141216", "#141216"),
    "mouth": ("#3a0e18", "#2a0912"),
    "teeth": ("#fbf2e4", "#d8cbc0"),
    "tongue": ("#b4485a", "#8a3245"),
    "stripe_blue": ("#2c52a0", "#1b2f7a"),
}
LINE = "#1d1115"
DETAIL = "#3a1a14"

# ------------------------------------------------------------------ reset
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ------------------------------------------------------------------ materials
def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    return m, nt


def light_factor(nt, threshold=0.10):
    diff = nt.nodes.new("ShaderNodeBsdfDiffuse")
    diff.inputs["Color"].default_value = (1, 1, 1, 1)
    s2r = nt.nodes.new("ShaderNodeShaderToRGB")
    nt.links.new(diff.outputs[0], s2r.inputs[0])
    bw = nt.nodes.new("ShaderNodeRGBToBW")
    nt.links.new(s2r.outputs["Color"], bw.inputs[0])
    gt = nt.nodes.new("ShaderNodeMath")
    gt.operation = "GREATER_THAN"
    gt.inputs[1].default_value = threshold
    nt.links.new(bw.outputs[0], gt.inputs[0])
    return gt.outputs[0]


def rgb(nt, h):
    n = nt.nodes.new("ShaderNodeRGB")
    n.outputs[0].default_value = hexc(h)
    return n.outputs[0]


def mix(nt, fac, a, b):
    """fac 0 -> a, 1 -> b"""
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type = "RGBA"
    if isinstance(fac, float):
        n.inputs["Factor"].default_value = fac
    else:
        nt.links.new(fac, n.inputs["Factor"])
    nt.links.new(a, n.inputs[6])
    nt.links.new(b, n.inputs[7])
    return n.outputs[2]


def attr(nt, name):
    n = nt.nodes.new("ShaderNodeAttribute")
    n.attribute_type = "GEOMETRY"
    n.attribute_name = name
    return n.outputs["Fac"]


def mnode(nt, op, a, b=None):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def finish(nt, color):
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(color, em.inputs["Color"])
    em.inputs["Strength"].default_value = 1.0
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(em.outputs[0], out.inputs["Surface"])


def toon(name, key, threshold=0.10):
    m, nt = new_mat(name)
    lit, sh = PAL[key]
    f = light_factor(nt, threshold)
    finish(nt, mix(nt, f, rgb(nt, sh), rgb(nt, lit)))
    return m


def layered(name, base, layers, threshold=0.10, lines=()):
    """layers: list of (mask_socket_builder(nt) -> socket 0/1, palette key)"""
    m, nt = new_mat(name)
    lit = rgb(nt, PAL[base][0]); sh = rgb(nt, PAL[base][1])
    for build, key in layers:
        k = build(nt)
        lit = mix(nt, k, lit, rgb(nt, PAL[key][0]))
        sh = mix(nt, k, sh, rgb(nt, PAL[key][1]))
    f = light_factor(nt, threshold)
    col = mix(nt, f, sh, lit)
    for build in lines:
        col = mix(nt, build(nt), col, rgb(nt, LINE))
    finish(nt, col)
    return m


def outline_mat():
    m, nt = new_mat("Outline")
    finish(nt, rgb(nt, LINE))
    m.use_backface_culling = True
    return m


OUTLINE = outline_mat()

# masks for body
def gt(name, v):
    return lambda nt: mnode(nt, "GREATER_THAN", attr(nt, name), v)


def band(name, w):
    return lambda nt: mnode(nt, "LESS_THAN", mnode(nt, "ABSOLUTE", attr(nt, name)), w)


def both(a, b):
    return lambda nt: mnode(nt, "MULTIPLY", a(nt), b(nt))


MAT = {}
MAT["body"] = layered("Body", "skin", [
    (gt("chalk", 0.0), "chalk_light"),
    (gt("chalk", 0.2), "chalk"),
    (gt("sock", 0.0), "white"),
    (gt("tank", 0.0), "tank"),
    (both(gt("tank", 0.0), gt("stripe", 0.5)), "white"),
], lines=[both(band("tank", 0.0022), gt("tank", -0.03))])
MAT["head"] = toon("Head", "skin_face")
MAT["beard"] = layered("Beard", "beard", [(lambda nt: mnode(nt, "LESS_THAN", attr(nt, "btop"), 0.011), "beard_top")], threshold=0.3)
MAT["hair"] = toon("Hair", "hair", 0.35)
MAT["shorts"] = layered("Shorts", "shorts", [
    (lambda nt: mnode(nt, "LESS_THAN", attr(nt, "hem"), 0.009), "white"),
    (both(lambda nt: mnode(nt, "LESS_THAN", attr(nt, "side"), 0.005), gt("x", 0.13)), "white"),
], lines=[lambda nt: mnode(nt, "MULTIPLY", mnode(nt, "LESS_THAN", attr(nt, "hem"), 0.0115),
                         mnode(nt, "GREATER_THAN", attr(nt, "hem"), 0.009))])
MAT["belt"] = layered("Belt", "belt", [
    (lambda nt: mnode(nt, "LESS_THAN", mnode(nt, "ABSOLUTE", mnode(nt, "SUBTRACT", mnode(nt, "ABSOLUTE", attr(nt, "bz")), 0.044)), 0.0012), "belt_stitch")])
MAT["buckle"] = toon("Buckle", "buckle")
MAT["tape"] = layered("Tape", "tape", [
    (lambda nt: mnode(nt, "LESS_THAN", mnode(nt, "ABSOLUTE", mnode(nt, "SUBTRACT", mnode(nt, "FRACT", mnode(nt, "MULTIPLY", mnode(nt, "ADD", attr(nt, "s"), 0.1), 90.0)), 0.5)), 0.07), "tape_line")])
MAT["shoes"] = layered("Shoes", "white", [
    (lambda nt: mnode(nt, "MULTIPLY",
                     mnode(nt, "LESS_THAN", mnode(nt, "ABSOLUTE",
                          mnode(nt, "SUBTRACT", attr(nt, "z"),
                               mnode(nt, "ADD", mnode(nt, "MULTIPLY", attr(nt, "y"), 0.55), 0.075))), 0.011),
                     mnode(nt, "GREATER_THAN", attr(nt, "x"), 0.165)), "stripe_blue"),
    (lambda nt: mnode(nt, "LESS_THAN", attr(nt, "z"), 0.03), "sole"),
])
MAT["soles"] = toon("Sole", "sole")
MAT["eyes"] = MAT["eye"] = toon("Eye", "eye", 0.05)
MAT["skin_face"] = toon("LidSkin", "skin_face")
MAT["teethm"] = toon("TeethM", "teeth", 0.05)
for k in ("iris", "pupil", "mouth", "teeth", "tongue", "brow"):
    MAT[k] = toon(k.title(), k, 0.1)
MAT["line"] = OUTLINE
m_, nt_ = new_mat("Detail"); finish(nt_, rgb(nt_, DETAIL)); MAT["detail"] = m_

OUT_W = {"body": 0.0085, "head": 0.0014, "beard": 0.0024, "hair": 0.003, "shorts": 0.0078,
         "belt": 0.0065, "buckle": 0.0015, "tape": 0.0035, "shoes": 0.0065, "soles": 0.004, "eyes": 0.0012, "teethm": 0.0009}
SMOOTH = { "belt": 4, "shoes": 4, "head": 8, "beard": 6, "hair": 2}

# ------------------------------------------------------------------ geometry
data = np.load(os.path.join(HERE, "build", "parts.npz"))
names = sorted({k.split("__")[0] for k in data.files})
OBJ = {}


def add_outline(ob, w):
    ob.data.materials.append(OUTLINE)
    mod = ob.modifiers.new("Outline", "SOLIDIFY")
    mod.thickness = w
    mod.offset = 1.0
    mod.use_flip_normals = True
    mod.use_rim = False
    mod.material_offset = len(ob.data.materials) - 1


for name in names:
    v = data[name + "__v"]; f = data[name + "__f"]
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.ravel())
    me.loops.add(f.size)
    me.loops.foreach_set("vertex_index", f.ravel())
    me.polygons.add(len(f))
    me.polygons.foreach_set("loop_start", np.arange(0, f.size, 3))
    me.polygons.foreach_set("loop_total", np.full(len(f), 3))
    me.update()
    me.validate()
    me.polygons.foreach_set("use_smooth", np.ones(len(f), bool))
    for k in data.files:
        if k.startswith(name + "__a__"):
            an = k.split("__a__")[1]
            a = me.attributes.new(an, "FLOAT", "POINT")
            a.data.foreach_set("value", data[k])
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    ob.data.materials.append(MAT[name])
    if name in SMOOTH:
        sm = ob.modifiers.new("Smooth", "SMOOTH")
        sm.factor = 0.5
        sm.iterations = SMOOTH[name]
    add_outline(ob, OUT_W.get(name, 0.004))
    OBJ[name] = ob


# ------------------------------------------------------------------ face details
def ellipsoid(name, loc, size, mat, outline=0.0, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = size
    bpy.ops.object.shade_smooth()
    ob.data.materials.append(MAT[mat])
    if outline:
        add_outline(ob, outline)
    return ob


def stroke(name, pts, width, mat, taper=True):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = width
    cu.bevel_resolution = 3
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(pts) - 1)
    for bp, p in zip(sp.bezier_points, pts):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    if taper:
        n = len(pts)
        for i, bp in enumerate(sp.bezier_points):
            t = i / (n - 1)
            bp.radius = 0.35 + 0.65 * math.sin(math.pi * min(max(t, 0.08), 0.92)) if n > 2 else 1
    ob = bpy.data.objects.new(name, cu)
    scene.collection.objects.link(ob)
    ob.data.materials.append(MAT[mat])
    return ob


for sx in (-1, 1):
    # iris + pupil
    ellipsoid("iris", (sx * 0.035, -0.1003, 1.8035), (0.0058, 0.0018, 0.005), "iris")
    ellipsoid("pupil", (sx * 0.035, -0.1019, 1.8035), (0.0024, 0.0008, 0.0026), "pupil")
    ellipsoid("glint", (sx * 0.0335, -0.1025, 1.806), (0.0013, 0.0004, 0.0013), "eye")
    # light upper lid skin, just trims the top of the eye
    ellipsoid("lidskin", (sx * 0.036, -0.0943, 1.8105), (0.0195, 0.0078, 0.0036), "skin_face")
    # bold upper lid line
    stroke("lid", [(sx * 0.017, -0.0975, 1.803), (sx * 0.026, -0.1025, 1.8075),
                   (sx * 0.043, -0.1022, 1.808), (sx * 0.055, -0.0955, 1.803)], 0.0028, "line")
    stroke("lowlid", [(sx * 0.024, -0.0995, 1.8), (sx * 0.038, -0.1002, 1.799),
                      (sx * 0.05, -0.097, 1.801)], 0.0006, "line")
    stroke("earc", [(sx * 0.111, -0.002, 1.812), (sx * 0.114, 0.012, 1.804), (sx * 0.114, 0.016, 1.79),
                    (sx * 0.111, 0.006, 1.778)], 0.0009, "line")
    stroke("nostril", [(sx * 0.006, -0.129, 1.764), (sx * 0.011, -0.126, 1.7625)], 0.0008, "line", False)
    # brows: thick, slightly arched, red
    stroke("brow", [(sx * 0.012, -0.1135, 1.819), (sx * 0.03, -0.1145, 1.8275),
                    (sx * 0.05, -0.1115, 1.830), (sx * 0.071, -0.1, 1.824)], 0.0112, "brow")
    stroke("crease", [(sx * 0.004, -0.106, 1.846), (sx * 0.025, -0.107, 1.849), (sx * 0.045, -0.104, 1.848)],
           0.0005, "line")
    # crow's feet / cheek lines
    stroke("crow1", [(sx * 0.066, -0.087, 1.806), (sx * 0.076, -0.080, 1.809)], 0.0006, "detail", False)
    stroke("crow2", [(sx * 0.066, -0.088, 1.800), (sx * 0.077, -0.081, 1.799)], 0.0006, "line", False)
    stroke("bag", [(sx * 0.026, -0.0995, 1.7905), (sx * 0.042, -0.0985, 1.7875), (sx * 0.055, -0.093, 1.792)],
           0.0006, "line")


HEAD_DZ = -0.12
HEAD_DY = -0.038
# mouth interior, teeth, tongue
bpy.ops.mesh.primitive_cube_add(location=(0, -0.0985, 1.703))
_m = bpy.context.active_object; _m.name = "mouth"; _m.scale = (0.05, 0.004, 0.0255)
_b = _m.modifiers.new("b", "BEVEL"); _b.width = 0.012; _b.segments = 4
_m.data.materials.append(MAT["mouth"])
ellipsoid("tongue", (0, -0.1025, 1.687), (0.02, 0.005, 0.008), "tongue")
for i in range(-4, 5):
    xx = i * 0.0098
    zt = 1.729 + 0.014 * (xx / 0.052) ** 2
    if i != 0:
        stroke("toothdiv", [(xx, -0.1068, zt - 0.001), (xx * 0.99, -0.1068, zt - 0.013)], 0.00028, "line", False)
stroke("noseside", [(0.007, -0.109, 1.83), (0.009, -0.117, 1.81), (0.011, -0.124, 1.79), (0.014, -0.128, 1.772)], 0.0009, "line")
for ob in list(scene.objects):
    if ob.name.split(".")[0] in {"iris", "pupil", "glint", "lid", "lowlid", "brow", "crow1", "crow2", "bag",
                                 "nosewing", "mouth", "tongue", "teeth", "toothline", "teethline", "crease", "lidskin", "noseside", "nostril", "toothdiv", "earc"}:
        ob.location.z += HEAD_DZ
        ob.location.y += HEAD_DY
# enlarge the whole head around the chin
HEAD_SCALE = 1.15
pivot = bpy.data.objects.new("HeadPivot", None)
scene.collection.objects.link(pivot)
pivot.location = (0, -0.04 + HEAD_DY, 1.625 + HEAD_DZ)
_head_names = {"head", "beard", "hair", "eyes", "teethm", "iris", "pupil", "glint", "lid", "lowlid", "brow", "crow1",
               "crow2", "bag", "mouth", "tongue", "toothdiv", "crease", "lidskin", "noseside", "nostril", "earc"}
for ob in list(scene.objects):
    if ob.name.split(".")[0] in _head_names:
        ob.parent = pivot
        ob.matrix_parent_inverse = Matrix.Translation(pivot.location).inverted()
pivot.scale = (HEAD_SCALE,) * 3

# body lines snapped onto the (smoothed) body surface, from the front
from mathutils.bvhtree import BVHTree
_dg = bpy.context.evaluated_depsgraph_get()
_body = OBJ["body"]
_mods = [m for m in _body.modifiers if m.type == "SOLIDIFY"]
for m in _mods:
    m.show_viewport = False
_dg.update()
_bvh = BVHTree.FromObject(_body, _dg)
for m in _mods:
    m.show_viewport = True


def body_line(name, xz, width, back=False, mat="detail"):
    pts = []
    for x, z in xz:
        o, dv = ((x, 1.0, z), (0, -1, 0)) if back else ((x, -1.0, z), (0, 1, 0))
        hit = _bvh.ray_cast(Vector(o), Vector(dv))
        if hit[0] is None:
            continue
        pts.append(tuple(hit[0] + hit[1] * 0.0015))
    if len(pts) >= 2:
        stroke(name, pts, width, mat)


# neck / chest lines (as in reference)
for sx in (-1, 1):
    body_line("clav", [(sx * 0.045, 1.335), (sx * 0.10, 1.345), (sx * 0.15, 1.36)], 0.0014)
    body_line("necktend", [(sx * 0.035, 1.47), (sx * 0.05, 1.41), (sx * 0.06, 1.355)], 0.0012)
    body_line("pecline", [(sx * 0.02, 1.30), (sx * 0.012, 1.275)], 0.0012)
    body_line("knee", [(sx * 0.10, 0.50), (sx * 0.125, 0.485), (sx * 0.15, 0.50)], 0.0013)
    body_line("knee2", [(sx * 0.105, 0.455), (sx * 0.125, 0.445), (sx * 0.145, 0.455)], 0.0011)
    body_line("delt", [(sx * 0.225, 1.30), (sx * 0.255, 1.25), (sx * 0.28, 1.21)], 0.0012)
    body_line("bicep", [(sx * 0.298, 1.20), (sx * 0.31, 1.14), (sx * 0.313, 1.09)], 0.0011)
    body_line("forearm", [(sx * 0.335, 1.00), (sx * 0.339, 0.94), (sx * 0.343, 0.89)], 0.0010)
    body_line("quad", [(sx * 0.07, 0.58), (sx * 0.085, 0.53), (sx * 0.10, 0.50)], 0.0011)
    body_line("calf", [(sx * 0.11, 0.40), (sx * 0.12, 0.33), (sx * 0.125, 0.27)], 0.0012, back=True)
    body_line("calf2", [(sx * 0.16, 0.41), (sx * 0.155, 0.34)], 0.0010, back=True)
    body_line("shoulderblade", [(sx * 0.12, 1.30), (sx * 0.15, 1.22), (sx * 0.14, 1.15)], 0.0011, back=True)
    body_line("fold", [(sx * 0.05, 1.12), (sx * 0.10, 1.10), (sx * 0.14, 1.115)], 0.0009)
    body_line("shin", [(sx * 0.112, 0.40), (sx * 0.115, 0.30), (sx * 0.118, 0.24)], 0.0010)

# ------------------------------------------------------------------ light & render
sun = bpy.data.lights.new("Sun", "SUN")
sun.energy = 3.0
sun.angle = 0.0
sun.use_shadow = False
sun_ob = bpy.data.objects.new("Sun", sun)
scene.collection.objects.link(sun_ob)
sun_ob.rotation_euler = (math.radians(55), 0, math.radians(-25))

world = bpy.data.worlds.new("W")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)
scene.world = world

scene.render.engine = "BLENDER_EEVEE"
ee = scene.eevee
for attr_name, val in (("taa_render_samples", 16), ("use_shadows", True), ("shadow_ray_count", 1),
                       ("shadow_step_count", 4), ("use_raytracing", False)):
    if hasattr(ee, attr_name):
        setattr(ee, attr_name, val)
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
scene.render.film_transparent = True
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"

# cameras: name -> (location, target, lens, w, h)
VIEWS = {
    "front": ((0, -3.5, 0.95), (0, 0, 0.89), 50, 4, 5),
    "three_q": ((2.0, -2.9, 1.05), (0, 0, 0.89), 50, 4, 5),
    "side": ((3.5, 0, 0.95), (0, 0, 0.89), 50, 4, 5),
    "back": ((-1.1, 3.3, 1.1), (0, 0, 0.89), 50, 4, 5),
    "low_hero": ((0.9, -2.2, 0.25), (0, 0, 0.92), 28, 4, 5),
    "face": ((0.42, -1.38, 1.70), (0, 0, 1.61), 85, 5, 6),
    "face_front": ((0.0, -1.45, 1.67), (0, 0, 1.615), 85, 5, 6),
    "bust": ((0.9, -2.2, 1.52), (0, 0, 1.38), 60, 1, 1),
}
sel = list(VIEWS) if args.views == "all" else args.views.split(",")
os.makedirs(args.out, exist_ok=True)

if args.save_blend:
    bpy.ops.wm.save_as_mainfile(filepath=args.save_blend)

for vname in sel:
    loc, tgt, lens, w, h = VIEWS[vname]
    cam_data = bpy.data.cameras.new(vname)
    cam_data.lens = lens
    cam = bpy.data.objects.new(vname, cam_data)
    scene.collection.objects.link(cam)
    cam.location = loc
    d = Vector(tgt) - Vector(loc)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    scene.render.resolution_x = int(args.res * w / max(w, h))
    scene.render.resolution_y = int(args.res * h / max(w, h))
    scene.render.filepath = os.path.join(args.out, vname + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", vname)
