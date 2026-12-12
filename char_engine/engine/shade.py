"""Toon materials that work the same in Cycles and EEVEE (no Shader-to-RGB).

Shading = flat colour picked by a hard threshold on N.L, where L is one global
light direction kept in the node group "SM_Light" (set_light()).
Everything is emission, so render samples only do antialiasing.
"""
import bpy

LINE = "#1e1a22"
DETAIL = "#b08c7c"

PAL = {
    "skin": ("#f0d6c0", "#c39e8c"),
    "skin_face": ("#f0d6c0", "#c39e8c"),
    "hair": ("#1f1d25", "#121117"),
    "tie": ("#53c3ad", "#3b9886"),
    "tank": ("#5db59c", "#3f8b78"),
    "trim": ("#eaf4ee", "#b9cfc6"),
    "pants": ("#2c2d36", "#1a1a21"),
    "stripe": ("#e9e9ee", "#b4b4bf"),
    "shoe": ("#2e3757", "#1e2440"),
    "sole": ("#e6e1d9", "#b0aaa1"),
    "white": ("#f4f0e8", "#b9b3cb"),
    "eye": ("#f3ede6", "#e0d8cf"),
    "iris": ("#3a2a22", "#3a2a22"),
    "pupil": ("#14100e", "#14100e"),
    "brow": ("#26222a", "#26222a"),
    "mouth": ("#8a5552", "#8a5552"),
    "teeth": ("#f6f2ea", "#f6f2ea"),
    "tongue": ("#c0616f", "#c0616f"),
    "freckle": ("#c39e8c", "#c39e8c"),
}


def srgb2lin(x):
    return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4


def hexc(h, a=1.0):
    h = h.lstrip("#")
    return (*[srgb2lin(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)], a)


# ------------------------------------------------------------------ tiny expression builder
class X:
    """scalar shader expression: X(nt, socket_or_float) with + - * / and helpers"""

    def __init__(self, nt, s):
        self.nt, self.s = nt, s

    def _m(self, op, *args):
        n = self.nt.nodes.new("ShaderNodeMath")
        n.operation = op
        for i, a in enumerate((self,) + args):
            v = a.s if isinstance(a, X) else a
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = float(v)
            else:
                self.nt.links.new(v, n.inputs[i])
        return X(self.nt, n.outputs[0])

    def __add__(s, o): return s._m("ADD", o)
    def __radd__(s, o): return s._m("ADD", o)
    def __sub__(s, o): return s._m("SUBTRACT", o)
    def __rsub__(s, o): return X(s.nt, float(o))._m("SUBTRACT", s) if isinstance(o, (int, float)) else o._m("SUBTRACT", s)
    def __mul__(s, o): return s._m("MULTIPLY", o)
    def __rmul__(s, o): return s._m("MULTIPLY", o)
    def __truediv__(s, o): return s._m("DIVIDE", o)
    def __neg__(s): return s._m("MULTIPLY", -1.0)
    def abs(s): return s._m("ABSOLUTE")
    def min(s, o): return s._m("MINIMUM", o)
    def max(s, o): return s._m("MAXIMUM", o)
    def pow(s, o): return s._m("POWER", o)
    def sqrt(s): return s._m("SQRT")
    def lt(s, o): return s._m("LESS_THAN", o)
    def gt(s, o): return s._m("GREATER_THAN", o)
    def fract(s): return s._m("FRACT")
    def sin(s): return s._m("SINE")
    def clamp(s, a=0.0, b=1.0): return s.max(a).min(b)

    def smooth(s, a, b):
        """smoothstep from a to b (a<b)"""
        n = s.nt.nodes.new("ShaderNodeMapRange")
        n.interpolation_type = "SMOOTHSTEP"
        s.nt.links.new(s.s, n.inputs["Value"])
        n.inputs["From Min"].default_value = a
        n.inputs["From Max"].default_value = b
        return X(s.nt, n.outputs["Result"])


def new_mat(name):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    return m, nt


def rgb(nt, h):
    n = nt.nodes.new("ShaderNodeRGB")
    n.outputs[0].default_value = hexc(h) if isinstance(h, str) else h
    return n.outputs[0]


def mix(nt, fac, a, b):
    """fac 0 -> a, 1 -> b (colours)"""
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type = "RGBA"
    f = fac.s if isinstance(fac, X) else fac
    if isinstance(f, (int, float)):
        n.inputs["Factor"].default_value = f
    else:
        nt.links.new(f, n.inputs["Factor"])
    nt.links.new(a, n.inputs[6])
    nt.links.new(b, n.inputs[7])
    return n.outputs[2]


def attr(nt, name, kind="GEOMETRY"):
    n = nt.nodes.new("ShaderNodeAttribute")
    n.attribute_type = kind
    n.attribute_name = name
    return X(nt, n.outputs["Fac"])


# ------------------------------------------------------------------ global light
def light_group():
    g = bpy.data.node_groups.get("SM_Light")
    if g:
        return g
    g = bpy.data.node_groups.new("SM_Light", "ShaderNodeTree")
    g.interface.new_socket("Lambert", in_out="OUTPUT", socket_type="NodeSocketFloat")
    out = g.nodes.new("NodeGroupOutput")
    geo = g.nodes.new("ShaderNodeNewGeometry")
    ldir = g.nodes.new("ShaderNodeCombineXYZ")
    ldir.name = "LightDir"
    nrm = g.nodes.new("ShaderNodeVectorMath"); nrm.operation = "NORMALIZE"
    g.links.new(ldir.outputs[0], nrm.inputs[0])
    dot = g.nodes.new("ShaderNodeVectorMath"); dot.operation = "DOT_PRODUCT"
    g.links.new(geo.outputs["Normal"], dot.inputs[0])
    g.links.new(nrm.outputs[0], dot.inputs[1])
    g.links.new(dot.outputs["Value"], out.inputs[0])
    set_light((-0.55, -0.8, 0.75))
    return g


def set_light(d):
    g = bpy.data.node_groups.get("SM_Light") or light_group()
    n = g.nodes["LightDir"]
    for i, v in enumerate(d):
        n.inputs[i].default_value = v


def lambert(nt):
    n = nt.nodes.new("ShaderNodeGroup")
    n.node_tree = light_group()
    return X(nt, n.outputs[0])


def finish(nt, color, alpha=None):
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(color, em.inputs["Color"])
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    if alpha is None:
        nt.links.new(em.outputs[0], out.inputs["Surface"])
        return
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    ms = nt.nodes.new("ShaderNodeMixShader")
    a = alpha.s if isinstance(alpha, X) else alpha
    nt.links.new(a, ms.inputs[0])
    nt.links.new(tr.outputs[0], ms.inputs[1])
    nt.links.new(em.outputs[0], ms.inputs[2])
    nt.links.new(ms.outputs[0], out.inputs["Surface"])


def layered(name, base, layers=(), threshold=0.15, lines=(), line_col=LINE, shadow=None):
    """base palette key + list of (mask builder(nt)->X 0/1, key); lines drawn on top"""
    m, nt = new_mat(name)
    lit = rgb(nt, PAL[base][0]); sh = rgb(nt, PAL[base][1])
    for build, key in layers:
        k = build(nt)
        lit = mix(nt, k, lit, rgb(nt, PAL[key][0]))
        sh = mix(nt, k, sh, rgb(nt, PAL[key][1]))
    f = lambert(nt).gt(threshold)
    if shadow is not None:
        f = f * (1.0 - shadow(nt))
    col = mix(nt, f, sh, lit)
    for build in lines:
        col = mix(nt, build(nt), col, rgb(nt, line_col))
    finish(nt, col)
    return m


def toon(name, key, threshold=0.15):
    return layered(name, key, threshold=threshold)


def flat(name, h):
    m, nt = new_mat(name)
    finish(nt, rgb(nt, h))
    return m


def outline_mat(name="SM_Outline", col=LINE):
    """inverted hull: hide the camera-facing (back-facing after flip) side"""
    m, nt = new_mat(name)
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(rgb(nt, col), em.inputs["Color"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    ms = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(geo.outputs["Backfacing"], ms.inputs[0])
    nt.links.new(em.outputs[0], ms.inputs[1])
    nt.links.new(tr.outputs[0], ms.inputs[2])
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(ms.outputs[0], out.inputs["Surface"])
    m.use_backface_culling = True
    try:
        m.surface_render_method = "DITHERED"
    except Exception:
        pass
    return m


def blob_shadow(obj):
    """mask = 1 inside the unit sphere of an empty's local space (fake cast shadow)"""
    def build(nt):
        tc = nt.nodes.new("ShaderNodeTexCoord")
        tc.object = obj
        ln = nt.nodes.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"
        nt.links.new(tc.outputs["Object"], ln.inputs[0])
        return X(nt, ln.outputs["Value"]).lt(1.0)
    return build
