# props2 + fx2d: notes (PROPS + FX agent)

## Files
- `lib/props2.py`: 3D props (Blender). Builds on `props.py`, `rival_geo.py` and `toonlib.py`. It does not reset the scene and adds no camera, lights or world.
- `lib/props2_preview.py`: renders `previews/props2_{phone,clip,bars,cuff,smash,misc}.png`, about 10 s in total.
- `lib/fx2d.py`: 2D overlays. Run it with the venv Python, not Blender. Output is `fx/<name>/0001.png...`: 1920x1080 RGBA with straight alpha, 60 fps.
- `assets/fx_chalk_strongman.json`: the chalk line art, traced from shot 09 of the reference at 13.00, 14.50 and 16.13 s.
- `assets/phone_screen.png` and `assets/clipboard_paper.png`: textures made by `fx2d.py textures`.
- Reference frames: `reference2/fx_*.png`. Frame runs: `fx_09run_*`, `fx_26run_*`, `fx_01run_*`, `fx_04run_*`, `fx_17run_*`, `fx_38run_*`, `fx_08run_*`.

## props2 API
Every builder returns a root empty named `Prop_*`. Animate the root. Parts face -Y.
- `build_phone_in_hand(location, rotation, screen_image=None, skin="tan"|"dark", sleeve="grey"|"green", with_hand=True)`
  - The emissive screen shows `screen_image`. Pass a render of the hero to fill it with the real shot.
- `build_clipboard(location, rotation, circle_progress)`
  - To draw the circle, keyframe `Prop_Clipboard_Circle.data.bevel_factor_end` from 0 to 1.
- `build_pencil(..., style="cream"|"yellow")`: the pencil lies along +X, tip first.
- `build_bent_bars(location, spread=0.42)`: two kinked tubes, upright.
- `build_cuff_open(location, rotation, scale)`: the cuff torn open into an S of two C shapes, with hinge, latch, pin and handle. Rusty grey outside, chrome inside.
- `build_debris(location, n_frag, n_clod, n_puff, ring=True)` returns a dict with `frags`, `clods`, `puffs` and `ring`.
  - `animate_debris(d, f0)` adds ballistic keys and scales the glassy ring from 0.05 to 1.6.
- `build_javelin(length=2.6)`: lies along X.
- `build_umbrella(color="yellow"|"red"|"teal", open=True|False)`: the origin is at the bottom of the handle.
- `build_tape_reel(tape_length)`: the tape runs along +X.
- `build_smoke_puff(size)` and `animate_puff(root, f0)`: the false-start puff (shot 38). The same puff is used for dust.
- `build_overlay_plane(seq_dir, location, rotation, width, crop)`: plays an fx2d sequence on an emissive plane.
  - Example for the chalk drawing on the wall: crop `(1050, 60, 1900, 820)`.

## fx2d overlays
Re-render with `python lib\fx2d.py <names>` and rebuild the sheets with `sheets`. Set `FX_PROCS` to choose the number of processes (default 6).

| name | frames | use |
|---|---|---|
| chalk | 308 (5.13 s) | Shot 09; t=0 is ref 12.30 s. Dust gathers, then the standing pose draws on (0.24–0.68 s), changes to the squat with the bar (1.03–1.54 s), the bar bends (1.6–3.2 s), the figure redraws into the lift pose (3.3–3.6 s) and erodes into falling streaks (4.1–4.75 s). Screen position matches the reference; it has `offset`, `scale` and `drift` parameters. |
| car | 328 (5.46 s) | Shot 26; t=0 is ref 34.77 s. The line flows in from the lower right and starts at the hero's back (0.75–2.0 s). Then the window, the tail retracting, the wheels and details (up to 3.45 s), and a burst into droplets at 4.25 s. **The reference cuts to the phone close-up at about 39.25 s, not at 40.23 s as the shot list says.** |
| burst | 30 | Manga focus burst, cream on navy (end of shot 17, flash frame in 38). `bg_alpha` sets how opaque the navy is. |
| edge | 33 | Thin white speed lines at the frame edges (pencil flight in shot 17). |
| streak | 146 | Directional white and cream hair streaks (shot 01). |
| glint / dust / twinkle | 48 / 48 / 180 | Gold star flare / dark dirt specks (cuff snap in shot 08) / ambient sparkles. |
| smear_arc / smear_line | 36 / 36 | Swing swoosh arcs (shot 04) / speed lines behind a fast object (javelin, pencil). |

Every class takes position and timing parameters; the docstrings list them. You can also add a new entry to `SPECS`.

## Limitations
- The chalk line art is traced, so a few small details are missing in places (an ear, parts of the moustache). The grain is fixed in screen space.
- The cuff handle sits slightly off its pin.
- The phone fist is simple: built from primitive shapes, with no rig.
- The glass ring material uses BLENDED mode, so do not count on it casting shadows.
