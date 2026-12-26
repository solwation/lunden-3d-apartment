"""#2357: the storage cages' bicycles on the ordinary L_Lunden (-WithRhi), from the ordinary game camera.

The web's garage.storageBicycles (export-yard-bicycle.js bicyclesMeasurements area "storage", build_yard_bicycle.py):
with the cage door shut the bike cannot be taken out (Player.mountBicycle: `cageDoor` wanted open and at least 0.2 rad
open); with the door opened, E with the view on the bike then takes it out through the door to its measured exit,
only that bike's parts moving; W rides it along the storage aisle; E puts the rider down and the bike goes back into its
cage as it stood (restoreOnDismount, bike.restore): the parked parts show again, the ride copy hides, and its pick is
back at home; the same bike can be taken out again. Our own cage's half-drawn bike (`partial`, no crank) does the same.
Writes Saved/StorageBicycle2357/result.json and pictures; logs LUNDEN_STORAGE_BICYCLE_PIE_OK.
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
RESULTS = PROJECT / "Saved/StorageBicycle2357"
MEASUREMENTS = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(420)


def xyz(p):
    return [round(value, 2) for value in (p.x, p.y, p.z)]


def chosen():
    stored = [b for b in MEASUREMENTS["interaction"]["bicycles"] if b["area"] == "storage"]
    if not stored:
        raise RuntimeError("Export the storage cages' bicycles (interaction.bicycles area storage) first")
    full = next(b for b in stored if not b.get("partial"))
    ours = next((b for b in stored if b.get("partial")), None)
    return [("cage", full, True), *([("our-cage", ours, False)] if ours else [])]


@u.AutomationScheduler.add_latent_command
def storage_bicycle_test():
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
              "storage": sum(1 for b in MEASUREMENTS["interaction"]["bicycles"] if b["area"] == "storage")}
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
            if pawn and all(u.GameplayStatics.get_all_actors_with_tag(game, f"bicycle:{b['id']}") for _, b, _ in bikes):
                return game, pawn, pawn.get_controller()
            yield from wait("starting the ordinary map")

    def aim(target):
        camera = controller.player_camera_manager
        controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), target))
        yield from frames(.13)

    def input_key(name, seconds, minimum=0):
        u.SystemLibrary.execute_console_command(world, f"Input.+key {name} 1", controller)
        try:
            yield from frames(seconds, minimum)
        finally:
            u.SystemLibrary.execute_console_command(world, f"Input.-key {name}", controller)
        yield from frames(.12, minimum)

    def view_hit():
        camera = controller.player_camera_manager
        eye = camera.get_camera_location()
        end = eye + u.MathLibrary.get_forward_vector(camera.get_camera_rotation()) * 260
        response = u.SystemLibrary.line_trace_single(world, eye, end, u.TraceTypeQuery.ECC_VISIBILITY, False,
                                                    [rider], u.DrawDebugTrace.NONE, True)
        if isinstance(response, tuple):
            response = response[-1] if response[0] else None
        data = response.to_tuple() if response else None
        return data[9] if data and data[0] else None

    def free(origin, direction):
        response = u.SystemLibrary.sphere_trace_single(world, origin, origin + direction * 600, 30, u.TraceTypeQuery.ECC_VISIBILITY,
                                                       False, [rider], u.DrawDebugTrace.NONE, True)
        if isinstance(response, tuple):
            response = response[-1] if response[0] else None
        data = response.to_tuple() if response else None
        return data[3] if data and data[0] else 600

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

    def one(area, bike, ride):
        cycle, = tagged(f"bicycle:{bike['id']}")
        get = cycle.get_editor_property
        row = {"id": bike["id"], "webId": bike["webId"], "cageDoor": bike["cageDoor"], "partial": bool(bike.get("partial"))}
        result["bikes"][area] = row
        home, departure, pick = (u.Vector(*bike[k]) for k in ("home", "departure", "pick"))
        require(get("Restore") and get("CageDoorId") == bike["cageDoor"], f"{area}: the bike is not bound to its cage door")
        door, = tagged("interact:" + bike["cageDoor"])
        originals = [tagged(name)[0] for name in bike["parts"]]
        copies = list(get("RideParts"))
        out = departure - home
        out.z = 0
        out = out / max(out.length(), 1)
        half = rider.capsule_component.get_scaled_capsule_half_height()
        require(rider.set_actor_location(departure + out * 50 + u.Vector(0, 0, half + 12), False, True), f"{area}: no room in the aisle")
        rider.character_movement.stop_movement_immediately()
        yield from frames(.6)
        # the door shut: the bike stays in its cage (the web's mountBicycle refuses)
        if door.get_editor_property("TargetOpen"):
            door.call_method("ToggleDoor")
            yield from frames(door.get_editor_property("Seconds") + .4)
        cycle.call_method("Mount")
        yield from frames(.1)
        row["mountWithDoorShut"] = bool(get("Active"))
        require(not get("Active"), f"{area}: the bike must stay in its cage while its door is shut")
        # the door opened (its own toggle; E on the cage doors is #2328's test_interaction)
        door.call_method("ToggleDoor")
        yield from frames(door.get_editor_property("Seconds") + .4)
        row["doorOpen"] = bool(door.get_editor_property("TargetOpen"))
        require(row["doorOpen"], f"{area}: the cage door did not open")
        # the cage's mesh front blocks the view from the aisle: step into the open doorway (the hinge is on the
        # front line at the doorway's west post, the leaf GARAGE.storage.door wide) and look at the bike from there
        hinge = door.get_actor_location()
        doorway = u.Vector(hinge.x + 45, hinge.y, home.z) - out * 15
        require(rider.set_actor_location(doorway + u.Vector(0, 0, half + 12), False, True), f"{area}: no room in the doorway")
        rider.character_movement.stop_movement_immediately()
        yield from frames(.4)
        row["doorway"] = xyz(rider.get_actor_location())
        yield from aim(pick)
        yield from shot(f"{area}-bike-door-open")
        aimed = view_hit()
        row["pickHit"] = aimed.get_name() if aimed else None
        require(aimed == get("Pick"), f"{area}: the stock pick hit {row['pickHit']}, not the bike")
        yield from input_key("E", .075)
        if not get("Active"):
            axis = u.Vector(math.cos(math.radians(get("Heading"))), math.sin(math.radians(get("Heading"))), 0)
            mid = departure + u.Vector(0, 0, 45)
            hits = u.SystemLibrary.sphere_trace_multi(world, mid + axis * -54, mid + axis * 46, 31, u.TraceTypeQuery.ECC_VISIBILITY, False,
                                                      list(get("TraceIgnore")), u.DrawDebugTrace.NONE, True)
            hits = hits[-1] if isinstance(hits, tuple) else hits
            row["hullHits"] = [[h.to_tuple()[9].get_name() if h.to_tuple()[9] else None, [str(t) for t in h.to_tuple()[9].tags][:3] if h.to_tuple()[9] else None, xyz(h.to_tuple()[5])] for h in (hits or [])][:6]
            row["why"] = {"door": str(cycle.call_method("CageDoorOpen")), "step": str(cycle.call_method("TryRideStep", (departure, get("Heading"), 0.0))),
                          "ground": rider.character_movement.is_moving_on_ground(), "reach": round((rider.get_actor_location() - get("Pick").get_actor_location()).length(), 1)}
        require(get("Active"), f"{area}: E did not take the bike out at {xyz(rider.get_actor_location())}: {row.get('why')} {row.get('hullHits')}")
        mounted = u.Vector(get("Feet").x, get("Feet").y, get("Feet").z)
        row["mountedAtExitCm"] = round((mounted - departure).length(), 2)
        require(row["mountedAtExitCm"] < 5, f"{area}: the bike must leave through the door to its exit, {row['mountedAtExitCm']} cm off")
        require(all(a.get_editor_property("hidden") for a in originals) and not any(a.get_editor_property("hidden") for a in copies),
                f"{area}: exactly this bike must move, without a copy left in its cage")
        if ride:
            side = u.Vector(-out.y, out.x, 0)
            origin = mounted + u.Vector(0, 0, 50)
            way = max((side, side * -1), key=lambda d: free(origin, d))
            row["aisleFreeCm"] = round(free(origin, way), 1)
            yield from aim(mounted + way * 400 + u.Vector(0, 0, 100))
            yield from input_key("W", 1.2, 4)
            row["rideCm"] = round((u.Vector(get("Feet").x, get("Feet").y, get("Feet").z) - mounted).length(), 1)
            require(row["rideCm"] > 80, f"{area}: W must ride along the aisle: {row['rideCm']} cm")
            controller.set_control_rotation(u.Rotator(pitch=-30, yaw=get("Heading")))
            yield from frames(.2)
            yield from shot(f"{area}-bike-riding")
        yield from input_key("E", .075)
        require(not get("Active"), f"{area}: E must put the rider down at {xyz(get('Feet'))}")
        yield from frames(.3)
        bike_at = get("Bike").get_actor_location()
        row["backHomeCm"] = round((bike_at - home).length(), 2)
        row["backHeadingDeg"] = round(abs((get("Bike").get_actor_rotation().yaw - bike["yaw"] + 540) % 360 - 180), 2)
        row["pickHomeCm"] = round((get("Pick").get_actor_location() - pick).length(), 2)
        row["partsBack"] = (not any(a.get_editor_property("hidden") for a in originals)
                            and all(a.get_editor_property("hidden") for a in copies))
        require(row["backHomeCm"] < .5 and row["backHeadingDeg"] < .5 and row["pickHomeCm"] < .5 and row["partsBack"]
                and not get("LeftSource"), f"{area}: the bike must go back into its cage: {row}")
        require(not controller.is_move_input_ignored(), f"{area}: the rider must walk again")
        yield from aim(pick)
        yield from shot(f"{area}-bike-back-in-cage")
        # it can be taken out again through the still open door
        here = rider.get_actor_location()
        rider.set_actor_location(doorway + u.Vector(0, 0, half + 12), False, True)
        yield from frames(.3)
        yield from aim(pick)
        yield from input_key("E", .075)
        row["remounted"] = bool(get("Active"))
        require(row["remounted"], f"{area}: the returned bike must be rideable again (from {xyz(here)})")
        yield from input_key("E", .075)
        yield from frames(.2)
        row["backAgainCm"] = round((get("Bike").get_actor_location() - home).length(), 2)
        require(not get("Active") and row["backAgainCm"] < .5, f"{area}: back in the cage again: {row}")

    try:
        world, rider, controller = yield from play()
        with viewport_capture.scripted_look(controller):
            yield from frames(.6)
            for area, bike, ride in bikes:
                yield from one(area, bike, ride)
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_STORAGE_BICYCLE_PIE_OK")
    finally:
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, EDITOR)
