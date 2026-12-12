# helpers_b.py - small shot-local helpers for shots 10-24 (shot agent B). No lib changes.
import bpy, math, random
import numpy as np
from mathutils import Vector, Matrix
import toonlib as T

_COLL = None


def _link(ob):
    global _COLL
    sc = bpy.context.scene
    if _COLL is None or _COLL.name not in bpy.data.collections:
        _COLL = bpy.data.collections.new("ShotB")
        sc.collection.children.link(_COLL)
    _COLL.objects.link(ob)
    return ob


def img_from_array(name, arr):
    h, w = arr.shape[:2]
    im = bpy.data.images.new(name, w, h, alpha=True)
    im.pixels.foreach_set(np.ascontiguousarray(arr[::-1], dtype=np.float32).ravel())
    im.pack()
    return im


def img_mat(name, im, strength=1.0, alpha=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = im
    tex.interpolation = "Linear"
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs[1].default_value = strength
    nt.links.new(tex.outputs[0], em.inputs[0])
    if alpha:
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mx = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(tex.outputs[1], mx.inputs[0])
        nt.links.new(tr.outputs[0], mx.inputs[1])
        nt.links.new(em.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], out.inputs[0])
        try:
            m.surface_render_method = "BLENDED"
        except Exception:
            pass
    else:
        nt.links.new(em.outputs[0], out.inputs[0])
    return m


def _srgb2lin(c):
    c = np.asarray(c, dtype=np.float32) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


CART = ["..XXXXXXXXXXXX..",
        ".XXXXXXXXXXXXXX.",
        ".XX..........XX.",
        ".XX.XXXX.XXX.XX.",
        ".XX.X..X.X.X.XX.",
        ".XX.XXXX.XXX.XX.",
        ".XX..........XX.",
        ".XXXXXXXXXXXXXX.",
        "..XXXXXXXXXXXX..",
        "...XX......XX...",
        "..XXXX....XXXX..",
        "..XXXX....XXXX..",
        "...XX......XX..."]


def led_image(name="ShotB_LED", cols=64, rows=30, px=16, icon=CART, icon_at=(9, 2)):
    """navy LED panel: dark dot grid + gold dot-matrix icon (ref 10/11 cart sign)."""
    W, H = cols * px, rows * px
    img = np.zeros((H, W, 4), np.float32)
    img[..., :3] = _srgb2lin((30, 46, 108))
    img[..., 3] = 1
    yy, xx = np.mgrid[0:px, 0:px]
    disk = ((xx - px / 2 + .5) ** 2 + (yy - px / 2 + .5) ** 2) <= (px * 0.36) ** 2
    on = set()
    ix, iy = icon_at
    for r, row in enumerate(icon):
        for c, ch in enumerate(row):
            if ch == "X":
                for a in range(2):
                    for b in range(2):
                        on.add((ix + c * 2 + a, iy + r * 2 + b))
    for r in range(rows):
        for c in range(cols):
            col = (236, 196, 112) if (c, r) in on else (46, 66, 140)
            tile = img[r * px:(r + 1) * px, c * px:(c + 1) * px]
            tile[disk, :3] = _srgb2lin(col)
    return img_from_array(name, img)


def _box(name, mat, loc, half, rot=(0, 0, 0), outline=0.0, parent=None, shadow=True):
    return T.prim("cube", name, mat, loc=loc, size=half, rot=rot, outline=outline, parent=parent, shadow=shadow)


def wall_material(name="ShotB_Wall"):
    def base(nt):
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Object"], sep.inputs[0])
        com = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(sep.outputs[0], com.inputs[0])
        nt.links.new(sep.outputs[2], com.inputs[1])
        br = nt.nodes.new("ShaderNodeTexBrick")
        br.offset = 0.0
        br.inputs["Scale"].default_value = 1.0
        br.inputs["Brick Width"].default_value = 1.6
        br.inputs["Row Height"].default_value = 1.05
        br.inputs["Mortar Size"].default_value = 0.025
        br.inputs["Bias"].default_value = 0.0
        br.inputs["Color1"].default_value = T.lin("#ecdcc0")
        br.inputs["Color2"].default_value = T.lin("#e0ccae")
        br.inputs["Mortar"].default_value = T.lin("#cdb898")
        nt.links.new(com.outputs[0], br.inputs["Vector"])
        return br.outputs[0]
    return T.toon(name, "#e6d4b6", base=base, paint=True, rim=False)


def wall_board(loc=(0, 0, 0), rot_z=0.0, wall_w=40.0, wall_h=4.2, wall_d=0.8, board_w=8.0, board_h=3.9, board_x=0.0,
               crack_pts=None, name="ShotB", led_on=True):
    """beige tiled stone wall (front at local y=0, facing -Y) with the navy LED scoreboard standing on top of it,
    speaker stacks either side and two flag poles (refs 10-13). Returns dict(root, board, wall, crack)."""
    root = bpy.data.objects.new(name + "_Root", None)
    _link(root)
    root.location, root.rotation_euler = loc, (0, 0, rot_z)
    T.OUTLINE_EVEN = True
    wm = wall_material()
    wall = _box(name + "_Wall", wm, (0, wall_d / 2, wall_h / 2), (wall_w / 2, wall_d / 2, wall_h / 2), outline=0.03,
                parent=root)
    cap = T.toon(name + "_Cap", "#f2e6cf", rim=False)
    _box(name + "_WallCap", cap, (0, wall_d / 2, wall_h + 0.06), (wall_w / 2 + .05, wall_d / 2 + .08, 0.06),
         outline=0.02, parent=root)
    bz = wall_h + 0.35 + board_h / 2
    blue = T.toon(name + "_Frame", "#2a4fb8", rim=False)
    _box(name + "_BoardFrame", blue, (board_x, 0.45, bz), (board_w / 2 + .18, 0.22, board_h / 2 + .18), outline=0.03,
         parent=root)
    led = img_mat(name + "_LEDm", led_image(icon=CART if led_on else []), 1.0 if led_on else 0.75)
    bpy.ops.mesh.primitive_plane_add(size=1)
    pl = bpy.context.active_object
    pl.name = name + "_LED"
    pl.data.materials.append(led)
    pl.parent = root
    pl.location = (board_x, 0.22, bz)
    pl.rotation_euler = (math.pi / 2, 0, 0)
    pl.scale = (board_w, board_h, 1)
    pl.visible_shadow = False
    dark = T.toon(name + "_Spk", "#33384a", rim=False)
    for sx in (-1, 1):
        for k in range(3):
            _box(name + "_Spk%d%d" % (sx, k), dark, (board_x + sx * (board_w / 2 + .55), 0.45, bz - 1.0 + k * 0.85),
                 (0.3, 0.3, 0.38), outline=0.02, parent=root)
    steel = T.toon(name + "_Pole", "#c9ccd6", rim=False)
    flag = T.toon(name + "_Flag", "#2547c8", rim=False)
    sign = T.toon(name + "_Sign", "#efe4c4", rim=False)
    for sx, h in ((-1, 9.8), (1, 10.6)):
        px = board_x + sx * (board_w / 2 + 1.6)
        T.prim("cyl", name + "_Pole%d" % sx, steel, loc=(px, 0.4, wall_h + h / 2), size=(0.07, 0.07, h / 2),
               outline=0.015, parent=root)
        if sx > 0:
            _box(name + "_Flag", flag, (px + 0.85, 0.4, wall_h + h - 0.6), (0.8, 0.03, 0.55), outline=0.02, parent=root)
        else:
            _box(name + "_SignBoard", sign, (px - 0.9, 0.4, wall_h + h - 0.7), (0.95, 0.03, 0.55), outline=0.02,
                 parent=root)
    T.OUTLINE_EVEN = False
    d = dict(root=root, wall=wall, board_z=bz, board_x=board_x, board_w=board_w, board_h=board_h, wall_h=wall_h)
    if crack_pts is not None:
        d["crack"] = crack(crack_pts, parent=root, y=0.19, name=name + "_Crack")
    return d


def crack(pts2d, parent=None, y=0.0, name="ShotB_Crack", width=0.06, branches=6, seed=3):
    """white jagged crack polyline (x, z pairs in parent space) + branches; animate obj.data.bevel_factor_end."""
    rnd = random.Random(seed)
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = width
    cu.bevel_resolution = 0
    cu.use_fill_caps = True
    cu.bevel_factor_mapping_end = "SPLINE"

    def add(poly):
        sp = cu.splines.new("POLY")
        sp.points.add(len(poly) - 1)
        for p, (x, z) in zip(sp.points, poly):
            p.co = (x, y, z, 1)
    # jitter main line
    main = []
    for i in range(len(pts2d) - 1):
        a, b = Vector(pts2d[i]), Vector(pts2d[i + 1])
        for k in range(4):
            t = k / 4
            q = a.lerp(b, t)
            if k:
                q += Vector((rnd.uniform(-.12, .12), rnd.uniform(-.12, .12)))
            main.append((q.x, q.y))
    main.append(tuple(pts2d[-1]))
    add(main)
    for k in range(branches):
        i = rnd.randrange(2, len(main) - 2)
        x, z = main[i]
        ang = rnd.uniform(0.3, 1.3) * rnd.choice((-1, 1)) + math.pi / 2
        L = rnd.uniform(0.4, 1.0)
        add([(x, z), (x + math.cos(ang) * L * .5 + rnd.uniform(-.1, .1), z + math.sin(ang) * L * .5),
             (x + math.cos(ang) * L, z + math.sin(ang) * L)])
    ob = bpy.data.objects.new(name, cu)
    _link(ob)
    cu.materials.append(T.flat(name + "_m", "#ffffff", 1.4))
    if parent:
        ob.parent = parent
    ob.visible_shadow = False
    return ob


def key_crack(ob, f0, f1, a=0.0, b=1.0):
    cu = ob.data
    cu.bevel_factor_end = a
    cu.keyframe_insert("bevel_factor_end", frame=f0)
    cu.bevel_factor_end = b
    cu.keyframe_insert("bevel_factor_end", frame=f1)


def rubble(n, x0, x1, y0, y1, z, size=(0.25, 0.6), seed=1, name="ShotB_Rub", parent=None, color="#fbf8f2"):
    """cream rounded rubble/smoke lumps (refs 10/11) along a strip."""
    rnd = random.Random(seed)
    m = T.toon(name + "_m", color, shade=T.lin("#b9b0dc"), threshold=0.3, rim=False)
    obs = []
    for i in range(n):
        s = rnd.uniform(*size)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1)
        ob = bpy.context.active_object
        for v in ob.data.vertices:
            v.co *= 1 + rnd.uniform(-0.18, 0.18)
        ob.data.transform(Matrix.Diagonal((s * rnd.uniform(1, 1.6), s, s * rnd.uniform(.55, .9), 1)))
        T.finish(ob, "%s%02d" % (name, i), m, (rnd.uniform(x0, x1), rnd.uniform(y0, y1), z + s * .4),
                 (0, 0, rnd.uniform(0, 6.28)), 0.02, True, 1, parent)
        obs.append(ob)
    return obs


def mirror_world(exclude=()):
    """parent every root object to an empty scaled (-1,1,1): mirrors the whole set (to match a reference
    composition that is the mirror image of the existing layout)."""
    mir = bpy.data.objects.new("ShotB_Mirror", None)
    _link(mir)
    mir.scale = (-1, 1, 1)
    for ob in list(bpy.context.scene.objects):
        if ob is mir or ob.parent is not None or ob.type == "CAMERA" or ob.name.startswith(exclude):
            continue
        ob.parent = mir
    return mir


def bottle(loc, rot=(0, 0, 0), name="ShotB_Bottle"):
    """white/blue sports bottle lying in the grass (ref 15)."""
    w = T.toon(name + "_w", "#f4f6fb", rim=False)
    b = T.toon(name + "_b", "#2d62d8", rim=False)
    root = bpy.data.objects.new(name, None)
    _link(root)
    root.location, root.rotation_euler = loc, rot
    T.prim("cyl", name + "_Body", w, loc=(0, 0, 0), size=(0.04, 0.04, 0.09), outline=0.004, parent=root)
    T.prim("cyl", name + "_Band", b, loc=(0, 0, 0.0), size=(0.0412, 0.0412, 0.035), outline=0.003, parent=root)
    T.prim("cyl", name + "_Cap", b, loc=(0, 0, 0.105), size=(0.03, 0.03, 0.018), outline=0.003, parent=root)
    return root



def cam_local_matrix(loc, fwd, back):
    """object matrix in camera space: local +Y along fwd, local +Z toward back (both camera-local vectors)."""
    Y = Vector(fwd).normalized()
    Z = Vector(back)
    Z = (Z - Y * Z.dot(Y)).normalized()
    X = Y.cross(Z)
    m = Matrix((X, Y, Z)).transposed().to_4x4()
    m.translation = Vector(loc)
    return m


def key_in_cam(ob, cam, f, loc, fwd, back):
    """parent ob to cam (once) and key its camera-space transform at frame f."""
    if ob.parent is not cam:
        ob.parent = cam
        ob.matrix_parent_inverse = Matrix.Identity(4)
        ob.rotation_mode = "QUATERNION"
    m = cam_local_matrix(loc, fwd, back)
    s = ob.scale.copy()
    ob.location = m.translation
    ob.rotation_quaternion = m.to_quaternion()
    ob.scale = s
    ob.keyframe_insert("location", frame=f)
    ob.keyframe_insert("rotation_quaternion", frame=f)


def force_key(vec, prop="key_dir"):
    """keep scene[prop] (toon key direction, world space) at vec for every rendered frame (mood setup overwrites it)."""
    v = tuple(Vector(vec).normalized())
    def _h(scene, *a):
        scene[prop] = v
    for h in list(bpy.app.handlers.frame_change_pre):
        if getattr(h, "__name__", "") == "_h":
            bpy.app.handlers.frame_change_pre.remove(h)
    bpy.app.handlers.frame_change_pre.append(_h)
    bpy.context.scene[prop] = v


def cam_key_dir(cam, local=(-0.45, 0.55, 0.7), frame=1):
    bpy.context.scene.frame_set(frame)
    return cam.matrix_world.to_3x3() @ Vector(local)


def grass_tufts(center, radius=0.7, n=900, h=(0.05, 0.13), seed=1, hole=None, name="ShotB_Grass"):
    """short toon grass blades (one mesh of bent triangles) for low close-ups where the stadium blades are too big.
    hole = (x, y, r) list to keep clear (e.g. under the feet)."""
    import bmesh
    rnd = random.Random(seed)
    bm = bmesh.new()
    cx, cy = center[0], center[1]
    for i in range(n):
        r = radius * math.sqrt(rnd.random())
        a = rnd.uniform(0, 6.283)
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        if hole and any((x - hx) ** 2 + (y - hy) ** 2 < hr * hr for hx, hy, hr in hole):
            continue
        hh = rnd.uniform(*h)
        w = rnd.uniform(0.006, 0.011)
        ang = rnd.uniform(0, 6.283)
        dx, dy = math.cos(ang) * w, math.sin(ang) * w
        lean = rnd.uniform(-0.35, 0.35) * hh
        la = rnd.uniform(0, 6.283)
        v1 = bm.verts.new((x - dx, y - dy, 0))
        v2 = bm.verts.new((x + dx, y + dy, 0))
        v3 = bm.verts.new((x + dx * 0.5 + lean * 0.4 * math.cos(la), y + dy * 0.5 + lean * 0.4 * math.sin(la), hh * 0.55))
        v4 = bm.verts.new((x - dx * 0.5 + lean * 0.4 * math.cos(la), y - dy * 0.5 + lean * 0.4 * math.sin(la), hh * 0.55))
        v5 = bm.verts.new((x + lean * math.cos(la), y + lean * math.sin(la), hh))
        bm.faces.new((v1, v2, v3, v4))
        bm.faces.new((v4, v3, v5))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    _link(ob)
    def base(nt):
        g = nt.nodes.new("ShaderNodeNewGeometry")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(g.outputs["Position"], sep.inputs[0])
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs[1].default_value, mr.inputs[2].default_value = 0.0, h[1]
        nt.links.new(sep.outputs[2], mr.inputs[0])
        return T.ramp3(nt, mr.outputs[0], [(0.0, "#2f8a2a"), (0.5, "#5cc23c"), (1.0, "#a6e65a")])
    m = T.toon(name + "_m", "#5cc23c", base=base, rim=False)
    m.use_backface_culling = False
    me.materials.append(m)
    return ob
