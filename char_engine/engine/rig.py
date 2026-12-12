"""Builds a generated character in Blender from parts.npz + its config:
toon materials (palette from the config), outlines, armature, skin weights, face decals.

    ch = rig.build(npz_path, cfg)
    ch.reset(); poses.stand(ch); ch.face(rig.emotion(ch, "happy"))
"""
import json
import numpy as np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import shade
from .shade import PAL, layered, flat, outline_mat, attr
from . import face as facemod
from .config import params, pair, mixc, line_of, shadow_of
from .rigbase import Character, mesh_from, stroke, add_outline, bone_parent, freckle_patch

PIV0 = (0.0, -0.04, 1.625)
HEAD_PARTS = {"head", "hair", "beard", "moustache", "hat", "glasses"}
OUT_W = {"body": 0.0060, "head": 0.0032, "hair": 0.0055, "beard": 0.0042, "moustache": 0.0026,
         "top": 0.0062, "bottom": 0.0060, "shoes": 0.0050, "belt": 0.0040, "bracelets": 0.0028,
         "hat": 0.0042, "glasses": 0.0011}
SMOOTH = {"shoes": 3, "bottom": 2, "top": 1}

# emotion presets (face decal values; same scales as the six characters)
EMOTIONS = {
    "neutral": dict(eye=dict(open=0.85), brow=dict(), mouth=dict(width=0.9)),
    "happy": dict(eye=dict(open=0.72, squint=0.35), brow=dict(raise_=0.35, arch=0.4),
                  mouth=dict(open=0.4, width=1.05, smile=0.75, teeth_up=1.0, teeth_low=0.4)),
    "angry": dict(eye=dict(open=0.7, tilt=0.9, squint=0.3), brow=dict(raise_=-0.8, tilt=1.2, thick=1.15),
                  mouth=dict(open=0.3, width=0.9, smile=-0.5, teeth_up=1.0, teeth_low=1.0)),
    "scared": dict(eye=dict(open=1.0, iris=0.7), brow=dict(raise_=0.8, tilt=-1.0),
                   mouth=dict(open=0.45, width=0.85, smile=-0.55, teeth_up=0.6, teeth_low=1.0)),
    "calm": dict(eye=dict(open=0.45), brow=dict(raise_=0.1, arch=0.2), mouth=dict(width=0.7, smile=0.3)),
    "surprised": dict(eye=dict(open=1.0, iris=0.8), brow=dict(raise_=1.0, arch=0.8),
                      mouth=dict(open=0.6, width=0.45, round=1.0)),
    "crying": dict(eye=dict(open=0.0, smile=-0.45, squint=0.4), brow=dict(raise_=0.5, tilt=-1.1),
                   mouth=dict(open=0.55, width=0.95, smile=-0.8, teeth_up=1.0), tears=True),
    "sad": dict(eye=dict(open=0.65, tilt=-0.8), brow=dict(raise_=0.2, tilt=-1.0),
                mouth=dict(width=0.65, smile=-0.6), head=dict(pitch=-8)),
    "laughing": dict(eye=dict(open=0.55, squint=0.45), brow=dict(raise_=0.6, arch=0.5),
                     mouth=dict(open=1.0, width=0.85, smile=0.35, teeth_up=0.8, tongue=1.0), head=dict(pitch=12)),
}


def palette(P):
    """fill the shared palette from the config (lit colours given, shadows derived)"""
    skin = P["skin"]; hair = P["hair_col"]
    beard = mixc(hair, "#1e1a22", 0.12)
    top, bot, shoe, acc = P["c_top"], P["c_bottom"], P["c_shoes"], P["c_accent"]
    lum = lambda h: sum(int(h[i:i + 2], 16) for i in (1, 3, 5)) / 765
    sole = "#e6e1d9" if lum(shoe) < 0.55 else "#2e2c36"
    set_ = {
        "skin": pair(skin), "skin_face": pair(skin), "hair": pair(hair), "beard": pair(beard),
        "stubble": pair(mixc(skin, beard, 0.24)), "scar": pair(mixc(skin, "#e8a59a", 0.55)),
        "top": pair(top), "top.trim": pair(acc), "top.collar": pair(mixc(top, "#1e1a22", 0.18)),
        "top.rib": pair(acc), "top.button": pair("#e9d9a8" if lum(top) < 0.6 else "#3a3540"),
        "bottom": pair(bot), "bottom.stripe": pair(acc),
        "shoes": pair(shoe), "shoes.sole": pair(sole), "shoes.band": pair(acc if acc != shoe else sole),
        "belt": pair("#4e2e2a"), "belt.buckle": pair("#a7a4a7"),
        "bracelets": pair(acc), "hat": pair(top), "hat.band": pair(acc), "glasses": pair("#2a2630"),
        "hair.tie": pair(acc), "stool": pair("#b07a4c"), "stool.top": pair("#c99560"),
    }
    PAL.clear()
    PAL.update(set_)
    PAL.update({
        "eye": ("#f3ede6", "#e0d8cf"), "iris": (P["eye_col"],) * 2, "pupil": ("#14100e",) * 2,
        "brow": (mixc(hair, "#1e1a22", 0.35),) * 2,
        "mouth": (mixc(shadow_of(skin), "#5a1a20", 0.55),) * 2, "teeth": ("#f6f2ea",) * 2,
        "tongue": ("#c0616f",) * 2, "freckle": (mixc(skin, "#a0502c", 0.45),) * 2,
        "white": ("#f4f0e8", "#b9b3cb"),
    })
    return {"hair": line_of(hair), "top": line_of(top), "skin": mixc(shadow_of(skin), "#1e1a22", 0.25),
            "bottom": line_of(bot)}


def part_material(name, attrs, lines_col, tag):
    base = {"head": "skin_face", "body": "skin", "moustache": "beard"}.get(name, name)
    layers = []
    for a in attrs:
        if a.startswith("L_"):
            key = a[2:]
            k = key if key in ("hair", "beard", "stubble", "scar") else f"{base}.{key}"
            if k in PAL:
                layers.append((lambda nt, a=a: attr(nt, a).gt(0.0), k))
    lines = [lambda nt, a=a: attr(nt, a).gt(0.0) for a in attrs if a.startswith("N_")]
    lc = lines_col.get({"head": "skin"}.get(name, name), "#1e1a22")
    return layered(f"{tag}_{name}", base, layers, threshold=0.10, lines=lines, line_col=lc)


def build(npz, cfg, tag="CH", with_details=True):
    P = params(cfg)
    scene = bpy.context.scene
    data = np.load(npz)
    bones = json.loads(bytes(data["__bones"]).decode())
    meta = json.loads(bytes(data["__meta"]).decode())
    lines_col = palette(P)
    piv = meta["piv"]; hs = meta["hs"]

    def head_xf(p):
        return tuple(piv[i] + (p[i] - PIV0[i]) * hs for i in range(3))

    ch = Character()
    ch.P = P; ch.meta = meta
    M = {"outline": outline_mat(f"{tag}_Outline"), "eye": facemod.eye_material(f"{tag}_Eye"),
         "brow": facemod.brow_material(f"{tag}_Brow"), "mouth": facemod.mouth_material(f"{tag}_Mouth"),
         "freckle": facemod.freckle_material(f"{tag}_Freckle"), "tear": flat(f"{tag}_Tear", "#9fd8f2")}
    ch.materials = M

    ad = bpy.data.armatures.new(f"{tag}Rig")
    arm = bpy.data.objects.new(tag, ad)
    scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for name, (h, t, parent) in bones.items():
        eb = ad.edit_bones.new(name)
        eb.head = h; eb.tail = t; eb.roll = 0.0
    for name, (h, t, parent) in bones.items():
        if parent:
            ad.edit_bones[name].parent = ad.edit_bones[parent]
            ad.edit_bones[name].use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    ch.arm = arm
    ch.rest = {n: (Vector(h), Vector(t)) for n, (h, t, p) in bones.items()}
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
    arm.hide_render = True

    names = sorted({k.split("__")[0] for k in data.files if not k.startswith("__")})
    for name in names:
        v = data[name + "__v"]; f = data[name + "__f"]
        attrs = {k.split("__a__")[1]: data[k] for k in data.files
                 if k.startswith(name + "__a__") and not k.split("__a__")[1].startswith("w_")}
        me = mesh_from(name, v, f, attrs)
        ob = bpy.data.objects.new(f"{tag}_{name}", me)
        scene.collection.objects.link(ob)
        me.materials.append(part_material(name, list(attrs), lines_col, tag))
        for k in data.files:
            if k.startswith(name + "__a__w_"):
                w = data[k]
                idx = np.nonzero(w > 0.002)[0]
                if not len(idx):
                    continue
                vg = ob.vertex_groups.new(name=k.split("__a__w_")[1])
                for wv in np.unique(np.round(w[idx], 3)):
                    sel = idx[np.round(w[idx], 3) == wv]
                    vg.add(sel.tolist(), float(wv), "REPLACE")
        ch.parts[name] = ob

    # face decals on the head surface (rest pose)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(ch.parts["head"], dg)

    def to_world(mx, mz):
        p = head_xf((mx, 0.0, mz))
        return p[0], p[2]

    ch.blush = []
    for sx, sd in ((1, "L"), (-1, "R")):
        e = facemod.make_patch(f"{tag}_eye.{sd}", (sx * 0.039, 1.711), (0.030, 0.021), sx, bvh, to_world,
                               M["eye"], facemod.EYE_DEFAULT, res=(80, 60), offset=0.0010)
        b = facemod.make_patch(f"{tag}_brow.{sd}", (sx * 0.040, 1.746), (0.038, 0.016), sx, bvh, to_world,
                               M["brow"], facemod.BROW_DEFAULT, res=(80, 34), offset=0.0012)
        ch.eyes.append(e); ch.brows.append(b)
    ch.mouth = facemod.make_patch(f"{tag}_mouth", (0.0, 1.634), (0.028, 0.024), 1, bvh, to_world,
                                  M["mouth"], facemod.MOUTH_DEFAULT, res=(80, 68), offset=0.0010)
    extras = []
    if P["freckles"]:
        extras.append(freckle_patch(M, bvh, to_world))
        extras[-1]["blush"] = 0.0
    ch.tears = []
    for sx in (1, -1):
        pts = []
        for mx, mz in ((0.041, 1.697), (0.044, 1.678), (0.046, 1.660), (0.046, 1.646)):
            p = head_xf((sx * mx, -1.0, mz))
            hit = bvh.ray_cast(Vector((p[0], -1.0, p[2])), Vector((0, 1, 0)))
            if hit[0] is not None:
                pts.append(tuple(hit[0] + hit[1] * 0.0016))
        if len(pts) >= 2:
            t = stroke(f"{tag}_tear", pts, 0.0024 * hs, M["tear"])
            t.hide_render = True
            ch.tears.append(t)

    k = max(0.92, (P["H"] / 1.75) ** 0.5)  # same line weight for kids as for adults
    for name, ob in ch.parts.items():
        if name in SMOOTH:
            sm = ob.modifiers.new("Smooth", "SMOOTH"); sm.factor = 0.5; sm.iterations = SMOOTH[name]
        if name in HEAD_PARTS:
            continue
        mod = ob.modifiers.new("Armature", "ARMATURE"); mod.object = arm
        ob.parent = arm
    for name, ob in ch.parts.items():
        add_outline(ob, OUT_W.get(name, 0.004) * (k if name not in ("head", "glasses") else hs), M["outline"])
    for ob in [ch.parts[n] for n in HEAD_PARTS if n in ch.parts] + ch.eyes + ch.brows + [ch.mouth] + extras + ch.tears:
        bone_parent(ob, arm, "head")
    ch.details = []
    ch.reset()
    return ch


def base_face(P):
    e, b = {}, {}
    if P["eyes"] == "big" or P["child"]:
        e["iris"] = 1.15
    if P["eyes"] == "narrow":
        e["open"] = 0.72; e["squint"] = 0.2
    b["thick"] = {"thin": 0.7, "thick": 1.35}.get(P["brows"], 1.0)
    return e, b


def emotion(ch, name):
    """emotion preset adapted to this character's eyes and brows"""
    emo = EMOTIONS.get(name, EMOTIONS["neutral"])
    be, bb = base_face(ch.P)
    eye = dict(be); eye.update(emo.get("eye", {}))
    if "iris" in be:
        eye["iris"] = be["iris"] * emo.get("eye", {}).get("iris", 1.0)
    if ch.P["eyes"] == "narrow":
        eye["open"] = eye.get("open", 0.85) * 0.8
    brow = dict(emo.get("brow", {})); brow["thick"] = bb["thick"] * emo.get("brow", {}).get("thick", 1.0)
    for t in getattr(ch, "tears", []):
        t.hide_render = not emo.get("tears", False)
    return dict(eye=eye, brow=brow, mouth=dict(emo.get("mouth", {})), head=emo.get("head"))
