"""Use the existing street bicycle with the normal player, inputs and profile."""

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
RESULTS = PROJECT / "Saved/YardBicycle2357"
SAVE_CLASS = "/Game/Lunden/Save/BPC_LundenSave.BPC_LundenSave_C"
STATS_CLASS = "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"
STATS_WIDGET = "/Game/Lunden/Stats/WBP_LundenStats.WBP_LundenStats_C"
UI_CLASS = "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(360)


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
    deadline = time.monotonic() + 285
    result = {"sourceBike": spec["webId"], "rack": spec["rack"], "daylight": daylight, "shots": {}, "statistics": []}
    tracked_feet = None
    route_cm = 0.0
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
            sample_cycle()
            yield from wait("waiting for game frames")
        sample_cycle()

    def get(name):
        return cycle.get_editor_property(name)

    def feet_snapshot():
        # Blueprint struct properties remain live across ticks.
        feet = get("Feet")
        return u.Vector(feet.x, feet.y, feet.z)

    def sample_cycle():
        nonlocal tracked_feet, route_cm
        if tracked_feet is not None and get("Active"):
            feet = feet_snapshot()
            route_cm += math.hypot(feet.x - tracked_feet.x, feet.y - tracked_feet.y)
            tracked_feet = feet

    def stats_component():
        return controller.get_component_by_class(u.load_class(None, STATS_CLASS))

    def stats_snapshot():
        stats = stats_component()
        saved = stats.call_method("LoadStats")
        counters = dict(saved.get_editor_property("Counters").items())
        whole = counters.get("cycleMetres", 0)
        fraction = saved.get_editor_property("CycleRemainder")
        pending = stats.get_editor_property("PendingCycle")
        return {"whole": whole, "savedFraction": fraction, "pending": pending,
                "metres": whole + fraction + pending, "drawn": counters.get("drawn", 0),
                "scooterMetres": counters.get("scooterMetres", 0) + saved.get_editor_property("ScooterRemainder")
                + stats.get_editor_property("PendingScooter"),
                "scooterTopKmh": max(counters.get("scooterTopKmh", 0), stats.get_editor_property("PendingScooterKmh"))}

    def cycle_stat(label, expected, tolerance=.00001):
        report = stats_snapshot()
        ok = abs(report["metres"] - expected) <= tolerance and report["scooterMetres"] == report["scooterTopKmh"] == 0
        result["statistics"].append({"check": label, "ok": ok, "expectedMetres": expected, **report})
        if not ok:
            raise RuntimeError(f"{label}: expected {expected:.6f} m by bicycle and no scooter statistics, got {report}")
        return report

    def stats_menu():
        menu = controller.get_component_by_class(u.load_class(None, UI_CLASS)).get_editor_property("Menu")
        menu.call_method("Open", (False,))
        for _ in range(4):
            yield from wait("opening the ordinary menu")
        menu.get_editor_property("ExtStats").get_editor_property("on_clicked").broadcast()
        kind = u.load_class(None, STATS_WIDGET)
        while True:
            widget = next((w for w in u.ObjectIterator(kind) if w.get_world() == world and w.is_in_viewport()), None)
            if widget:
                return widget
            yield from wait("opening the statistics menu")

    def stats_picture():
        if not RHI:
            return
        path = RESULTS / "yard-bike-statistics.png"
        path.unlink(missing_ok=True)
        for _ in range(25):
            yield from wait("settling the statistics view")
        screenshots = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "Screenshots/WindowsEditor"
        known = set(screenshots.glob("*.png"))
        u.SystemLibrary.execute_console_command(world, "shot showui", controller)
        while not (new := [shot for shot in screenshots.glob("*.png") if shot not in known]):
            yield from wait("capturing the statistics menu")
        yield from wait("saving the statistics screenshot")
        path.write_bytes(max(new, key=lambda shot: shot.stat().st_mtime).read_bytes())
        result["shots"][path.stem] = viewport_capture.verify(path, None)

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
        legacy = os.environ.get("LUNDEN_LEGACY_CYCLE_STATS_FIXTURE")
        if legacy:
            slot, valid = stats_component().call_method("Slot")
            if not valid:
                raise RuntimeError("The test player needs a statistics slot")
            save_isolation.slot_file(slot).write_bytes(Path(legacy).read_bytes())
            older = cycle_stat("an older statistics save starts the new field at zero", 0)
            if older["drawn"] != 4 or older["savedFraction"]:
                raise RuntimeError(f"Expected the earlier drawing fixture with its four drawings: {older}")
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
        cycle_stat("walking and fixture repositioning add no cycling distance", 0)
        yield from aim(approach)
        yield from shot("yard-bike-ready")
        yield from e(True)
        mounted = feet_snapshot()
        result["mounted"] = xyz(mounted)
        if (mounted - departure).length() > 5 or not controller.is_move_input_ignored():
            raise RuntimeError("Mounting should reach the clear rack exit and engage steering")
        result["firstMountParts"] = part_visibility(originals, copies)
        yield from frames(.4)
        cycle_stat("mounting and idling add no cycling distance", 0)

        tracked_feet = feet_snapshot()
        yield from input_key("W", .7, 4)
        contact = feet_snapshot()
        result["rackContactCm"] = round((contact - mounted).length(), 3)
        if result["rackContactCm"] > 55 or abs(get("Speed")) > 25:
            raise RuntimeError("The bicycle must stop at the existing rack footprint when pedalled into it")
        cycle_stat("the rack approach counts its accepted distance only", route_cm / 100, .02)
        yield from input_key("W", .4, 4)
        rack_stat = cycle_stat("pedalling into the rack still counts only accepted distance", route_cm / 100, .02)
        yield from input_key("D", 1.0, 4)
        cycle_stat("turning in place adds no distance", rack_stat["metres"], .00001)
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
        cycle_stat("ordinary W and steered travel count the summed horizontal route", route_cm / 100, .03)
        if result["routeCm"] < 200 or ridden.y >= contact.y - 190:
            raise RuntimeError(f"The bike must travel at least two metres up the real paved aisle: "
                               f"{result['routeCm']} cm, from {xyz(contact)} to {xyz(ridden)}, turn {turn}°; {samples}")
        if (get("Bike").get_actor_location() - ridden).length() > .1:
            raise RuntimeError("The reused physical bicycle must move with the rider")
        controller.set_control_rotation(u.Rotator(pitch=-42, yaw=get("Heading")))
        yield from frames(.15)
        yield from shot("yard-bike-riding")
        yield from e(False)
        tracked_feet = None
        dismounted = cycle_stat("E dismount adds no displacement to the accepted ride", route_cm / 100, .05)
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
        yield from frames(2.15)
        flushed = cycle_stat("walking and remounting leave the total unchanged across the timer flush", dismounted["metres"])
        if flushed["pending"] or not 0 < flushed["savedFraction"] < 1:
            raise RuntimeError(f"The save must hold the fractional metres after its normal timer: {flushed}")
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
        reloaded = cycle_stat("whole and fractional metres survive PIE restart", flushed["metres"])
        if reloaded["pending"] or reloaded["savedFraction"] != flushed["savedFraction"]:
            raise RuntimeError(f"Expected the same stored fraction after restart: {reloaded}")
        widget = yield from stats_menu()
        rows = str(widget.get_editor_property("Rows").get_content().get_text()).splitlines()
        expected = f"Cyklat   {math.floor(reloaded['metres'] + .5)} m"
        if expected not in rows:
            raise RuntimeError(f"The statistics menu must show {expected}: {rows}")
        result["statisticsRow"] = expected
        yield from stats_picture()
        u.log("LUNDEN_YARD_BICYCLE_PIE_OK " + json.dumps(result, ensure_ascii=False))
    finally:
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, EDITOR, timeout=75)
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
