"""#2357: the storage cages' bicycles on the ordinary L_Lunden (-WithRhi), from the ordinary game camera.

The web's garage.storageBicycles (export-yard-bicycle.js bicyclesMeasurements area "storage", build_yard_bicycle.py):
with the cage door shut the bike cannot be taken out (Player.mountBicycle: `cageDoor` wanted open and at least 0.2 rad
open); with the door opened, E with the view on the bike then takes it out through the door to its measured exit,
only that bike's parts moving; W rides it along the storage aisle (1.6 m, no safe side to step off) and turns into the
room's open floor in front of its door; E puts the rider down there and the bike goes back into its cage as it stood (restoreOnDismount, bike.restore): the parked parts show again, the ride copy hides, and its pick is
back at home; the same bike can be taken out again. Our own cage's half-drawn bike (`partial`, no crank) does the same.
Before that the whole bike is ridden a little way east in the narrow aisle, where no side is free within BICYCLE.stand:
E there puts the rider back where they stood to get on (Player.bicycleSavePlace: riding.lastStanding, Mount's
MountFrom) instead of saying "Här finns ingen säker plats att kliva av.", and the bike goes back into its cage.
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
u.AutomationScheduler.set_latent_command_timeout(720)


def xyz(p):
    return [round(value, 2) for value in (p.x, p.y, p.z)]


# GARAGE.storage (src/config.js): the passage z 3.2 ... 4.8 m between the cages; bay [-5.23, 0.02] has no second south
# cage (skipSouth), so x -2.6 ... 0.02 m, z 4.8 ... 7.5 m is open floor in front of the room's door (forradDoor). Plan cm.
ROOM_WAYPOINTS = ((-130, 400), (-130, 590))
# #2357: a little way east of cage xm508's exit, still between its mesh front (z 4.8 m) and the north cages (z 3.2 m)
CORRIDOR_OFFSET_CM = 70


def chosen():
    stored = [b for b in MEASUREMENTS["interaction"]["bicycles"] if b["area"] == "storage"]
    if not stored:
        raise RuntimeError("Export the storage cages' bicycles (interaction.bicycles area storage) first")
    full = next(b for b in stored if not b.get("partial"))
    ours = next((b for b in stored if b.get("partial")), None)
    return [("cage", full, True), *([("our-cage", ours, False)] if ours else [])]  # True: the aisle picture and a second ride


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
    deadline = time.monotonic() + 700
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
        row["mountHeadingDeg"] = round(get("Heading"), 1)
        if ride:
            yield from corridor_dismount(area, bike, cycle, get, originals, copies, row)
            yield from take_out(area, cycle, doorway, pick, half, row, "afterCorridor")
            require(row["afterCorridor"], f"{area}: the bike must come out again after the corridor dismount")
            yield from drive(get, ROOM_WAYPOINTS[0], row, "aisleRideCm")
            require(row["aisleRideCm"] > 80, f"{area}: W must ride along the aisle: {row['aisleRideCm']} cm")
            controller.set_control_rotation(u.Rotator(pitch=-30, yaw=get("Heading")))
            yield from frames(.2)
            yield from shot(f"{area}-bike-riding")
        yield from to_free_floor(area, get, row, "first")
        yield from back_in_cage(area, bike, get, originals, copies, row, "back")
        # the picture from the doorway, as the door-open one (from the open floor the cage's side mesh fills the view)
        rider.set_actor_location(doorway + u.Vector(0, 0, half + 12), False, True)
        rider.character_movement.stop_movement_immediately()
        yield from frames(.3)
        yield from aim(pick)
        yield from shot(f"{area}-bike-back-in-cage")
        if not ride:
            return
        # it can be taken out again through the still open door, ridden out and put back once more
        yield from take_out(area, cycle, doorway, pick, half, row, "remounted")
        require(row["remounted"], f"{area}: the returned bike must be rideable again")
        yield from to_free_floor(area, get, row, "again")
        yield from back_in_cage(area, bike, get, originals, copies, row, "backAgain")

    def corridor_dismount(area, bike, cycle, get, originals, copies, row):
        """#2357 (Player.dismountBicycle: bikeStanding() ?? bicycleSavePlace()): in the 1.6 m aisle neither side is
        free at BICYCLE.stand, so E puts the rider back where they stood to take the bike out."""
        saved = get("MountFrom")
        saved = u.Vector(saved.x, saved.y, saved.z)
        start = feet(get)
        yield from drive(get, (start.x + CORRIDOR_OFFSET_CM, start.y), row, "corridorRideCm", tolerance=20)
        at = feet(get)
        row["corridor"] = {"savedPlace": xyz(saved), "rodeTo": xyz(at), "heading": round(get("Heading"), 1)}
        require(row["corridorRideCm"] > 30 and abs(at.y - start.y) < 25,
                f"{area}: W must ride east along the narrow aisle: {row['corridor']} {row['corridorRideCm']}")
        controller.set_control_rotation(u.Rotator(pitch=-25, yaw=get("Heading")))
        yield from frames(.2)
        yield from shot(f"{area}-corridor-riding")
        yield from input_key("E", .075)
        stood = rider.get_actor_location()
        row["corridor"].update({"dismounted": not get("Active"), "stoodAt": xyz(stood),
                                "fromSavedCm": round(u.Vector(stood.x - saved.x, stood.y - saved.y, 0).length(), 2),
                                "fromBikeCm": round(u.Vector(stood.x - at.x, stood.y - at.y, 0).length(), 1)})
        c = row["corridor"]
        require(c["dismounted"], f"{area}: E in the narrow aisle must put the rider down at the saved place: {c}")
        require(c["fromSavedCm"] < 3 and abs(stood.z - saved.z) < 5,
                f"{area}: the rider must stand where they got on (bicycleSavePlace), not beside the bike: {c}")
        yield from back_in_cage(area, bike, get, originals, copies, row, "backAfterCorridor")
        # the picture: from the saved place along the aisle the bike was ridden down
        controller.set_control_rotation(u.Rotator(pitch=-12, yaw=math.degrees(math.atan2(at.y - stood.y, at.x - stood.x))))
        yield from frames(.2)
        yield from shot(f"{area}-corridor-dismounted")

    def take_out(area, cycle, doorway, pick, half, row, key):
        rider.set_actor_location(doorway + u.Vector(0, 0, half + 12), False, True)
        rider.character_movement.stop_movement_immediately()
        yield from frames(.3)
        yield from aim(pick)
        yield from input_key("E", .075)
        row[key] = bool(cycle.get_editor_property("Active"))

    def feet(get):
        f = get("Feet")
        return u.Vector(f.x, f.y, f.z)

    def drive(get, target, row, key, tolerance=30):
        """Pedal towards a plan point with the view (and so the ride's heading) turned to it: W for about the time that
        pedalling (motion.pedal) and coasting cover the gap, then roll to a stop; a few such legs, ending on a stall."""
        start = feet(get)
        for _ in range(5):
            gap = u.Vector(target[0], target[1], 0) - feet(get)
            gap.z = 0
            if gap.length() < tolerance:
                break
            before = feet(get)
            controller.set_control_rotation(u.Rotator(pitch=-15, yaw=math.degrees(math.atan2(gap.y, gap.x))))
            yield from frames(.1, 2)
            yield from input_key("W", min(.7, max(.1, math.sqrt(gap.length() * .8 / 730))), 2)
            for _ in range(80):
                if abs(get("Speed")) < 3:
                    break
                yield from frames(.05, 1)
            if (feet(get) - before).length() < 5:
                break
        row[key] = round((feet(get) - start).length(), 1)
        row[key + "At"] = xyz(feet(get))

    def to_free_floor(area, get, row, key):
        """The storage aisle (GARAGE.storage north/south: 1.6 m) has no side free within BICYCLE.stand, so ride east
        along it and turn south into the room's open floor where its door comes in (skipSouth: the bay without a
        second south cage), as a player has to on the web, and step off there."""
        for point in ROOM_WAYPOINTS:
            yield from drive(get, point, row, f"{key}RideCm")
        at = feet(get)
        row[f"{key}DismountFrom"] = xyz(at)
        require(abs(at.x - ROOM_WAYPOINTS[-1][0]) < 60 and abs(at.y - ROOM_WAYPOINTS[-1][1]) < 60,
                f"{area}: the ride must reach the room's open floor: {row}")
        yield from input_key("E", .075)
        row[f"{key}Dismounted"] = not get("Active")
        row[f"{key}StoodAt"] = xyz(rider.get_actor_location())
        require(row[f"{key}Dismounted"], f"{area}: E must put the rider down on the open floor at {xyz(at)}")

    def back_in_cage(area, bike, get, originals, copies, row, key):
        yield from frames(.3)
        home, pick = u.Vector(*bike["home"]), u.Vector(*bike["pick"])
        state = {
            "homeCm": round((get("Bike").get_actor_location() - home).length(), 2),
            "headingDeg": round(abs((get("Bike").get_actor_rotation().yaw - bike["yaw"] + 540) % 360 - 180), 2),
            "pickHomeCm": round((get("Pick").get_actor_location() - pick).length(), 2),
            "partsBack": (not any(a.get_editor_property("hidden") for a in originals)
                          and all(a.get_editor_property("hidden") for a in copies)),
            "leftSource": bool(get("LeftSource")), "walks": not controller.is_move_input_ignored()}
        row[key] = state
        require(state["homeCm"] < .5 and state["headingDeg"] < .5 and state["pickHomeCm"] < .5 and state["partsBack"]
                and not state["leftSource"], f"{area}: the bike must go back into its cage: {row}")
        require(state["walks"], f"{area}: the rider must walk again")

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
