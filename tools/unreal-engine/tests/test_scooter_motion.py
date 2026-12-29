"""#3040: the e-scooter's standing eye, speedometer, take-off, jump slow motion and chase camera on the ordinary L_Lunden
(-WithRhi).

Set LUNDEN_SCOOTER_ROAD=1 for the #3427 road crossing at HepCat Store instead of the test strip.

A pavement scooter (build_scooters.py, scooter_ride.py) is mounted through the stock pick and E: the eye stands
SCOOTER.eye over the ground (scooter-contract.json view.eyeCm) and the speedometer shows whole km/h of the ride's speed
with the untuned line ("MAX 20"). Then it is set on a test strip high above the map (an upper deck ending in a kicker
over a lower deck 4 m down, spawned for this test only): W from rest; over the kicker's top it takes off (the bicycle's
bicycleTakeoff with the scooter's launch speed and lift cap); once a flight is jump.slowmo clear of the ground the slow
motion latches (slowMoStep): SlowK eases toward 1 and the ride's own step shrinks to 1 + (scale - 1) * SlowK of the frame
while the world's clock runs on; the chase camera (chaseCamera) takes the view, chase.back behind the scooter and
chase.up over its ground; on the landing the slow motion ends, eases out and the first-person view comes back. E on the
lower deck puts the rider down: the walking eye back and the speedometer gone. Writes Saved/ScooterMotion3040/result.json
and pictures; logs LUNDEN_SCOOTER_MOTION_PIE_OK. #2876 also checks distance and maximum speed from the
accepted ride in the ordinary statistics menu, with a collision, a position correction and a profile restart.

#3040 tuning (src/scooters.js Tuner, scooter_ride.py tuning): the screwdriver (furn_screwdriver_l1007) is taken with E from
the hall's opened EL/C cabinet (its own inventory icon), then on the lower deck, with it in the hand, E held at the hatch grows the
progress by the frame time and shows the web's prompt, looking away pauses it, letting go ends the hold, and at
tune.timeS the scooter is tuned and `scooterTunes` counts; E at a tuned hatch says the web's blocked line and does not
mount; ridden, the tuned scooter follows the web's tuned speed (fixtures.tunedPedalling) past the untuned cap and the
speedometer says "TRIMMAD · MAX 90". The statistics row ends with " · 1 trimmade".
"""

import json
import math
import os
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/ScooterMotion3040"
MEASUREMENTS = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
SPEC = MEASUREMENTS["interaction"]["scooters"]
CONTRACT = json.loads((PROJECT.parents[1] / "tools/unreal-engine/scooter-contract.json").read_text(encoding="utf-8"))
BIKE = json.loads((PROJECT.parents[1] / "tools/unreal-engine/bicycle-contract.json").read_text(encoding="utf-8"))
STATS_CLASS = "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"
STATS_WIDGET = "/Game/Lunden/Stats/WBP_LundenStats.WBP_LundenStats_C"
UI_CLASS = "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C"
HAND_CLASS = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
TASKS_CLASS = "/Game/Lunden/Tasks/BPC_LundenTasks.BPC_LundenTasks_C"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
ACTORS = u.get_editor_subsystem(u.EditorActorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(420)
TOP = 30000  # the upper deck's top (cm), high over the map's middle
UPPER = (-1500, 300)
LOWER = (300, 3200, 400)  # start, end, how far below the upper deck
HALF_WIDTH = (80, 300)  # the upper deck's and the lower deck's half width
RAMP = (0, 300, 45)  # start x, length, rise (its top at the upper deck's end)


def xyz(p):
    return [round(value, 2) for value in (p.x, p.y, p.z)]


def cube(name, centre, size, pitch=0.0):
    mesh = u.load_asset("/Engine/BasicShapes/Cube.Cube")
    actor = ACTORS.spawn_actor_from_class(u.StaticMeshActor, centre, u.Rotator(pitch=pitch))
    actor.set_actor_label(name)
    actor.static_mesh_component.set_static_mesh(mesh)
    actor.set_actor_scale3d(u.Vector(size[0] / 100, size[1] / 100, size[2] / 100))
    actor.tags = [u.Name("test:3040")]
    return actor


def strip():
    made = [cube("3040 upper deck", u.Vector((UPPER[0] + UPPER[1]) / 2, 0, TOP - 20), (UPPER[1] - UPPER[0], 2 * HALF_WIDTH[0], 40)),
            cube("3040 lower deck", u.Vector((LOWER[0] + LOWER[1]) / 2, 0, TOP - LOWER[2] - 20), (LOWER[1] - LOWER[0], 2 * HALF_WIDTH[1], 40))]
    x0, length, rise = RAMP
    angle = math.degrees(math.atan2(rise, length))
    run = math.hypot(length, rise)
    centre_z = TOP + rise / 2 - 5 / math.cos(math.radians(angle)) + .5
    made.append(cube("3040 kicker", u.Vector(x0 + length / 2, 0, centre_z), (run, 2 * HALF_WIDTH[0], 10), angle))
    # a flat lip over the kicker's top end: the tilted box's end face overhangs there, and a trace straight down onto it
    # finds a wall (the ride's ground must be upright); the web's kicker has no such face
    made.append(cube("3040 lip", u.Vector(x0 + length, 0, TOP + rise + .5 - 5), (8, 2 * HALF_WIDTH[0], 10)))
    made.append(cube("2876 stop wall", u.Vector(2950, 0, TOP - LOWER[2] + 90), (30, 2 * HALF_WIDTH[1], 180)))
    camera = ACTORS.spawn_actor_from_class(u.CameraActor, u.Vector(450, 900, TOP - 150), u.Rotator(pitch=4, yaw=-90))
    camera.set_actor_label("3040 side camera")
    camera.tags = [u.Name("test:3040"), u.Name("test:3040:camera")]
    camera.camera_component.set_editor_property("field_of_view", 80)
    made.append(camera)
    return made


@u.AutomationScheduler.add_latent_command
def scooter_motion_test():
    source_world = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    if not source_world:
        raise RuntimeError("The composed map is required")
    sky, = u.GameplayStatics.get_all_actors_with_tag(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14.0, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    RESULTS.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    road = os.environ.get("LUNDEN_SCOOTER_ROAD") == "1"
    test_actors = [] if road else strip()
    deadline = time.monotonic() + 400
    J, C = CONTRACT["jump"], CONTRACT["chase"]
    result = {"engine": u.SystemLibrary.get_engine_version(), "shots": {}, "statistics": [],
              "contract": {k: CONTRACT[k] for k in ("view", "launch", "jump", "chase")}}
    world = rider = controller = None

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
            raise RuntimeError(message)

    def statistics(name, ok, **details):
        result["statistics"].append({"check": name, "ok": ok, **details})
        require(ok, f"{name}: {details}")

    def component():
        return controller.get_component_by_class(u.load_class(None, STATS_CLASS))

    def profile():
        stats = component()
        saved = stats.call_method("LoadStats")
        counters = dict(saved.get_editor_property("Counters").items())
        whole = counters.get("scooterMetres", 0)
        fraction = saved.get_editor_property("ScooterRemainder")
        pending = stats.get_editor_property("PendingScooter")
        return {"metres": whole + fraction + pending, "whole": whole, "savedFraction": fraction,
                "pending": pending, "topKmh": max(counters.get("scooterTopKmh", 0), stats.get_editor_property("PendingScooterKmh")),
                "storedTop": counters.get("scooterTopKmh", 0), "drawn": counters.get("drawn", 0),
                "cyclingMetres": counters.get("cycleMetres", 0) + saved.get_editor_property("CycleRemainder")
                + stats.get_editor_property("PendingCycle")}

    def distance_check(name, expected):
        data = profile()
        statistics(name, abs(data["metres"] - expected) < .001, expectedMetres=expected, **data)
        return data

    def horizontal(begin, end):
        return math.hypot(end.x - begin.x, end.y - begin.y)

    def tagged(tag):
        return u.GameplayStatics.get_all_actors_with_tag(world, tag)

    def play():
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and u.GameplayStatics.get_all_actors_with_tag(game, "scooter:controller"):
                return game, pawn, pawn.get_controller()
            yield from wait("starting the ordinary map")

    def press(name, seconds, minimum=0, observe=None):
        u.SystemLibrary.execute_console_command(world, f"Input.+key {name} 1", controller)
        try:
            for frame in frames(seconds, minimum):
                if observe and observe():
                    break
                yield frame
        finally:
            u.SystemLibrary.execute_console_command(world, f"Input.-key {name}", controller)
        yield from frames(.1, 2)

    def capture(name):
        """The viewport with the HUD (the speedometer is a widget)."""
        if not RHI:
            return
        path = RESULTS / (name + ".png")
        path.unlink(missing_ok=True)
        u.SystemLibrary.execute_console_command(world, f'shot showui filename="{path.as_posix()}" -nosuffix', controller)
        while not path.is_file() or path.stat().st_size < 24:
            yield from wait(f"capturing {name}")
        result["shots"][name] = viewport_capture.verify(path, None)

    def shot(name):
        yield from capture(name)
        yield from frames(.15, 4)

    def free(origin, direction, length=1200):
        picks = [c.get_editor_property("Pick") for c in tagged("scooter:controller")]  # (#3040: the 80 cm E picks are no obstacles)
        hit = u.SystemLibrary.line_trace_single(world, origin + u.Vector(0, 0, 40), origin + u.Vector(0, 0, 40) + direction * length,
                                               u.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [rider, *picks], u.DrawDebugTrace.NONE, True)
        data = hit.to_tuple() if hit else None
        return length if not data or not data[0] else data[2] * length

    def speedo(cycle):
        widget = cycle.get_editor_property("Speedo")
        if not widget:
            return None
        texts = {}
        for name in ("Value", "Line"):
            texts[name + "Text"] = str(widget.get_editor_property(name).get_content().get_text())
        texts["visible"] = str(widget.get_visibility())
        return texts

    try:
        world, rider, controller = yield from play()
        with viewport_capture.scripted_look(controller):
            yield from frames(.6)
            legacy = os.environ.get("LUNDEN_LEGACY_SCOOTER_STATS_FIXTURE")
            if legacy:
                slot, valid = component().call_method("Slot")
                require(valid, "The test player needs a statistics slot")
                save_isolation.slot_file(slot).write_bytes(Path(legacy).read_bytes())
            loaded = profile()
            rows, _, _ = component().call_method("Describe")
            statistics("An older or fresh profile starts dormant at zero",
                       loaded["metres"] == loaded["topKmh"] == 0 and "Elsparkcykel" not in rows
                       and (not legacy or loaded["drawn"] == 4), legacy=bool(legacy), **loaded)
            stand_eye = rider.get_editor_property("base_eye_height")
            # a scooter with room behind it (as test_scooters.py)
            best = None
            for row in SPEC["scooters"]:
                home = u.Vector(*row["home"])
                ahead = u.Vector(math.cos(math.radians(row["yaw"])), math.sin(math.radians(row["yaw"])), 0)
                run = free(home + ahead * 60, ahead)
                behind = free(home - ahead * 60, ahead * -1, 240) + 60
                if behind > 200 and (best is None or run > best[0]):
                    best = (run, row, ahead)
            require(best, "no scooter has room behind it to stand")
            run, row, ahead = best
            result["scooter"] = {"id": row["id"], "freeAheadCm": round(run, 1)}
            cycle, = tagged(f"scooter:{row['id']}")
            get = cycle.get_editor_property
            home = u.Vector(*row["home"])
            half = rider.capsule_component.get_scaled_capsule_half_height()
            rider.set_actor_location(home - ahead * 130 + u.Vector(0, 0, half + 12), False, True)
            rider.character_movement.stop_movement_immediately()
            yield from frames(.6)
            controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(
                controller.player_camera_manager.get_camera_location(), u.Vector(*row["pick"])))
            yield from frames(.15)
            yield from press("E", .075)
            yield from frames(.15)
            require(get("Active"), "E did not mount the scooter")
            distance_check("Mounting and waiting record no distance", 0)

            if road:
                # #3427. Actual road in front of HepCat Store, in cm (web x=24.6, z=-4).
                # Exercise the same swept steps as RideFrame without billing test travel.
                result["road"] = []
                for tuned in (False, True):
                    for sign in (1, -1):
                        yaw = 90.0 * sign
                        cycle.set_editor_property("Tuned", tuned)
                        cycle.set_editor_property("Speed", 0.0)
                        start = u.Vector(2460, -400 - sign * 225, -25)
                        rider.set_actor_location(start + u.Vector(0, 0, get("CentreHeight")), False, True)
                        require(cycle.call_method("TryRideStep", (start, yaw, 0.0)), f"start blocked at {start}")
                        controller.set_control_rotation(u.Rotator(yaw=yaw, pitch=-27))
                        yield from frames(.15, 4)
                        if sign == 1 and not tuned:
                            yield from shot("approach")
                        speed = 2500.0 if tuned else 555.6
                        cycle.set_editor_property("Speed", speed)
                        heights = []
                        for i in range(90):
                            at = get("Feet")
                            if not cycle.call_method("TryRideStep", (at + u.Vector(0, sign * 5, 0), yaw, 5 / speed)):
                                break
                            heights.append(round(get("Feet").z, 3))
                        cycle.set_editor_property("Speed", 0.0)
                        entry = dict(tuned=tuned, sign=sign, steps=len(heights), end=xyz(get("Feet")), heights=heights)
                        result["road"].append(entry)
                        u.log(f"LUNDEN_ROAD tuned={tuned} sign={sign} steps={len(heights)} end={entry['end']}")
                        if sign == 1 and not tuned:
                            yield from shot("end")
                require(all(r["steps"] == 90 for r in result["road"]), "scooter stopped at an asphalt patch")
                u.log("LUNDEN_SCOOTER_ROAD_OK")
                return

            # 1. the standing eye and the speedometer on the pavement
            controller.set_control_rotation(u.Rotator(pitch=CONTRACT["view"]["pitchDeg"], yaw=get("Heading")))
            pavement_start = rider.get_actor_location()
            pavement_speeds = []

            def sample_speed():
                pavement_speeds.append(math.floor(abs(get("Speed")) * .036 + .5))
                return False

            yield from press("W", min(1.6, run / 600), observe=sample_speed)
            pavement_metres = horizontal(pavement_start, rider.get_actor_location()) / 100
            pavement_stats = distance_check("Ordinary W records the accepted horizontal pavement distance", pavement_metres)
            eye = controller.player_camera_manager.get_camera_location().z - get("Feet").z
            shown = speedo(cycle)
            kmh = round(abs(get("Speed")) * .036)
            result["pavement"] = {"eyeOverGroundCm": round(eye, 2), "speed": round(get("Speed"), 1), "kmh": kmh, "speedo": shown,
                                  "standEye": stand_eye, "ridingEye": rider.get_editor_property("base_eye_height")}
            require(abs(eye - CONTRACT["view"]["eyeCm"]) < 1.5, f"the eye must stand SCOOTER.eye over the ground: {result['pavement']}")
            require(shown and "VISIBLE" in shown["visible"].upper() and "COLLAPSED" not in shown["visible"].upper(),
                    f"the speedometer must show while riding: {shown}")
            require(shown["LineText"] == CONTRACT["texts"]["untuned"].upper(),
                    f"the speedometer's words: {shown}")
            require(abs(int(shown["ValueText"]) - kmh) <= 1, f"the speedometer must show the ride's km/h: {result['pavement']}")
            statistics("The observed speed raises the top speed without adding regular cycling",
                       pavement_metres > .1 and pavement_stats["topKmh"] == max(kmh, *pavement_speeds) > 0
                       and pavement_stats["cyclingMetres"] == 0,
                       speedometerKmh=kmh, fastestObservedKmh=max(pavement_speeds), **pavement_stats)
            result["pavement"]["pose"] = {"feet": xyz(get("Feet")), "heading": get("Heading"), "pitch": controller.get_control_rotation().pitch}
            yield from shot("unreal-scooter-speedo")
            # the chase camera's pose here, as the web's picture of it: SlowK set to 1 and the game nearly stopped for the picture
            cycle.set_editor_property("SlowK", 1.0)
            u.SystemLibrary.execute_console_command(world, "slomo 0.02", controller)
            yield from frames(0, 2)
            u.SystemLibrary.execute_console_command(world, "pause", controller)
            yield from capture("unreal-scooter-chase-pavement")
            result["pavement"]["chase"] = {"slowK": get("SlowK"), "chaseOn": get("ChaseOn"), "feet": xyz(get("Feet")), "heading": get("Heading"),
                                           "camera": xyz(controller.player_camera_manager.get_camera_location())}
            u.SystemLibrary.execute_console_command(world, "pause", controller)
            u.SystemLibrary.execute_console_command(world, "slomo 1", controller)
            while get("SlowK") > 0 or get("ChaseOn"):
                yield from wait("the pavement chase easing out")

            # 2. the test strip: the take-off off the kicker, the slow motion and the chase camera
            start = u.Vector(UPPER[0] + 150, 0, TOP)
            before_reset = profile()["metres"]
            rider.set_actor_location(start + u.Vector(0, 0, get("CentreHeight")), False, True)
            require(cycle.call_method("TryRideStep", (start, 0.0, 0.0)), "the scooter could not stand on the test deck")
            cycle.set_editor_property("Speed", 0.0)
            controller.set_control_rotation(u.Rotator(pitch=-10, yaw=0))
            yield from frames(.3)
            distance_check("Moving the test fixture between decks is not billed as travel", before_reset)
            corrected = rider.get_actor_location()
            rider.set_actor_location(corrected + u.Vector(0, 30, 0), False, True)
            yield from frames(.1)
            require(horizontal(corrected, rider.get_actor_location()) < .1, "The stationary ride did not correct the capsule")
            distance_check("A stationary capsule correction is not billed as travel", before_reset)
            jump_start = rider.get_actor_location()
            samples = []
            pictured = {}

            def watch():
                cam = controller.player_camera_manager
                target = controller.get_view_target()
                s = {"t": round(now(), 3), "feet": xyz(get("Feet")), "speed": round(get("Speed"), 1), "airborne": get("Airborne"),
                     "clear": round(get("Clear"), 1), "slowOn": get("SlowOn"), "slowK": round(get("SlowK"), 4), "step": round(get("Step"), 5),
                     "chase": get("ChaseOn"), "viewIsScooter": target == cycle, "camera": xyz(cam.get_camera_location()),
                     "heading": round(get("Heading"), 2)}
                samples.append(s)
                if s["slowK"] > .97 and s["chase"] and "chase" not in pictured:
                    pictured["chase"] = s
                return False

            yield from press("W", 9.0, 10, lambda: watch() or (samples and samples[-1]["feet"][0] > LOWER[0] + 300
                                                                and not samples[-1]["airborne"] and not samples[-1]["slowOn"]
                                                                and samples[-1]["slowK"] == 0))
            for _ in range(10):
                watch()
                yield from frames(.05, 1)
            launch = next((i for i, s in enumerate(samples) if s["airborne"] and s["feet"][0] >= RAMP[0] + RAMP[1] - 40), None)
            air = [s for s in samples[launch:] if s["airborne"]] if launch is not None else []
            slow = [s for s in samples if s["slowOn"]]
            deep = [s for s in samples if s["slowK"] > .97]
            frame = 1 / 20  # (-FixedFps 20)
            steps = [round(s["step"] / frame, 3) for s in deep]
            result["jump"] = {"launchAt": samples[launch] if launch is not None else None, "airFrames": len(air),
                              "maxClearCm": max((s["clear"] for s in air), default=0), "slowFrames": len(slow),
                              "firstSlow": slow[0] if slow else None, "deepStepShare": steps[:8],
                              "chaseSample": pictured.get("chase"), "end": samples[-1], "samples": samples[::3]}
            j = result["jump"]
            counted = {str(k): int(v) for k, v in component().call_method("LoadStats").get_editor_property("Counters").items()}
            j["counted"] = {k: counted.get(k, 0) for k in ("scooterJumps", "scooterJumpCm")}
            require(j["counted"]["scooterJumps"] >= 1 and abs(j["counted"]["scooterJumpCm"] - j["maxClearCm"]) <= 1,
                    f"the landing must count the jump and keep the highest: {json.dumps(j)[:1500]}")
            require(launch is not None and samples[launch - 1]["speed"] >= CONTRACT["launch"]["launchSpeedCm"] - 30,
                    f"the scooter must take off over the kicker: {json.dumps(j)[:1500]}")
            require(slow and slow[0]["clear"] >= J["slowmoCm"] and slow[0]["airborne"],
                    f"the slow motion must start once the flight is jump.slowmo clear: {json.dumps(j)[:1500]}")
            require(deep and all(abs(v - J["scale"]) < .03 for v in steps),
                    f"the ride's own step must shrink to jump.scale of the frame: {json.dumps(j)[:1500]}")
            c = pictured.get("chase")
            require(c and c["viewIsScooter"], f"the chase camera must take the view in the slow motion: {json.dumps(j)[:1500]}")
            h = math.radians(c["heading"])
            want = [c["feet"][0] - math.cos(h) * C["backCm"], c["feet"][1] - math.sin(h) * C["backCm"], c["feet"][2] + C["upCm"]]
            result["jump"]["chaseOffCm"] = round(math.dist(want, c["camera"]), 1)
            # (smoothstep(SlowK) > .999 at SlowK .97; the feet are read a frame apart from the camera)
            require(result["jump"]["chaseOffCm"] < 40, f"the chase camera must stand behind and over the scooter: {json.dumps(j)[:1500]}")
            end = samples[-1]
            require(not end["airborne"] and not end["slowOn"] and end["slowK"] == 0 and not end["chase"] and not end["viewIsScooter"],
                    f"the landing must end the slow motion and give the first-person view back: {end}")
            require(abs(end["feet"][2] - (TOP - LOWER[2])) < 3, f"the scooter must land on the lower deck: {end}")
            jump_metres = horizontal(jump_start, rider.get_actor_location()) / 100
            distance_check("Takeoff, flight and landing record only the horizontal distance", before_reset + jump_metres)

            # pictures: the chase camera mid-flight and a side view of the flight (the same strip again)
            for name in ("unreal-scooter-chase", "unreal-scooter-jump-side"):
                rider.set_actor_location(start + u.Vector(0, 0, get("CentreHeight")), False, True)
                cycle.call_method("TryRideStep", (start, 0.0, 0.0))
                cycle.set_editor_property("Speed", 0.0)
                controller.set_control_rotation(u.Rotator(pitch=-10, yaw=0))
                yield from frames(.3)
                u.SystemLibrary.execute_console_command(world, "Input.+key W 1", controller)
                try:
                    if name.endswith("side"):
                        while not (get("Airborne") and get("Feet").x > RAMP[0] + RAMP[1] + 120):
                            yield from wait("the pictured flight")
                    else:
                        while not (get("SlowK") > .97 and get("ChaseOn")):
                            yield from wait("the chase camera")
                    u.SystemLibrary.execute_console_command(world, "slomo 0.02", controller)
                finally:
                    u.SystemLibrary.execute_console_command(world, "Input.-key W", controller)
                if name.endswith("side"):
                    camera, = tagged("test:3040:camera")
                    controller.set_view_target_with_blend(camera, 0)
                    yield from frames(.004, 3)
                yield from shot(name)
                u.SystemLibrary.execute_console_command(world, "slomo 1", controller)
                if name.endswith("side"):
                    controller.set_view_target_with_blend(rider, 0)
                while get("Airborne") or get("SlowK") > 0:
                    yield from wait("landing after the picture")
                yield from frames(.3)

            # Approach a real blocking collider through the normal input.
            wall_start = rider.get_actor_location()
            before_wall = profile()["metres"]
            blocked = []

            def at_wall():
                if get("Blocked"):
                    blocked.append(True)
                    return True
                return False

            yield from press("W", 6, observe=at_wall)
            wall_end = rider.get_actor_location()
            accepted = horizontal(wall_start, wall_end) / 100
            stopped = distance_check("Wall approach bills exactly the accepted route", before_wall + accepted)
            statistics("The collider prevents further travel under W",
                       bool(blocked) and accepted > 0 and 2800 < wall_end.x < 2935, acceptedMetres=accepted, end=xyz(wall_end))
            # A slower retry can still fit a shorter step before the wall.
            yield from press("W", .5)
            final_centimetres = horizontal(wall_end, rider.get_actor_location())
            stopped = distance_check("Short final steps at the wall bill only actual movement",
                                     stopped["metres"] + final_centimetres / 100)
            yield from press("W", .35)
            distance_check("Holding W at the wall records zero additional distance", stopped["metres"])

            # 3. E on the lower deck: the walking eye back, the speedometer gone
            yield from press("E", .075)
            yield from frames(.2)
            gone = speedo(cycle)
            result["dismount"] = {"active": get("Active"), "eye": rider.get_editor_property("base_eye_height"), "standEye": stand_eye,
                                  "speedo": gone, "viewIsRider": controller.get_view_target() == rider}
            require(not get("Active"), f"E on the wide deck must put the rider down: {result['dismount']}")
            require(abs(result["dismount"]["eye"] - stand_eye) < .01 and result["dismount"]["viewIsRider"],
                    f"the walking eye and view must come back: {result['dismount']}")
            require(gone and "COLLAPSED" in gone["visible"].upper(), f"the speedometer must hide after the ride: {gone}")
            distance_check("Dismounting does not add scooter distance", stopped["metres"])
            yield from frames(2.15)
            flushed = profile()
            statistics("The usual timer saves whole metres, the fraction and the best speed",
                       flushed["pending"] == 0 and 0 < flushed["savedFraction"] < 1 and flushed["metres"] >= 50
                       and flushed["topKmh"] == flushed["storedTop"] > 0 and flushed["cyclingMetres"] == 0, **flushed)

            # 4. #3040: the screwdriver taken from the hall's EL/C cabinet with E, then the tuning at the hatch and a ride on
            # the tuned scooter
            T, TX = CONTRACT["tune"], CONTRACT["texts"]
            hand = rider.get_component_by_class(u.load_class(None, HAND_CLASS))
            carries = MEASUREMENTS["interaction"]["carry"]["items"]
            index, item_row = next(((i, item) for i, item in enumerate(carries) if item["id"] == T["tool"]), (-1, None))
            require(item_row, f"the export must carry the screwdriver {T['tool']}")
            require(hand.get_editor_property("Held") < 0, "the hand must be empty after the ride")
            require(str(get("ToolTag")) == T["tool"], f"the tool that tunes must be the screwdriver: {get('ToolTag')}")
            tune = result["tune"] = {"tool": item_row["id"]}
            deck_spot, deck_turn = rider.get_actor_location(), controller.get_control_rotation()

            def look_at(target):
                controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(
                    controller.player_camera_manager.get_camera_location(), target))
                yield from frames(.2, 2)

            # in front of the cabinet, as test_flashlight.py: E opens its door, E on the screwdriver's grab box takes it
            power = MEASUREMENTS["interaction"]["power"]
            centre = u.Vector(*power["pick"]["centre"]["unreal"])
            approach = centre + u.Vector(*power["normal"]) * 95
            approach.z = rider.capsule_component.get_scaled_capsule_half_height() + 4
            rider.set_actor_location(approach, False, True)
            rider.character_movement.stop_movement_immediately()
            yield from frames(.8)
            yield from look_at(centre)
            cabinet, = tagged("interact:" + power["cabinet"])
            opening = tune["opening"] = []
            for _ in range(3):  # (as test_flashlight.py: now and then the console's E never reaches the controller)
                if cabinet.get_editor_property("TargetOpen"):
                    break
                hand.call_method("Look")
                seen = hand.get_editor_property("HitActor")
                opening.append({"sight": seen.get_name() if seen else None, "eye": xyz(controller.player_camera_manager.get_camera_location()),
                                "feet": xyz(rider.get_actor_location()), "uses": controller.get_editor_property("HandUses")})
                yield from press("E", .15, 2)
                yield from frames(.5)
            require(cabinet.get_editor_property("TargetOpen"), f"E must open the hall's electrical cabinet: {tune}")
            box, = tagged("carry:" + item_row["id"])
            home = box.get_attach_parent_actor().get_actor_location()
            yield from look_at(box.get_actor_location())
            hand.call_method("Look")
            hit = hand.get_editor_property("HitActor")
            tune["cabinet"] = {"home": xyz(home), "sight": hit.get_name() if hit else None}
            require(hit == box, f"the hand's trace must reach the screwdriver's grab box in the cabinet: {tune}")
            yield from press("E", .075)
            yield from frames(.3)
            held = hand.get_editor_property("Held")
            icons = hand.get_editor_property("ItemIconTextures")
            tune["taken"] = {"held": held, "index": index, "icon": icons[held + 1].get_name() if 0 <= held < len(icons) - 1 else None,
                             "home": xyz(home), "now": xyz(box.get_attach_parent_actor().get_actor_location())}
            require(held == index and tune["taken"]["icon"] == "T_Inventory_1fa9b",
                    f"E must take the screwdriver into the hand with its own icon: {tune}")
            yield from capture("unreal-screwdriver-taken")
            # back on the lower deck beside the scooter, the screwdriver in the hand
            rider.set_actor_location(deck_spot, False, True)
            rider.character_movement.stop_movement_immediately()
            controller.set_control_rotation(deck_turn)
            yield from frames(.6)
            require(hand.get_editor_property("Held") == index, f"the screwdriver must stay in the hand: {tune}")

            def aim_hatch():
                hatch = cycle.call_method("HatchPoint")
                eye = controller.player_camera_manager.get_camera_location()
                controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, hatch))
                return round((hatch - eye).length(), 1)

            def prompt():
                widget = cycle.get_editor_property("TunePrompt")
                if not widget:
                    return None
                return {"words": str(widget.get_editor_property("Words").get_content().get_text()),
                        "fill": round(widget.get_editor_property("Fill").get_editor_property("percent"), 3),
                        "visible": str(widget.get_visibility())}

            tune["eyeToHatchCm"] = aim_hatch()
            yield from frames(.15)
            u.SystemLibrary.execute_console_command(world, "Input.+key E 1", controller)
            try:
                yield from frames(3.0)
                tune["held3s"] = {"progress": round(get("TuneProgress"), 3), "holding": get("TuneHolding"), "active": get("Active"),
                                  "prompt": prompt()}
                yield from capture("unreal-scooter-tune-prompt")
                held = tune["held3s"]
                require(held["holding"] and not get("Tuned") and not held["active"],
                        f"E with the tool at the hatch must start the hold, not the mount: {tune}")
                require(abs(held["progress"] - 3.0) < .25, f"the hold must grow by the frame time: {tune}")
                pct = round(held["progress"] / T["timeS"] * 100)
                require(held["prompt"] and held["prompt"]["words"] == f"{TX['tunePrompt']['keyboard']}{pct} %"
                        and "COLLAPSED" not in held["prompt"]["visible"].upper() and abs(held["prompt"]["fill"] - pct / 100) < .02,
                        f"the hatch's prompt with its percent: {tune}")
                # looking away pauses it, nothing is lost
                turned = controller.get_control_rotation()
                controller.set_control_rotation(u.Rotator(pitch=0, yaw=turned.yaw + 100))
                yield from frames(0, 3)  # (the camera follows the control rotation a frame later)
                before = get("TuneProgress")
                yield from frames(1.0)
                tune["away"] = {"progress": round(get("TuneProgress"), 3), "holding": get("TuneHolding"), "prompt": prompt()}
                require(abs(tune["away"]["progress"] - before) < 1e-3 and tune["away"]["holding"]
                        and "COLLAPSED" in tune["away"]["prompt"]["visible"].upper(), f"looking away must pause the hold: {tune}")
            finally:
                u.SystemLibrary.execute_console_command(world, "Input.-key E", controller)
            yield from frames(.2)
            tune["released"] = {"progress": round(get("TuneProgress"), 3), "holding": get("TuneHolding")}
            require(not tune["released"]["holding"] and abs(tune["released"]["progress"] - before) < 1e-3,
                    f"letting go must end the hold and keep the progress: {tune}")
            # again, until it is tuned
            aim_hatch()
            yield from frames(.15)
            yield from press("E", T["timeS"], observe=lambda: get("Tuned"))
            counters = {str(k): int(v) for k, v in component().call_method("LoadStats").get_editor_property("Counters").items()}
            tune["done"] = {"tuned": get("Tuned"), "progress": round(get("TuneProgress"), 3), "holding": get("TuneHolding"),
                            "active": get("Active"), "count": counters.get(T["stat"], 0), "prompt": prompt()}
            require(tune["done"]["tuned"] and abs(tune["done"]["progress"] - T["timeS"]) < 1e-3 and not tune["done"]["holding"]
                    and not tune["done"]["active"] and tune["done"]["count"] == 1, f"the hold must tune the scooter and count it: {tune}")
            # a tuned hatch says so and does not mount
            tasks = controller.get_component_by_class(u.load_class(None, TASKS_CLASS))
            aim_hatch()
            yield from frames(.15)
            yield from press("E", .075)
            yield from frames(.15)
            said = [str(w) for w in tasks.get_editor_property("Said")]
            tune["blocked"] = {"active": get("Active"), "said": said[-3:]}
            require(not get("Active") and TX["tunedBlocked"] in said, f"a tuned hatch says the web's line: {tune}")
            # the screwdriver out of play: E mounts the tuned scooter (the test unsets the tool rather than stowing it)
            cycle.set_editor_property("ToolTag", u.Name("None"))
            controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(
                controller.player_camera_manager.get_camera_location(), get("Pick").get_actor_location()))
            yield from frames(.15)
            yield from press("E", .075)
            yield from frames(.15)
            require(get("Active"), f"E must mount the tuned scooter: {tune}")
            tuned_start = u.Vector(LOWER[0] + 100, 0, TOP - LOWER[2])
            rider.set_actor_location(tuned_start + u.Vector(0, 0, get("CentreHeight")), False, True)
            require(cycle.call_method("TryRideStep", (tuned_start, 0.0, 0.0)), "the tuned scooter could not stand on the lower deck")
            cycle.set_editor_property("Speed", 0.0)
            controller.set_control_rotation(u.Rotator(pitch=CONTRACT["view"]["pitchDeg"], yaw=0))
            yield from frames(.3)
            fixture = dict(CONTRACT["fixtures"]["tunedPedalling"])
            began = now()
            reading = {}

            def tuned_speed():
                if now() - began >= 2.0 and "speed" not in reading:
                    reading.update(speed=round(get("Speed"), 1), at=round(now() - began, 3))
                    return True
                return False

            u.SystemLibrary.execute_console_command(world, "Input.+key W 1", controller)
            try:
                while not tuned_speed():
                    yield from wait("riding the tuned scooter")
                shown = speedo(cycle)
                yield from capture("unreal-scooter-tuned-speedo")
            finally:
                u.SystemLibrary.execute_console_command(world, "Input.-key W", controller)
            want = fixture[2] + (reading["at"] - 2.0) * (fixture[2] - fixture[1])
            tune["ride"] = {**reading, "web": round(want, 1), "speedo": shown, "kmh": round(reading["speed"] * .036)}
            require(reading["speed"] > CONTRACT["profile"]["capCm"] + 300 and abs(reading["speed"] - want) < .05 * want,
                    f"the tuned scooter must follow the web's tuned speed: {tune}")
            require(shown["LineText"] == TX["tuned"].upper() and abs(int(shown["ValueText"]) - tune["ride"]["kmh"]) <= 2,
                    f"the speedometer must say the tuned line: {tune}")
            yield from frames(.3)
            yield from press("E", .075)
            yield from frames(.2)
            require(not get("Active"), f"E must put the rider down after the tuned ride: {tune}")
            yield from frames(2.15)
            flushed = profile()
        LEVELS.editor_request_end_play()
        while EDITOR.get_game_world():
            yield from wait("closing the ordinary profile")
        world, rider, controller = yield from play()
        yield from frames(.6)
        restored = distance_check("Restart keeps the exact accumulated scooter distance", flushed["metres"])
        statistics("The previous speed, fraction and drawing data survived restart",
                   restored == flushed, **restored)
        panel = controller.get_component_by_class(u.load_class(None, UI_CLASS)).get_editor_property("Menu")
        panel.call_method("Open", (False,))
        for _ in range(4):
            yield from wait("opening the main menu")
        panel.get_editor_property("ExtStats").get_editor_property("on_clicked").broadcast()
        kind = u.load_class(None, STATS_WIDGET)
        while not (widget := next((w for w in u.ObjectIterator(kind) if w.get_world() == world and w.is_in_viewport()), None)):
            yield from wait("opening the ordinary statistics menu")
        rows = str(widget.get_editor_property("Rows").get_content().get_text()).splitlines()
        kept = {str(k): int(v) for k, v in component().call_method("LoadStats").get_editor_property("Counters").items()}
        high = f" · högsta {kept['scooterJumpCm']} cm" if kept.get("scooterJumpCm") else ""
        row = (f"Elsparkcykel   {restored['metres'] / 1000:.1f} km  ·  {kept.get('scooterJumps', 0)} hopp{high}"
               f" · max {restored['topKmh']} km/h · {kept.get('scooterTunes', 0)} trimmade")
        statistics("The loaded menu shows kilometres, real top speed and the tunings", row in rows and kept.get("scooterTunes") == 1,
                   row=row, rows=rows)
        for _ in range(12):
            yield from wait("settling the statistics menu")
        yield from capture("unreal-statistik-elsparkcykel")
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_SCOOTER_MOTION_PIE_OK")
    finally:
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, EDITOR, timeout=75)
        for actor in test_actors:
            ACTORS.destroy_actor(actor)
