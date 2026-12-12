# sets2_preview.py - headless previews of lib/sets2.py (+ the v2 stadium/sky moods) -> previews\env_*.png (960x540, 16 spp)
# blender -b --factory-startup --python lib\sets2_preview.py -- <name> [name ...]     (default: all, one process each is faster)
# names: sunny overcast sunset wet wetdown board giant blocks extras aerial
import bpy, sys, os, time, math
LIB = os.path.dirname(os.path.abspath(__file__))
WD = os.path.dirname(LIB)
sys.path.insert(0, LIB)
import toonlib as T, stadium as S, sky as SKY, lighting as L, sets2 as S2

ALL = ["sunny", "overcast", "sunset", "wet", "wetdown", "board", "giant", "blocks", "extras", "aerial"]
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
which = [a for a in argv if a in ALL] or ALL
OUT = os.path.join(WD, "previews")
os.makedirs(OUT, exist_ok=True)


def camera(loc, tgt, lens=35.0, roll=0.0):
    cam = T.preview_camera(loc, tgt, lens)
    cam.data.clip_start, cam.data.clip_end = 0.05, 3000.0
    if roll:
        cam.rotation_euler.rotate_axis("Z", math.radians(roll))
    return cam


def grass_ground():
    M = S._mats()
    return S._ground(M)


def finish(name, mood, cam, probe=None, parallax=None):
    sc = bpy.context.scene
    info = S2.setup_mood(sc, mood)
    L.render_settings(sc, "preview")
    if probe is not None:
        S2.enable_reflections(sc, probe_loc=probe, parallax=parallax)
    L.setup_compositor(sc, cam, sun_object=bpy.data.objects.get("Sky_Sun"), frames=[1], **info["comp"])
    S2.mood_grade(sc, mood)
    t1 = time.time()
    T.render_still(os.path.join(OUT, "env_%s.png" % name))
    print("RENDER %s %.1fs" % (name, time.time() - t1))


def shot(name):
    T.reset_scene()
    sc = bpy.context.scene
    sc.frame_start = sc.frame_end = 1
    t0 = time.time()
    if name == "sunny":
        SKY.build_sky(detail=0.8)
        S.build_stadium(detail=0.6)
        cam = camera((-6, -12, 2.5), (5, 10, 3.0), 24)
        print("BUILD %.1fs" % (time.time() - t0))
        finish(name, "sunny", cam)
    elif name == "overcast":      # ref 26: hero spot on the wet back straight, blue seats + umbrellas behind
        SKY.build_sky(detail=0.6, mood="overcast")
        S.build_stadium(detail=0.0, variant="overcast", scoreboard=None)
        S2.build_wet_track(None, 0.62, seed=4, oval=True, animate=False)
        S2.build_wet_track((-20.0, 25.0, -1.0, 5.9), 0.5, seed=6, axis="x", lanes=6, curbs=False, animate=False,
                           ripples=[(2.0, 2.6, 0.9)], footprints=S2.footprint_trail((-1.5, 2.4), (1.6, 2.6)))
        cam = camera((2.0, -6.5, 1.8), (2.0, 12.0, 3.0), 32)
        print("BUILD %.1fs" % (time.time() - t0))
        finish(name, "overcast", cam, probe=(2.0, 2.0, 1.4), parallax=30.0)
    elif name == "sunset":        # ref 39: reaction board on the wet track, empty stand behind
        SKY.build_sky(detail=0.6, mood="sunset")
        S.build_stadium(detail=0.0, variant="overcast", crowd="none", scoreboard=None)
        S2.build_wet_track(None, 0.55, seed=9, oval=True, animate=False)
        S2.build_reaction_board((4.0, 7.2, 0), 0.0, "0.110")
        cam = camera((2.6, -1.0, 1.25), (3.6, 14.0, 3.4), 28)
        print("BUILD %.1fs" % (time.time() - t0))
        finish(name, "sunset", cam, probe=(3.0, 4.0, 1.3), parallax=40.0)
    elif name == "wet":           # ref 24: wet straight track leading to the brick building, overcast
        SKY.build_sky(detail=0.6, mood="overcast")
        S2.add_board_to_far_building(S2.BOARD_ROLES[:4])
        grass_ground()
        prints = S2.footprint_trail((-13.4, -9.6), (-13.9, -1.0), stride=0.9, gauge=0.16)
        S2.build_wet_track((-22.0, -8.0, -30.0, 30.2), 0.55, seed=3, lanes=8, ripples=[(-14.6, 5.5, 0.7)],
                           footprints=prints, animate=False)
        cam = camera((-15.2, -13.0, 1.2), (-14.4, 30.0, 4.2), 30)
        print("BUILD %.1fs" % (time.time() - t0))
        finish(name, "overcast", cam, probe=(-15.0, -4.0, 1.2), parallax=45.0)
    elif name == "wetdown":       # ref 31: looking down into puddles, board reflected
        SKY.build_sky(detail=0.5, mood="overcast")
        S2.build_facade((0, 20.0, 0))
        grass_ground()
        S2.build_wet_track((-14.0, 14.0, 4.0, 17.6), 0.6, seed=12, axis="x", lanes=10, animate=False, rain=0.5,
                           puddle_scale=2.6)
        cam = camera((0.4, 11.8, 1.75), (0.4, 15.6, 0.0), 30)
        print("BUILD %.1fs" % (time.time() - t0))
        finish(name, "overcast", cam, probe=(0.4, 14.5, 1.0), parallax=8.0)
    elif name == "board":         # ref 32: board + door + windows, looking up
        SKY.build_sky(detail=0.5, mood="overcast")
        S2.build_facade((0, 20.0, 0), lines=S2.BOARD_ROLES)
        grass_ground()
        cam = camera((0.2, 13.2, 1.9), (0.0, 19.7, 5.9), 26)
        print("BUILD %.1fs" % (time.time() - t0))
        finish(name, "overcast", cam)
    elif name == "giant":         # ref 30: GIANT board mid-flip, wet track + steps
        SKY.build_sky(detail=0.5, mood="overcast")
        S2.build_facade((0, 20.0, 0), lines=S2.BOARD_GIANTS)
        S2.set_board(S2.BOARD_GIANTS, garble=0.12, seed=3, board="Env_Facade_Board")
        grass_ground()
        S2.build_wet_track((-14.0, 14.0, 4.0, 17.6), 0.45, seed=5, axis="x", lanes=10, animate=False, puddle_scale=1.8)
        cam = camera((0.6, 5.0, 1.7), (0.3, 19.7, 4.3), 28)
        print("BUILD %.1fs" % (time.time() - t0))
        finish(name, "overcast", cam, probe=(0.5, 9.0, 1.2), parallax=14.0)
    elif name == "blocks":        # ref 37: sunset, starting blocks on the wet track, building + gold board behind
        SKY.build_sky(detail=0.6, mood="sunset")
        S2.add_board_to_far_building(S2.BOARD_ROLES[:4])
        grass_ground()
        S2.build_wet_track((-25.0, -7.0, -30.0, 30.2), 0.6, seed=7, lanes=9, animate=False)
        S2.place_starting_blocks(-25.0, -7.0, 14.0, lanes=9, rot_z=math.pi)
        cam = camera((-23.5, 10.5, 1.1), (-11.0, 34.0, 4.8), 28)
        print("BUILD %.1fs" % (time.time() - t0))
        finish(name, "sunset", cam, probe=(-18.0, 13.0, 1.2), parallax=30.0)
    elif name == "extras":
        SKY.build_sky(detail=0.5)
        grass_ground()
        S2.build_pullup_rig((0, 6, 0), 0.0, bend=0.3)
        S2.build_aframe_sign((-6.2, 3.0, 0), math.radians(12))
        S2.build_bench((-3.6, 0.5, 0), math.radians(8))
        S2.build_reaction_board((7.6, 7.5, 0), math.radians(-18))
        S2.build_stopwatch_board((4.4, 0.6, 0), math.radians(-12))
        S2.build_goalposts((-11.0, 14.0, 0), math.radians(20))
        for k in range(3):
            S2.build_starting_blocks((-0.8 + k * 0.7, -1.4, 0), math.radians(180), ("#2f55c0", "#f2f0ea")[k % 2],
                                     name="Env_SB%d" % k)
        S2.build_pigeon((1.8, -1.6, 0), math.radians(30), 1.4)
        cam = camera((0.0, -9.0, 2.6), (0.0, 4.0, 1.9), 30)
        print("BUILD %.1fs" % (time.time() - t0))
        finish(name, "sunny", cam)
    elif name == "aerial":        # ref 10: high wide, packed crowd, town on the horizon
        SKY.build_sky(detail=0.8, town=True)
        S.build_stadium(detail=0.0, variant="aerial")
        cam = camera((46.0, -18.0, 22.0), (-6.0, 26.0, 0.0), 24)
        print("BUILD %.1fs" % (time.time() - t0))
        finish(name, "sunny", cam)


for n in which:
    shot(n)



