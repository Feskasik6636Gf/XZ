"""Renders the six drawn characters with the same orthographic lineup camera as the engine.
    /opt/bvenv/bin/python -I engine/lineup_old.py <out_dir> [pkg ...]"""
import os, sys, importlib
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bpy
from engine.render import LINEUP, LIGHT0, rot_z

OLD = ["strongman", "miko", "blondin", "babushka", "atlet", "zhenshchina"]


def one(pkg, out):
    rig = importlib.import_module(pkg + ".rig"); poses = importlib.import_module(pkg + ".poses")
    stage = importlib.import_module(pkg + ".stage"); shade = importlib.import_module(pkg + ".shade")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    stage.setup(res=LINEUP["res"], samples=8)
    ch = rig.build()
    ch.reset(); poses.stand(ch)
    em = getattr(poses, "EMOTIONS", {}).get("neutral")
    if em:
        try:
            ch.face(em)
        except Exception:
            pass
    shade.set_light(rot_z(LIGHT0, LINEUP["az"]))
    loc = rot_z((0, -8.0, 0), LINEUP["az"])
    cam = stage.camera("cam", (loc[0], loc[1], LINEUP["zc"]), (0, 0, LINEUP["zc"]), 50, sensor=36)
    cam.data.type = "ORTHO"; cam.data.ortho_scale = LINEUP["scale"]; cam.data.sensor_fit = "VERTICAL"
    stage.render(os.path.join(out, pkg + ".png"))


if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    for p in (sys.argv[2:] or OLD):
        one(p, out)
        print("OLD", p, flush=True)
