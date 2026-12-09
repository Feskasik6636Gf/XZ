"""Builds the toon strongman in Blender from build/parts.npz and renders views.

blender -b --python scene.py -- --views front,three_q --out renders --res 1080
"""
import os
import sys
import math
import argparse
import numpy as np
import bpy
from mathutils import Vector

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
    "skin": ("#e8b48f", "#b8775c"),
    "skin_face": ("#e3a985", "#a9654f"),
    "tank": ("#2c52a0", "#1b2f7a"),
    "shorts": ("#2b4a95", "#1a2c72"),
    "white": ("#f3ece2", "#c9bdb6"),
    "chalk": ("#f1dfcc", "#cdb3a3"),
    "belt": ("#5c3429", "#3b1f1d"),
    "buckle": ("#d9d6d2", "#8f8a8c"),
    "hair": ("#a63b2a", "#6a2321"),
    "beard": ("#7a2a24", "#561a1f"),
    "brow": ("#8e3326", "#5e1f1f"),
    "tape": ("#e2b437", "#a77a22"),
    "sole": ("#5b5c66", "#3a3a44"),
    "eye": ("#f4efe9", "#cfc6c4"),
    "iris": ("#56606b", "#3b434c"),
    "mouth": ("#3a0e18", "#2a0912"),
    "teeth": ("#fbf2e4", "#d8cbc0"),
    "tongue": ("#b4485a", "#8a3245"),
    "stripe_blue": ("#2c52a0", "#1b2f7a"),
}
LINE = "#1d1115"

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


def light_factor(nt, threshold=0.22):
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


def toon(name, key, threshold=0.22):
    m, nt = new_mat(name)
    lit, sh = PAL[key]
    f = light_factor(nt, threshold)
    finish(nt, mix(nt, f, rgb(nt, sh), rgb(nt, lit)))
    return m


def layered(name, base, layers, threshold=0.22, lines=()):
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
    (gt("chalk", 0.0), "chalk"),
    (gt("sock", 0.0), "white"),
    (gt("tank", 0.0), "tank"),
    (both(gt("tank", 0.0), gt("stripe", 0.5)), "white"),
], lines=[both(band("tank", 0.0022), gt("tank", -0.03))])
MAT["head"] = toon("Head", "skin_face")
MAT["beard"] = toon("Beard", "beard", 0.3)
MAT["hair"] = toon("Hair", "hair", 0.3)
MAT["shorts"] = layered("Shorts", "shorts", [
    (lambda nt: mnode(nt, "LESS_THAN", attr(nt, "hem"), 0.011), "white"),
], lines=[lambda nt: mnode(nt, "MULTIPLY", mnode(nt, "LESS_THAN", attr(nt, "hem"), 0.017),
                         mnode(nt, "GREATER_THAN", attr(nt, "hem"), 0.011))])
MAT["belt"] = toon("Belt", "belt")
MAT["buckle"] = toon("Buckle", "buckle")
MAT["tape"] = toon("Tape", "tape")
MAT["shoes"] = layered("Shoes", "white", [
    (lambda nt: mnode(nt, "MULTIPLY",
                     mnode(nt, "LESS_THAN", mnode(nt, "ABSOLUTE",
                          mnode(nt, "SUBTRACT", attr(nt, "z"),
                               mnode(nt, "ADD", mnode(nt, "MULTIPLY", attr(nt, "y"), 0.55), 0.075))), 0.008),
                     mnode(nt, "GREATER_THAN", attr(nt, "x"), 0.165)), "stripe_blue"),
])
MAT["soles"] = toon("Sole", "sole")
MAT["eyes"] = MAT["eye"] = toon("Eye", "eye", 0.05)
for k in ("iris", "mouth", "teeth", "tongue", "brow"):
    MAT[k] = toon(k.title(), k, 0.1)
MAT["line"] = OUTLINE

OUT_W = {"body": 0.0065, "head": 0.0025, "beard": 0.0022, "hair": 0.003, "shorts": 0.006,
         "belt": 0.005, "buckle": 0.0015, "tape": 0.003, "shoes": 0.005, "soles": 0.005, "eyes": 0.0012}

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
    ellipsoid("iris", (sx * 0.037, -0.1004, 1.8035), (0.0052, 0.0018, 0.0056), "iris")
    ellipsoid("pupil", (sx * 0.037, -0.1018, 1.8035), (0.0022, 0.0008, 0.0024), "mouth")
    ellipsoid("glint", (sx * 0.0355, -0.1024, 1.805), (0.0011, 0.0004, 0.0011), "eye")
    # upper lid (heavy dark line)
    stroke("lid", [(sx * 0.018, -0.0985, 1.8045), (sx * 0.03, -0.1015, 1.809),
                   (sx * 0.045, -0.1005, 1.809), (sx * 0.056, -0.096, 1.804)], 0.0016, "line")
    stroke("lowlid", [(sx * 0.025, -0.0985, 1.797), (sx * 0.04, -0.099, 1.7955),
                      (sx * 0.052, -0.096, 1.799)], 0.0006, "line")
    # brows: thick, slightly arched, red
    stroke("brow", [(sx * 0.013, -0.1135, 1.826), (sx * 0.03, -0.114, 1.8335),
                    (sx * 0.05, -0.1105, 1.8355), (sx * 0.07, -0.100, 1.829)], 0.0055, "brow")
    # crow's feet / cheek lines
    stroke("crow1", [(sx * 0.066, -0.087, 1.806), (sx * 0.076, -0.080, 1.809)], 0.0006, "line", False)
    stroke("crow2", [(sx * 0.066, -0.088, 1.800), (sx * 0.077, -0.081, 1.799)], 0.0006, "line", False)
    stroke("bag", [(sx * 0.026, -0.0995, 1.7905), (sx * 0.042, -0.0985, 1.7875), (sx * 0.055, -0.093, 1.792)],
           0.0006, "line")
    # nose wing line
    stroke("nosewing", [(sx * 0.012, -0.121, 1.775), (sx * 0.021, -0.114, 1.763), (sx * 0.013, -0.117, 1.757)],
           0.0009, "line")

HEAD_DZ = -0.20
# mouth interior, teeth, tongue
ellipsoid("mouth", (0, -0.1025, 1.719), (0.046, 0.012, 0.026), "mouth")
ellipsoid("tongue", (0, -0.1075, 1.704), (0.024, 0.008, 0.009), "tongue")
bpy.ops.mesh.primitive_cube_add(location=(0, -0.112, 1.7275))
t = bpy.context.active_object
t.name = "teeth"
t.scale = (0.038, 0.006, 0.0055)
bev = t.modifiers.new("b", "BEVEL"); bev.width = 0.004; bev.segments = 3
sub = t.modifiers.new("s", "SUBSURF"); sub.levels = 2
t.data.materials.append(MAT["teeth"])
for i in range(-4, 5):
    stroke("toothline", [(i * 0.0078, -0.1185, 1.7325), (i * 0.0078, -0.1185, 1.7225)], 0.00035, "line", False)
stroke("teethline", [(-0.036, -0.1186, 1.722), (0, -0.1195, 1.7215), (0.036, -0.1186, 1.722)], 0.0007, "line", False)
for ob in list(scene.objects):
    if ob.name.split(".")[0] in {"iris", "pupil", "glint", "lid", "lowlid", "brow", "crow1", "crow2", "bag",
                                 "nosewing", "mouth", "tongue", "teeth", "toothline", "teethline"}:
        ob.location.z += HEAD_DZ
# neck / chest lines (as in reference)
for sx in (-1, 1):
    stroke("clav", [(sx * 0.05, -0.125, 1.335), (sx * 0.10, -0.118, 1.345), (sx * 0.15, -0.105, 1.355)],
           0.0010, "line")

# ------------------------------------------------------------------ light & render
sun = bpy.data.lights.new("Sun", "SUN")
sun.energy = 3.0
sun.angle = 0.0
sun.use_shadow = False
sun_ob = bpy.data.objects.new("Sun", sun)
scene.collection.objects.link(sun_ob)
sun_ob.rotation_euler = (math.radians(50), 0, math.radians(-35))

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
    "low_hero": ((1.1, -2.9, 0.3), (0, 0, 0.95), 35, 4, 5),
    "face": ((0.32, -1.05, 1.62), (0, 0, 1.55), 85, 5, 6),
    "face_front": ((0.0, -1.1, 1.60), (0, 0, 1.56), 85, 5, 6),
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
