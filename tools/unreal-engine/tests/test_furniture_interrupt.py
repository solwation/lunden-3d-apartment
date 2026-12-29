"""#3409. Editor.Python.Lunden.test_furniture_interrupt, -WithRhi.

Exercise the real menu switch, active ride listener, seated exit and egg action in
L_Lunden. Machine phase fixtures cover running, paused and finished programmes.
Only the isolated PIE session is changed. Evidence goes in Saved/FurnitureInterrupt3409.
"""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

OUT = PROJECT / "Saved/FurnitureInterrupt3409"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
G = u.GameplayStatics
NEVER = u.PropertyAccessChangeNotifyMode.NEVER
ARMCHAIR = "f-armchair-0-0.78-8.38-0-0"
u.AutomationScheduler.set_latent_command_timeout(420)


def component(owner, kind):
    return next(c for c in owner.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == kind + "_C")


@u.AutomationScheduler.add_latent_command
def run():
    assert u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "result.json").unlink(missing_ok=True)
    deadline = time.monotonic() + 240
    result = {"engine": u.SystemLibrary.get_engine_version(), "shots": {}}
    saved = save_isolation.isolate()

    def frame():
        if time.monotonic() > deadline:
            raise RuntimeError("Timed out testing furniture " + str(result))
        yield

    def wait(seconds):
        until = G.get_time_seconds(game) + seconds
        while G.get_time_seconds(game) < until:
            yield from frame()

    def shot(name):
        if "-nullrhi" in u.SystemLibrary.get_command_line().lower():
            return
        path = OUT / (name + ".png")
        path.unlink(missing_ok=True)
        size = viewport_capture.request(game, path, pc)
        while not path.exists() or path.stat().st_size < 24:
            yield from frame()
        result["shots"][name] = viewport_capture.verify(path, size)

    def toggle():
        menu.call_method("Open", (False,))
        menu.call_method("ShowSettings")
        assert menu.get_editor_property("IsOpen")
        menu.call_method("ToggleFurniture")
        menu.call_method("Close")
        assert not menu.get_editor_property("IsOpen") and not G.is_game_paused(game)

    def snapshot(key):
        pos = pawn.get_actor_location()
        row = result[key] = {
            "off": menu.get_editor_property("FurnitureOff"), "riding": bike.get_editor_property("Active"),
            "airborne": bike.get_editor_property("Airborne"), "seated": rest.get_editor_property("Spot"),
            "ground": pawn.character_movement.is_moving_on_ground(), "collision": pawn.get_actor_enable_collision(),
            "ignored": pc.is_move_input_ignored(), "position": [pos.x, pos.y, pos.z],
            "laundry": [list(wash.get_editor_property(k)) for k in ("Phase", "Ids", "Left")],
            "clothes": list(wash.get_editor_property("State")),
            "dishwasher": [dish.get_editor_property(k) for k in ("Phase", "Ids", "Left")],
            "egg": [hob.get_editor_property(k) for k in ("Action", "EggState", "RawOut", "EggsTaken")],
            "holdingEgg": (hand.get_editor_property("Held") >= 0 and
                           hand.get_editor_property("HeldActor") == hob.get_editor_property("RawEgg")),
        }
        u.log("LUNDEN_FURNITURE_STEP " + key + " " + json.dumps(row))
        return row

    def stand(where, target):
        pawn.set_actor_location(where, False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from wait(.6)
        assert pawn.character_movement.is_moving_on_ground(), where
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), target))
        yield from wait(.25)

    def actor(tag):
        item, = G.get_all_actors_with_tag(game, tag)
        return item

    try:
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = G.get_player_character(game, 0) if game else None
            if pawn and pawn.get_controller():
                break
            yield from frame()
        pc = pawn.get_controller()
        rest = component(pawn, "BPC_LundenRest")
        hand = component(pawn, "BPC_LundenHand")
        for _ in range(20):
            yield from frame()
        menu = component(pc, "BPC_LundenUI").get_editor_property("Menu")
        if menu.get_editor_property("IsOpen"):
            menu.call_method("Close")
        yield from wait(1)
        assert G.get_all_actors_with_tag(game, "yard-bicycle:controller"), (
            "Run build_yard_bicycle.py after the last rebuild of Level_kvarteret_interaction")
        wash, dish = actor("lunden:laundry"), actor("lunden:dishwasher")
        hob, bike = actor("lunden:hob"), actor("yard-bicycle:controller")
        while not (menu.get_editor_property("FurnitureReady") and wash.get_editor_property("Ready")
                   and dish.get_editor_property("Ready")):
            yield from frame()
        assert not menu.get_editor_property("FurnitureOff")
        sky = actor("lunden:sky")
        sky.set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Year": 2026, "Month": 6,
                                   "Day": 15, "Hour": 14.0, "Wet": 0.0, "Rain": 0.0, "Snow": 0.0})
        sky.call_method("UpdateSky")
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        departure = bike.get_editor_property("Departure")
        away = departure - bike.get_editor_property("Home")
        away.z = 0
        start = departure + away / max(away.length(), 1) * 45 + u.Vector(0, 0, half + 12)
        yield from stand(start, bike.get_editor_property("Pick").get_actor_location())
        bike.call_method("Mount")
        yield from wait(.45)
        assert bike.get_editor_property("Active")
        # Look down at the handlebars, not over the rack at the street.
        pc.set_control_rotation(u.Rotator(pitch=-55, yaw=bike.get_editor_property("Heading")))
        yield from wait(.25)
        yield from shot("bike-before")
        # No intervening frame can land the bicycle or tick a washing programme.
        bike.set_editor_property("Airborne", True, NEVER)
        for key, value in (("Phase", [1, 3]), ("Ids", [1, 0]), ("Left", [15.0, 0.0])):
            wash.set_editor_property(key, value, NEVER)
        for key, value in (("Phase", 2), ("Ids", 1), ("Left", 14.0)):
            dish.set_editor_property(key, value, NEVER)
        before = snapshot("airborne")
        toggle()
        assert snapshot("denied") == before
        bike.set_editor_property("Airborne", False, NEVER)
        yield from wait(.35)  # let the listener's E debounce expire
        yield from shot("bike-denied")
        assert not bike.get_editor_property("Airborne")
        toggle()
        row = snapshot("dismounted")
        assert row["off"] and not row["riding"] and row["ground"] and not row["ignored"]
        assert row["laundry"] == [[0, 3], [0, 0], [0, 0]] and row["clothes"] == before["clothes"]
        assert row["dishwasher"] == [0, 0, 0]
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(
            pc.player_camera_manager.get_camera_location(), bike.get_editor_property("Feet") + u.Vector(0, 0, 58)))
        yield from wait(.4)
        yield from shot("bike-after")

        # Switching on also interrupts programmes.
        wash.set_editor_property("Phase", [2, 1], NEVER)
        dish.set_editor_property("Phase", 1, NEVER)
        snapshot("beforeEnable")
        toggle()
        row = snapshot("enabled")
        assert not row["off"] and row["laundry"][0] == [0, 0] and row["dishwasher"][0] == 0
        cls = u.load_class(None, "/Game/Lunden/Furniture/BP_LundenFurnitureLayout.BP_LundenFurnitureLayout_C")
        chair = next(a for a in G.get_all_actors_of_class(game, cls) if a.get_editor_property("FurnitureId") == ARMCHAIR)
        spot = chair.get_editor_property("SeatIndex")[0]
        aim = rest.get_editor_property("SpotAim")[spot]
        yaw = math.radians(rest.get_editor_property("SpotYaw")[spot])
        yield from stand(u.Vector(aim.x + 100 * math.cos(yaw), aim.y + 100 * math.sin(yaw), half + 3), aim)
        rest.call_method("BeginRest", (spot,))
        yield from wait(.55)
        assert snapshot("seated")["seated"] == spot
        yield from shot("seat-before")
        toggle()
        row = snapshot("standing")
        assert row["off"] and row["seated"] == -1 and row["collision"] and not row["ignored"]
        yield from wait(.5)
        yield from shot("seat-after")
        toggle()

        # Real UseHob and TickAction, with the pan and raw egg prepared in PIE.
        get = hob.get_editor_property
        pan_at = get("PanOnHobLocation")
        yield from stand(u.Vector(430, pan_at.y, half + 3.4), pan_at)
        egg, box = get("RawEgg"), get("RawEggBox")
        egg_id = next(str(tag)[6:] for tag in box.tags if str(tag).startswith("carry:"))
        index = [str(tag) for tag in hand.get_editor_property("ItemTags")].index(egg_id)
        hob.set_editor_property("RawOut", True, NEVER)
        hob.set_editor_property("EggsTaken", 1, NEVER)
        egg_home = egg.get_actor_location()
        hand.call_method("Take", (index, egg, box))
        get("Pan").set_actor_location_and_rotation(pan_at, get("PanOnHobRotation"), False, True)
        hob.call_method("UseHob", (get("PanBox"), egg, True))
        hob.call_method("TickAction", (get("CrackSeconds") * .2,))
        # Freeze the action while the renderer writes the before frame.
        G.set_game_paused(game, True)
        try:
            yield from shot("egg-before")
        finally:
            G.set_game_paused(game, False)
        row = snapshot("cracking")
        assert row["egg"] == [1, 0, True, 1] and row["holdingEgg"]
        toggle()
        yield from wait(get("CrackSeconds") + .3)
        row = snapshot("unconsumed")
        assert row["off"] and row["egg"] == [0, 0, True, 1] and not row["holdingEgg"]
        toggle()
        yield from wait(.5)
        yield from shot("egg-after")
        row = snapshot("playing")
        assert not row["off"] and row["ground"] and not row["ignored"] and not row["holdingEgg"]
        assert row["egg"] == [0, 0, True, 1] and (egg.get_actor_location() - egg_home).length() < .5
        assert not pc.get_editor_property("show_mouse_cursor")
        origin = pawn.get_actor_location()
        u.SystemLibrary.execute_console_command(game, "Input.+key S 1", pc)
        try:
            yield from wait(.25)
        finally:
            u.SystemLibrary.execute_console_command(game, "Input.-key S", pc)
        result["walkedCm"] = (pawn.get_actor_location() - origin).length()
        assert result["walkedCm"] > 5, result["walkedCm"]
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, EDITOR)
    (OUT / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    u.log("LUNDEN_FURNITURE_INTERRUPT_OK " + json.dumps(result["shots"]))
