# Rival "Brick" + props — notes

Files: `lib/rival.py` (character), `lib/props.py` (props), `lib/rival_geo.py` (shared mesh helpers for both;
import path must contain `lib`), `lib/rival_preview.py` (preview stills -> `previews/rival_*.png`).
Neither module resets the scene or adds lights/camera/world. Build time: rival ~21 s, props < 1 s.

## Rival API
```python
import rival as R
d = R.build_rival(location=(1.2, 0.2, 0), rotation_z=0.0)   # collection "Rival"
rig = d["rig"]                                               # armature object "Rival_Rig"
R.pose_reset(rig)            # rest = A-pose (arms ~34 deg out), used for skinning
R.pose_stand(rig)            # relaxed standing (arms down, loose fingers)
centre, rot = R.pose_hold_barbell(rig, height=1.50, forward=0.44, half_width=0.27)  # overhand grip, chest height
import props as P; P.build_barbell(location=centre, rotation=(0, 0, rotation_z))     # bar lands in his hands
R.set_fingers(rig, "L", curl=78, thumb=40)   # degrees per joint, 0 = straight
R.pose_chest_tilt(rig, 4)
```
`pose_hold_barbell` works in rig space and returns the world centre of the bar (bar axis = rig X).
Height 2.30 m to the top of the hair, faces -Y, character's left = +X (`.L`).

Returned dict keys: `root` (empty `Rival_Root`; move/rotate this), `rig`, `body`, `body_lines`, `singlet`, `shorts`,
`belt`, `buckle`, `wraps` [L,R], `hands`, `hand_lines`, `boots`, `head`, `hair`, `ears`, `eye_L/R`, `iris_L/R`,
`brow_L/R`, `mouth`, `face_lines`, `collection`, `materials`.

Face parts are separate objects (head-local space, origin at the head centre, rigid on bone `head`):
animate their location/rotation/scale for brow raises (`Rival_Brow.*`), blinks (scale Z of `Rival_Eye.*` +
`Rival_Iris.*`), small gaze shifts (`Rival_Iris.*`, a few mm only: the iris is pre-clipped to the eye).

## Bones (`Rival_Rig`)
root > hips > spine > chest > neck > head
chest > upper_arm.L/R > forearm.L/R > hand.L/R > {index, middle, ring, pinky, thumb}.01/.02/.03.L/R
hips > thigh.L/R > shin.L/R > foot.L/R
Hand and finger bones: local Z points to the palm, so +X rotation curls a finger (see `set_fingers`).

## Build notes
- Body: one metaball union of ~50 muscle ellipsoids (traps, delts, pecs, lats, biceps/triceps, forearms, quads,
  teardrop, calves...) converted to a mesh + Taubin smoothing. Skin weights come from the same muscle fields.
- Clothing: singlet / shorts are cut from the body mesh along smooth iso-lines (clean edges) and offset outward,
  with swept white trims; belt and wrist wraps are ray-cast lofts around the body. Everything carries body weights.
- Head: shaped superellipsoid (square jaw, brow ridge, nose, chin) with a stubble region cut into it; flat-top hair
  shell; face features projected onto the head surface. Inner muscle lines = thin tapered ribbons on the surface.
- Materials: `T.toon(rim=True, hi=True)`, skin `#c98858` with warm-lavender shade `#c2a6ba`. Outlines: toonlib
  inverted hull (body 5.8 mm, head 4.5 mm, small parts 2.5 mm). All names prefixed `Rival_`.

## Props API (collection "Props", names `Prop_*`, rigid: animate the returned root empty)
- `build_barbell(location, rotation, plates=4, name="Prop_Barbell", plate_radius=0.225)` bar along local X,
  radius 0.018, knurled grip |x| 0.12–0.50, plates from |x| 0.704 outward, red clamp levers.
- `build_cuff(label="500 KG", location, rotation, inner_radius=0.0475)` limb axis = local Z, label block faces
  local -Y, orange band, buckle on +X side. For a forearm pointing along X: rotation=(0, pi/2, 0).
- `build_dumbbell(location, rotation)` hex dumbbell along X (~0.38 m). `build_kettlebell(location, rotation)`.

## Limitations
- Rest pose is an A-pose; extreme arm raises (> 120 deg) will pinch the delts/traps (field-based weights, no
  corrective shapes). Fingers are only curl-rigged (no spread).
- Hair shell's open edge can show a short dark hull sliver at the temple in some angles.
- Face decals hug the rest-head surface; do not scale the head non-uniformly.

## v7 additions (SHOTLIST2, hero+strongman agent)
Rival poses are rig-space, euler (XYZ) like the old ones; key them with `R.key_pose(rig, frame)`.
```python
R.set_expression(d, "grin")                       # already existed (05 / 52)
loc, rot = R.pose_hammer_swing(rig, "a"|"b"|"c" or 0..2)   # 02/04: bar held at ONE end like a hammer
bar = P.build_barbell(...); bar.location, bar.rotation_euler = loc, rot
R.hammer_swing_anim(d, bar, f0, f1, ease_in=1.8)  # keys rig + bar EVERY frame (slow wind-up, fast strike)
bars = R.hold_bent_bars(d)                        # 05: poses + builds Prop_BentBar.L/R parented to the hands
R.pose_bent_bars(rig) / R.build_bent_bar(matrix_world)      # same, separately
R.pose_wipe_forehead(rig, t)                      # 51: t 0 (right temple) .. 1 (swept across)
loc, rot = R.pose_overhead_press(rig, t)          # 52: t 0 front rack .. 1 lockout above the head
R.walk_cycle(d, f0, f1, speed=1.15, direction=(x, y), stride=1.15)   # 35: keys every frame + Rival_Root
```
- Swing grip: left hand at the near-plate end, right hand 17 cm further along; bar centre = grip + 0.555 m along the bar.
  Wide bent-knee stance (`_legs_stance`) and torso twist are part of each swing pose (stance=False to skip).
- Walk: planted feet do not slide (2-bone leg IK), hips bob from the leg geometry, arms swing on top of pose_stand.
- Ref note: in the reference his wrist wraps are gold and the hands chalk-white; ours stay white wraps (unchanged).
