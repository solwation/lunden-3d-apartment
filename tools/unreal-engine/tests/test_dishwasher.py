"""Run L1007's dishwasher with ordinary E presses, a power cut and a restart (#2892).

Copy to Content/Python and run run-tests.ps1 [-WithRhi] with filter Editor.Python.Lunden.test_dishwasher on the composed map.
The test owns a temporary save profile and puts the previous local save files back even on failure.

1. Two plates soiled (BPC_LundenDishes.Soil, the hook of the eating flow still to come), the plates' cabinet opened; E takes
   each plate, E folds the door down, E rolls the lower rack out and E puts both plates into it (they ride with the rack).
   E on the door with the rack out leaves it down (the web's "Skjut in korgarna först").
2. E on the panel with the door down is refused; rack in, door up; in a power cut the start is refused; E starts it.
3. Opening the door pauses the programme. E takes out a plate. The paused machine refuses it and the cabinet
   refuses the dirty plate too. F2 stows it. Closing the door resumes the programme.
   A power cut stops the clock, the power back it goes on with the time left.
4. Restart PIE mid-programme: phase, time left and the plate in the rack are back.
5. At 0 only the plate that was in the rack from the start and still is is clean; the other one stays dirty;
   resetKitchen.dishes is registered. Pictures: the rack out with the dishes, the panel running.
6. After the restart with the door left down, the shut door carries the panel in its place again (BP_LundenHomeKeep posed
   the door open before FindFixtures). The chat's cleaning code stops a running programme (src/cheatclean.js cleanHome:
   dishProg.cancel()): the clean plate soiled again, E starts it, `clean` through BPC_LundenSharedRoom.RunLine leaves it
   idle with no time, no hum and no pling, saved; after a restart it is still idle.
"""

import json
from pathlib import Path
import sys
import time

import unreal as u

project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(project.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

measurements = json.loads((project / "Import/measurements.json").read_text(encoding="utf-8"))
spec = measurements["interaction"]["dishwasher"]
carry = measurements["interaction"]["carry"]
STORES = {s["id"]: s for s in carry["stores"]}
FLOORS = sorted(p["unreal"][2] if isinstance(p, dict) else p[2] for p in carry["floors"])
T = spec["texts"]
NORMAL = u.Vector(*spec["normal"])
LOWER = spec["stores"]["lower"]
REST_CM = 6.0  # a released plate rests a few cm above the rack's slot point
PLATES = ["furn_life_plates_2", "furn_life_plates_1"]  # the top plate first (E takes the one the view hits)
ITEMS = {i["id"]: i for i in carry["items"]}
weather = u.EditorAssetLibrary.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("Compose L_Lunden with the dishwasher before testing it")
capture_enabled = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(420)
NEVER = u.PropertyAccessChangeNotifyMode.NEVER


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "engine": u.SystemLibrary.get_engine_version(), "checks": []}
    out = project / "Saved" / "Dishwasher2892"
    out.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    deadline = time.monotonic() + 400
    state = {}

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Dishwasher test timed out")
        yield

    def seconds(duration):
        game = state["game"]
        end = u.GameplayStatics.get_time_seconds(game) + duration
        while u.GameplayStatics.get_time_seconds(game) < end:
            yield from wait()

    def check(label, ok, **details):
        result["checks"].append({"check": label, "ok": bool(ok), **details})
        if not ok:
            raise RuntimeError(f"{label}: {details}")

    def actor(tag):
        actors = u.GameplayStatics.get_all_actors_with_tag(state["game"], tag)
        if len(actors) != 1:
            raise RuntimeError(f"Expected one actor tagged {tag}, found {len(actors)}")
        return actors[0]

    def dw(name):
        return state["dw"].get_editor_property(name)

    def thing(ident):
        return actor("carry:" + ident).get_attach_parent_actor()

    def level(ident):
        dishes = state["dishes"]
        tags = [str(t) for t in dishes.get_editor_property("ItemTags")]
        return dishes.get_editor_property("Levels")[tags.index(ident)]

    def snapshot():
        return {"phase": dw("Phase"), "left": round(dw("Left"), 2), "ids": dw("Ids"), "shown": dw("Shown"),
                "refusal": dw("LastRefusal"), "washed": dw("Washed"), "levels": {p: level(p) for p in PLATES}}

    def power(on):
        u.MaterialLibrary.set_scalar_parameter_value(state["game"], weather, "PowerAvailable", 1 if on else 0)

    def play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                comps = pawn.get_components_by_class(u.ActorComponent)
                hands = [c for c in comps if c.get_class().get_name() == "BPC_LundenHand_C"]
                dishes = [c for c in comps if c.get_class().get_name() == "BPC_LundenDishes_C"]
                found = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:dishwasher")
                if hands and dishes and found and hands[0].get_editor_property("HomeReady") and found[0].get_editor_property("Ready") \
                        and dishes[0].get_editor_property("Ready"):
                    break
            yield from wait()
        state.update(game=game, pawn=pawn, hand=hands[0], dishes=dishes[0], pc=pawn.get_controller(), dw=found[0])
        if capture_enabled:
            u.SystemLibrary.execute_console_command(game, "viewmode lit", state["pc"])
            skies = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
            if skies:
                skies[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 21, "Hour": 14,
                                                "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
                skies[0].call_method("UpdateSky")
        power(True)
        yield from seconds(0.4)

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()

    def stand(target, back=70.0, facing=None, eye_over=None):
        """`back` cm out from the target along `facing` (default the dishwasher's front), looking at it."""
        pawn, pc = state["pawn"], state["pc"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        floor = max([f for f in FLOORS if f <= target.z + 1] or [FLOORS[0]])
        offset = (facing or NORMAL) * back
        pawn.set_actor_location(u.Vector(target.x + offset.x, target.y + offset.y, floor + height + 2), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(0.35)
        eye = pc.player_camera_manager.get_camera_location()
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, target))
        yield from seconds(0.25)

    def press(key="E"):
        pc, game = state["pc"], state["game"]
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", pc)
        yield
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", pc)
        yield from seconds(0.35)

    def use(at, back=70.0, facing=None):
        state["dw"].set_editor_property("LastRefusal", "", NEVER)
        yield from stand(at, back, facing)
        yield from press()
        hit = state["hand"].get_editor_property("HitActor")
        result["lastAim"] = {"target": [at.x, at.y, at.z], "handHit": hit.get_actor_label() if hit else None}

    def held():
        hand = state["hand"]
        return hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None

    def picture(file, at, back=110.0, facing=None):
        if not capture_enabled:
            return
        yield from stand(at, back, facing)
        target = out / (file + ".png")
        target.unlink(missing_ok=True)
        size = viewport_capture.request(state["game"], target, state["pc"])
        while not target.is_file():
            yield from wait()
        result.setdefault("pictures", {})[target.name] = viewport_capture.verify(target, size)

    def front(ident):
        return actor("interact:" + ident)

    def is_open(ident):
        return front(ident).get_editor_property("TargetOpen")

    def toggle(ident, back=70.0):
        """E on a front's use box where it is now (the rack's moves with it)."""
        yield from use(actor("storage-use:" + ident).get_actor_location(), back)
        yield from seconds(0.9)

    def slot_now(store, k):
        """Where a riding slot is now: its level-start pose moved with its rack."""
        rack = front(STORES[store]["front"])
        start = u.Vector(*STORES[store]["slots"][k]["location"]["unreal"])
        return start + (rack.get_actor_location() - state["rackStart"])

    def panel():
        return state["dw"].get_editor_property("Panel").get_actor_location()

    DOOR, RACK = spec["door"], spec["racks"][0]
    try:
        yield from play()
        state["rackStart"] = front(RACK).get_actor_location()
        state["panelStart"] = panel()
        check("a fresh dishwasher: idle, door and racks shut", dw("Phase") == 0 and not is_open(DOOR) and not is_open(RACK), **snapshot())
        # 1. load two dirty plates
        for p in PLATES:
            check(f"Soil makes {p} dirty", state["dishes"].call_method("Soil", (p, 2)))
        cabinet = front(ITEMS[PLATES[0]]["store"]["front"])
        cabinet.call_method("OpenDoor")
        yield from seconds(1.0)
        yield from use(thing(PLATES[0]).get_actor_location(), 60)
        a = held()
        check("E takes the top plate", a == thing(PLATES[0]), hit=result["lastAim"])
        yield from toggle(DOOR, 80)
        check("E folds the dishwasher's door down", is_open(DOOR), hit=result["lastAim"])
        yield from toggle(RACK, 70)
        check("E rolls the lower rack out", is_open(RACK), hit=result["lastAim"])
        yield from use(slot_now(LOWER, 0) + u.Vector(0, 0, 4), 60)
        check("E puts the dirty plate into the rack, riding with it", held() is None and a.get_attach_parent_actor() == front(RACK)
              and (a.get_actor_location() - slot_now(LOWER, 0)).length() < REST_CM, hit=result["lastAim"], at=str(a.get_actor_location()))
        yield from use(thing(PLATES[1]).get_actor_location(), 60)
        b = held()
        check("E takes the second plate", b == thing(PLATES[1]), hit=result["lastAim"])
        yield from use(slot_now(LOWER, 1) + u.Vector(0, 0, 4), 60)
        check("and puts it into the rack", held() is None and b.get_attach_parent_actor() == front(RACK), hit=result["lastAim"])
        yield from picture("dishwasher-rack-out", slot_now(LOWER, 0), 120)
        yield from toggle(DOOR, 80)
        check("the door stays down over a rack that is out", is_open(DOOR), hit=result["lastAim"])
        # 2. the panel
        yield from use(panel(), 60)
        check("start with the door down is refused", dw("Phase") == 0 and dw("LastRefusal") == T["shut"], hit=result["lastAim"], **snapshot())
        yield from toggle(RACK, 70)
        check("E rolls the rack in", not is_open(RACK), hit=result["lastAim"])
        yield from toggle(DOOR, 80)
        check("E shuts the door", not is_open(DOOR), hit=result["lastAim"])
        yield from seconds(0.6)
        power(False)
        yield from use(panel(), 60)
        check("start in a power cut is refused", dw("Phase") == 0 and dw("LastRefusal") == T["power"], hit=result["lastAim"], **snapshot())
        power(True)
        yield from use(panel(), 60)
        check("E on the panel starts the programme with both plates", dw("Phase") == 1 and abs(dw("Left") - spec["seconds"]) < 0.8
              and bin(dw("Ids")).count("1") == 2, hit=result["lastAim"], **snapshot())
        yield from seconds(1.2)
        check("it counts down", dw("Left") < spec["seconds"] - 0.8 and dw("Shown").startswith(T["running"]), **snapshot())
        led = state["dw"].get_editor_property("Led")
        result["spotVisible"] = not state["dw"].get_editor_property("Spot").get_editor_property("hidden")
        check("the red spot shows on the floor", result["spotVisible"])
        hum = dw("HumSound")
        check("#2892: it hums while it runs (sfx.dishwasher, looping; the tests run with -nosound, so the state)",
              dw("Humming") and hum.get_name() == "SW_LundenDishwasherHum" and hum.get_editor_property("looping")
              and dw("PlingSound").get_name() == "SW_LundenDishwasherPling", hum=str(hum))
        yield from use(panel(), 60)
        check("E on the panel while it runs shows the time left", dw("Phase") == 1 and dw("LastRefusal").startswith(T["running"])
              and T["left"] in dw("LastRefusal"), **snapshot())
        yield from picture("dishwasher-running", panel(), 90)
        result["led"] = str(led.get_actor_location())
        # 3. pause, take one plate out, refuse putting it back
        yield from toggle(DOOR, 80)
        paused = dw("Left")
        yield from seconds(0.8)
        check("the door down pauses it", dw("Phase") == 2 and abs(dw("Left") - paused) < 0.05 and dw("Shown").startswith(T["paused"]), **snapshot())
        yield from toggle(RACK, 70)
        yield from use(b.get_actor_location(), 55)
        check("the second plate is taken out while paused", held() == b, hit=result["lastAim"])
        yield from use(slot_now(LOWER, 1) + u.Vector(0, 0, 4), 60)
        check("putting it back while the programme is paused is refused", held() == b and dw("LastRefusal") == T["busy"],
              hit=result["lastAim"], **snapshot())
        home = u.Vector(*STORES[ITEMS[PLATES[1]]["store"]["id"]]["slots"][ITEMS[PLATES[1]]["store"]["slot"]]["location"]["unreal"])
        yield from use(home + u.Vector(0, 0, 3), 60)
        # #3151: the cabinet is cleanOnly. Keep the removed plate dirty to test Finish after the restart.
        refusal = state["dishes"].get_editor_property("LastRefusal")
        check("the cabinet refuses the dirty plate", held() == b and refusal == "Diska den först",
              hit=result["lastAim"], refusal=refusal)
        yield from press("F2")
        check("the empty second slot frees the hand and the plate stays dirty",
              held() is None and state["hand"].get_editor_property("ActiveSlot") == 1 and level(PLATES[1]) == 2,
              **snapshot())
        yield from toggle(RACK, 70)
        yield from toggle(DOOR, 80)
        yield from seconds(0.6)
        check("shut, it goes on", dw("Phase") == 1 and dw("Left") < paused, **snapshot())
        power(False)
        cut = dw("Left")
        yield from seconds(1.0)
        check("a power cut stops the clock", dw("Phase") == 1 and abs(dw("Left") - cut) < 0.05
              and state["dw"].get_editor_property("Spot").get_editor_property("hidden"), **snapshot())
        check("#2892: and the hum", not dw("Humming"))
        power(True)
        yield from seconds(0.6)
        check("the power back, it goes on with the time left", dw("Left") < cut - 0.3, **snapshot())
        # 4. restart mid-programme
        yield from seconds(3.4)  # (past one SAVE_EVERY write)
        before = dw("Left")
        yield from stop()
        yield from play()
        a = thing(PLATES[0])
        check("after a restart the programme runs on with its time left and the plate in the rack",
              dw("Phase") == 1 and abs(dw("Left") - before) < 4.0 and bin(dw("Ids")).count("1") == 2
              and a.get_attach_parent_actor() == front(RACK) and level(PLATES[0]) == 2, before=before, **snapshot())
        # 5. the end
        state["dw"].set_editor_property("Left", 1.0, NEVER)  # (the rest of the 60 s: the countdown is shown above)
        yield from seconds(1.6)
        check("at 0 only the plate inside from the start is clean, the one taken out stays dirty",
              dw("Phase") == 3 and level(PLATES[0]) == 0 and level(PLATES[1]) == 2 and dw("LastWashed") == 1, **snapshot())
        check("#2892: done, it plings once and the hum stops", dw("Plings") == 1 and not dw("Humming"),
              plings=dw("Plings"))
        tasks = [c for c in state["pc"].get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenTasks_C"]
        if tasks:
            result["tasks"] = {k: str(tasks[0].get_editor_property(k)) for k in ("Completed",) if k in dir(tasks[0])} or None
        yield from toggle(DOOR, 80)
        yield from toggle(RACK, 70)
        yield from picture("dishwasher-clean", slot_now(LOWER, 0), 120)
        yield from stop()
        yield from play()
        check("after a restart the finished programme and the clean plate are kept", dw("Phase") == 3 and level(PLATES[0]) == 0
              and level(PLATES[1]) == 2, **snapshot())
        # 6. the cleaning code stops a running programme (#2892)
        if is_open(RACK):
            yield from toggle(RACK, 70)
        if is_open(DOOR):
            yield from toggle(DOOR, 80)
        yield from seconds(0.6)
        check("the door is shut again", not is_open(DOOR) and not is_open(RACK))
        check("the panel is back on the shut door after a restart with the door down (home keep posed it open first)",
              (panel() - state["panelStart"]).length() < 1.0, panel=str(panel()), start=str(state["panelStart"]))
        check("Soil makes the rack's plate dirty again", state["dishes"].call_method("Soil", (PLATES[0], 2)))
        yield from use(panel(), 60)
        check("E starts it again", dw("Phase") == 1 and bin(dw("Ids")).count("1") == 1, hit=result["lastAim"], **snapshot())
        yield from seconds(0.6)
        room = state["pawn"].get_component_by_class(u.load_class(None, "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom.BPC_LundenSharedRoom_C"))
        check("the cleaning code runs", room is not None and room.call_method("RunLine", ("clean",)))
        yield from seconds(0.6)
        check("the cleaning code stops the programme: idle, no time, nothing washed by it, no hum, no pling",
              dw("Phase") == 0 and dw("Left") == 0 and dw("Ids") == 0 and not dw("Humming") and dw("Plings") == 0
              and state["dw"].get_editor_property("Spot").get_editor_property("hidden"), **snapshot())
        yield from stop()
        yield from play()
        check("after a restart it is still idle", dw("Phase") == 0 and dw("Left") == 0, **snapshot())
        u.log("LUNDEN_DISHWASHER_PIE_OK")
    finally:
        try:
            if editor.get_game_world():
                yield from stop()
        finally:
            original.restore()
            (out / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
