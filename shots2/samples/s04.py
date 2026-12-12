# s04 (5.93-8.13 s): STRONGMAN (left foreground, waist up) swings the barbell into HERO (right, unmoved);
# the far plates smash off on impact: glassy shockwave ring, iron shards, grass clods, camera shake. Stands behind.
# EDIT: white flash 5.83-5.96 s (the cut into this shot), optional fx\smear_arc swoosh on the first 0.2 s.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import sky as SKY, stadium as ST, rival as R, props as P, props2 as P2, hero as H
import a_util as A

S = begin(4)
SKY.build_sky()
ST.build_stadium(scoreboard=None, grass_center=(0.0, -1.5, 0.0), grass_radius=(2.0, 9.0))

h = H.build_hero(location=(0.0, 0.0, 0.0), rotation_z=math.radians(28))
H.set_expression(h, "angry", frame=1)
H.set_look(h, -0.6, frame=1)
H.set_blink(h, 0.0, frame=30); H.set_blink(h, 1.0, frame=32); H.set_blink(h, 0.0, frame=35)

TH = math.radians(32)
# strike low, at the hero's CHEST (ref 04): runtime override of the swing grip heights (lib file untouched)
R.SWING["c"] = dict(R.SWING["c"], G=(0.03, -0.50, 1.00))
R.SWING["b"] = dict(R.SWING["b"], G=(-0.18, -0.48, 1.04))
IMP = 6                                   # impact frame (~6.15 s)
d = R.build_rival(location=(0.0, 0.0, 0.0), rotation_z=TH)
A.gold_wraps(d)
R.set_expression(d, "grin")
rig = d["rig"]
root = d["root"]
HEAD = Vector((0.0, 0.0, 1.42))
PLATE_X = 0.81                            # far plate stack centre along the bar (local X)


def phase(f):                             # anticipation pull-back, fast strike, overshoot + settle
    if f <= IMP:
        u = (f - 1) / (IMP - 1)
        return 1.30 - 0.12 * math.sin(u * math.pi) * (1 - u) + 0.70 * ease_in(u)
    return 2.0 + 0.05 * math.exp(-(f - IMP) / 4.0) * math.sin((f - IMP) / 1.8)


def rz(f):                                # whole body turns through the swing
    if f <= IMP:
        u = (f - 1) / (IMP - 1)
        return TH - math.radians(22) * (1 - ease_in(u)) + math.radians(6) * ease_in(u)
    return TH + math.radians(6) + math.radians(4) * (1 - math.exp(-(f - IMP) / 5.0))


def pose_at(f):
    root.rotation_euler = (0, 0, rz(f))
    bpy.context.view_layer.update()
    return R.pose_hammer_swing(rig, phase(f))


def plate_c(loc, rot):
    return Vector(loc) + rot.to_matrix() @ Vector((PLATE_X, 0, 0))


# place him so at impact the plates stop IN FRONT of the hero's face/chest (toward the camera), never through him
root.location = (0, 0, 0)
loc, rot = pose_at(IMP)
dw = rot.to_matrix() @ Vector((1, 0, 0))
pc = Vector(loc) - dw * 0.555 + dw * 0.95        # bar point that passes the hero
goal = Vector((0.0, -0.45, 0.0))                  # 0.45 m in front of his torso (camera side)
root.location = (goal.x - pc.x, goal.y - pc.y, 0.0)
bpy.context.view_layer.update()

bar = P.build_barbell(location=(0, 0, 0), plates=4, plate_radius=0.25)
dmin = 1e9
for f in range(1, S.n24 + 1):
    loc, rot = pose_at(f)
    root.keyframe_insert("rotation_euler", frame=f)
    R.key_pose(rig, f)
    bar.location, bar.rotation_euler = loc, rot
    bar.keyframe_insert("location", frame=f)
    bar.keyframe_insert("rotation_euler", frame=f)
    if f <= IMP:
        dmin = min(dmin, (plate_c(loc, rot) - HEAD).length)
print("CLEARANCE min plate-head %.3f m (need > %.2f)" % (dmin, 0.25 + 0.35))
_l, _r = pose_at(IMP)
impact = Vector(_l) + _r.to_matrix() @ Vector((-PLATE_X, 0, 0))   # near plates (strongman side) = glassy disc

# hero flinch: brows pop, head snaps back + wobbles, chest leans away, blink
hr = h["rig"]
H.set_expression(h, "angry", frame=IMP)
H.set_expression(h, "surprised", frame=IMP + 2)
H.set_expression(h, "surprised", frame=IMP + 6)
H.set_expression(h, "angry", frame=IMP + 12)
H.set_blink(h, 0.0, frame=IMP); H.set_blink(h, 1.0, frame=IMP + 1); H.set_blink(h, 0.0, frame=IMP + 4)
for f in range(1, S.n24 + 1):
    k = 0.0 if f < IMP else math.exp(-(f - IMP) / 6.0)
    hb, cb = hr.pose.bones["head"], hr.pose.bones["chest"]
    hb.rotation_quaternion = Quaternion((1, 0, 0), -0.22 * k * math.cos((f - IMP) / 1.3)) @ \
        Quaternion((0, 0, 1), 0.12 * k * math.sin((f - IMP) / 1.7))
    cb.rotation_quaternion = Quaternion((1, 0, 0), -0.10 * k)
    hb.keyframe_insert("rotation_quaternion", frame=f)
    cb.keyframe_insert("rotation_quaternion", frame=f)
# far plates fly off at impact
bpy.context.scene.frame_set(IMP)
orig = [c for c in bar.children if "_Plate.L" in c.name or "_Clamp.L" in c.name or "_Lever.L" in c.name]
plates = A.copy_detached(orig)
A.key_vis(orig, IMP, True); A.key_vis(orig, IMP + 1, False)
A.key_vis(plates, IMP, False); A.key_vis(plates, IMP + 1, True)
rng = __import__("random").Random(3)
for i, o in enumerate(plates):
    p0 = o.location.copy()
    r0 = o.rotation_euler.copy()
    v = Vector((rng.uniform(1.0, 3.0), rng.uniform(-2.5, -0.5), rng.uniform(2.0, 4.5)))
    w = Vector((rng.uniform(-9, 9), rng.uniform(-9, 9), rng.uniform(-6, 6)))
    for f in range(IMP, S.n24 + 1, 2):
        t = (f - IMP) / 24.0
        o.location = p0 + v * t + Vector((0, 0, -4.9 * t * t))
        o.rotation_euler = (r0.x + w.x * t, r0.y + w.y * t, r0.z + w.z * t)
        o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_euler", frame=f)

deb = P2.build_debris(location=tuple(impact), n_frag=18, n_clod=12, n_puff=4, ring=True)
P2.animate_debris(deb, f0=IMP, frames=40, fps=24, speed=3.5, ring_frames=6, ring_radius=0.75)
gr = P2.build_debris(location=(0.4, -0.6, 0.05), name="Prop_DebrisGrass", n_frag=4, n_clod=16, n_puff=3, ring=False, seed=9)
P2.animate_debris(gr, f0=IMP + 18, frames=30, fps=24, speed=3.0, seed=8)
for dd, f0 in ((deb, IMP), (gr, IMP + 18)):
    objs = list(dd["root"].children_recursive)
    A.key_vis(objs, f0 - 1, False); A.key_vis(objs, f0, True)

cam = make_camera()
base = Vector((-0.35, -3.2, 1.25))
key_camera(cam,
           lambda u, f: base + (shake(f, 0.06 * math.exp(-(f - IMP) / 5.0), 2.0) if f >= IMP else Vector()),
           lambda u, f: Vector((-0.75, 0.0, 1.35)),
           lambda u, f: 32.0, fstop=4.0, focus_fn=lambda u, f: 3.2)
# screen-space check: the bar must stay below the hero's chin on every frame
from bpy_extras.object_utils import world_to_camera_view as w2c
sc_ = bpy.context.scene
mm = 9.0
for f in range(1, S.n24 + 1):
    sc_.frame_set(f)
    chin = w2c(sc_, cam, h["head"].matrix_world.translation - Vector((0, 0, 0.30)))
    M = bar.matrix_world
    for i in range(41):
        p = w2c(sc_, cam, M @ Vector((-0.70 + 1.62 * i / 40.0, 0, 0)))
        if abs(p.x - chin.x) < 0.07:
            mm = min(mm, chin.y - p.y)
print("SCREEN min chin-bar margin %.3f (must be > 0)" % mm)
sc_.frame_set(1)
finish(cam, mood="sunny", comp=dict(rays=0.5, glow=0.3))
