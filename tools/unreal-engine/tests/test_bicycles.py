"""#2702: the other yard bicycles on the ordinary L_Lunden (-WithRhi), from the ordinary game camera.

For three yard bikes other than #2357's and one in the garage (#3032; export-yard-bicycle.js bicyclesMeasurements, build_yard_bicycle.py):
stand in the aisle behind
it, aim at it and press E (the stock pick and use path); it leaves its rack backwards to its measured exit and only that
bike's parts move; W rides it and both wheels keep contact with the ground under them (the frame pitched between them,
Player.bikeSupport), one also down the courtyard ramp by Hus L, where E between the ramp's walls keeps the rider on the
bike; E puts the rider down at a safe side and the bike stays where it was left; W walks again. One is mounted with the
basketball in the hand: it leaves the hand while riding and is back after the dismount (holdable.js stowBicycleHand /
restoreBicycleHand). A restart puts every ridden bike back at its rack. Writes Saved/Bicycles2702/result.json and
pictures; logs LUNDEN_BICYCLES_PIE_OK.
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
RESULTS = PROJECT / "Saved/Bicycles2702"
MEASUREMENTS = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
CONTRACT = json.loads((PROJECT.parents[1] / "tools/unreal-engine/bicycle-contract.json").read_text(encoding="utf-8"))
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(420)


def xyz(p):
    return [round(value, 2) for value in (p.x, p.y, p.z)]


def rideable():
    """The bikes build_yard_bicycle.py binds: those with parked parts of their own."""
    bikes = MEASUREMENTS["interaction"]["bicycles"]
    uses = {}
    for bike in bikes:
        for part in bike["parts"]:
            uses[part] = uses.get(part, 0) + 1
    return [b for b in bikes if all(uses[p] == 1 for p in b["parts"])]


def chosen():
    bikes = rideable()
    # the bikes with the most room round their rack exit: far from the rack's ends and from every other bike's home
    racks = {r["id"]: r for r in MEASUREMENTS["site"]["parkedVehicles"]["blockers"]}
    every = MEASUREMENTS["interaction"]["bicycles"]
    def room(b):
        d = u.Vector(*b["departure"])
        others = min((d - u.Vector(*o["home"])).length() for o in every if o is not b)
        rack = racks.get(b["rack"])
        if not rack:
            return others
        xs, ys = [p[0] * 100 for p in rack["foot"]], [p[1] * 100 for p in rack["foot"]]
        ends = min(d.x - min(xs), max(xs) - d.x) if max(xs) - min(xs) > max(ys) - min(ys) else min(d.y - min(ys), max(ys) - d.y)
        return min(others, ends)
    others = sorted((b for b in bikes if b["area"] == "yard" and b["id"] != "yard-bicycle-0"), key=room, reverse=True)
    first = others[0]
    second = next((b for b in others if b["rack"] != first["rack"]), others[1])
    third = next(b for b in others if b not in (first, second))
    # (the courtyard's ramp by Hus L's east gable, src/config.js COURTYARD ramp: x 11.6-13.5, z 11.5-24.5, 0.9 m)
    garage = max((b for b in bikes if b["area"] == "garage"), key=room)  # #3032: its own parts since the racks were thinned
    return [("yard-a", first, False, None), ("yard-b", second, False, (1255.0, 1250.0, 2350.0)), ("yard-c", third, True, None),
            ("garage-a", garage, False, None)]


@u.AutomationScheduler.add_latent_command
def bicycles_test():
    source_world = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    if not source_world:
        raise RuntimeError("The composed map is required")
    sky, = u.GameplayStatics.get_all_actors_with_tag(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14.0, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    RESULTS.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    deadline = time.monotonic() + 400
    bikes = chosen()
    result = {"engine": u.SystemLibrary.get_engine_version(), "bikes": {}, "shots": {},
              "counts": {a: sum(1 for b in MEASUREMENTS["interaction"]["bicycles"] if b["area"] == a) for a in ("yard", "courtyard", "garage")},
              "rideable": len(rideable())}
    world = rider = controller = None

    def wait(reason):
        if time.monotonic() > deadline:
            raise RuntimeError(f"Timed out while {reason}: {json.dumps(result)[:1500]}")
        yield

    def frames(seconds, minimum=0):
        end = u.GameplayStatics.get_time_seconds(world) + seconds
        while minimum > 0 or u.GameplayStatics.get_time_seconds(world) < end:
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
            if pawn and len(u.GameplayStatics.get_all_actors_with_tag(game, "bicycle:controller")) == len(rideable()):
                return game, pawn, pawn.get_controller()
            yield from wait("starting the ordinary map")

    def aim(target):
        camera = controller.player_camera_manager
        controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), target))
        yield from frames(.13)

    def input_key(name, seconds, minimum=0, observe=None):
        u.SystemLibrary.execute_console_command(world, f"Input.+key {name} 1", controller)
        try:
            for frame in frames(seconds, minimum):
                if observe:
                    observe()
                yield frame
        finally:
            u.SystemLibrary.execute_console_command(world, f"Input.-key {name}", controller)
        yield from frames(.12, minimum)

    def trace_down(point):
        response = u.SystemLibrary.line_trace_single(world, point + u.Vector(0, 0, 60), point - u.Vector(0, 0, 80),
                                                    u.TraceTypeQuery.ECC_VISIBILITY, False, [rider], u.DrawDebugTrace.NONE, True)
        if isinstance(response, tuple):
            response = response[-1] if response[0] else None
        data = response.to_tuple() if response else None
        return data[4].z if data and data[0] else None

    def view_hit():
        camera = controller.player_camera_manager
        eye = camera.get_camera_location()
        end = eye + u.MathLibrary.get_forward_vector(camera.get_camera_rotation()) * 220
        response = u.SystemLibrary.line_trace_single(world, eye, end, u.TraceTypeQuery.ECC_VISIBILITY, False,
                                                    [rider], u.DrawDebugTrace.NONE, True)
        if isinstance(response, tuple):
            response = response[-1] if response[0] else None
        data = response.to_tuple() if response else None
        return data[9] if data and data[0] else None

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

    def ride_one(area, bike, holding, slope=None):
        cycle, = tagged(f"bicycle:{bike['id']}")
        get = cycle.get_editor_property
        row = {"id": bike["id"], "webId": bike["webId"], "rack": bike["rack"]}
        result["bikes"][area] = row
        home, departure, pick = (u.Vector(*bike[k]) for k in ("home", "departure", "pick"))
        originals = [tagged(name)[0] for name in bike["parts"]]
        copies = list(get("RideParts"))
        require(not any(a.get_editor_property("hidden") for a in originals) and all(a.get_editor_property("hidden") for a in copies),
                f"{area}: only the parked parts should show before the ride")
        out = departure - home
        out.z = 0
        out = out / max(out.length(), 1)
        half = rider.capsule_component.get_scaled_capsule_half_height()
        require(rider.set_actor_location(departure + out * 45 + u.Vector(0, 0, half + 12), False, True), f"{area}: no room in the aisle")
        rider.character_movement.stop_movement_immediately()
        yield from frames(.6)
        if holding:
            carries = MEASUREMENTS["interaction"]["carry"]["items"]
            index, item_row = next((i, item) for i, item in enumerate(carries) if item["id"].startswith("furn_basketball_"))
            thing, = tagged(item_row["id"])
            box, = tagged("carry:" + item_row["id"])
            hand().call_method("Take", (index, thing, box))
            yield from frames(.2)
            require(hand().get_editor_property("Held") == index, "the hand did not take the basketball")
            row["heldBefore"] = item_row["id"]
        yield from aim(pick)
        yield from shot(f"{area}-bike-choice")
        aimed = view_hit()
        require(aimed == get("Pick"), f"{area}: the stock pick hit {aimed.get_name() if aimed else None}, not the bike")
        yield from input_key("E", .075)
        require(get("Active"), f"{area}: E did not mount at {xyz(rider.get_actor_location())}")
        mounted = u.Vector(get("Feet").x, get("Feet").y, get("Feet").z)
        row["mountedAtExitCm"] = round((mounted - departure).length(), 2)
        require(row["mountedAtExitCm"] < 5, f"{area}: mounting must reach the rack exit, {row['mountedAtExitCm']} cm off")
        require(all(a.get_editor_property("hidden") for a in originals) and not any(a.get_editor_property("hidden") for a in copies),
                f"{area}: exactly this bike must move, without a copy left at its rack")
        if holding:
            row["heldWhileRiding"] = hand().get_editor_property("Held")
            require(row["heldWhileRiding"] < 0 and get("Stowed") and thing.get_editor_property("hidden"),
                    "the held basketball must leave the hand while riding")
        samples = []

        def contact():
            feet, heading, pitch = get("Feet"), get("Heading"), get("Pitch")
            forward = u.Vector(math.cos(math.radians(heading)), math.sin(math.radians(heading)), 0)
            wheels = []
            for at in (CONTRACT["ground"]["wheelRearCm"], CONTRACT["ground"]["wheelFrontCm"]):
                point = u.Vector(feet.x, feet.y, feet.z) + forward * at
                ground = trace_down(point)
                wheel = feet.z + math.sin(math.radians(pitch)) * at
                wheels.append(None if ground is None else round(wheel - ground, 2))
            samples.append({"feet": xyz(feet), "pitch": round(pitch, 2), "speed": round(get("Speed"), 1), "wheelGapCm": wheels})

        # ride the way with the most open ground ahead: along the aisle either way, or straight out
        side = u.Vector(-out.y, out.x, 0)
        def free(direction):
            origin = mounted + u.Vector(0, 0, 50)
            response = u.SystemLibrary.sphere_trace_single(world, origin, origin + direction * 600, 30, u.TraceTypeQuery.ECC_VISIBILITY,
                                                           False, [rider], u.DrawDebugTrace.NONE, True)
            if isinstance(response, tuple):
                response = response[-1] if response[0] else None
            data = response.to_tuple() if response else None
            return data[3] if data and data[0] else 600
        def hull(direction):
            mid = mounted + u.Vector(0, 0, 45)
            hit = u.SystemLibrary.sphere_trace_single(world, mid + direction * -54, mid + direction * 46, 31, u.TraceTypeQuery.ECC_VISIBILITY, False,
                                                      list(get("TraceIgnore")), u.DrawDebugTrace.NONE, True)
            hit = hit[-1] if isinstance(hit, tuple) and hit[0] else (hit if not isinstance(hit, tuple) else None)
            data = hit.to_tuple() if hit else None
            return [data[9].get_name() if data[9] else None, xyz(data[5])] if data and data[0] else None
        row["hullAtExit"] = {name: hull(d) for name, d in (("side", side), ("otherSide", side * -1), ("out", out))}
        row["freeAtExit"] = {name: round(free(d), 1) for name, d in (("side", side), ("otherSide", side * -1), ("out", out))}
        way = max((side, side * -1, out), key=free)
        row["rideDirectionFreeCm"] = round(free(way), 1)
        yield from aim(mounted + way * 400 + u.Vector(0, 0, 100))
        yield from input_key("W", 1.4, 4, contact)
        travelled = u.Vector(get("Feet").x, get("Feet").y, get("Feet").z)
        row["rideCm"] = round((travelled - mounted).length(), 1)
        row["samples"] = samples[::4]
        gaps = [abs(g) for s in samples for g in s["wheelGapCm"] if g is not None]
        row["maxWheelGapCm"] = round(max(gaps), 2) if gaps else None
        row["pitchRange"] = [min(s["pitch"] for s in samples), max(s["pitch"] for s in samples)]
        if row["rideCm"] <= 100:
            feet, heading = get("Feet"), get("Heading")
            ahead = u.Vector(feet.x, feet.y, feet.z) + u.Vector(math.cos(math.radians(heading)), math.sin(math.radians(heading)), 0) * 10
            ground = cycle.call_method("RideGround", (ahead, 12.5, 35.5))
            hull = cycle.call_method("RideHull", (ground[1] if isinstance(ground, tuple) else ahead, heading))
            axis = u.Vector(math.cos(math.radians(heading)), math.sin(math.radians(heading)), 0)
            mid = ahead + u.Vector(0, 0, 45)
            hit = u.SystemLibrary.sphere_trace_single(world, mid + axis * -54, mid + axis * 46, 31, u.TraceTypeQuery.ECC_VISIBILITY, False,
                                                      list(get("TraceIgnore")), u.DrawDebugTrace.NONE, True)
            hit = hit[-1] if isinstance(hit, tuple) and hit[0] else (hit if not isinstance(hit, tuple) else None)
            data = hit.to_tuple() if hit else None
            row["hullHit"] = [data[9].get_name() if data[9] else None, data[10].get_name() if data[10] else None, xyz(data[5])] if data and data[0] else None
            row["blocked"] = {"ahead": xyz(ahead), "ground": str(ground), "hull": str(hull), "heading": heading,
                              "pawn": xyz(rider.get_actor_location()), "attached": [a.get_name() for a in rider.get_attached_actors()], "ignored": [a.get_name() for a in get("TraceIgnore")], "near": [a.get_name() for a in u.GameplayStatics.get_all_actors_of_class(world, u.Actor)
                                                                           if (a.get_actor_location() - ahead).length() < 120][:30]}
        require(row["rideCm"] > 100, f"{area}: W must ride the bike out of the rack: {row['rideCm']} cm, {row.get('hullHit')} {row.get('hullAtExit')} {row.get('freeAtExit')}")
        require(gaps and max(gaps) < 6, f"{area}: both wheels must keep ground contact: {samples[-5:]}")
        if slope:
            # the courtyard's ramp by Hus L's east gable (src/config.js COURTYARD ramp: x 11.6-13.5, z 11.5-24.5, 0.9 m)
            x, y0, y1 = slope
            top = u.Vector(x, y1, 300)
            response = u.SystemLibrary.line_trace_single(world, top, top - u.Vector(0, 0, 600), u.TraceTypeQuery.ECC_VISIBILITY,
                                                        False, [rider], u.DrawDebugTrace.NONE, True)
            response = response[-1] if isinstance(response, tuple) and response[0] else (response if not isinstance(response, tuple) else None)
            start = response.to_tuple()[4]
            rider.set_actor_location(start + u.Vector(0, 0, get("CentreHeight")), False, True)
            placed = cycle.call_method("TryRideStep", (start, -90.0, 0.0))
            require(placed, f"{area}: the bike could not stand at the ramp's top {xyz(start)}")
            yield from frames(.3)
            controller.set_control_rotation(u.Rotator(pitch=-12, yaw=-90))
            slope_samples = []
            before = len(samples)
            # (#3033: gravity along the slope speeds the bike up as on the web: 1.1 s keeps it between the ramp's walls)
            yield from input_key("W", 1.1, 4, contact)
            slope_samples = samples[before:]
            row["slope"] = {"from": xyz(start), "to": slope_samples[-1]["feet"], "samples": slope_samples[::4],
                            "pitchRange": [min(s["pitch"] for s in slope_samples), max(s["pitch"] for s in slope_samples)],
                            "maxWheelGapCm": max(abs(g) for s in slope_samples for g in s["wheelGapCm"] if g is not None),
                            "dropCm": round(start.z - slope_samples[-1]["feet"][2], 1)}
            # between the ramp's retaining walls there is no safe side to stand at, and (#2357) the place the rider got on
            # is taken away here (Player.bicycleSavePlace: no clear ground there): E keeps the rider on the bike
            # (main.js: "Här finns ingen säker plats att kliva av."), then the bike rolls on out of the ramp
            saved = get("MountFrom")
            saved = u.Vector(saved.x, saved.y, saved.z)  # (a copy: the property's struct reads through to the actor)
            cycle.set_editor_property("MountFrom", u.Vector(saved.x, saved.y, saved.z + 5000))
            yield from input_key("E", .075)
            cycle.set_editor_property("MountFrom", saved)
            row["slope"]["dismountRefusedOnRamp"] = bool(get("Active"))
            row["slope"]["riderAfterE"] = xyz(rider.get_actor_location())
            require(get("Active"), f"{area}: E between the ramp's walls must keep the rider on the bike")
            # #3113: along the ramp's lowest metres the ground east of its railing is free and within the stand drop, but the
            # railing stands between: the web's bikeStanding tries the way there step by step and refuses every spot beyond
            # it. In the ramp's middle no side is safe, so E keeps the rider on (the saved place taken away again); close
            # beside the railing (where the bike can roll as well) the spots east are refused, the west ones are open ramp.
            foot = row["slope"]["foot"] = []
            for fx, y in [(x, y) for y in (1330.0, 1292.0, 1250.0, 1210.0, 1170.0)] + [(1300.0, y) for y in (1339.0, 1270.0, 1190.0)]:
                top = u.Vector(fx, y, 300)
                response = u.SystemLibrary.line_trace_single(world, top, top - u.Vector(0, 0, 600), u.TraceTypeQuery.ECC_VISIBILITY,
                                                            False, list(get("TraceIgnore")) + [get("Bike")], u.DrawDebugTrace.NONE, True)
                response = response[-1] if isinstance(response, tuple) and response[0] else (response if not isinstance(response, tuple) else None)
                at = response.to_tuple()[4]
                rider.set_actor_location(at + u.Vector(0, 0, get("CentreHeight")), False, True)
                placed = cycle.call_method("TryRideStep", (at, -90.0, 0.0))
                require(placed, f"{area}: the bike could not stand at the ramp's foot {xyz(at)}")
                controller.set_control_rotation(u.Rotator(pitch=-12, yaw=-90))
                cycle.set_editor_property("Heading", -90.0)  # (down the ramp: its sides are east and west)
                cycle.set_editor_property("Speed", 0.0)
                yield from frames(.1, 2)
                cycle.set_editor_property("Speed", 0.0)
                spot = {"x": fx, "y": y, "feet": xyz(get("Feet")), "east": {}}
                foot.append(spot)
                for d in CONTRACT["dismount"]["standCm"]:
                    before = rider.get_actor_location()
                    safe = cycle.call_method("TryStand", (float(d),))
                    safe = safe[0] if isinstance(safe, tuple) else safe
                    spot["east"][str(d)] = [bool(safe), xyz(rider.get_actor_location())]
                    require(not safe and (rider.get_actor_location() - before).length() < 1,
                            f"{area}: the spot {d} cm east, beyond the ramp's railing, must be refused: {spot}")
                if fx != x:
                    continue
                cycle.set_editor_property("MountFrom", u.Vector(saved.x, saved.y, saved.z + 5000))
                yield from input_key("E", .075)
                cycle.set_editor_property("MountFrom", saved)
                spot["kept"], spot["riderAfterE"] = bool(get("Active")), xyz(rider.get_actor_location())
                require(get("Active"), f"{area}: E at the ramp's foot by its railing must keep the rider on the bike: {spot}")
                if y == 1250.0:
                    controller.set_control_rotation(u.Rotator(pitch=-8, yaw=-20))  # (toward the railing and the free ground beyond)
                    yield from frames(.15)
                    yield from shot(f"{area}-ramp-foot-refused")
            controller.set_control_rotation(u.Rotator(pitch=-12, yaw=-90))
            yield from input_key("W", 1.0, 4)
            row["slope"]["after"] = xyz(get("Feet"))
            require(row["slope"]["dropCm"] > 15 and max(abs(v) for v in row["slope"]["pitchRange"]) > 1.5
                    and row["slope"]["maxWheelGapCm"] < 6, f"{area}: down the ramp both wheels must follow it, pitched: {row['slope']}")
        controller.set_control_rotation(u.Rotator(pitch=-30, yaw=get("Heading")))
        yield from frames(.2)
        yield from shot(f"{area}-bike-riding")
        aimed = view_hit()
        stopped = u.Vector(get("Bike").get_actor_location().x, get("Bike").get_actor_location().y, get("Bike").get_actor_location().z)
        yield from input_key("E", .075)
        require(not get("Active"), f"{area}: E must put the rider down (aimed at {aimed.get_name() if aimed else None} {[str(t) for t in aimed.tags] if aimed else ''} "
                f"{xyz(aimed.get_actor_location()) if aimed else ''}, pick {xyz(get('Pick').get_actor_location())}, feet {xyz(get('Feet'))})")
        parked = get("Bike").get_actor_location()
        standing = rider.get_actor_location()
        offset = u.Vector(standing.x - parked.x, standing.y - parked.y, 0).length()
        row["parked"] = xyz(parked)
        row["standingOffsetCm"] = round(offset, 1)
        stands = CONTRACT["dismount"]["standCm"]
        require(stands[0] - 2 <= offset <= stands[-1] + 2 and not controller.is_move_input_ignored(),
                f"{area}: the rider must stand at the web's stand distances beside the bike, {offset} cm")
        row["rolledUntilECm"] = round((parked - stopped).length(), 2)
        yield from frames(.6)
        row["movedAfterDismountCm"] = round((get("Bike").get_actor_location() - parked).length(), 2)
        require(row["movedAfterDismountCm"] < .1, f"{area}: the bike must stay where it was left ({row['movedAfterDismountCm']} cm)")
        if holding:
            row["heldAfter"] = hand().get_editor_property("Held")
            require(row["heldAfter"] == index and not thing.get_editor_property("hidden") and not get("Stowed"),
                    "the basketball must be back in the hand after the dismount")
        yield from aim(parked + u.Vector(0, 0, 55))
        yield from shot(f"{area}-bike-parked")
        # away from the bike, or along it when a wall stands beside the rider (the courtyard ramp's foot)
        heading = get("Heading")
        along = u.Vector(math.cos(math.radians(heading)), math.sin(math.radians(heading)), 0) * 150
        for target in (standing + (standing - parked), standing + along, standing - along):
            here = rider.get_actor_location()
            yield from aim(target + u.Vector(0, 0, 74))
            yield from input_key("W", .2)
            row["walkingAfterCm"] = round((rider.get_actor_location() - here).length(), 1)
            if row["walkingAfterCm"] > 15:
                break
        require(row["walkingAfterCm"] > 15, f"{area}: W must walk again after the dismount")
        if holding:
            hand().call_method("Release", (rider.get_actor_location() + u.Vector(0, 0, -half + 15), u.Rotator(), True))
        return home

    try:
        world, rider, controller = yield from play()
        homes = {}
        with viewport_capture.scripted_look(controller):
            yield from frames(.6)
            for area, bike, holding, slope in bikes:
                homes[bike["id"]] = yield from ride_one(area, bike, holding, slope)
        LEVELS.editor_request_end_play()
        while EDITOR.get_game_world():
            yield from wait("closing the first visit")
        world, rider, controller = yield from play()
        yield from frames(.6)
        back = {}
        for bike_id, home in homes.items():
            cycle, = tagged(f"bicycle:{bike_id}")
            back[bike_id] = round((cycle.get_editor_property("Bike").get_actor_location() - home).length(), 2)
        result["restartHomeErrorCm"] = back
        require(all(v < .1 for v in back.values()), f"A restart must put every ridden bike back at its rack: {back}")
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_BICYCLES_PIE_OK")
    finally:
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, EDITOR)
