# people_preview.py - preview stills for lib/people.py -> previews/people_*.png (960x540, 16 samples)
# blender -b --factory-startup --python lib\people_preview.py -- [lineup,coach,judge,poses,walk]
import sys, os, time, math
LIB = os.path.dirname(os.path.abspath(__file__))
WD = os.path.dirname(LIB)
sys.path.insert(0, LIB)
for m in ("toonlib", "people"):
    sys.modules.pop(m, None)
import bpy
import toonlib as T
import people as P

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SHOTS = argv[0].split(",") if argv and argv[0] != "-" else ["lineup", "coach", "judge"]
OUT = os.path.join(WD, "previews")
t0 = time.time()
T.reset_scene()
T.preview_rig(sky_top="#7f93b8", sky_bottom="#d9dde6")


def grass_base(nt):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = T.noise(nt, 0.6, tc.outputs["Object"], detail=4.0)
    return T.ramp3(nt, n.outputs["Fac"], [(0.3, "#4fab36"), (0.5, "#5cb83e"), (0.7, "#6cc548")])


ground = T.toon("Prev_Grass", "#5cb83e", base=grass_base, shade=T.lin("#b8c0e8"))
T.prim("grid", "Prev_Ground", ground, loc=(0, 6, 0), size=(40, 40, 1), xs=2, ys=2)

people = {}
times = {}


def build(kind, x, **kw):
    t = time.time()
    p = P.build_person(kind, location=(x, 0, 0), **kw)
    times[p["name"]] = time.time() - t
    return p


lineup = [("coach", {}), ("judge", {}), ("sprinter_blonde", {}), ("sprinter_dark", {}), ("tall_woman", {}),
          ("javelin", {}), ("fan", dict(seed=1, umbrella="yellow")), ("fan", dict(seed=2)),
          ("fan", dict(seed=3, umbrella="red")), ("fan", dict(seed=4)), ("fan", dict(seed=5, umbrella="teal"))]
xs = [(i - (len(lineup) - 1) / 2) * 0.95 for i in range(len(lineup))]
for (kind, kw), x in zip(lineup, xs):
    people.setdefault(kind, []).append(build(kind, x, **kw))
print("BUILD TIMES", {k: round(v, 2) for k, v in times.items()}, "total %.1fs" % (time.time() - t0))
extra = argv[1] if len(argv) > 1 else ""


def shot(name, loc, target, lens):
    cam = T.preview_camera(loc, target, lens)
    try:
        T.screen_space_outlines(cam)
    except Exception as ex:
        print("ssol", ex)
    path = os.path.join(OUT, "people_%s.png" % name)
    T.render_still(path, samples=16)
    print("RENDERED", path, "%.1fs" % (time.time() - t0))


if "lineup" in SHOTS:
    shot("lineup", (0, -11.5, 1.3), (0, 0, 1.0), 35)
if "coach" in SHOTS:
    c = people["coach"][0]
    x = c["root"].location.x
    shot("coach", (x - 0.55, -2.3, 1.62), (x, 0, 1.40), 50)
if "judge" in SHOTS:
    j = people["judge"][0]
    x = j["root"].location.x
    P.pose(j, "point_flag")
    shot("judge", (x - 0.3, -2.6, 1.5), (x - 0.15, 0, 1.35), 45)
if "reel" in SHOTS:       # ref 46: judge with the tape-measure reel, surprised
    for lst in people.values():
        for p in lst:
            for ob in p["collection"].objects:
                ob.hide_render = True
    jr = P.build_person("judge", location=(0, -3, 0), flag=False, reel=True, tape=1.2, expression="surprised")
    shot("judge_reel", (-0.1, -5.0, 1.45), (0.05, -3, 1.3), 50)
if "poses" in SHOTS:
    P.pose(people["sprinter_blonde"][0], "set")
    P.pose(people["sprinter_dark"][0], "walk_a")
    P.pose(people["tall_woman"][0], "arm_up")
    P.pose(people["javelin"][0], "throw")
    P.pose(people["judge"][0], "flag_up")
    P.pose(people["coach"][0], "walk_b")
    shot("poses", (0, -11.5, 1.3), (0, 0, 1.0), 35)
if "side" in SHOTS:      # side views of set / throw / walk contact
    P.pose(people["sprinter_blonde"][0], "set")
    P.pose(people["javelin"][0], "throw")
    P.pose(people["sprinter_dark"][0], "walk_a")
    P.pose(people["tall_woman"][0], "walk_b")
    keep = {people[k][0]["name"]: x for k, x in (("sprinter_blonde", -1.6), ("javelin", 0.0), ("sprinter_dark", 1.6),
                                                  ("tall_woman", 3.2))}
    for lst in people.values():
        for p in lst:
            if p["name"] in keep:
                p["root"].location = (0, keep[p["name"]], 0)
            else:
                for ob in p["collection"].objects:
                    ob.hide_render = True
    shot("side", (-8.0, 0.8, 1.0), (0, 0.8, 0.85), 35)
if "fans" in SHOTS:
    x = people["fan"][2]["root"].location.x
    shot("fans", (x - 0.2, -3.6, 1.55), (x + 0.6, 0, 1.3), 40)
if "walk" in SHOTS:
    w = people["sprinter_dark"][0]
    P.walk_cycle(w, 1, 48, 1.3, 0.0)
    bpy.context.scene.frame_set(13)
    shot("walk", (2.5, -9, 1.2), (0.6, -0.6, 1.0), 35)
print("DONE %.1fs" % (time.time() - t0))
