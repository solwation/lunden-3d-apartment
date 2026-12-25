"""#2341: the cooker hood's fan and the kitchen's smoke alarm on L_Lunden (BP_LundenOven, oven_hood.py; src/hood.js).

1. E on the hood switches the fan on (green LED) and E again off; also with the chicken in the hand (no bite).
2. A smoking chicken carried under the running hood is drawn in (the smoke's data 1); not with the fan off.
3. Burnt fries in the running air fryer: after SMOKE_ALARM.delay s the alarm rings once, with penalties.smokeAlarm off the
   score and a flashing red LED; the fan does not quiet it (as on the web); stopping the fryer does.

Copy to Content/Python and run with run-tests.ps1 -WithRhi -FixedFps 20 -Filter Editor.Python.Lunden.test_hood_alarm.
LUNDEN_HOOD_CAPTURE=<folder> writes viewport pictures. The save profile is temporary.
"""
import json
import os
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

MEASURE = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]
SCORE = json.loads((PROJECT.parents[1] / "tools/unreal-engine/score-contract.json").read_text(encoding="utf-8"))
HOOD, ALARM, OVEN = MEASURE["hood"], MEASURE["smokeAlarm"], MEASURE["oven"]
CHICKEN, FRIDGE = OVEN["chicken"]["id"], MEASURE["drinks"]["fridgeDoor"]
STATS = "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"
FLOOR = 1.4
u.AutomationScheduler.set_latent_command_timeout(600)


@u.AutomationScheduler.add_latent_command
def run():
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
        raise RuntimeError("Compose L_Lunden first")
    capture = os.environ.get("LUNDEN_HOOD_CAPTURE")
    isolated = save_isolation.isolate()
    state = {}
    deadline = time.monotonic() + 500

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("The hood test timed out")
        yield

    def seconds(duration):
        game = state["game"]
        end, frames = u.GameplayStatics.get_time_seconds(game) + duration, 0
        while u.GameplayStatics.get_time_seconds(game) < end or frames < 10:
            frames += 1
            yield from wait()

    def ov(name):
        return state["oven"].get_editor_property(name)

    def held():
        hand = state["hand"]
        return hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None

    def check(label, ok, **details):
        if not ok:
            hit = state["hand"].get_editor_property("HitActor")
            raise RuntimeError(f"{label}: {details} held={held()} hit={[str(t) for t in hit.tags] if hit else None}")
        u.log("LUNDEN_HOOD_CHECK " + label)

    def actor(tag):
        return u.GameplayStatics.get_all_actors_with_tag(state["game"], tag)[0]

    def stand(target, where, settle=0.4):
        pawn, pc = state["pawn"], state["pc"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(where[0], where[1], FLOOR + height + 2), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(settle)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), target))
        yield from seconds(0.25)

    def press():
        pc, game = state["pc"], state["game"]
        u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
        yield
        u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
        yield from seconds(0.4)

    def use(target, where):
        yield from stand(target, where)
        yield from press()

    def picture(name, fov=0.0):
        if not capture:
            return
        if fov:  # (closer)
            u.SystemLibrary.execute_console_command(state["game"], f"fov {fov}", state["pc"])
            yield from seconds(0.3)
        Path(capture).mkdir(parents=True, exist_ok=True)
        target = Path(capture) / (name + ".png")
        target.unlink(missing_ok=True)
        size = viewport_capture.request(state["game"], target, state["pc"])
        while not target.is_file():
            yield from wait()
        viewport_capture.verify(target, size)
        if fov:
            u.SystemLibrary.execute_console_command(state["game"], "fov 0", state["pc"])

    try:
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hands = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C"]
                if hands and hands[0].get_editor_property("HomeReady"):
                    break
            yield from wait()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pawn.get_controller(), oven=None)
        yield from seconds(1.0)
        state["oven"] = actor("lunden:oven")
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 21, "Hour": 14,
                                   "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
        sky.call_method("UpdateSky")
        weather = u.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
        u.MaterialLibrary.set_scalar_parameter_value(game, weather, "PowerAvailable", 1)

        pick = u.Vector(*HOOD["pick"]["centre"])
        front = (pick.x - 85, pick.y)
        meshes = {a.get_actor_label(): a for a in u.GameplayStatics.get_all_actors_of_class(game, u.StaticMeshActor)}
        hood_led = meshes["Cooker hood LED"]
        check("the fan is off and its LED dark", not ov("HoodOn") and hood_led.get_editor_property("hidden"))
        yield from use(pick, front)
        check("E on the hood switches the fan and its green LED on", ov("HoodOn") and not hood_led.get_editor_property("hidden"))
        yield from picture("hood-on")
        yield from use(pick, front)
        check("E again switches it off", not ov("HoodOn") and hood_led.get_editor_property("hidden"))

        # the chicken from the fridge, smoking as off the grill, under the hood
        box = actor("carry:" + CHICKEN)
        bird = box.get_attach_parent_actor()
        home = bird.get_actor_location()
        door_front = (home.x, home.y - 110)
        yield from use(actor("storage-use:" + FRIDGE).get_actor_location(), door_front)
        yield from seconds(0.9)
        yield from use(box.get_actor_location(), door_front)
        check("the chicken is in the hand", held() == bird)
        state["oven"].set_editor_property("SmokeT", ov("SmokeSeconds"))
        intake = u.Vector(*HOOD["intake"])
        under = (intake.x - 48, intake.y)
        yield from stand(u.Vector(intake.x, intake.y, intake.z - 40), under)
        check("with the fan off the smoke rises", not ov("HoodDrawn"), at=str(bird.get_actor_location()), intake=str(intake))
        yield from stand(u.Vector(intake.x, intake.y, intake.z - 8), (intake.x - 75, intake.y))  # (the smoke and the hood)
        yield from picture("chicken-smoke-fan-off")
        yield from use(pick, under)
        check("E with the chicken in the hand works the hood, no bite", ov("HoodOn") and held() == bird)
        yield from stand(u.Vector(intake.x, intake.y, intake.z - 40), under)
        check("the running hood draws the smoke of the bird under it", ov("HoodDrawn"), at=str(bird.get_actor_location()),
              intake=str(intake), smoke=ov("SmokeT"))
        yield from stand(u.Vector(intake.x, intake.y, intake.z - 8), (intake.x - 75, intake.y))
        yield from picture("chicken-smoke-drawn")
        yield from stand(u.Vector(intake.x - 250, intake.y, 100), (intake.x - 220, intake.y))
        check("out of its reach it is not drawn", not ov("HoodDrawn"))

        # burnt fries in the running air fryer
        stats = state["pc"].get_component_by_class(u.load_class(None, STATS))
        def rung():
            return int(stats.call_method("LoadStats").get_editor_property("Counters").get("penalties.smokeAlarm") or 0)

        score, before = stats.call_method("TotalScore"), rung()
        check("the alarm is quiet", not ov("AlarmRinging") and ov("AlarmRings") == 0 and ov("AlarmDelay") == ALARM["delay"])
        state["oven"].set_editor_property("FryerOpen", False)
        state["oven"].set_editor_property("FriesCount", 5)
        state["oven"].set_editor_property("FriesCook", ov("FriesBurnAt") + 0.5)
        state["oven"].set_editor_property("FryerLeft", 60.0)
        state["oven"].set_editor_property("FryerRunning", True)
        yield from seconds(ALARM["delay"] - 1.5)
        check("not before SMOKE_ALARM.delay", ov("FryerSmoky") and not ov("AlarmRinging"), smoky=ov("SmokyFor"))
        yield from seconds(2.5)
        points = SCORE["penalties"]["smokeAlarm"]
        check("after it the alarm rings once and takes its points", ov("AlarmRinging") and ov("AlarmRings") == 1
              and rung() == before + 1 and stats.call_method("TotalScore") == max(0, score - points) and ov("HoodOn"),
              before=score, now=stats.call_method("TotalScore"), rings=ov("AlarmRings"), counted=rung() - before)
        red = meshes["Smoke alarm LED lit"]
        seen = set()
        for _ in range(12):
            seen.add(red.get_editor_property("hidden"))
            yield from wait()
        check("its red LED flashes", seen == {True, False}, seen=str(seen))
        at = u.Vector(*ALARM["location"])
        yield from stand(at, (at.x - 90, at.y))
        for _ in range(12):
            if not red.get_editor_property("hidden"):
                break
            yield from wait()
        yield from picture("smoke-alarm", 30.0)
        yield from seconds(3.0)
        check("ringing on, it counts no second time", ov("AlarmRinging") and ov("AlarmRings") == 1
              and rung() == before + 1)
        state["oven"].set_editor_property("FryerRunning", False)
        yield from seconds(0.5)
        check("the fryer stopped, the alarm is quiet", not ov("AlarmRinging") and ov("SmokyFor") == 0)
        u.log("LUNDEN_HOOD_OK")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated, editor)
