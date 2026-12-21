"""#3041: the jetpack on the ordinary L_Lunden (-WithRhi, a fixed 20 fps step), from the ordinary game camera.

The pack hangs on its hook in the portik's small room (build_jetpack.py; jetpack-contract.mjs). E on it puts it on. Out in
the courtyard the test flies the contract's three web flights with the real keys and compares the feet, frame by frame
from the first thrusting frame, with the web's samples (0.05 s apart):
  * `climb`: Space 3 s, then 1.5 s let go (thin air higher up);
  * `cruise`: Space 2 s, then Space and W 2 s, along a direction the capsule finds clear (the distance along it too);
  * `hop`: Space 0.6 s and the soft landing: the landing frame, the web's impact² / 2g as the player's own fall drop and
    no damage.
After each long flight it comes down with short thrusts and lands. Then: E on open ground stands it down a step in
front of the feet, E on it puts it on again, Space indoors (L1007) gives no flight and the web's hint once, a death sends
it home to its hook.
#3232: the sounds' state (the test runs -nosound): the roar runs from the first thrust with the volume k and stops when it
has died down; with the heat set just under 1, one thrust cuts it out with the hiss and the warning beeps. Writes Saved/Jetpack3041/result.json and pictures; logs LUNDEN_JETPACK_PIE_OK.
"""

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import pie_input  # noqa: E402
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

C = json.loads((REPO / "tools/unreal-engine/jetpack-contract.json").read_text(encoding="utf-8"))
FLIGHTS = {f["name"]: f for f in C["flights"]}
WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/Jetpack3041"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
SPOT = (-2500.0, 2250.0)  # cm: the courtyard between the row-house patios and Hus A (web x -25, z 22.5)
INDOOR = (520.0, 560.0, 0.0)  # cm: L1007's living room floor (*the test's choice*)
TOLERANCE = 12.0  # cm between the web's feet and the game's at the same flight frame
u.AutomationScheduler.set_latent_command_timeout(900)


def xyz(p):
    return [round(v, 1) for v in (p.x, p.y, p.z)]


@u.AutomationScheduler.add_latent_command
def jetpack_test():
    source_world = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    if not source_world:
        raise RuntimeError("The composed map is required")
    sky, = u.GameplayStatics.get_all_actors_with_tag(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14.0, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    RESULTS.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    deadline = time.monotonic() + 880
    result = {"engine": u.SystemLibrary.get_engine_version(), "shots": {}, "flights": {}}
    world = pawn = controller = jet = None

    def wait(reason):
        if time.monotonic() > deadline:
            raise RuntimeError(f"Timed out while {reason}: {json.dumps(result)[:1500]}")
        yield

    def now():
        return u.GameplayStatics.get_time_seconds(world)

    def frames(seconds, minimum=0):
        end = now() + seconds
        while minimum > 0 or now() < end:
            minimum -= 1
            yield from wait("waiting for game frames")

    def require(ok, message):
        if not ok:
            raise RuntimeError(f"{message}: {json.dumps(result)[:2500]}")

    def tagged(tag):
        return u.GameplayStatics.get_all_actors_with_tag(world, tag)

    def prop(name):
        return jet.get_editor_property(name)

    def feet():
        return pawn.get_actor_location() - u.Vector(0, 0, pawn.capsule_component.get_scaled_capsule_half_height() + 2.15)

    def key(name, down):
        u.SystemLibrary.execute_console_command(world, f"Input.{'+' if down else '-'}key {name}{' 1' if down else ''}", controller)

    def play():
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            who = u.GameplayStatics.get_player_character(game, 0) if game else None
            if who and u.GameplayStatics.get_all_actors_with_tag(game, "jetpack:controller"):
                return game, who, who.get_controller()
            yield from wait("starting the ordinary map")

    def look(yaw, pitch):
        controller.set_control_rotation(u.Rotator(roll=0, pitch=pitch, yaw=yaw))

    def aim(target):
        camera = controller.player_camera_manager
        controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), target))
        yield from frames(.15, 2)

    def stand_at(location, look_at=None):
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(location + u.Vector(0, 0, half + 3), False, True)
        pawn.character_movement.set_editor_property("velocity", u.Vector(0, 0, 0))
        yield from frames(.4, 4)
        if look_at is not None:
            yield from aim(look_at)

    def ground(x, y, top=5000):
        hit = u.SystemLibrary.line_trace_single(world, u.Vector(x, y, top), u.Vector(x, y, -3000), u.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                False, [pawn], u.DrawDebugTrace.NONE, True)
        return hit.to_tuple()[4].z if hit and hit.to_tuple()[0] else None

    def shot(name):
        if not RHI:
            return
        path = RESULTS / (name + ".png")
        path.unlink(missing_ok=True)
        requested = viewport_capture.request(world, path, controller, (1280, 720))
        while not path.is_file() or path.stat().st_size < 24:
            yield from wait(f"capturing {name}")
        result["shots"][name] = viewport_capture.verify(path, requested)
        yield from frames(.15, 4)

    def view_record(name):
        view = controller.get_control_rotation()
        pitch = view.pitch - 360 if view.pitch > 180 else view.pitch
        camera = controller.player_camera_manager.get_camera_location()
        result.setdefault("views", {})[name] = {"eyeCm": xyz(camera), "webAt": f"{camera.x / 100:.2f},{camera.y / 100:.2f},{(-90 - view.yaw) % 360:.1f},{pitch:.1f}",
                                                "webEyeY": round(camera.z / 100, 3)}

    def until(check, reason, limit):
        end = now() + limit
        while not check():
            require(now() < end, f"{reason} within {limit} s of game time")
            yield from wait(reason)

    def fly(name, plan, yaw=None):
        """Hold the keys of the contract flight `name` (plan(i) -> keys at web step i) from the first thrusting frame and
        compare the feet with the web's samples, frame by frame."""
        spec = FLIGHTS[name]
        samples = spec["samples"]
        start = feet()
        forward = u.Vector(math.cos(math.radians(yaw or 0)), math.sin(math.radians(yaw or 0)), 0)
        held = set()

        def hold(keys):
            for k in held - set(keys):
                key(k, False)
            for k in set(keys) - held:
                key(k, True)
            held.clear()
            held.update(keys)
        hold(plan(0))
        rows, worst = [], {"y": 0.0, "along": 0.0}
        # the steering arrives through the player's Enhanced Input (W -> AddMovementInput), which a console-pressed key
        # reaches one frame after the thrust's raw key read: `along` is compared from the first frame the steer input is seen
        # (the lag, in frames, is recorded)
        first_web = next((i for i in range(len(samples)) if "W" in plan(i)), None)
        seen = None
        try:
            yield from until(lambda: prop("Thrusting"), f"{name}: the first thrusting frame", 3)
            for i, s in enumerate(samples):
                here = feet()
                d = here - start
                y = d.z / 100
                along = (d.x * forward.x + d.y * forward.y) / 100
                rows.append([s["t"], round(y, 4), s["y"], round(along, 4), s["along"], prop("Thrusting"), round(prop("Heat"), 4), s["heat"],
                             xyz(prop("Jv")), xyz(prop("Input")), round(prop("TS"), 3), xyz(pawn.get_velocity()), xyz(pawn.get_actor_location()),
                             xyz(tagged("jetpack:flames")[0].get_actor_location()), str(pawn.character_movement.movement_mode),
                             str(pawn.get_attach_parent_actor()), round(controller.get_control_rotation().yaw, 2)])
                worst["y"] = max(worst["y"], abs(y - s["y"]) * 100)
                if seen is None and first_web is not None and prop("Input").length() > 0:
                    seen = i
                lag = (seen - first_web) if seen is not None else 0
                web_along = samples[i - lag]["along"] if i - lag >= 0 else 0.0
                worst["along"] = max(worst["along"], abs(along - web_along) * 100)
                if spec["landed"] and s["t"] >= spec["landed"]["t"]:
                    break
                hold(plan(i + 1))
                # one sample per game frame: the editor may tick without the game (a new material's first draw held the
                # game's clock for three editor ticks while the smoke first showed, #3232)
                last = now()
                yield from wait(f"{name} frame {i}")
                while now() <= last:
                    yield from wait(f"{name} frame {i}")
        finally:
            hold([])
        result["flights"][name] = {"worstCm": {k: round(v, 1) for k, v in worst.items()}, "frames": len(rows), "rows": rows[::5],
                                   "steerLagFrames": (seen - first_web) if seen is not None else None,
                                   "heatEnd": round(prop("Heat"), 4), "heatWeb": samples[len(rows) - 1]["heat"]}
        require(worst["y"] <= TOLERANCE and worst["along"] <= TOLERANCE, f"the {name} flight must follow the web's within {TOLERANCE} cm")

    def come_down(reason):
        """Short thrusts against the fall (vertical speed under -2.5 m/s: Space) until it stands; a soft landing."""
        down = False
        end = now() + 40
        try:
            while not pawn.character_movement.is_moving_on_ground():
                require(now() < end, f"{reason}: landing")
                fast = pawn.get_velocity().z < -250
                if fast != down:
                    key("SpaceBar", fast)
                    down = fast
                yield from wait(reason)
        finally:
            key("SpaceBar", False)
        yield from frames(.5, 5)

    try:
        world, pawn, controller = yield from play()
        jet, = tagged("jetpack:controller")
        pack, = tagged("jetpack:pack")
        pick, = tagged("jetpack:pick")
        yield from frames(.5, 5)
        home = u.Vector(*C["home"]["at"])
        result["homeErrorCm"] = round((pack.get_actor_location() - home).length(), 2)
        require(prop("State") == 0 and result["homeErrorCm"] < 1, "the jetpack must hang on its hook")
        result["jumpBefore"] = pawn.get_editor_property("jump_max_count")

        # the hook in the portik's small room: the pack, the hook and the sign; E puts it on
        floor = ground(home.x - 160, home.y, 250) or 0.0
        result["portikFloorCm"] = round(floor, 1)
        yield from stand_at(u.Vector(home.x - 160, home.y, floor), home + u.Vector(0, 0, 60))
        view_record("hook")
        yield from shot("jetpack-hook")
        initial_pick = pack.get_actor_transform().inverse_transform_location(pick.get_actor_location())
        yield from aim(pick.get_actor_location())
        yield from pie_input.press_counted(world, controller)
        yield from frames(.3, 3)
        result["stateAfterE"] = prop("State")
        result["jumpWorn"] = pawn.get_editor_property("jump_max_count")
        require(prop("State") == 1 and prop("PutOns") == 1 and result["jumpWorn"] == 0, "E on the pack must put it on (and Space no longer jump)")
        require(pack.get_actor_location().z < -50000, "the worn pack must leave the hook")

        # the courtyard: the climb
        gz = ground(*SPOT)
        require(gz is not None, "no ground at the courtyard spot")
        overhead = u.SystemLibrary.line_trace_single(world, u.Vector(SPOT[0], SPOT[1], gz + 200), u.Vector(SPOT[0], SPOT[1], gz + 3000),
                                                     u.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [pawn], u.DrawDebugTrace.NONE, True)
        require(not (overhead and overhead.to_tuple()[0]), "the courtyard spot must be open overhead")
        yield from stand_at(u.Vector(SPOT[0], SPOT[1], gz))
        look(0, -10)
        yield from frames(.3, 3)
        yield from fly("climb", lambda i: ["SpaceBar"] if i < 60 else [])
        result["flightsAfterClimb"] = prop("Flights")
        require(prop("Flights") == 1, "a take-off must count one flight")
        yield from come_down("after the climb")

        # the cruise: the first clear direction (the capsule swept 18 m at 9 and 21 m over the ground)
        yield from stand_at(u.Vector(SPOT[0], SPOT[1], gz))
        r, h = pawn.capsule_component.get_scaled_capsule_radius(), pawn.capsule_component.get_scaled_capsule_half_height()
        clear = None
        for yaw in (0, 180, 90, 270, 45, 135, 225, 315):
            way = u.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0) * 1800
            ok = True
            for lift in (900, 1500, 2100):
                a = u.Vector(SPOT[0], SPOT[1], gz + lift + h)
                hit = u.SystemLibrary.capsule_trace_single(world, a, a + way, r + 20, h, u.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [pawn],
                                                           u.DrawDebugTrace.NONE, True)
                ok = ok and not (hit and hit.to_tuple()[0])
            if ok:
                clear = yaw
                break
        result["cruiseYaw"] = clear
        require(clear is not None, "no clear direction for the cruise")
        look(clear, -5)
        yield from frames(.3, 3)
        shots = []

        def cruise_keys(i):
            if i == 70 and not shots:
                shots.append(i)
            return ["SpaceBar"] if i < 40 else ["SpaceBar", "W"] if i < 80 else []
        yield from fly("cruise", cruise_keys, clear)
        # a picture in the air: high over the courtyard, the view ahead and down
        key("SpaceBar", True)
        yield from frames(.2, 2)
        key("SpaceBar", False)
        look(clear, -25)
        view_record("air")
        key("SpaceBar", True)
        yield from frames(.1, 2)
        yield from shot("jetpack-in-the-air")
        key("SpaceBar", False)
        result["airHeightCm"] = round(prop("Height"), 1)
        yield from come_down("after the cruise")

        # the hop: a soft landing, the web's impact as the fall drop, no damage
        yield from stand_at(u.Vector(SPOT[0], SPOT[1], gz))
        lives = pawn.get_editor_property("Lives")
        yield from fly("hop", lambda i: ["SpaceBar"] if i < 12 else [])
        yield from until(lambda: pawn.character_movement.is_moving_on_ground(), "the hop's landing", 3)
        yield from frames(.2, 2)
        hop = FLIGHTS["hop"]["landed"]
        result["hop"] = {"impactWeb": hop["impact"], "impact": round(prop("LastImpact") / 100, 3), "dropWeb": hop["drop"],
                         "drop": round(pawn.get_editor_property("LastFallDrop") / 100, 3), "damage": pawn.get_editor_property("LastFallDamage"),
                         "livesBefore": lives, "livesAfter": pawn.get_editor_property("Lives")}
        require(abs(result["hop"]["impact"] - hop["impact"]) < .35 and abs(result["hop"]["drop"] - hop["drop"]) < .25
                and result["hop"]["damage"] == 0, "the hop must land as the web's (impact, the fall's drop, no damage)")

        # flames: thrusting, looking down at the feet
        look(clear, -80)
        key("SpaceBar", True)
        yield from frames(.35, 4)
        flames = tagged("jetpack:flames")[0]
        result["flamesShown"] = prop("K") > .5 and (flames.get_actor_location() - feet()).length() < 150
        result["roar"] = {"roaring": prop("Roaring"), "k": round(prop("RoarK"), 3), "flameK": round(prop("K"), 3), "starts": prop("RoarStarts")}
        yield from shot("jetpack-flames")
        key("SpaceBar", False)
        require(result["flamesShown"], "the flames must show while it thrusts")
        require(result["roar"]["roaring"] and result["roar"]["k"] == result["roar"]["flameK"] and result["roar"]["starts"] >= 3,
                "the roar must follow the thrust (one start per flight)")
        yield from come_down("after the flames")

        # too hot: one thrust at the edge cuts it out with the hiss, and the warning beeps (Jetpack.lift)
        result["roarAfterLanding"] = prop("Roaring")
        warns, hisses = prop("Warns"), prop("Hisses")
        key("SpaceBar", True)
        yield from frames(.1, 2)
        jet.set_editor_property("Heat", .9995)  # (set while it thrusts: standing, it cools 0.01 a frame)
        yield from frames(.15, 3)
        key("SpaceBar", False)
        result["hot"] = {"cut": prop("Cut"), "hisses": prop("Hisses") - hisses, "warns": prop("Warns") - warns}
        yield from until(lambda: pawn.character_movement.is_moving_on_ground(), "the landing after the cut", 3)
        yield from frames(.3, 3)
        require(not result["roarAfterLanding"] and result["hot"] == {"cut": True, "hisses": 1, "warns": 1},
                f"the roar must stop after landing; cutting out must hiss once with one warning: {result}")

        # E on open ground stands it down a step in front of the feet; E on it puts it on again
        look(clear, -30)
        yield from frames(.3, 3)
        at = feet()
        key("E", True)
        yield from frames(.05, 1)
        key("E", False)
        result["standDownPress"] = {"pending": prop("Pending"), "now": now(), "grounded": pawn.character_movement.is_moving_on_ground(),
                                    "indoor": prop("Indoor")}
        eye = controller.player_camera_manager.get_camera_location()
        ray = controller.get_control_rotation().get_forward_vector()
        seen = u.SystemLibrary.line_trace_single(world, eye, eye + ray * 220, u.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [pawn], u.DrawDebugTrace.NONE, True)
        result["standDownPress"]["seen"] = str(seen.to_tuple()[9].get_class().get_name()) if seen and seen.to_tuple()[0] and seen.to_tuple()[9] else None
        yield from until(lambda: prop("State") == 2, "the stand-down", 2)
        spot = pack.get_actor_location()
        result["standDown"] = {"feet": xyz(at), "pack": xyz(spot), "aheadCm": round(u.Vector(spot.x - at.x, spot.y - at.y, 0).length(), 1),
                               "jump": pawn.get_editor_property("jump_max_count")}
        require(result["standDown"]["aheadCm"] < 80 and result["standDown"]["jump"] == result["jumpBefore"], "the pack must stand where it was put down")
        yield from stand_at(at - u.Vector(math.cos(math.radians(clear)), math.sin(math.radians(clear)), 0) * 90, spot + u.Vector(0, 0, 40))
        view_record("ground")
        yield from shot("jetpack-on-the-ground")
        current_pick = pack.get_actor_transform().inverse_transform_location(pick.get_actor_location())
        result["pickDriftCm"] = (current_pick - initial_pick).length()
        require(result["pickDriftCm"] < .1, f"E moved the pick by {result['pickDriftCm']} cm")
        yield from aim(pack.get_actor_transform().transform_location(initial_pick))
        eye = controller.player_camera_manager.get_camera_location()
        ray = controller.get_control_rotation().get_forward_vector()
        seen = u.SystemLibrary.line_trace_single(world, eye, eye + ray * 220, u.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [pawn], u.DrawDebugTrace.NONE, True)
        use, = tagged("jetpack:use")
        result["putOnAgain"] = {"seen": seen.to_tuple()[9].get_actor_label() if seen and seen.to_tuple()[0] and seen.to_tuple()[9] else None,
                                "pick": xyz(pick.get_actor_location()), "use": xyz(use.get_actor_location()), "changes": use.get_editor_property("ChangeCount"),
                                "buttonSeen": prop("ButtonSeen")}
        yield from pie_input.press_counted(world, controller)
        yield from frames(.3, 3)
        result["putOnAgain"].update({"state": prop("State"), "putOns": prop("PutOns"), "takeOffs": prop("TakeOffs"),
                                     "changesAfter": use.get_editor_property("ChangeCount"), "buttonSeenAfter": prop("ButtonSeen")})
        require(prop("State") == 1 and prop("PutOns") == 2, "E on the stood-down pack must put it on again")

        # indoors: no flight, the hint once
        yield from stand_at(u.Vector(*INDOOR))
        hints = prop("Hints")
        key("SpaceBar", True)
        yield from frames(.6, 6)
        result["indoor"] = {"hints": prop("Hints") - hints, "line": prop("LastHint"), "height": round(feet().z - INDOOR[2], 1),
                            "flying": pawn.character_movement.is_flying()}
        key("SpaceBar", False)
        require(result["indoor"]["hints"] == 1 and result["indoor"]["line"] == C["texts"]["indoors"] and not result["indoor"]["flying"]
                and result["indoor"]["height"] < 5, "indoors there is no flight and one hint")

        # a death sends it home to its hook
        homes = prop("Homes")
        pawn.call_method("Revive")
        yield from frames(.3, 3)
        result["home"] = {"homes": prop("Homes") - homes, "state": prop("State"), "errorCm": round((pack.get_actor_location() - home).length(), 2)}
        require(result["home"]["state"] == 0 and result["home"]["errorCm"] < 1, "waking up must send it home to its hook")
        result["ok"] = True
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_JETPACK_PIE_OK " + json.dumps({k: v for k, v in result.items() if k != "flights"})[:1500])
    finally:
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, EDITOR)
