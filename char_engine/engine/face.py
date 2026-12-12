"""Face as drawn 'decals': eyes, brows and mouth are small patches laid on the
head / beard surface. Their shapes are 2D signed-distance formulas inside the
material, driven by keyframable custom properties on each patch object.

Patch coordinates: attributes pu (sideways, + = away from the nose) and
pv (up), in metres of the original (unscaled) head model.

Eye props:   open (1 open .. 0 shut), smile (closed-eye arc up), tilt (+ angry, - sad),
             squint (lower lid up), look_x, look_y (-1..1), iris (size mul)
Brow props:  raise, arch, tilt (+ angry / inner end down), thick
Mouth props: open, width, smile, teeth_up, teeth_low, tongue, shift (sideways), round (O-shape)
"""
import math
import bpy
from .shade import X, new_mat, rgb, mix, attr, finish, PAL, LINE

EYE_DEFAULT = dict(open=1.0, smile=0.0, tilt=0.0, squint=0.0, look_x=0.0, look_y=0.0, iris=1.0)
BROW_DEFAULT = dict(raise_=0.0, arch=0.0, tilt=0.0, thick=1.0)
MOUTH_DEFAULT = dict(open=0.0, width=1.0, smile=0.0, teeth_up=0.0, teeth_low=0.0, tongue=0.0, shift=0.0, round=0.0)


def P(nt, name):
    return attr(nt, name, "OBJECT")


def eye_material(name="SM_Eye"):
    m, nt = new_mat(name)
    u = attr(nt, "pu"); v = attr(nt, "pv")
    op = P(nt, "open"); sm = P(nt, "smile"); tl = P(nt, "tilt"); sq = P(nt, "squint")
    lx = P(nt, "look_x"); ly = P(nt, "look_y"); ir = P(nt, "iris")
    w = 0.0225
    xn = u / w
    k = (1.0 - xn * xn).max(0.0)
    kt = k.pow(0.6)
    # upper lid: almond, outer corner a bit lower; tilt: + = inner end down (angry)
    up_open = kt * 0.0105 - xn * 0.0010 - (xn * -1.0 + 1.0) * tl * 0.0022 + tl * 0.0016
    lo = (k.pow(0.8) * -0.0068) + sq * k * 0.0038 - xn * 0.0006
    # closing: upper lid goes down to the lower lid; 'smile' bends the shut line upward
    shut = lo + k * sm * 0.0045
    up = shut + (up_open - shut) * op
    inside = (v.lt(up) * v.gt(lo)) * xn.abs().lt(1.0)
    # iris & pupil
    cx = lx * 0.0062
    cy = ly * 0.0026 + 0.0008
    dx = u - cx; dy = v - cy
    rr = (dx * dx + dy * dy).sqrt()
    r_ir = ir * 0.0066
    iris = rr.lt(r_ir) * inside
    pupil = rr.lt(r_ir * 0.45) * inside
    gx = u - cx + 0.0018; gy = v - cy - 0.0018
    glint = (gx * gx + gy * gy).sqrt().lt(0.0011) * inside
    # lid lines: thick upper (tapers at the ends), thin lower
    th_u = (kt * 0.0016 + 0.0005)
    upper_line = (v - up).abs().lt(th_u * (op * 0.5 + 0.5)) * xn.abs().lt(1.06)
    lower_line = (v - lo).abs().lt(0.00045) * xn.abs().lt(0.85)
    # small crease above the eye
    crease_y = up_open + 0.0030
    crease = (v - crease_y).abs().lt(0.00035) * xn.gt(-0.3) * xn.lt(0.85) * op.gt(0.3)
    col = rgb(nt, PAL["eye"][0])
    col = mix(nt, iris, col, rgb(nt, PAL["iris"][0]))
    col = mix(nt, pupil, col, rgb(nt, PAL["pupil"][0]))
    col = mix(nt, glint, col, rgb(nt, "#f4f4f6"))
    lines = upper_line.max(lower_line).max(crease)
    col = mix(nt, lines, col, rgb(nt, LINE))
    alpha = inside.max(lines)
    finish(nt, col, alpha)
    return m


def brow_material(name="SM_Brow"):
    m, nt = new_mat(name)
    u = attr(nt, "pu"); v = attr(nt, "pv")
    rs = P(nt, "raise_"); ar = P(nt, "arch"); tl = P(nt, "tilt"); tk = P(nt, "thick")
    w = 0.030
    xn = u / w                         # -1 inner .. +1 outer
    k = (1.0 - xn * xn).max(0.0)
    c = rs * 0.006 + (ar * 0.003 + 0.0015) * k - (xn * -1.0 + 1.0) * tl * 0.0035 - xn * 0.0012
    # thick at the inner/middle part, tapering to the outer end
    t = ((xn + 1.0) * 0.5).clamp()
    th = tk * (0.0080 - t * t * 0.0040)
    band = (v - c).abs().lt(th * 0.5) * xn.abs().lt(1.0)
    col = mix(nt, (v - c).gt(0.0), rgb(nt, PAL["brow"][0]), rgb(nt, PAL["brow"][0]))
    finish(nt, col, band)
    return m


def mouth_material(name="SM_Mouth"):
    m, nt = new_mat(name)
    u = attr(nt, "pu"); v = attr(nt, "pv")
    op = P(nt, "open"); wd = P(nt, "width"); sm = P(nt, "smile")
    tu = P(nt, "teeth_up"); tlw = P(nt, "teeth_low"); tg = P(nt, "tongue")
    sh = P(nt, "shift"); rd = P(nt, "round")
    w = wd * 0.021
    uu = u - sh * 0.01
    xn = uu / w
    k = (1.0 - xn * xn).max(0.0)
    # top edge: corners lift with smile; 'round' makes the top arch up (O shape)
    top = xn * xn * sm * 0.005 + k.pow(0.5) * rd * op * 0.006 - sm.abs() * 0.001
    depth = op * 0.020
    bot = top - k.pow(0.55 - rd * 0.2) * depth - sm * xn * xn * 0.002
    inside = v.lt(top) * v.gt(bot) * xn.abs().lt(1.0)
    # teeth
    tu_line = top - tu * 0.0050 * (1.0 - xn * xn * 0.35)
    teeth_up = v.gt(tu_line) * inside
    tl_line = bot + tlw * 0.0045 * (1.0 - xn * xn * 0.5)
    teeth_low = v.lt(tl_line) * inside
    teeth = teeth_up.max(teeth_low)
    # gaps between teeth
    tooth_w = 0.0040
    gap = ((uu / tooth_w + 0.5).fract() - 0.5).abs().lt(0.05) * teeth
    gum = (v - tu_line).abs().lt(0.0004) * teeth_up.max(inside * tu.gt(0.01) * v.gt(tu_line - 0.0004))
    # tongue: ellipse resting at the bottom
    tx = uu / (w * 0.55); ty = (v - bot - 0.002) / 0.0045
    tongue = (tx * tx + ty * ty).lt(1.0) * inside * tg.gt(0.01) * (1.0 - teeth_low)
    # outline of the opening (also the closed-mouth line)
    th = 0.0008 + op * 0.0003
    edge = ((v - top).abs().lt(th) + (v - bot).abs().lt(th)) * xn.abs().lt(1.03)
    side = inside.max(edge)
    col = rgb(nt, PAL["mouth"][0])
    col = mix(nt, tongue, col, rgb(nt, PAL["tongue"][0]))
    col = mix(nt, teeth, col, rgb(nt, PAL["teeth"][0]))
    col = mix(nt, gap.max(gum), col, rgb(nt, "#8c6f66"))
    col = mix(nt, edge.clamp(), col, rgb(nt, "#24080f"))
    finish(nt, col, side.clamp())
    return m


def freckle_material(name="BL_Freckle"):
    m, nt = new_mat(name)
    f = attr(nt, "frk")
    finish(nt, rgb(nt, PAL["freckle"][0]), f.gt(0.0))
    return m


def make_patch(name, center, half, sx, target_bvh, to_world, mat, props, res=(90, 60), offset=0.0009,
               ray_dir=(0, 1, 0)):
    """grid patch in model-space (x,z plane) projected along +Y onto the target surface.
    center/half are in head-model metres; to_world maps model->final coords (numpy-free)."""
    from mathutils import Vector
    nx, nz = res
    verts, pu, pv = [], [], []
    for j in range(nz):
        for i in range(nx):
            a = -1 + 2 * i / (nx - 1); b = -1 + 2 * j / (nz - 1)
            mx = center[0] + a * half[0]; mz = center[1] + b * half[1]
            wx, wz = to_world(mx, mz)
            hit = target_bvh.ray_cast(Vector((wx, -1.0, wz)), Vector(ray_dir))
            if hit[0] is None:
                p = Vector((wx, -0.05, wz))
                n = Vector((0, -1, 0))
            else:
                p, n = hit[0], hit[1]
            p = p + n * offset
            verts.append(tuple(p))
            pu.append(a * half[0] * sx)
            pv.append(b * half[1])
    faces = []
    for j in range(nz - 1):
        for i in range(nx - 1):
            q = j * nx + i
            faces.append((q, q + 1, q + nx + 1, q + nx))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    for an, vals in (("pu", pu), ("pv", pv)):
        a = me.attributes.new(an, "FLOAT", "POINT")
        a.data.foreach_set("value", vals)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(mat)
    for k, val in props.items():
        ob[k] = float(val)
    ob.visible_shadow = False
    return ob
