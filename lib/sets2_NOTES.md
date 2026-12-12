# sets2.py: SHOTLIST2 environments (plus v2 extensions to stadium.py and sky.py)

All the old calls still work: `build_stadium()`, `build_sky()` and `set_scoreboard()` render the same as before.
Everything here builds into the current scene. Collection `Env_Sets2`, object prefix `Env_`. Build time is a few seconds.
Reference frames: `reference2\env_<shot>.png`. Previews: `lib\sets2_preview.py -- <name>` writes `previews\env_<name>.png`
(names: sunny, overcast, sunset, wet, wetdown, board, giant, blocks, extras, aerial).

## Shot recipe (call order matters)
```python
SKY.build_sky(mood="overcast")                     # or build the sky, then let setup_mood switch it
S.build_stadium(variant="overcast")                # optional
S2.build_wet_track((-6, 6, -40, 30), 0.45, seed=3) # optional
info = S2.setup_mood(sc, "overcast")               # sky dome/sun/clouds + env haze/tint + Light_Sun + world
L.render_settings(sc, "preview")                   # (this switches ray tracing off...)
S2.enable_reflections(sc, probe_loc=(x, y, 1.2))   # ...so call this AFTER it, whenever puddles are visible
L.setup_compositor(sc, cam, sun_object=bpy.data.objects.get("Sky_Sun"), **info["comp"])
S2.mood_grade(sc, "overcast")                      # optional final warm/cool multiply over the compositor
```

## Moods (`setup_mood(scene, mood, sun_dir=None, shadow_mode="front"|"back")`)
- `sunny`: the existing look. `comp` holds the v6 grade from shots_v4.
- `overcast` (shots 25–29, 34–36, 48–51): a grey-blue dome with two layers of soft painted stratus. The sun disc, glow and
  3D clouds are hidden. Soft shadows (9°), cel steps flattened through `scene["env_flat"]=0.55`, cool haze, no rays.
- `sunset` (shots 37–47): a low sun (elevation 7.5°) at the back left. The dome runs cream-gold → peach → lavender with gold-edged
  cloud bands. Warm key, energy 6, long shadows. `shadow_mode="back"` throws the shadows toward the camera.
- `MOODS[m]["comp"]` holds the recommended `L.setup_compositor` kwargs (also returned as `info["comp"]`).
- The mood hooks live in the materials. `stadium.env_mat` and `sky.paint/ink` read `scene["env_horizon"]` (haze colour),
  `["env_tint"]` (multiply) and `["env_flat"]` through View-Layer attributes. When these are unset the output is unchanged.
- sky.py additions: `set_sky_mood(mood)`, `setup_world_sky_mood()`, `sky_color_tree()`, `MOOD_SUN`, `build_town()`
  (cream houses with red roofs, refs 10/11) and `build_sky(detail, mood=None, town=False)`.

## Wet track (`build_wet_track(extent, puddle_density, seed, ...)`)
- `extent=(x0,x1,y0,y1)` builds a straight track patch. `axis="y"` means the lanes run along Y. `lanes` or `lane_width` set the lanes.
  `oval=True` also makes the stadium's `Env_Track` wet. `extent=None` gives only the oval.
- The water is a raytraced mirror (Glossy, roughness 0) with a cool tint, a thin dark outer line, a wobbly light meniscus line,
  a darker wet ring around each puddle and faint sheen streaks. The track gets speckles and lane lines. Cel cast shadows fall on both track and water.
- `puddle_scale` (1 = long puddles for wides; 2–3 for close-ups like shot 31). `wetness`, `rain` (rings inside the puddles),
  `ripples=[(x, y, r)]` (rings around the feet; animated from `frame` by a driver, `animate=False` freezes them).
- `footprints=True` or a list of `(x, y, heading_deg)`. `footprint_trail(start, end)` makes the list. `build_footprints()` makes decals
  (some water-filled).
- Reflections come from EEVEE screen tracing (for anything on screen) plus a 2048 sphere probe `Env_ReflProbe` (for off-screen things:
  the sky, the building, the board). Put `probe_loc` about 1.2 m above the main puddles. `parallax` ≈ the distance to what gets reflected.
  Objects whose names start with Hero_/Rival_/People_/Prop_ are hidden from the probe. Planar probes don't work headless in 5.2.

## Stadium v2 (`build_stadium(..., variant=None)`)
- `variant="overcast"` (shots 26/27/29/39/45): empty blue chair-back cards (with white diagonal seat patterns), a sparse crowd in
  raincoats in groups (front rows first) under yellow and orange umbrellas, 1.5 m white stairs, and tall banner pillars (white, blue,
  yellow and green, with pictograms). Overrides: `crowd="dense"|"sparse"|"none"`, `crowd_density`, `chairs`, `pillars`, `aisle_width`.
- `variant="aerial"` (shot 10): a second card per row plus a "crowd carpet" on the seat treads, so no blue seats show from above.
- `S.pictogram_atlas()` / `S.PICTO` hold 12 white pictograms (run, javelin, reach, lift, deadlift, squat, trophy, stopwatch, laurel, jump,
  flex, hammer). `S.picto_uv(nt, slot, u, v)` returns the alpha of one of them.

## Brick facade + gold board (shots 30/32/33/52)
- `build_facade(loc=(0,20,0), rot_z, width=26, lines=None)` builds the empty `Env_Facade`. In local coordinates the wall front sits at y=0
  facing -Y, the door is centred at x=0 and the steps reach y=-2.3. Materials: brick with mortar, cream pilasters and string courses,
  3×4 sash windows (blue glass with streaks), a green double door with glass panes and transom, 6 steps, cheek walls with
  urns and topiary, globe lamps, a cream ledge with 2 pigeons, and the board `Env_Facade_Board` (centre z=6.37, 9.1×3.7 m).
- `set_board(lines, icons=None, trophies=None, garble=0, seed=0, board="Env_Facade_Board")`. Ready-made line sets:
  `BOARD_ROLES` gives ["SPRINTER","THROWER","TALL ONE","GIANT","412 OF 412 YOU"]. Each role row gets its icon at col 3, the word
  from col 5 and a trophy at col 14. Number rows squeeze "OF" into one tile and right-align the trailing word.
  `BOARD_GIANTS` uses "GIANT|GIANT" rows: two entries, each with its own lifter icon. A 6th line fills the bottom row. `garble` half-flips random letters
  (the mid-flip look of shot 30). For a flip animation, call set_board on different frames from a frame_change handler.
- `build_board(loc, rot_z, scale, lines, parent, name)` builds a standalone board. `add_board_to_far_building(lines)` puts the gold board
  on sky.py's far building, replacing TRAINING CENTER (shots 24 and 37).

## Extras (each returns a root empty; local -Y = front)
`build_pullup_rig(loc, rot_z, width=5, height=4.1, bend)` gives blue A-frames, cream caps, a silver bar with drops, a hanging
bar `<name>_LowBar` (a bezier) and a 3×2 grid of blue and teal mats. `set_pullup_bend(rig, bend, frame)` keys the sag.
`build_goalposts`, `build_bench(length, bottles)`, `build_aframe_sign(lines=("FINALS:","21 DAYS"))`,
`build_reaction_board(text="0.110")` + `set_reaction(text)` (amber 7-segment digits with ghost segments),
`build_stopwatch_board(text="41")` + `set_stopwatch(text)`, `build_starting_blocks`,
`place_starting_blocks(x0, x1, y, lanes, rot_z)`, `build_pigeon(loc, rot_z, scale)`.

## Limitations
- The crowd stays static. Reference-scale athletes with umbrellas (shots 30/34) come from people.py.
- The overcast stands keep the oval-stand geometry. Shot 26's concrete dividers and vomitories aren't modelled.
- The water reflection of off-screen near objects comes from the probe and is only approximate. Move the probe for each shot.
