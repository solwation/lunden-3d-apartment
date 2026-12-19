"""Use the existing street bicycle with the normal player, inputs and profile."""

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
RESULTS = PROJECT / "Saved/YardBicycle2357"
SAVE_CLASS = "/Game/Lunden/Save/BPC_LundenSave.BPC_LundenSave_C"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(190)


def xyz(p):
    return [round(value, 3) for value in (p.x, p.y, p.z)]


@u.AutomationScheduler.add_latent_command
def yard_bicycle_test():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["yardBicycle"]
    source_world = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    if not source_world:
        raise RuntimeError("The composed map is required")
    daylight = {"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14.0, "TimeScale": 0.0,
                "Rain": 0.0, "Snow": 0.0, "Wet": 0.0}
    sky, = u.GameplayStatics.get_all_actors_with_tag(source_world, "lunden:sky")
    sky.set_editor_properties(daylight)
    RESULTS.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    deadline = time.monotonic() + 165
    result = {"sourceBike": spec["webId"], "rack": spec["rack"], "daylight": daylight, "shots": {}}
    home = u.Vector(*spec["home"])
    departure = u.Vector(*spec["departure"])
    approach = u.Vector(*spec["pick"])
    outward = math.copysign(1, departure.x - home.x)

    def wait(reason):
        if time.monotonic() > deadline:
            raise RuntimeError(f"Timed out while {reason}: {result}")
        yield

    def tagged(tag):
        return u.GameplayStatics.get_all_actors_with_tag(world, tag)

    def frames(seconds, minimum=0):
        end = u.GameplayStatics.get_time_seconds(world) + seconds
        while minimum > 0 or u.GameplayStatics.get_time_seconds(world) < end:
            minimum -= 1
            yield from wait("waiting for game frames")

    def get(name):
        return cycle.get_editor_property(name)

    def feet_snapshot():
        # Blueprint struct properties remain live across ticks.
        feet = get("Feet")
        return u.Vector(feet.x, feet.y, feet.z)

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

    def play():
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                options = u.GameplayStatics.get_all_actors_with_tag(game, "yard-bicycle:controller")
                if len(options) == 1:
                    return game, pawn, pawn.get_controller(), options[0]
            yield from wait("starting the ordinary map")

    def e(expected):
        aimed = view_hit()
        if aimed != get("Pick"):
            label = aimed.get_name() if aimed else None
            raise RuntimeError(f"Stock pick did not hit the bicycle interaction, hit {label}")
        yield from input_key("E", .075)
        if get("Active") != expected:
            raise RuntimeError(f"E should make cycling {expected}: at {xyz(rider.get_actor_location())}, "
                               f"feet {xyz(get('Feet'))}, pick {xyz(get('Pick').get_actor_location())}")

    def part_visibility(originals, copies):
        bound = list(get("OriginalParts")) == originals
        parts = list(get("RideParts"))
        proof = {
            "boundToSource": bound,
            # (#3033: each part's copy is cut into its fixed and turning pieces, all tagged with the part)
            "copiesReused": parts == copies and all(len(tagged(f"yard-bicycle:part-{i}")) >= 1 for i in range(1, 5))
                            and sum(len(tagged(f"yard-bicycle:part-{i}")) for i in range(1, 5)) == len(copies),
            "sourceHidden": [actor.get_editor_property("hidden") for actor in originals],
            "ridingVisible": [not actor.get_editor_property("hidden") for actor in parts],
        }
        if not (bound and proof["copiesReused"] and all(proof["sourceHidden"]) and all(proof["ridingVisible"])):
            raise RuntimeError("Exactly the borrowed bicycle should move, without a duplicate at its rack: " + json.dumps(proof))
        return proof

    try:
        world, rider, controller, cycle = yield from play()
        yield from frames(.55)
        originals = [tagged(name)[0] for name in spec["parts"]]
        copies = list(get("RideParts"))
        if len(tagged(spec["rack"])) != 1 or len(copies) < 4 or len(tagged("world-time:shared")) != 1:
            raise RuntimeError("The existing rack, exact original bicycle and world clock are required")
        if any(actor.get_editor_property("hidden") for actor in originals) or not all(
                actor.get_editor_property("hidden") for actor in copies):
            raise RuntimeError("Only the four original parts should be visible before the first ride")
        half = rider.capsule_component.get_scaled_capsule_half_height()
        start = departure + u.Vector(45 * outward, 0, half + 12)
        if not rider.set_actor_location(start, False, True):
            raise RuntimeError("Could not place the fixture in the open aisle")
        yield from frames(.55)
        yield from aim(approach)
        off = rider.get_actor_location()
        yield from input_key("W", .14)
        result["walkingBeforeCm"] = round((rider.get_actor_location() - off).length(), 3)
        if result["walkingBeforeCm"] < 15:
            raise RuntimeError("The stock player must still walk in the bike yard")
        yield from aim(approach)
        yield from shot("yard-bike-ready")
        yield from e(True)
        mounted = feet_snapshot()
        result["mounted"] = xyz(mounted)
        if (mounted - departure).length() > 5 or not controller.is_move_input_ignored():
            raise RuntimeError("Mounting should reach the clear rack exit and engage steering")
        result["firstMountParts"] = part_visibility(originals, copies)

        yield from input_key("W", .7, 4)
        contact = feet_snapshot()
        result["rackContactCm"] = round((contact - mounted).length(), 3)
        if result["rackContactCm"] > 55 or abs(get("Speed")) > 25:
            raise RuntimeError("The bicycle must stop at the existing rack footprint when pedalled into it")
        yield from input_key("D", 1.0, 4)
        heading = get("Heading")
        turn = abs((heading - spec["yaw"] + 180) % 360 - 180)
        if not 75 < turn < 110:
            raise RuntimeError(f"Ordinary D should steer into the aisle, got {heading} ({turn}°)")
        samples = []
        sample_at = u.GameplayStatics.get_time_seconds(world)

        def watch_route():
            nonlocal sample_at
            now = u.GameplayStatics.get_time_seconds(world)
            if now < sample_at:
                return
            sample_at += .15
            samples.append({"time": round(now, 3), "feet": xyz(get("Feet")),
                            "bike": xyz(get("Bike").get_actor_location()), "pawn": xyz(rider.get_actor_location()),
                            "beforeSweep": xyz(get("BeforeMove")),
                            "moveMode": str(rider.character_movement.movement_mode), "previousSpeed": get("LastSpeed"),
                            "speed": get("Speed"), "step": get("Step"), "heading": get("Heading"),
                            "wantedHeading": get("WantedHeading")})

        yield from input_key("W", 1.55, 4, watch_route)
        ridden = feet_snapshot()
        result["routeCm"] = round((ridden - contact).length(), 3)
        result["turnDegrees"] = round(turn, 3)
        result["routeEnd"] = xyz(ridden)
        if result["routeCm"] < 200 or ridden.y >= contact.y - 190:
            raise RuntimeError(f"The bike must travel at least two metres up the real paved aisle: "
                               f"{result['routeCm']} cm, from {xyz(contact)} to {xyz(ridden)}, turn {turn}°; {samples}")
        if (get("Bike").get_actor_location() - ridden).length() > .1:
            raise RuntimeError("The reused physical bicycle must move with the rider")
        controller.set_control_rotation(u.Rotator(pitch=-42, yaw=get("Heading")))
        yield from frames(.15)
        yield from shot("yard-bike-riding")
        yield from e(False)
        parked = get("Bike").get_actor_location()
        standing = rider.get_actor_location()
        offset = u.Vector(standing.x - parked.x, standing.y - parked.y, 0).length()
        result["parked"] = xyz(parked)
        result["standingOffsetCm"] = round(offset, 3)
        if not 88 <= offset <= 152 or controller.is_move_input_ignored() or not rider.character_movement.is_moving_on_ground():
            raise RuntimeError("E must park the bike and restore normal standing controls at a clear side")
        if not get("Parking").get_actor_enable_collision():
            raise RuntimeError("The detached parked bicycle should have a physical body")
        result["parkedParts"] = part_visibility(originals, copies)
        yield from aim(parked + u.Vector(0, 0, 55))
        yield from shot("yard-bike-parked")
        away = standing - parked
        yield from aim(standing + u.Vector(away.x, away.y, 74))
        yield from input_key("W", .14)
        result["walkingAfterCm"] = round((rider.get_actor_location() - standing).length(), 3)
        if result["walkingAfterCm"] < 15:
            raise RuntimeError("W must work through the same player's ordinary movement after parking")
        yield from aim(parked + u.Vector(0, 0, 55))
        yield from e(True)
        result["remountParts"] = part_visibility(originals, copies)
        save_component = controller.get_component_by_class(u.load_class(None, SAVE_CLASS))
        if not save_component or not save_component.call_method("SavePlace"):
            raise RuntimeError("The normal profile must still save a standing-safe place while cycling")
        saved = rider.get_actor_location()
        LEVELS.editor_request_end_play()
        while EDITOR.get_game_world():
            yield from wait("closing the ordinary profile")
        world, rider, controller, cycle = yield from play()
        yield from frames(.6)
        restored = rider.get_actor_location()
        result["savedStanding"] = xyz(saved)
        result["restoredStanding"] = xyz(restored)
        result["restoreErrorCm"] = round((restored - saved).length(), 3)
        if get("Active") or (get("Bike").get_actor_location() - home).length() > .1 or result["restoreErrorCm"] > 5:
            raise RuntimeError("A fresh visit must restore safe standing and put the transient cycle back at the rack")
        if controller.is_move_input_ignored() or not rider.character_movement.is_moving_on_ground():
            raise RuntimeError("The returning player should be standing in ordinary movement")
        if get("Parking").get_actor_enable_collision():
            raise RuntimeError("The source bicycle should use its existing rack collision on a fresh visit")
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_YARD_BICYCLE_PIE_OK " + json.dumps(result))
    finally:
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, EDITOR)
