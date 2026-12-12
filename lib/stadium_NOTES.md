# stadium.py — environment module (Env_)

```python
import sys; sys.path.insert(0, LIB); import toonlib as T, stadium as S
parts = S.build_stadium(detail=1.0, scoreboard=(-5.0, 3.5, 25.0, 1.0),
                        grass_center=(0, -1, 0), grass_radius=(2.0, 9.0))
S.set_scoreboard("21 DAYS")     # any string, auto-fits the panel
```
Builds into the current scene (collection `Env_Stadium`). It doesn't reset the scene or add lights, a camera, a world or a compositor. Build takes about 1.5 s. Pass `scoreboard=None` to skip the board; `detail` scales the 3D grass and clover density (0 = none).

## Layout
- Oval track: centre y = -19, straight from x -40 to 30, inner radius 25 / outer radius 28, so on the back straight it spans y 6..9. A white curb sits on the inner edge.
- Path used by the stands/boards: the back straight from x=-60, then the right curve around (30,-19), 120°.
- Stands start at x = -18 (left/back stays open). Lower tier: 18 rows from y≈10.6. A concourse with a railing. Upper tier: 17 rows. A white arched parapet at y≈26.4, z≈9.5, with 20 flag poles.
- Painted field lines in the ground shader: an oval line, lines at x=3.6 and x=-10, and an arc.

## Parts (dict keys -> objects)
ground, track, curb, stands, crowd, rails, rail_posts, boards, low_walls, banners, banner_poles,
hang_banners, flags (list, Wave modifier = animated), flag_poles, scoreboard (empty `Env_Scoreboard`: move/rotate/scale it),
scoreboard_text (`Env_ScoreText`), grass / clover / flowers (geometry-nodes scatter areas), materials, info.

## Look
- `env_mat()`: one soft cel step with a lavender multiply, a painted noise overlay, then camera-distance haze toward #b9ddf6 (Camera Data "View Distance"). Emission based, so it doesn't depend on light strength.
- Crowd: a 4096x1024 numpy atlas (8 row variants × 96 people: heads, hair/caps, shirts, raised arms, small flags, empty seats), mapped onto one vertical alpha card per seat row with a random variant and offset. About 35 rows, roughly 15k people. Aisles cut through the cards.
- Grass: painted ground (large value blotches, ±6% mowing stripes 4 m wide, big brush strokes, fine hatch, clover patches, lines). The 3D blades reuse the ground shader at their own position, so they blend in with no patch edge. Density falls off as (1-t)^3 around grass_center, about 45k blades. Plus clover and tiny white flowers.
- The stands, crowd, rails and hanging banners don't cast shadows, so they keep the track and field sunny. Boards, poles and the scoreboard do cast them.

## Limitations
- The back of the stands reaches y≈26.4 for x in -18..0, a slight overlap with the building zone (y ≥ 25).
- Track lane lines only read in shots that look down onto the track.
- The crowd is static: there's no per-person animation.
