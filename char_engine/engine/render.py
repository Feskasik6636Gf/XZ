"""Renders one generated character: 10 views + 6 poses, transparent PNGs, and a contact sheet.

    /opt/bvenv/bin/python -I engine/render.py <char_dir> [--samples=8] [--views=a,b] [--poses=a,b]
<char_dir> holds config.json and parts.npz (made by body.py).
"""
import os, sys, json, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bpy
from mathutils import Vector

from engine import rig, stage, shade, poses as P_

VIEWS = ["front", "back", "left", "right", "34_left", "34_right", "face", "face_34", "top", "bottom", "lineup"]
LINEUP = dict(scale=2.3, zc=1.10, res=(560, 1150), az=-12)   # orthographic, same for every character
POSES = ["stand", "walk", "run", "sit", "arms_up", "surprised"]
LIGHT0 = (-0.55, -0.8, 0.75)


# ------------------------------------------------------------------ poses
def ground(ch):
    """drop/raise the hips so the lowest foot touches the floor"""
    bpy.context.view_layer.update()
    low = 1e9
    for sd in ("L", "R"):
        toe_r = ch.rest[f"foot.{sd}"][1].z; an_r = ch.rest[f"foot.{sd}"][0].z
        low = min(low, ch.tail_world(f"foot.{sd}").z - toe_r, ch.head_world(f"foot.{sd}").z - an_r)
    hb = ch.pb("hips")
    hb.location = (hb.location[0], hb.location[1] - low, hb.location[2])
    bpy.context.view_layer.update()


def base(ch):
    if ch.P["age"] == "old":
        P_.torso(ch, bend=10)
        P_.head(ch, pitch=8)


def stand(ch):
    base(ch)
    out = 0.12 + 0.25 * ch.P["fat"] + 0.15 * ch.P["mus"]
    P_.arm(ch, "L", (out, 0.05, -1), (out * 0.5, -0.12, -1))
    P_.arm(ch, "R", (out, 0.05, -1), (out * 0.5, -0.12, -1))
    P_.open_hand(ch, "L"); P_.open_hand(ch, "R")


def walk(ch):
    base(ch)
    P_.leg(ch, "L", (0.02, -0.36, -0.93), (0.0, 0.02, -1.0), (0.0, -0.85, -0.2))
    P_.leg(ch, "R", (0.02, 0.30, -0.95), (0.0, 0.62, -0.78), (0.0, -0.55, -0.83))
    o = 0.12 + 0.25 * ch.P["fat"]
    P_.arm(ch, "R", (o, -0.38, -0.92), (o * 0.4, -0.62, -0.78))
    P_.arm(ch, "L", (o, 0.32, -0.94), (o * 0.4, 0.18, -0.98))
    P_.open_hand(ch, "L"); P_.open_hand(ch, "R")
    P_.torso(ch, twist=-5)
    ground(ch)


def run(ch):
    P_.torso(ch, bend=14)
    P_.head(ch, pitch=10)
    P_.leg(ch, "L", (0.02, -0.78, -0.62), (0.0, 0.18, -0.98), (0.0, -0.9, -0.3))
    P_.leg(ch, "R", (0.02, 0.42, -0.90), (0.0, 0.88, -0.45), (0.0, 0.2, -0.98))
    o = 0.15 + 0.25 * ch.P["fat"]
    P_.arm(ch, "R", (o, -0.55, -0.82), (0.0, -0.78, 0.62))
    P_.arm(ch, "L", (o, 0.62, -0.78), (0.0, 0.30, 0.95))
    P_.fist(ch, "L", 0.8); P_.fist(ch, "R", 0.8)
    ground(ch)


def sit(ch):
    base(ch)
    for sd in ("L", "R"):
        P_.leg(ch, sd, (0.10, -0.99, -0.06), (0.02, 0.06, -1.0), (0.0, -0.92, -0.25))
    ground(ch)
    P_.torso(ch, bend=6)
    P_.arm(ch, "L", (0.18, -0.28, -0.94), (-0.05, -0.80, -0.60))
    P_.arm(ch, "R", (0.18, -0.28, -0.94), (-0.05, -0.80, -0.60))
    P_.open_hand(ch, "L"); P_.open_hand(ch, "R")


def arms_up(ch):
    P_.arm(ch, "L", (0.75, 0.05, 0.62), (0.25, 0.0, 1), (0.1, 0, 1))
    P_.arm(ch, "R", (0.75, 0.05, 0.62), (0.25, 0.0, 1), (0.1, 0, 1))
    P_.open_hand(ch, "L", 1); P_.open_hand(ch, "R", 1)
    P_.head(ch, pitch=10)


def surprised(ch):
    P_.torso(ch, bend=-6)
    P_.arm(ch, "L", (0.55, -0.35, -0.75), (-0.15, -0.45, 0.88), (0.0, -0.3, 1))
    P_.arm(ch, "R", (0.55, -0.35, -0.75), (-0.15, -0.45, 0.88), (0.0, -0.3, 1))
    P_.open_hand(ch, "L", 1); P_.open_hand(ch, "R", 1)
    P_.head(ch, pitch=4, roll=-4)


POSE_FN = {"stand": stand, "walk": walk, "run": run, "sit": sit, "arms_up": arms_up, "surprised": surprised}
POSE_EMO = {"arms_up": "happy", "surprised": "surprised", "run": None, "sit": None}
POSE_AZ = {"stand": -25, "walk": -62, "run": -70, "sit": -35, "arms_up": -15, "surprised": -20}


# ------------------------------------------------------------------ cameras
def rot_z(d, a):
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return (d[0] * c - d[1] * s, d[0] * s + d[1] * c, d[2])


def cam_for(ch, view):
    H = ch.P["H"]; piv = ch.meta["piv"]; hs = ch.meta["hs"]
    t = math.tan(math.atan(18 / 50))
    full_d = (H * 1.18 / 2) / t
    hw = ch.head_world("head")
    face_c = (hw.x, hw.y - 0.03, hw.z + 0.115 * hs)
    face_d = (0.46 * hs / 2) / t
    az, elev, tgt, d, res = 0, 0, (0, 0, H * 0.5), full_d, (640, 960)
    if view == "back":
        az = 180
    elif view == "left":
        az = 90
    elif view == "right":
        az = -90
    elif view == "34_left":
        az = 45
    elif view == "34_right":
        az = -45
    elif view == "face":
        tgt, d, res = face_c, face_d, (720, 720)
    elif view == "face_34":
        az, tgt, d, res = -35, face_c, face_d, (720, 720)
    elif view == "top":
        az, elev, tgt = -20, 62, (0, 0, H * 0.42)
    elif view == "bottom":
        az, elev, tgt = -15, -20, (0, 0, H * 0.56)
    elif view.startswith("pose:"):
        az = POSE_AZ.get(view[5:], -25)
    e = math.radians(elev)
    off = rot_z((0, -math.cos(e) * d, math.sin(e) * d), az)
    loc = tuple(tgt[i] + off[i] for i in range(3))
    return loc, tgt, res, az


def shoot_lineup(path):
    L = LINEUP
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = L["res"]
    shade.set_light(rot_z(LIGHT0, L["az"]))
    loc = rot_z((0, -8.0, 0), L["az"])
    cam = stage.camera("cam", (loc[0], loc[1], L["zc"]), (0, 0, L["zc"]), 50, sensor=36)
    cam.data.type = "ORTHO"; cam.data.ortho_scale = L["scale"]; cam.data.sensor_fit = "VERTICAL"
    stage.render(path)
    bpy.data.objects.remove(cam)


def shoot(ch, path, view, samples):
    if view == "lineup":
        return shoot_lineup(path)
    loc, tgt, res, az = cam_for(ch, view)
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = res
    shade.set_light(rot_z(LIGHT0, az))
    cam = stage.camera("cam", loc, tgt, 50, sensor=36)
    cam.data.sensor_fit = "VERTICAL" if res[1] > res[0] else "AUTO"
    if res[1] > res[0]:
        cam.data.sensor_height = 36
    stage.render(path)
    bpy.data.objects.remove(cam)


def make_stool(ch):
    import bmesh
    me = bpy.data.meshes.new("stool")
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new("stool", me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(shade.toon("Stool", "stool", 0.10))
    rig.add_outline(ob, 0.006, ch.materials["outline"])
    ob.hide_render = True
    bv = ob.modifiers.new("bevel", "BEVEL"); bv.width = 0.012; bv.segments = 3
    ob.modifiers.move(len(ob.modifiers) - 1, 0)
    return ob


def apply_face(ch, emo_name):
    e = rig.emotion(ch, emo_name)
    ch.face(e)
    if e.get("head"):
        P_.head(ch, **e["head"])


def render_all(cdir, samples=8, views=None, poses=None):
    cfg = json.load(open(os.path.join(cdir, "config.json")))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    stage.setup(res=(640, 960), samples=samples)
    ch = rig.build(os.path.join(cdir, "parts.npz"), cfg)
    stool = make_stool(ch)
    emo = cfg.get("emotion", "neutral")
    os.makedirs(os.path.join(cdir, "views"), exist_ok=True)
    os.makedirs(os.path.join(cdir, "poses"), exist_ok=True)
    out = []
    for v in (views if views is not None else VIEWS):
        ch.reset(); stand(ch); apply_face(ch, emo)
        p = os.path.join(cdir, "views", f"{v}.png"); shoot(ch, p, v, samples); out.append(p)
        print("VIEW", v, flush=True)
    for name in (poses if poses is not None else POSES):
        ch.reset(); POSE_FN[name](ch)
        e = POSE_EMO.get(name, emo) or emo
        apply_face(ch, e)
        stool.hide_render = name != "sit"
        if name == "sit":
            bpy.context.view_layer.update()
            hz = ch.head_world("hips").z - 0.085 * ch.meta["zf"]
            stool.location = (0, 0.04 * ch.meta["wf"], hz / 2)
            stool.scale = (0.34 * ch.meta["wf"], 0.30 * ch.meta["wf"], hz)
        p = os.path.join(cdir, "poses", f"{name}.png"); shoot(ch, p, "pose:" + name, samples); out.append(p)
        stool.hide_render = True
        print("POSE", name, flush=True)
    return out


def contact_sheet(cdir, out=None):
    from PIL import Image, ImageDraw
    files = [("views", v) for v in VIEWS] + [("poses", p) for p in POSES]
    ims = []
    for sub, n in files:
        f = os.path.join(cdir, sub, n + ".png")
        if os.path.exists(f):
            ims.append((n, Image.open(f).convert("RGBA")))
    if not ims:
        return
    cw, chh = 240, 330
    cols = 8
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cw * cols, chh * rows), "#d9dde3")
    dr = ImageDraw.Draw(sheet)
    for i, (n, im) in enumerate(ims):
        sc = min(cw / im.width, (chh - 22) / im.height)
        im2 = im.resize((int(im.width * sc), int(im.height * sc)), Image.LANCZOS)
        x = (i % cols) * cw + (cw - im2.width) // 2; y = (i // cols) * chh
        sheet.paste(im2, (x, y + 2), im2)
        dr.text(((i % cols) * cw + 6, y + chh - 18), n, fill="#333")
    sheet.save(out or os.path.join(cdir, "sheet.jpg"), quality=88)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opt = dict(a[2:].split("=", 1) for a in sys.argv[1:] if a.startswith("--") and "=" in a)
    vs = opt["views"].split(",") if "views" in opt else None
    ps = opt["poses"].split(",") if "poses" in opt else None
    if vs == [""]:
        vs = []
    if ps == [""]:
        ps = []
    render_all(args[0], int(opt.get("samples", 8)), vs, ps)
    contact_sheet(args[0])
