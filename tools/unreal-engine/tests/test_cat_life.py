"""#3192: the indoor cat's ears towards what it hears and its tail's spring (cat_life.py) in the composed game world.

A grown cat is pinned behind a ground-floor door (indoor-cats-scenes.json `floor-walk`), sitting and looking about (the Look
clip frozen: play rate 0, so the clip's own pose stands still and every change is the life layer's):
  - ears: Hear at a point straight out of the head's +x side; EarRel is +pi/2 and the ears turn by catlife earYaw (the +x
    ear outwards to ears.max, the other inwards to 0.35 of it); each ear's bone turned about the axis the web's ear.rotation.y
    turns about (Rz(s rot[2])^-1 y, glTF to Unreal bone space) by that angle, its opening (bone +Y, glTF +z) towards the
    sound; a door opening is heard (HearDoor);
  - tail: the figure turned at a steady 90 deg/s for 1.6 s; TailX follows catlife TailMotion's spring (simulated here with
    the same frames) and settles at -turn x follow; the tail lags the turn: every ring is the clip's ring turned about ring 0
    by -BendNow x u^BEND_POW about the cat's up (bendPoint, the mirror to Unreal); stopped, it swings back to the clip.
  - #3369: after a map restart (the pause menu's Byt spelare: WBP_LundenPlayers' Restart, an OpenLevel) every figure has its
    ABP_LundenCatLife class (LifeAnims) and post-process instance again, and a heard sound still turns the shown cat's ear.
Photographs of both (RHI runs) go to Saved/CatLife3192.
"""

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
PLAYERS = u.load_class(None, "/Game/Lunden/Save/WBP_LundenPlayers.WBP_LundenPlayers_C")  # #3369: the player switch's restart
WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/CatLife3192"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(600)
LOOK, STAND = 1, 16  # build_indoor_cats.py's clip slots
TURN_DEG = 90.0  # deg/s the test turns the figure


def xyz(v):
    return [round(v.x, 2), round(v.y, 2), round(v.z, 2)]


def spring(spec, yaws, dt):
    """catlife.js TailMotion.step's spring (x only) over Unreal yaws (deg) one frame apart, as LifeTail feeds it."""
    t = spec["life"]["tail"]
    x = v = 0.0
    out = []
    for a, b in zip(yaws, yaws[1:]):
        d = (b - a + 540.0) % 360.0 - 180.0
        turn = -math.radians(d) / dt
        target = max(-t["max"], min(t["max"], -turn * t["follow"]))
        left = dt
        while left > 1e-6:
            h = min(left, 1 / 60)
            v += (t["stiff"] * (target - x) - t["damp"] * v) * h
            x = max(-t["max"], min(t["max"], x + v * h))
            left -= 1 / 60
        out.append(x)
    return out


@u.AutomationScheduler.add_latent_command
def cat_life():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["indoorCats"]
    scenes = json.loads((TESTS / "indoor-cats-scenes.json").read_text(encoding="utf-8"))
    sc = next(s for s in scenes["scenes"] if s["file"] == "floor-walk")
    doors = {d["id"]: d for d in spec["doors"]}
    result = {"engine": u.SystemLibrary.get_engine_version(), "scene": sc["file"]}
    start_world = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    if not start_world:
        raise RuntimeError("The composed world is required")
    sky_values = {"UseClock": False, "Hour": 14.0, "Month": 7, "Day": 15, "TimeScale": 0.0,
                  "Rain": 0.0, "Snow": 0.0, "Wet": 0.0, "WeatherOvercast": 0.0}
    authored_sky, = u.GameplayStatics.get_all_actors_of_class(start_world, u.load_class(None, SKY))
    authored_sky.set_editor_properties(sky_values)
    saved = save_isolation.isolate()
    until = time.monotonic() + 720

    def wait():
        if time.monotonic() > until:
            raise RuntimeError("Timed out in the cat life test")
        yield

    try:
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and u.GameplayStatics.get_all_actors_with_tag(game, "indoor-cat"):
                break
            yield from wait()
        control = pawn.get_controller()
        cat, = u.GameplayStatics.get_all_actors_with_tag(game, "indoor-cat")
        figures = cat.get_editor_property("FigureActors")

        def get(name):
            return cat.get_editor_property(name)

        def game_time():
            return u.GameplayStatics.get_time_seconds(game)

        standing = [False]

        def keep():
            """sitting and looking about (the Look clip), or (standing) just put down on its feet (cat_care's Stand clip)"""
            cat.set_editor_properties({"Ignored": 0.0, "TailWait": 99.0, "PlayWait": 99.0, "SitT": 1.0, "Block": 0, "Choice": 2})
            if standing[0]:
                cat.set_editor_properties({"Released": True, "ReleasedT": 0.0, "Outdoor": False})

        def frames(seconds):
            end = game_time() + seconds
            while game_time() < end:
                keep()
                yield from wait()

        def need(ok, what, **seen):
            if not ok:
                raise RuntimeError(f"{what}: {seen}")

        def stand(at, look_at):
            half = pawn.capsule_component.get_scaled_capsule_half_height()
            pawn.set_actor_location(u.Vector(at.x, at.y, at.z + half + 5), False, True)
            pawn.character_movement.stop_movement_immediately()
            camera = control.player_camera_manager
            control.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), look_at))

        def photograph(name, fov):
            """a close-up: the camera's FOV narrowed to `fov` degrees for the shot (the cat is small at 85 cm)"""
            if not RHI:
                return None
            RESULTS.mkdir(parents=True, exist_ok=True)
            path = RESULTS / (name + ".png")
            path.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(game, f"fov {fov}", control)  # (APlayerController::FOV: locks the camera manager's FOV)
            try:
                yield from wait()
                yield from wait()
                expected = viewport_capture.request(game, path, control)
                while not path.is_file() or path.stat().st_size < 32:
                    yield from wait()
            finally:
                u.SystemLibrary.execute_console_command(game, "fov 0", control)  # (0 unlocks it)
            return {"size": viewport_capture.verify(path, expected), "fov": fov}

        # the cat behind the door, sitting on the floor
        d = doors[sc["door"]]
        c, n = d["centreCm"], d["normal"]
        sign = 1 if sc["side"] == 0 else -1

        def behind_door():
            leaf, = u.GameplayStatics.get_all_actors_with_tag(game, "interact:" + sc["door"])
            leaf.call_method("CloseDoor")
            yield from frames(0.2)
            stand(u.Vector(c[0] + n[0] * 90 * sign, c[1] + n[1] * 90 * sign, c[2]), u.Vector(c[0], c[1], c[2] + 40))
            yield from frames(0.3)
            cat.set_editor_properties({"ForceRoll": 0.0, "ForceSet": sc["set"], "ForceSpot": sc["spot"], "ForceFigure": sc["figure"],
                                       "ForceKitten": False, "ForceMiele": False, "KittenChance": 0.0})
            leaf.call_method("OpenDoor")
            yield from frames(0.5)
            need(get("Visible") and get("Rest") == 0 and get("Figure") == sc["figure"], "a cat sitting behind the door",
                 visible=get("Visible"), rest=get("Rest"), figure=get("Figure"))

        def lives():
            """#3357/#3369: every figure has its ABP_LundenCatLife class (LifeAnims) and runs it as its post-process instance"""
            anims = list(get("LifeAnims"))
            posts = [f.skeletal_mesh_component.get_post_process_instance() for f in figures]
            bad = [i for i, p in enumerate(posts) if p is None or not p.get_class().get_name().startswith("ABP_LundenCatLife_")]
            need(len(anims) == len(figures) and not bad, "every figure runs its post-process AnimBlueprint (LifeAnims)",
                 anims=len(anims), figures=len(figures), without=bad[:5])
            return len(anims)

        result["lifeAnims"] = lives()
        yield from behind_door()
        # another door opening is heard (src/cat.js onOpen: a shown cat's ears to the door; a high roll: the cat stays)
        other = next(i for i in spec["doors"] if i["id"] != sc["door"])
        other_leaf, = u.GameplayStatics.get_all_actors_with_tag(game, "interact:" + other["id"])
        other_leaf.call_method("CloseDoor")
        yield from frames(0.2)
        cat.set_editor_property("ForceRoll", 0.999)
        hears = get("Hears")
        other_leaf.call_method("OpenDoor")
        yield from frames(0.1)
        heard_at = get("EarAt")
        need(get("Hears") == hears + 1 and get("Visible") and (heard_at - u.Vector(*other["centreCm"])).length() < 1,
             "a door opening is heard (src/cat.js onOpen)", hears=get("Hears") - hears, at=xyz(heard_at), door=other["centreCm"])
        result["door"] = other["id"]
        fig = figures[get("Figure")]
        mesh = fig.skeletal_mesh_component
        bones = spec["cats"][get("Figure")]["life"]
        post = mesh.get_post_process_instance()
        need(post is not None and post.get_class().get_name().startswith("ABP_LundenCatLife_")
             and mesh.get_skeletal_mesh_asset().get_editor_property("post_process_anim_blueprint") is None,
             "the figure runs its post-process AnimBlueprint, the imported rig has none (#3357)")
        sitting = fig.get_actor_location()
        doorway = u.Vector(c[0] + n[0] * 90 * sign, c[1] + n[1] * 90 * sign, c[2])
        back = doorway - u.Vector(sitting.x, sitting.y, doorway.z)
        stand(u.Vector(sitting.x, sitting.y, doorway.z) + back * (85.0 / back.length()), sitting + u.Vector(0, 0, 18))  # (85 cm towards the doorway)
        yield from frames(1.0)
        need(get("Clip") == LOOK and get("LifeOn") and get("LifeActor") == fig, "it sits and looks about, its life layer on",
             clip=get("Clip"), on=get("LifeOn"))
        mesh.set_play_rate(0.0)  # the clip's pose stands still from here
        yield from frames(spec["life"]["ears"]["hold"] + 0.6)  # (what it heard so far is over: the ears back to the clip's)
        need(get("HearT") == 0 and abs(get("EarCurL")) < 1e-3 and abs(get("EarCurR")) < 1e-3, "the ears at rest",
             l=get("EarCurL"), r=get("EarCurR"))

        # ears: a sound straight out of the head's +x side
        camera = control.player_camera_manager
        ears = bones["ears"]
        head = mesh.get_socket_transform(bones["head"], u.RelativeTransformSpace.RTS_WORLD)
        control.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), head.translation))
        yield from frames(0.2)
        shots = {}
        shots["earsRest"] = yield from photograph("ears-rest", 12.0)
        rest = [mesh.get_socket_transform(b, u.RelativeTransformSpace.RTS_WORLD) for b in ears]
        head = mesh.get_socket_transform(bones["head"], u.RelativeTransformSpace.RTS_WORLD)
        side = head.transform_direction(u.Vector(1, 0, 0))
        side = side * (1.0 / side.length())
        at = head.translation + side * 120
        cat.call_method("Hear", (at,))
        yield from frames(0.5)
        e = spec["life"]["ears"]
        rel, curs = get("EarRel"), [get("EarCurL"), get("EarCurR")]
        need(abs(rel - math.pi / 2) < 0.15, "the sound is at +pi/2 in the head's frame", rel=rel)
        need(abs(curs[1] - e["max"]) < 1e-3 and abs(curs[0] - 0.35 * e["max"]) < 1e-3,
             "catlife earYaw: the +x ear outwards to max, the other inwards to 0.35 of it", ears=curs)
        turned = [mesh.get_socket_transform(b, u.RelativeTransformSpace.RTS_WORLD) for b in ears]
        z = e["rotation"][2]
        out = []
        for i, s in enumerate((-1, 1)):
            q = rest[i].rotation.inversed() * turned[i].rotation  # (in the ear bone's own frame)
            axis, angle = q.get_rotation_axis(), q.get_angle()
            want = u.Vector(math.sin(s * z), 0, math.cos(s * z))
            dot = axis.x * want.x + axis.y * want.y + axis.z * want.z
            signed = angle * (1 if dot > 0 else -1)
            need(abs(abs(dot) - 1) < 0.02 and abs(signed + curs[i]) < 0.02, "the ear turns about the web's ear.rotation.y axis",
                 ear=i, axis=xyz(axis), want=xyz(want), angle=signed, cur=curs[i])
            towards = at - turned[i].translation
            towards = towards * (1.0 / towards.length())

            def facing(t):
                f = t.transform_direction(u.Vector(0, 1, 0))
                return (f.x * towards.x + f.y * towards.y + f.z * towards.z) / max(f.length(), 1e-6)
            need(facing(turned[i]) > facing(rest[i]), "the ear's opening turns towards the sound", ear=i,
                 before=facing(rest[i]), after=facing(turned[i]))
            out.append({"side": s, "rad": round(curs[i], 4), "axisDot": round(dot, 4), "facing": [round(facing(rest[i]), 3), round(facing(turned[i]), 3)]})
        result["ears"] = {"relRad": round(rel, 3), "ears": out}
        shots["earsTurned"] = yield from photograph("ears-turned", 12.0)
        cat.set_editor_property("HearT", 0.0)
        yield from frames(0.5)

        # tail: turn the figure at TURN_DEG deg/s, the tail lags behind (sitting, then on its feet)
        tail = bones["tail"]

        def rings():
            return [mesh.get_socket_transform(b, u.RelativeTransformSpace.RTS_COMPONENT).translation for b in tail]

        def turn(label):
            control.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), fig.get_actor_location() + u.Vector(0, 0, 10)))
            yield from frames(0.3)
            before = rings()
            need(abs(get("BendNow")) < 0.03, "the tail at rest before the turn", bend=get("BendNow"))
            shots[label + "Rest"] = yield from photograph(f"tail-{label}-rest", 30.0)
            yaw0 = fig.get_actor_rotation().yaw
            start = game_time()
            yaws = [yaw0]
            while game_time() - start < 1.6:
                keep()
                yield from wait()
                now = yaw0 + TURN_DEG * (game_time() - start)
                fig.set_actor_rotation(u.Rotator(roll=0.0, pitch=0.0, yaw=now), True)
                yaws.append(now)
            bend, post, tx = get("BendNow"), get("PostBend"), get("TailX")
            after = rings()
            t = spec["life"]["tail"]
            want_x = math.radians(TURN_DEG) * t["follow"]  # -turn x follow, the web's turn = -Unreal's
            sim = spring(spec, yaws, 0.05)
            need(abs(tx - want_x) < 0.03, "the spring settles at -turn x follow", label=label, x=tx, want=want_x)
            need(abs(tx - sim[-1]) < 0.03, "TailX as TailMotion's spring over the same frames", label=label, x=tx, sim=sim[-1])
            need((after[0] - before[0]).length() < 0.05, "ring 0 (the tail's root) stays", moved=(after[0] - before[0]).length())
            worst, last = 0.0, len(tail) - 1
            for j in range(1, len(tail)):
                w = (j / last) ** spec["life"]["bendPow"]
                r = u.MathLibrary.rotator_from_axis_and_angle(u.Vector(0, 0, 1), -math.degrees(bend * w))
                want = before[0] + r.quaternion().rotate_vector(before[j] - before[0])
                worst = max(worst, (after[j] - want).length())
            tip0, tip1 = before[-1] - before[0], after[-1] - after[0]
            az = math.degrees(math.atan2(tip1.y, tip1.x) - math.atan2(tip0.y, tip0.x))
            az = (az + 540) % 360 - 180
            moved = (after[-1] - before[-1]).length()
            need(worst < 0.3 and moved > 1.0, "every ring turned about the root by -bend x u^BEND_POW", label=label, worstCm=worst,
                 tipMovedCm=moved)
            need(az < 0 and bend > 0, "the tail lags the turn (swings out the other way)", label=label, azimuthDeg=az, bend=bend)
            out = {"turnDegPerS": TURN_DEG, "tailX": round(tx, 4), "wantX": round(want_x, 4), "simX": round(sim[-1], 4),
                   "postBend": round(post, 3), "bendNow": round(bend, 4), "tipMovedCm": round(moved, 2), "tipAzimuthDeg": round(az, 2),
                   "worstRingCm": round(worst, 3)}
            control.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), fig.get_actor_location() + u.Vector(0, 0, 10)))
            shots[label + "Lag"] = yield from photograph(f"tail-{label}-lag", 30.0)
            # stopped: it swings back
            yield from frames(2.0)
            back = rings()
            need(abs(get("TailX")) < 0.03 and (back[-1] - before[-1]).length() < 0.6, "stopped, the tail swings back", label=label,
                 x=get("TailX"), tipCm=(back[-1] - before[-1]).length())
            out["backTipCm"] = round((back[-1] - before[-1]).length(), 3)
            return out

        result["tail"] = {"sitting": (yield from turn("sitting"))}
        need(get("Clip") == LOOK, "still sitting and looking", clip=get("Clip"))
        # on its feet: just put down (cat_care's Stand clip, src/cat.js releasedBehave), the clip frozen again
        mesh.set_play_rate(1.0)
        standing[0] = True
        keep()
        cat.call_method("PlayClip", (STAND,))
        yield from frames(0.6)
        mesh.set_play_rate(0.0)
        yield from frames(0.6)
        need(get("Clip") == STAND and abs(get("PostBend") - 1.0) < 1e-3, "on its feet, the tail's full share", clip=get("Clip"),
             post=get("PostBend"))
        result["tail"]["standing"] = yield from turn("standing")
        standing[0] = False
        mesh.set_play_rate(1.0)

        # #3369: a map restart as the pause menu's Byt spelare does it (WBP_LundenPlayers' Restart: OpenLevel, as test_players)
        old = game
        ui = next(x for x in control.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenUI_C")
        menu = ui.get_editor_property("Menu")
        menu.call_method("Open", (False,))
        yield from wait()
        menu.get_editor_property("ExtPlayers").get_editor_property("on_clicked").broadcast()
        for _ in range(3):
            yield from wait()
        made = [x for x in u.ObjectIterator(PLAYERS) if x.get_world() == game and x.is_in_viewport()]
        need(len(made) == 1, "Byt spelare opens one players window", windows=len(made))
        made[0].call_method("Restart")
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game and game != old else None
            if pawn and u.GameplayStatics.get_all_actors_with_tag(game, "indoor-cat"):
                break
            yield from wait()
        control = pawn.get_controller()
        camera = control.player_camera_manager
        cat, = u.GameplayStatics.get_all_actors_with_tag(game, "indoor-cat")
        figures = cat.get_editor_property("FigureActors")
        sky, = u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, SKY))
        sky.set_editor_properties(sky_values)
        standing[0] = False
        yield from frames(0.5)
        restart = {"lifeAnims": lives()}
        yield from behind_door()
        fig = figures[get("Figure")]
        mesh = fig.skeletal_mesh_component
        sitting = fig.get_actor_location()
        stand(u.Vector(sitting.x, sitting.y, doorway.z) + back * (85.0 / back.length()), sitting + u.Vector(0, 0, 18))
        yield from frames(1.0)
        need(get("Clip") == LOOK and get("LifeOn") and get("LifeActor") == fig, "after the restart it sits and looks about, its life layer on",
             clip=get("Clip"), on=get("LifeOn"))
        mesh.set_play_rate(0.0)
        yield from frames(spec["life"]["ears"]["hold"] + 0.6)
        head = mesh.get_socket_transform(bones["head"], u.RelativeTransformSpace.RTS_WORLD)
        control.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), head.translation))
        yield from frames(0.2)
        rest = [mesh.get_socket_transform(b, u.RelativeTransformSpace.RTS_WORLD) for b in ears]
        side = head.transform_direction(u.Vector(1, 0, 0))
        cat.call_method("Hear", (head.translation + side * (120.0 / side.length()),))
        yield from frames(0.5)
        turned = [mesh.get_socket_transform(b, u.RelativeTransformSpace.RTS_WORLD) for b in ears]
        angles = [(r.rotation.inversed() * t.rotation).get_angle() for r, t in zip(rest, turned)]
        need(abs(get("EarCurR") - e["max"]) < 1e-3 and abs(angles[1] - e["max"]) < 0.02,
             "after the restart a sound still turns the ear (the post-process AnimBlueprint runs)", cur=get("EarCurR"), angles=angles)
        restart["earRad"] = [round(a, 4) for a in angles]
        shots["earsAfterRestart"] = yield from photograph("ears-turned-after-restart", 12.0)
        mesh.set_play_rate(1.0)
        result["restart"] = restart
        result["shots"] = {k: v for k, v in shots.items() if v}
        RESULTS.mkdir(parents=True, exist_ok=True)
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_CAT_LIFE_PIE_OK " + json.dumps({k: v for k, v in result.items() if k != "shots"}))
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
