# gait.py - generic sagittal walk-cycle keyer shared by hero.py (walk_cycle) and rival.py (walk_cycle).
# Keys EVERY frame (smooth at 60 fps, no stepping), planted feet do not slide (2-bone leg IK in the
# rig's Y/Z plane), hips height follows the leg geometry (compass-gait bob).  Works with quaternion
# (hero) and XYZ-euler (rival) pose bones.  Pure helper: no scene/camera/light changes.
import math
from mathutils import Vector, Quaternion


def axis_local(rig, bname, axis):
    """rig-space axis expressed in the bone's REST frame (pose rotations are applied in that frame)."""
    return (rig.data.bones[bname].matrix_local.to_3x3().inverted() @ Vector(axis)).normalized()


def q_about(rig, bname, axis, ang):
    """local quaternion = rotation about a rig-space axis (in the rest frame) by ang radians."""
    return Quaternion(axis_local(rig, bname, axis), ang)


def loc_local(rig, bname, offset):
    """rig-space translation -> pose-bone location (bone rest axes)."""
    return rig.data.bones[bname].matrix_local.to_3x3().inverted() @ Vector(offset)


def get_q(pb):
    if pb.rotation_mode == "QUATERNION":
        return pb.rotation_quaternion.copy()
    return pb.rotation_euler.to_quaternion()


def set_q(pb, q, frame=None, prev=None):
    if pb.rotation_mode == "QUATERNION":
        pb.rotation_quaternion = q
        if frame is not None:
            pb.keyframe_insert("rotation_quaternion", frame=frame)
    else:
        e = q.to_euler(pb.rotation_mode, prev) if prev is not None else q.to_euler(pb.rotation_mode)
        pb.rotation_euler = e
        if frame is not None:
            pb.keyframe_insert("rotation_euler", frame=frame)
        return e.copy()
    return None


def fwd_angle(dy, dz):
    """forward angle (toward -Y) of a segment direction, measured from straight down."""
    return math.atan2(-dy, -dz)


def leg_ik_2d(H, A, L1, L2):
    """H, A = (y, z) hip and ankle. Returns forward angles (thigh, shin); the knee bends forward."""
    dy, dz = A[0] - H[0], A[1] - H[1]
    d = math.hypot(dy, dz)
    d = min(max(d, abs(L1 - L2) + 1e-4), (L1 + L2) * 0.9995)
    phi = fwd_angle(dy, dz)
    c = (L1 * L1 + d * d - L2 * L2) / (2 * L1 * d)
    pt = phi + math.acos(max(-1.0, min(1.0, c)))
    K = (H[0] - L1 * math.sin(pt), H[1] - L1 * math.cos(pt))
    return pt, fwd_angle(A[0] - K[0], A[1] - K[1])


def _smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def walk(rig, root, f0, f1, bones, speed=0.8, stride=0.8, direction=None, fps=None, duty=0.6, lift=0.05,
         lean=0.0, head_comp=0.7, arm_swing=12.0, arm_lag=0.04, elbow=8.0, elbow_extra=10.0, arm_hang=1.0,
         hip_twist=4.0, chest_twist=4.0, chest_roll=2.0, head_nod=1.5, extra_drop=0.0, toe_drag=14.0,
         heel=8.0, move_root=True, phase=0.0, start=None):
    """Key a walk on `rig` for frames f0..f1 (inclusive).
    bones: dict(hips, spine, chest, neck, head, thigh=(L,R), shin=(L,R), foot=(L,R), upper=(L,R), fore=(L,R)).
    speed m/s, stride = metres per full cycle (two steps).  direction = world (x, y) travel direction
    (None: the root's current facing).  The current pose of spine/arms/head is used as the base pose.
    move_root: key root location/rotation every frame (False = walk in place).  Returns the cycle length (frames)."""
    import bpy
    sc = bpy.context.scene
    fps = fps or (sc.render.fps / sc.render.fps_base)
    T = stride / max(speed, 1e-4)                      # seconds per cycle
    pb = rig.pose.bones
    B = rig.data.bones
    base = {n: get_q(pb[n]) for n in pb.keys()}
    # ---- leg geometry (rest, rig space)
    legs = []
    for s, (th, sh, ft) in enumerate(zip(bones["thigh"], bones["shin"], bones["foot"])):
        h0, k0, a0 = B[th].head_local, B[sh].head_local, B[sh].tail_local
        legs.append(dict(th=th, sh=sh, ft=ft, H=(h0.y, h0.z), A=(a0.y, a0.z),
                         L1=(k0 - h0).length, L2=(a0 - k0).length,
                         pr_t=fwd_angle(k0.y - h0.y, k0.z - h0.z), pr_s=fwd_angle(a0.y - k0.y, a0.z - k0.z),
                         peel=0.6 * B[ft].length * math.sin(math.radians(toe_drag)), side=s))
    hips = bones["hips"]
    hc = B[hips].head_local
    # compass-gait bob + drop so the stance extremes stay reachable (knees never lock)
    S = duty * stride
    worst = 0.0
    for lg in legs:
        Lmax = 0.985 * (lg["L1"] + lg["L2"])
        H0 = lg["H"][1] - lg["A"][1]
        worst = max(worst, H0 - math.sqrt(max(Lmax * Lmax - (S / 2) ** 2, 1e-6)))
    bob = min(0.045, max(0.010, 0.6 * worst))
    drop = max(0.0, worst - bob) + 0.004 + extra_drop
    # ---- root motion
    if direction is None:
        rz = root.rotation_euler.z
        direction = (math.sin(rz), -math.cos(rz))
    dv = Vector((direction[0], direction[1], 0.0))
    if dv.length < 1e-6:
        dv = Vector((0, -1, 0))
    dv.normalize()
    facing = math.atan2(dv.x, -dv.y)
    p0 = Vector(start) if start is not None else root.location.copy()
    up_L, up_R = bones["upper"]
    fo_L, fo_R = bones["fore"]
    prev = {}
    lean_r = math.radians(lean)
    for f in range(int(f0), int(f1) + 1):
        t = (f - f0) / fps
        pL = (t / T + phase) % 1.0
        ph = (pL, (pL + 0.5) % 1.0)
        # hips
        dz = -drop - bob * (0.5 + 0.5 * math.cos(4 * math.pi * (pL - 0.04)))
        tw = -math.radians(hip_twist) * math.cos(2 * math.pi * pL)
        qh = q_about(rig, hips, (0, 0, 1), tw) @ base[hips]
        prev[hips] = set_q(pb[hips], qh, f, prev.get(hips))
        pb[hips].location = loc_local(rig, hips, (0, 0, dz))
        pb[hips].keyframe_insert("location", frame=f)
        # legs (hips pitch is assumed ~0: lean lives in spine/chest)
        for lg in legs:
            p = ph[lg["side"]]
            if p < duty:                       # stance: planted foot slides back in rig space at `speed`
                s = p / duty
                fwd = (S / 2) * (1 - 2 * s)
                k = _smooth((s - 0.78) / 0.22)  # heel peels off at push-off (rotates about the ball)
                toe = -math.radians(heel) * (1 - _smooth(s / 0.18)) + math.radians(toe_drag) * k
                lz = lg["peel"] * k
            else:                              # swing
                s = (p - duty) / (1 - duty)
                e = _smooth(s)
                fwd = (S / 2) * (-1 + 2 * e)
                lz = lift * math.sin(math.pi * s) ** 1.2 + lg["peel"] * (1 - _smooth(s / 0.3))
                toe = math.radians(toe_drag) * (1 - _smooth(s / 0.55)) - math.radians(heel) * _smooth((s - 0.6) / 0.4)
            H = (lg["H"][0], lg["H"][1] + dz)
            A = (lg["A"][0] - fwd, lg["A"][1] + lz)
            pt, ps = leg_ik_2d(H, A, lg["L1"], lg["L2"])
            psi_t = lg["pr_t"] - pt
            psi_s = lg["pr_s"] - ps
            for bn, loc_ang in ((lg["th"], psi_t), (lg["sh"], psi_s - psi_t), (lg["ft"], toe - psi_s)):
                q = q_about(rig, bn, (1, 0, 0), loc_ang)
                prev[bn] = set_q(pb[bn], q, f, prev.get(bn))
        # spine / chest / neck / head
        nod = math.radians(head_nod) * math.cos(4 * math.pi * (pL - 0.08))
        ct = math.radians(chest_twist) * math.cos(2 * math.pi * pL)
        roll = math.radians(chest_roll) * math.sin(2 * math.pi * pL)
        for bn, q in ((bones["spine"], q_about(rig, bones["spine"], (1, 0, 0), lean_r * 0.45)
                       @ q_about(rig, bones["spine"], (0, 0, 1), -tw * 0.6)),
                      (bones["chest"], q_about(rig, bones["chest"], (1, 0, 0), lean_r * 0.55 + nod * 0.3)
                       @ q_about(rig, bones["chest"], (0, 0, 1), ct) @ q_about(rig, bones["chest"], (0, 1, 0), roll)),
                      (bones["neck"], q_about(rig, bones["neck"], (1, 0, 0), -lean_r * head_comp * 0.5)),
                      (bones["head"], q_about(rig, bones["head"], (1, 0, 0), -lean_r * head_comp * 0.5 - nod)
                       @ q_about(rig, bones["head"], (0, 0, 1), -ct * 0.5) @ q_about(rig, bones["head"], (0, 1, 0), -roll * 0.8))):
            prev[bn] = set_q(pb[bn], q @ base[bn], f, prev.get(bn))
        # arms: pendulum opposite to the same-side leg (+ lag), forearm bends a little on the forward swing
        A_sw = math.radians(arm_swing)
        for s, (ub, fb) in enumerate(((up_L, fo_L), (up_R, fo_R))):
            fwd = -A_sw * math.cos(2 * math.pi * (ph[s] - arm_lag))
            hang = -lean_r * arm_hang
            qu = q_about(rig, ub, (1, 0, 0), -fwd + hang) @ base[ub]
            prev[ub] = set_q(pb[ub], qu, f, prev.get(ub))
            bend = math.radians(elbow) + math.radians(elbow_extra) * max(0.0, fwd) / max(A_sw, 1e-6)
            qf = q_about(rig, fb, (1, 0, 0), -bend) @ base[fb]
            prev[fb] = set_q(pb[fb], qf, f, prev.get(fb))
        if move_root:
            root.location = p0 + dv * (speed * t)
            root.rotation_euler = (root.rotation_euler.x, root.rotation_euler.y, facing)
            root.keyframe_insert("location", frame=f)
            root.keyframe_insert("rotation_euler", frame=f)
    return T * fps
