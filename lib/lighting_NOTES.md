# lighting.py + toonlib v2 — notes (look-dev)

## Shot recipe
```python
import toonlib as T, lighting as L
# ... build assets (hero/rival/props/stadium/sky) ...
L.setup_lighting(scene)                      # key lamp + lavender ambient world, writes scene["key_dir"/"shadow_dir"/"sun_dir"]
L.render_settings(scene, "final")            # or "preview" (960x540 = 50 %, 16 samples, no motion blur)
L.setup_compositor(scene, cam, sun_object=bpy.data.objects.get("Sky_Sun"))   # call AFTER camera animation is keyed
```

## lighting.py API
- `setup_lighting(scene, sun_dir=T.SUN_DIR, key_dir=None, shadow_dir=None, energy=T.KEY_ENERGY(4.5), ambient=T.AMBIENT(0.1), color="#fff3dc", sky_top/sky_mid/sky_horizon, ambient_color="#c9c6f0", sun_angle_deg=0.6, world=True)` -> `Light_Sun`.
  Cartoon cheat (three directions):
  - `sun_dir`: where the visible sun is (upper-left, behind). Used by the compositor glow/rays and the toon rim.
  - `key_dir` (default `T.key_from_sun(sun_dir, 0.42)`): front-left, low key for the **analytic** cel terminator (faces lit, crescent on the right like ref 07).
  - `shadow_dir` (default `T.key_from_sun(sun_dir, 0.70, 1.0)`): direction of the shadow-casting lamp `Light_Sun` (higher, so cast shadows stay compact).
  World: camera rays see a fallback sky gradient with a sun glow (sky.py's dome covers it); lighting rays get a flat lavender ambient so non-toon materials never go grey. Raytracing/GI off; shadows: filter 1.5, no jitter, 0.5 mm max resolution.
- `render_settings(scene, quality)`: 1920x1080, Standard view / look None, filter 1.5 px (final), 64 samples final / 16 preview, motion blur shutter 0.5 (final only), overscan 3 %.
- `setup_compositor(scene, camera, sun_object=None, haze=0.6, haze_start=8, haze_end=75, haze_color="#d3e8fa", glow=0.8, rays=0.5, bloom=0.35, vignette=0.22, grain=0.009, saturation=1.05, lift=0.06, warm=0.35, screen_outlines=True, outline_strength=0.45, frames=None, rays_depth=150)`.
  Chain: depth haze (0 below 8 m, warms toward the sun) -> radial warm sun glow (veil only on near objects) -> god rays (Glare *Sun Beams* on sky/far pixels near the sun, occluded by geometry) -> bloom (threshold 0.9, warm tint) -> grade (lavender-blue lift in darks, warm highlights, saturation) -> lavender vignette -> animated grain + paper noise.
  Sun screen position is keyframed **every frame** of `frames` (default scene range) on the glow vector socket and on the Sun Beams `Sun Position`; re-run after changing the camera. Also adds the outline-width drivers (below). Re-calling replaces node group `Light_Comp`.
- `sun_screen_pos(scene, camera, sun_object=None)` helper; `key_from_sun(sun_dir, elev, frontal)`.

## toonlib v2 (API frozen; new optional kwargs only)
- `toon(..., paint=False, soft=0.02, hue_keep=0.55, sat_boost=1.05, shadow_value=1.0, rim_col=None, rim_dir=None, hi_amt=0.3, hi_size=0.5, paint_amt=0.035, paint_scale=2.5)`.
  Terminator = smooth analytic N·key (no faceted self-shadow stair-steps); received cast shadows from Shader-to-RGB, trusted away from the lamp terminator. Shadow colour = fill × `shade`, then hue pulled back toward the fill (`hue_keep`, only for saturated fills) and saturation kept (`sat_boost`). Default `SHADE` lightened to `#cac1e0` (hero #dcd8ee -> ~#aaa0d2; skin #c98858 -> ~#9a5d3c). Explicit `shade=` still works.
  Rim: view-space crescent on the sun side, forced to the left half of the screen, tapering at the ends; width ≈ (1-rim_amt)·18 % of silhouette radius. `hi`: hard glossy spot (subtle). `paint=True`: object-space value/temperature noise for backgrounds.
  `threshold` keeps its meaning (0.5 ≈ 72° from key). For a narrower ref-07 crescent on faces use `threshold=0.4`.
- `screen_space_outlines(camera, strength=0.45, ref_dist=4, ref_lens=35)`: simple-expression drivers on every `Outline` solidify: `base * ((dist/lens)/(4/35))^0.45` -> ~10–12 px close-ups (85 mm), ~4 px mediums at 1080p. Per object (origin distance); `base` stored in `ob["outline_base"]`.
- `OUTLINE_EVEN = False` module flag: set True before building rigid hard props for even-offset hulls (spikes on deforming meshes, so off by default). `use_quality_normals` is on.
- `prim("cube", subsurf>0)` is now smooth-shaded (faceted subsurf cubes gave blocky cel shadows). Plain cubes stay flat.
- `add_lineart(collection, thickness=0.004, color="#2a2540", crease_deg=120, taper=True, opacity=0.85, intersections=True, contour=False)`: GP v3 Line Art (works headless), crease + intersection lines, tapered by a GN modifier (`TL_StrokeTaper`), smoothed. Caveat: hull solidify geometry participates, so intersections with a neighbour's hull draw a line offset by the hull thickness; Line Art recomputes per frame (slow on dense crowds — use only on character collections).
- `preview_rig()` now calls `lighting.setup_lighting()` (fallback: plain lamp + gradient, writes `key_dir`/`shadow_dir`).
- Old toonlib kept as `toonlib_v1_backup.py`; smoke test: `lib\toonlib_smoke.py -- main`.

## Previews
`previews\lookdev_medium.png`, `lookdev_close.png` (test set), `lookdev_combo.png`, `lookdev_comboclose.png` (hero/rival/props/stadium/sky), `lookdev_lineart_test.png`. Script: `lib\lookdev_preview.py -- main medium,close,combo,comboclose`.

## Known limitations
- Sun at T.SUN_DIR (30° elevation) is above the frame in typical medium shots, so the glow only washes the top-left and god rays are faint; lower the sun or tilt the camera for ref-05-strength glow.
- Flat faces at grazing angles get a full-face rim (rim is silhouette-based); use `rim=False` on big boxes.
- stadium's own ground material does not show character cast shadows (it doesn't use toon()).
