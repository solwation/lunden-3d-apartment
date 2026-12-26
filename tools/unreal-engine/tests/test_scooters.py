"""#2703: the rental e-scooters on the ordinary L_Lunden (-WithRhi), from the ordinary game camera.

On the scooter with the longest open pavement ahead (build_scooters.py; export-scooters.js places them as the web
does): stand behind it with the basketball in the hand, aim and press E (the stock pick and use path); the ball leaves
the hand; W from rest is sampled against the web's own speed (scooter-contract.json fixtures: bicycleSpeed with
SCOOTER.untuned, 20 km/h); letting go coasts as the web; S brakes to a stop within the web's time and distance; a block
put in its way stops it where the web's hull stops (front + radius); E puts the rider down beside it, the ball is back
and W walks; a restart puts it back at its place and the player profile opens standing. Writes
Saved/Scooters2703/result.json and pictures; logs LUNDEN_SCOOTERS_PIE_OK.
"""

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/Scooters2703"
MEASUREMENTS = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
SPEC = MEASUREMENTS["interaction"]["scooters"]
CONTRACT = json.loads((PROJECT.parents[1] / "tools/unreal-engine/scooter-contract.json").read_text(encoding="utf-8"))
BIKE = json.loads((PROJECT.parents[1] / "tools/unreal-engine/bicycle-contract.json").read_text(encoding="utf-8"))
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(420)


def xyz(p):
    return [round(value, 2) for value in (p.x, p.y, p.z)]


def hit_of(response):
    if isinstance(response, tuple):
        response = response[-1] if response[0] else None
    data = response.to_tuple() if response else None
    return data if data and data[0] else None


@u.AutomationScheduler.add_latent_command
def scooters_test():
    source_world = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    if not source_world:
        raise RuntimeError("The composed map is required")
    sky, = u.GameplayStatics.get_all_actors_with_tag(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14.0, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    RESULTS.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    deadline = time.monotonic() + 400
    result = {"engine": u.SystemLibrary.get_engine_version(), "scooters": len(SPEC["scooters"]), "shots": {},
              "web": CONTRACT["fixtures"]}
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

    def tagged(tag):
        return u.GameplayStatics.get_all_actors_with_tag(world, tag)

    def play():
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and len(u.GameplayStatics.get_all_actors_with_tag(game, "scooter:controller")) == len(SPEC["scooters"]):
                return game, pawn, pawn.get_controller()
            yield from wait("starting the ordinary map")

    def aim(target):
        camera = controller.player_camera_manager
        controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), target))
        yield from frames(.13)

    def press(name, seconds, observe=None):
        u.SystemLibrary.execute_console_command(world, f"Input.+key {name} 1", controller)
        try:
            end = now() + seconds
            while now() < end:
                if observe:
                    observe()
                yield from wait(f"holding {name}")
        finally:
            u.SystemLibrary.execute_console_command(world, f"Input.-key {name}", controller)

    def view_hit():
        camera = controller.player_camera_manager
        eye = camera.get_camera_location()
        end = eye + u.MathLibrary.get_forward_vector(camera.get_camera_rotation()) * 260
        data = hit_of(u.SystemLibrary.line_trace_single(world, eye, end, u.TraceTypeQuery.ECC_VISIBILITY, False, [rider],
                                                         u.DrawDebugTrace.NONE, True))
        return data[9] if data else None

    obstacles = []  # (picks moved into the way as a block: they count)

    def free(origin, direction, length=1200):
        # (the scooters' E picks are no obstacles: #3040 made them an 80 cm box round the stem and its hatch)
        picks = [c.get_editor_property("Pick") for c in tagged("scooter:controller")]
        picks = [p for p in picks if p not in obstacles]
        data = hit_of(u.SystemLibrary.sphere_trace_single(world, origin + u.Vector(0, 0, 50), origin + u.Vector(0, 0, 50) + direction * length,
                                                          32, u.TraceTypeQuery.ECC_VISIBILITY, False, [rider, *picks], u.DrawDebugTrace.NONE, True))
        return data[3] if data else length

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

    def hand():
        return next(c for c in rider.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C")

    try:
        world, rider, controller = yield from play()
        yield from frames(.6)
        # the scooter with the longest open, level run ahead of it
        best = None
        for row in SPEC["scooters"]:
            home = u.Vector(*row["home"])
            ahead = u.Vector(math.cos(math.radians(row["yaw"])), math.sin(math.radians(row["yaw"])), 0)
            run = free(home + ahead * 60, ahead)
            behind = free(home - ahead * 60, ahead * -1, 240) + 60  # (from past its own pick)
            if behind > 200 and (best is None or run > best[0]):
                best = (run, row, ahead)
        require(best, "no scooter has room behind it to stand")
        run, row, ahead = best
        result["scooter"] = {"id": row["id"], "home": row["home"], "yaw": row["yaw"], "freeAheadCm": round(run, 1)}
        require(run > 900, f"No scooter has 9 m of open pavement ahead: {result['scooter']}")
        cycle, = tagged(f"scooter:{row['id']}")
        get = cycle.get_editor_property
        home = u.Vector(*row["home"])
        parked, = tagged(f"scooter:{row['id']}:parked")
        half = rider.capsule_component.get_scaled_capsule_half_height()
        require(rider.set_actor_location(home - ahead * 130 + u.Vector(0, 0, half + 12), False, True), "no room behind the scooter")
        rider.character_movement.stop_movement_immediately()
        yield from frames(.6)
        carries = MEASUREMENTS["interaction"]["carry"]["items"]
        index, item_row = next((i, item) for i, item in enumerate(carries) if item["id"].startswith("furn_basketball_"))
        ball, = tagged(item_row["id"])
        ball_box, = tagged("carry:" + item_row["id"])
        hand().call_method("Take", (index, ball, ball_box))
        yield from aim(u.Vector(*row["pick"]))
        yield from shot("scooter-choice")
        aimed = view_hit()
        require(aimed == get("Pick"), f"the stock pick hit {aimed.get_name() if aimed else None}, not the scooter")
        yield from press("E", .075)
        yield from frames(.15)
        require(get("Active"), f"E did not mount the scooter from {xyz(rider.get_actor_location())}")
        result["mountedFromHomeCm"] = round((get("Feet") - home).length(), 2)
        require(result["mountedFromHomeCm"] < 5, "the scooter mounts where it stands (the web's extraction from 0 m)")
        require(parked.get_editor_property("hidden") and not get("RideParts")[0].get_editor_property("hidden"), "only this scooter moves")
        require(hand().get_editor_property("Held") < 0 and ball.get_editor_property("hidden"), "the ball must leave the hand while riding")

        # W from rest against the web's speed
        controller.set_control_rotation(u.Rotator(pitch=CONTRACT["view"]["pitchDeg"], yaw=get("Heading")))
        yield from frames(.2)
        trace = []
        clock = [0.0]

        def record():
            # (the ride's own clock: the sum of its clamped steps, BICYCLE.maxDt, as the web's; an editor hitch longer
            # than maxDt loses game time in both, so the web's fixtures are compared on this clock)
            clock[0] += get("Step")
            trace.append((clock[0], get("Speed")))

        def at(times, onset):
            out = []
            for t in times:
                want = onset + t
                after = next((k for k, (tt, _) in enumerate(trace) if tt >= want), None)
                if after is None or after == 0:
                    continue
                (t0, v0), (t1, v1) = trace[after - 1], trace[after]
                out.append([t, round(v0 + (v1 - v0) * (want - t0) / max(t1 - t0, 1e-6), 1)])
            return out

        # W held until the ride's own clock has run 4.1 s since the motor started (an editor hitch costs game time)
        u.SystemLibrary.execute_console_command(world, "Input.+key W 1", controller)
        try:
            while not any(v > 0 for _, v in trace) or clock[0] - next(t for t, v in trace if v > 0) < 4.15:
                record()
                yield from wait("holding W")
        finally:
            u.SystemLibrary.execute_console_command(world, "Input.-key W", controller)
        # the clock starts where the motor started (the key reaches the game a frame or two after it is pressed):
        # the first moving frame, less the time its speed took at the web's net acceleration (pedal - rolling)
        net = CONTRACT["profile"]["pedalCm"] - CONTRACT["profile"]["rollingCm"]
        first = next((t, v) for t, v in trace if v > 0)
        onset = first[0] - first[1] / net
        samples = at([t for t, _ in CONTRACT["fixtures"]["pedalling"]], onset)
        result["pedalling"] = samples
        web = dict((t, v) for t, v in CONTRACT["fixtures"]["pedalling"])
        result["pedallingErrorCm"] = round(max(abs(v - web[t]) for t, v in samples), 1)
        require(len(samples) == len(web) and result["pedallingErrorCm"] < 25, f"W must follow the web's speed: {samples} vs {web}")
        trace.clear()
        released = now()
        while now() - released < 2.4:
            record()
            yield from wait("coasting")
        released = trace[0][0]
        top_v = CONTRACT["fixtures"]["topCm"]
        # (the release reaches the game a frame later too: the clock starts at the last frame at the top speed)
        onset = max(t for t, v in trace if v >= top_v - .5) if any(v >= top_v - .5 for _, v in trace) else released
        samples = at([t for t, _ in CONTRACT["fixtures"]["coasting"]], onset)
        result["coasting"] = samples
        cweb = dict((t, v) for t, v in CONTRACT["fixtures"]["coasting"])
        result["coastingErrorCm"] = max(abs(v - cweb[t]) for t, v in samples)
        require(result["coastingErrorCm"] < 25, f"letting go must coast as the web: {samples} vs {cweb}")
        yield from shot("scooter-riding")
        # back up to speed, then S to a stop
        yield from press("W", 2.0)
        top, braked_from = get("Speed"), u.Vector(get("Feet").x, get("Feet").y, get("Feet").z)
        trace.clear()
        # S held until stopped, by the ride's own clock (at most 2 s of it)
        u.SystemLibrary.execute_console_command(world, "Input.+key S 1", controller)
        try:
            began = clock[0]
            while clock[0] - began < 2.0 and not any(v <= 0 for _, v in trace):
                record()
                yield from wait("holding S")
        finally:
            u.SystemLibrary.execute_console_command(world, "Input.-key S", controller)
        # (from the last frame at full speed, as for coasting: the key reaches the game a frame or two later)
        onset = max(t for t, v in trace if v >= top - .5) if any(v >= top - .5 for _, v in trace) else trace[0][0]
        stop = next((t for t, v in trace if v <= 0), None)
        result["brakeSeconds"] = round(stop - onset, 3) if stop is not None else None
        at_onset = next(k for k, (t, _) in enumerate(trace) if t >= onset)
        braked_to = get("Feet")
        result["brake"] = {"fromCm": round(top, 1), "seconds": result.get("brakeSeconds"),
                           "distanceCm": round(sum((trace[k][1] + trace[k - 1][1]) / 2 * (trace[k][0] - trace[k - 1][0]) for k in range(at_onset + 1, len(trace))), 1),
                           "travelledCm": round((u.Vector(braked_to.x, braked_to.y, braked_to.z) - braked_from).length(), 1),
                           "web": CONTRACT["fixtures"]["braking"]}
        scale = top / CONTRACT["fixtures"]["topCm"]
        require(result.get("brakeSeconds") is not None and abs(result["brakeSeconds"] - CONTRACT["fixtures"]["braking"]["seconds"] * scale) < .25
                and abs(result["brake"]["distanceCm"] - CONTRACT["fixtures"]["braking"]["distanceCm"] * scale * scale) < 45,
                f"S must brake as the web: {result['brake']}")

        # an obstacle ahead: the web's hull stops the scooter at its front + radius
        feet = get("Feet")
        heading = get("Heading")
        forward = u.Vector(math.cos(math.radians(heading)), math.sin(math.radians(heading)), 0)
        if free(u.Vector(feet.x, feet.y, feet.z), forward, 500) < 450:
            heading += 180
            forward = forward * -1
            controller.set_control_rotation(u.Rotator(pitch=-10, yaw=heading))
            yield from frames(.3)
        face = u.Vector(feet.x, feet.y, feet.z) + forward * 400
        # (the block: another scooter's E pick in this play session, a box that blocks the view channel the ride's hull
        # sweeps, moved into the way and widened to a wall 2.4 m wide)
        other = next(r for r in SPEC["scooters"] if r["id"] != row["id"])
        block, = tagged(f"scooter:{other['id']}:pick-surface")
        block.detach_from_actor(u.DetachmentRule.KEEP_WORLD, u.DetachmentRule.KEEP_WORLD, u.DetachmentRule.KEEP_WORLD)
        obstacles.append(block)
        # (#3040: the pick is now PICK_HALF 40 cm each way; keep the block 40 x 240 x 174 cm as with the old 20 x 20 x 29 pick)
        block.set_actor_scale3d(u.Vector(.5, 3, 2.175))
        block.set_actor_location_and_rotation(face + forward * 20 + u.Vector(0, 0, 80), u.Rotator(yaw=heading), False, True)
        yield from frames(.2)
        seen = free(u.Vector(feet.x, feet.y, feet.z), forward, 600)
        result["blockSeenAtCm"] = round(seen, 1)
        require(seen < 420, f"the block must stand in the way ({seen} cm free)")
        yield from press("W", 3.0)
        yield from frames(.3)
        feet = get("Feet")
        gap = (face - u.Vector(feet.x, feet.y, feet.z)).dot(forward)
        expected = SPEC["motion"]["front"] + SPEC["motion"]["radius"]
        result["obstacle"] = {"gapCm": round(gap, 1), "webCm": expected, "speed": round(get("Speed"), 1)}
        require(abs(gap - expected) < 15 and abs(get("Speed")) < 1, f"the block must stop the scooter at the web's hull: {result['obstacle']}")
        block.set_actor_location(u.Vector(0, 0, -100000), False, True)
        yield from frames(.2)

        # E: down beside it, the ball back, walking
        yield from press("E", .075)
        yield from frames(.2)
        require(not get("Active"), "E must put the rider down")
        left = get("Bike").get_actor_location()
        standing = rider.get_actor_location()
        result["standingOffsetCm"] = round(u.Vector(standing.x - left.x, standing.y - left.y, 0).length(), 1)
        stands = BIKE["dismount"]["standCm"]
        require(stands[0] - 2 <= result["standingOffsetCm"] <= stands[-1] + 2, f"stand at the web's distances: {result['standingOffsetCm']}")
        require(hand().get_editor_property("Held") == index and not ball.get_editor_property("hidden"), "the ball must be back in the hand")
        yield from frames(.5)
        result["movedAfterDismountCm"] = round((get("Bike").get_actor_location() - left).length(), 2)
        require(result["movedAfterDismountCm"] < .1, "the scooter stays where it was left")
        yield from aim(left + u.Vector(0, 0, 60))
        yield from shot("scooter-left")
        hand().call_method("Release", (standing + u.Vector(0, 0, -half + 15), u.Rotator(), True))
        walked = rider.get_actor_location()
        yield from aim(standing + (standing - left) + u.Vector(0, 0, 74))
        yield from press("W", .25)
        result["walkingAfterCm"] = round((rider.get_actor_location() - walked).length(), 1)
        require(result["walkingAfterCm"] > 15, "W must walk again")

        stats_class = u.load_class(None, "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C")
        stats = controller.get_component_by_class(stats_class)
        saved = stats.call_method("LoadStats")
        result["ordinaryCycleMetres"] = (dict(saved.get_editor_property("Counters").items()).get("cycleMetres", 0)
                                         + saved.get_editor_property("CycleRemainder")
                                         + stats.get_editor_property("PendingCycle"))
        require(result["ordinaryCycleMetres"] == 0, "Riding the scooter must not add ordinary cycling metres")

        # restart: the scooter back at its place, the player standing in the reopened profile
        LEVELS.editor_request_end_play()
        while EDITOR.get_game_world():
            yield from wait("closing the first visit")
        world, rider, controller = yield from play()
        yield from frames(.8)
        cycle, = tagged(f"scooter:{row['id']}")
        result["restartHomeErrorCm"] = round((cycle.get_editor_property("Bike").get_actor_location() - home).length(), 2)
        result["restartStanding"] = bool(rider.character_movement.is_moving_on_ground()) and not controller.is_move_input_ignored()
        require(result["restartHomeErrorCm"] < .1 and result["restartStanding"], f"a restart must reopen normally: {result}")
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_SCOOTERS_PIE_OK")
    finally:
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, EDITOR)
