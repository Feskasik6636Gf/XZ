# sky.py: sky + far background

## API
```python
import sky
sky.setup_world_sky()          # optional: replaces the World shader with the same gradient + sun glow
res = sky.build_sky(detail=1.0)  # builds into the current scene, no reset, no lights/camera/compositor
```
`res` keys: `collection` (Sky), `dome`, `sun`, `sun_glow`, `clouds` (collection Sky_Clouds), `cloud_objects`,
`building` (empty `Sky_Building`, parent of the mesh, texts and hedges; move this to relocate it), `trees` (list), `trees_collection`,
`mountains`, `hills`, `far_ground`, `path`.
`detail` (0.3 to 1.0) scales the far-tree count, tree LOD, cloud count and metaball resolution. Build takes about 1.3 s at 1.0 (100 objects).

## Layout (world m)
- Building: front wall at y=35.5, x -29..-1, back at y 45.5. The portico steps reach y 31.1. Faces -Y. Top of the flag is about z 22.
  Plaza (y 30.2..34.8) and path (x -17..-13, y 22.5..30.3) at z=-0.02.
- Trees: group A at x -70..-33, y 30..46 (big trees, close-up group). Groups B/C at y 49..61 behind/right.
  46 low-detail far trees at y 78..150, some on the hills.
- Hills: y 150..215. Mountains: (-46,200) H100, (22,240), (-175,265), (125,285).
- Far ground plane: z=-0.04 from y=22 to 750, so another module's ground at z=0 covers it.
- Dome radius 800. Sun disc (emission strength 9) + glow sprite sit at T.SUN_DIR*700. Clouds 300..650 m away, wisps at z 280..330.
- **Cameras must use clip_end >= 1000** (the preview uses 3000).

## Look
- Every far material is emission-only (`sky.paint`): a fake key light `FAKE_L` from the upper-left-front with soft toon steps
  (shadow / lit / highlight), painterly noise, and aerial haze toward #b9ddf6 based on camera View Distance. The lights in
  the scene do not affect these materials, and they cast no shadows (`visible_shadow=False`).
- Outlines are thin inverted hulls (0.03 to 0.07 m) in darker versions of each fill colour, also hazed.
- Clouds are metaballs converted to meshes with flat lavender undersides. Their soft edges come from alpha (BLENDED render method).
- Bloom and god-rays are left to the compositor. Only the sun disc goes above 1.0.

## Animate
- Clouds: slide `cloud_objects` slowly along +X (the wisps are in the same list).
- Clock hands are part of the building mesh and are static.
