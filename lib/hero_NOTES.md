# hero.py — "Pip" (CHARACTER agent)

```python
import sys; sys.path.insert(0, LIB); import hero as H
h = H.build_hero(location=(0, 0, 0), rotation_z=0.0)   # builds into the current scene, ~2 s
H.set_expression(h, "angry", frame=10)   # neutral | angry (= "determined") | surprised | strained
H.set_blink(h, 1.0, frame=12)            # 0..1
H.set_look(h, -1.0, frame=12)            # -1 screen-left .. +1 screen-right
H.fist(h, "L", 1.0, frame=10)            # finger curl 0..1 (L/R)
H.pose_preset(h, "flex")                 # rest | flex (double biceps, fists up) | guard (fists at chin)
H.aim_bone(h["rig"], "forearm.L", (0, 0, 1), frame=10)   # point any bone along a world direction
H.reset_pose(h)
```
Everything (without `frame`) sets values only; with `frame` it also inserts keyframes.
`h` also has the same helpers as lambdas: `h["set_expression"]("surprised")`, `h["fist"]("R", 0.5)`.

## Returned dict
`root` (empty Hero_Root: move/rotate the whole character), `rig` (Hero_Rig), `head`, `body`,
`face` {eye_L/R, catch_L/R, lid_L/R, brow_L/R, mouth, teeth, tooth_lines, wrinkle},
`hands` {L,R}, `cuffs` {L,R: [cuff, band, text, scuffs]}, `shoes` {L,R: [...]}, `clothes`
{tank, tank_lines, shorts, shorts_lines, stripe, patch, stitch, folds}, `headband`, `tails` {L,R}, `lines`,
`collection` ("Hero"), `materials`, `expressions`.

## Bones (Hero_Rig, quaternion rotation mode)
root > hips > spine > chest > neck > head > band_tail.L/R (headband tails, rigid)
chest > shoulder.L/R > upper_arm > forearm > hand > f_{index,middle,ring,pinky,thumb}_{1,2}.L/R
hips > thigh.L/R > shin > foot
Finger bones: +X local rotation curls toward the palm (that's what `fist()` does).
Hero faces -Y, hero's left = +X (.L). Head centre z = 1.42, R = 0.30, top ≈ 1.75 m (band ≈ 1.76).

## Construction
- Body: one continuous mesh (lofted torso/neck/arm/leg tubes with muscle bulges → voxel remesh →
  Laplacian smooth), skinned with computed distance weights (smoothed over the mesh) + Armature modifier.
- Clothes: shells cut from the body along smooth iso-lines and offset outward; border ink = tube lines;
  weights copied from the body. Inner muscle lines (neck tendons, collarbones, deltoid, biceps, elbow,
  forearm, knees, calf) = thin tapered tubes on the skin, also skinned.
- Head, cuffs ("500 KG"), shoes, headband tails: rigid, bone-parented. Face parts parented to the head;
  each is a flat mesh on the sphere with shape keys (angry, surprised, strained, blink, look_l, look_r).
  Teeth / tooth lines / brow wrinkles are collapsed in the basis and only appear with "strained".
- Outlines: T.finish inverted hull (head 0.013, body 0.0062, clothes 0.0055, hands 0.0045, props 0.004).
  Deforming meshes have `use_even_offset` off (even offset spikes where elbows/armpits fold).

## Notes / limits
- Never call build_hero twice in one scene without renaming (names get .001 suffixes).
- Extreme arm raises stretch the armpit skin a bit (simple distance weights, no corrective shapes).
- Preview: `lib\hero_preview.py` uses `toonlib_dev` (aliased as toonlib) if it imports, else the frozen
  toonlib plus a front-left key; set env HERO_FROZEN_TOONLIB=1 to force the frozen one.

## v7 additions (SHOTLIST2, hero+strongman agent) - all old calls unchanged
Preview: `blender -b --factory-startup --python lib\char2_preview.py -- hand,hero,rival [shot,...]` -> `previews\char2_*.png`.
Reference frames: `reference2\char_*.png`. Shared walk keyer: `lib\gait.py` (used by hero + rival).
```python
H.set_expression(h, "tired")         # 21/22: half-moon eyes + bar lids, blush, grit-teeth grid, sweat
H.set_expression(h, "exhausted")     # 47: droopy half eyes, worried brows, small open mouth + tongue, blush, sweat
H.set_expression(h, "one_eye_half")  # 20: hero's RIGHT eye (screen-left) half closed, brows skewed
H.set_expression(h, "effort")        # 27: angry eyes/brows + grit mouth + blush + sweat + red anger mark
H.set_eye_half(h, "L", 1.0, frame)   # per-side droop (simple + ECU eyes); H.set_blush / set_sweat / set_stress(h, v)
H.set_talk(h, "a"|"o"|"e"|None, amount, frame); H.talk(h, f0, f1, rate=7)   # 19: additive talk mouths
H.set_eye_detail(h, True, iris="navy"|"stadium"|"crowd", frame=None)       # 18-20 ECU eyes (+ lower-lip detail)
H.pose_preset(h, "pullup", lift=1.0)     # == H.pose_pullup -> returns world bar centre (bar axis = rig X)
H.pose_preset(h, "bent_over")            # 47 hands on knees
H.pose_preset(h, "cuff_strap", amount=0.5)  # 07 right hand wraps the left cuff (amount slides around it)
H.key_pose(h, frame); H.grip_point(h)    # key all bones (rot/loc/scale) / world point inside the fists
H.walk_cycle(h, f0, f1, speed=0.55, direction=(x, y), stride=0.62, heavy=True)  # keys EVERY frame + Hero_Root
ph = H.build_pov_hand("R", location, rotation, scale=1.0, outline=0.0016)        # 12, 13, 16
H.pov_hand_pose(ph, "relaxed"|"reach"|"swipe"|"open"|"fist", frame, amount); H.pov_fingers(ph, curl=..., wrist=...)
```
- New face objects (in `h["face"]`): `blush`, `sweat` (drops A-D), `anger`, `tongue`, `mouth_detail`. New shape keys on the
  old decals: tired/exhausted/one_eye_half/effort/lid_half/talk_a/o/e/stress. All collapse to nothing at value 0.
- ECU eyes: `h["eye_detail"]["eyes"|"lids"][side]` = `Hero_EyeDetail.*` (socket, dark rim, sclera, image iris in slot 3,
  catchlights, lash/crease/lower lines; keys look_l/look_r) + `Hero_EyeDetailLid.*` (keys blink, lid_half, one_eye_half).
  set_blink / set_look / set_expression drive them too. Iris images are numpy-painted (`Hero_Iris_navy|stadium|crowd`).
  Use the detail eyes with neutral/angry/one_eye_half/blink; tired/exhausted/effort use the simple eyes.
- Pull-up: the short arms cannot reach over the 0.6 m head, so the pose stretches upper arm/forearm (bone scale Y
  1.55/1.15; forearm+hand bones now `inherit_scale="NONE"`, no effect at scale 1). Body rises via the `root` bone.
- POV hand: own collection/rig `Hero_POV<side>_*`, voxel-unioned skin (no seams), knuckle/joint lines, wrist creases,
  tendon hints, nails with ink rims (all skinned). Fingers point local +Y, palm -Z, thumb -X (R) / +X (L); soft cel
  (wider AA band) + lavender facing gradient, no cream rim. It is lit by the scene key: aim it so the back of the hand
  faces the key (preview uses rotation z=pi) or set scene["key_dir"] for the shot.
