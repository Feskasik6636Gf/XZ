# people.py — notes

Anime-realistic adults (refs: shots 25, 34, 35, 40–46, 49 → `reference2\people_*.png`).
Builds into the current scene: it does not reset the scene and adds no lights, camera or world. Each person takes about 0.1–0.3 s to build (12 people take 1.7 s).
Preview: `blender -b --factory-startup --python lib\people_preview.py -- [lineup,coach,judge,reel,poses,side,fans,walk]`
(the default is lineup,coach,judge → `previews\people_*.png`).

## API
```python
import people as P
p = P.build_person(kind, location=(0,0,0), rotation_z=0.0, seed=0, **opts)
# p: root (empty: move/rotate/scale this), rig, body, parts {"body", "flag", "reel", "tablet", "umbrella", "javelin"},
#    kind, name ("Ppl_<kind><n>"), collection (child of "People"), holds {prop: side}, spec, build_time
P.pose(p, "stand", frame=None, side=None)       # frame -> also inserts keys
P.walk_cycle(p, start_frame, end_frame, speed_m_s=1.3, direction=0.0, fps=None, start_phase=0.0)
P.set_expression(p, "surprised")                # swaps body mesh: neutral smile surprised squint half focused
P.clear_pose(p)
```
Kinds: `coach`, `judge`, `sprinter_blonde`, `sprinter_dark`, `tall_woman`, `javelin`, `fan`.
Options:
- `expression`
- `colors={slot: hex}`: slots are skin, hair, top, top2, bottom, shoes, hat, prop
- `hair`: short, side_part, swept, ponytail, bob, long, curly, cap, hood, bald
- `height` (metres, scales the root)
- `umbrella`: "yellow", "red", "teal", "blue", a hex value, or True. It is held in the right hand.
- coach only: `tablet` (left hand, default on), `headset` (default on)
- judge only: `flag` (default on), `flag_hand` ("R"), `reel` (left hand, default off), `tape` (m), `glasses`, `mustache`
- javelin only: `javelin` (right hand, default on)
- fan only: `sex` ("m"/"f"), `coat` (raincoat, jacket, hoodie), `scale`. Everything else is varied by `seed`.

`direction` is either a heading in radians (same convention as rotation_z, where 0 means walking toward -Y) or an (x, y) vector.
The walk starts from the root's current location. It keys the root (linear), hips location, and all bone quaternions.
The feet are planted using analytic IK, and the walk includes pelvis bob, sway and yaw, chest counter-rotation and arm swing.
Timing uses the scene fps (keys every round(fps/24) frames, with Bezier interpolation in between).
An arm holding an umbrella, tablet or reel keeps holding it while walking.

## Poses
- `stand`: arms holding a prop use their hold pose automatically.
- `walk_a` / `walk_b`: contact poses, left leg forward or right leg forward.
- `set`: sprinter crouch in the blocks. Hands are on the line about 0.3 m in front of the root, and the hips are high.
- `flag_up`: right arm raised; the flag is near vertical.
- `point_flag`: flag arm out to the side and the other hand on the chest, like ref 41.
- `arm_up` (`side=`): one arm straight up, like ref 49.
- `hold_umbrella`, `hold_tablet`, `hold_reel` (`side=`).
- `throw`: javelin withdrawal pose. The right arm is back, the left arm points forward, and the body is in a stride.

## Rig (`Ppl_<kind><n>_Rig`, faces -Y, character's left = +X = `.L`)
root > hips > spine > chest > neck > head;  chest > upper_arm.L/R > forearm.L/R > hand.L/R;
hips > thigh.L/R > shin.L/R > foot.L/R.

All bones use QUATERNION rotation. Armature data is shared by every instance of the same kind, and each instance has its own pose.

Internally, poses are absolute rig-space rotation deltas per bone, converted to local rotations with no depsgraph updates.
`P._apply(p, {bone: Matrix3}, hips_offset, frame)` is available if you need custom poses.

## Objects / look
Each person has these objects:
- `Root` (empty)
- `Rig`
- `Body`: one mesh containing body, clothes, hair, hands, face decals and headset. It has an Armature modifier and an Outline Solidify modifier (vertex group `ppl_ol` sets the line width per part; face decals have none).
- One object per prop, bone-parented to `hand.L` or `hand.R`.

To throw the javelin, clear its parent while keeping its transform, then animate it.

Body parts are rigid "puppet" segments (shoulder caps, limb tubes, hands with 4 fingers and a thumb) with inverted-hull lines at every joint, like the reference.

Shading: a single `T.toon(rim=True)` material (`Ppl_Toon_*`) reads its colour from a face-corner attribute `Col`.
Alpha 0.1–0.8 selects the colour slots stored as object custom properties `ppl_c1..8`.
Props use `Ppl_ToonProp_*` (no rim), face decals use `Ppl_Flat_*`, and lines use `Ppl_Ink_*`. That is 4 shaders for every person in a scene.

Recolour a person by setting `body["ppl_c3"] = (r, g, b)` (linear values).

Meshes are cached per variant (`Ppl_Mesh_*`) and shared. Call `T.screen_space_outlines(cam)` after building for screen-constant lines.

## Limitations
- No finger bones. The hand shape (relaxed, grip or flat) is chosen at build time from the props.
- Rigid segments: very extreme bends show overlapping joints, which is the intended puppet look.
- Raincoat skirts are rigid on the hips, so thighs can graze them during long strides.
- walk_cycle handles straight-line walking only (no running or turning). Chain several calls to change direction.
