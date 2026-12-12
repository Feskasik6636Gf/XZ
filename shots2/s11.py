# s11 (38.20-41.00): "Weaker than the oldest woman on Earth." On the sunny field a tiny grandma lifts a dumbbell
# overhead with ease; next to her the hero, bent over, can't lift his.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import sky as SKY, stadium as ST, people as PP, props as PR, hero as H
S = begin(11)
SKY.build_sky()
ST.build_stadium(scoreboard=None, grass_center=(0, -1, 0), grass_radius=(2.0, 9.0))
g = PP.build_person("fan", location=(-0.75, 0, 0), rotation_z=math.radians(12), seed=3, sex="f", hair="curly",
                    colors={"hair": "#e4e2ea", "top": "#8d5fb5", "top2": "#8d5fb5", "bottom": "#5a5470",
                            "shoes": "#3a3550", "skin": "#e8b48e"}, height=1.48, expression="smile")
PP.pose(g, "arm_up", side="R")
bpy.context.view_layer.update()
rig = g["rig"]
hb = rig.pose.bones["hand.R"]
db = PR.build_dumbbell(location=(0, 0, 0), name="Prop_DumbbellGran")
dbo = db if isinstance(db, bpy.types.Object) else (db.get("root") if isinstance(db, dict) else db)
dbo.parent = rig
dbo.parent_type = "BONE"
dbo.parent_bone = "hand.R"
dbo.location = (0, 0.05, 0)
dbo.rotation_euler = (0, 0, math.pi / 2)
h = H.build_hero(location=(0.75, 0.15, 0), rotation_z=math.radians(-15))
for k in ("cuffs", "ankle_cuffs"):
    for sd in (h.get(k) or {}).values():
        for o in (sd if isinstance(sd, (list, tuple)) else [sd]):
            o.hide_render = True
H.pose_preset(h, "bent_over")
H.set_expression(h, "exhausted", frame=1)
PR.build_dumbbell(location=(0.75, -0.45, 0.07), name="Prop_DumbbellHero")
def pos(u, f):
    return Vector((0.2, -4.6, 1.0)).lerp(Vector((0.1, -3.9, 0.95)), ease(u))
cam = make_camera()
key_camera(cam, pos, lambda u, f: Vector((0.0, 0.0, 1.0)), lambda u, f: 35.0, fstop=4.0)
T.screen_space_outlines(cam)
finish(cam, mood="sunny")
