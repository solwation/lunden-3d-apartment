"""Use ordinary input to brew L1007 coffee, restart PIE, and serve it; #2875: the dust puff and the cup's steam.

Copy to Content/Python and run run-tests.ps1 -WithRhi -FixedFps 20 with filter
Editor.Python.Lunden.test_coffee on the composed map. #3342: at real time a whole-map frame on a loaded PC is longer than
the waits after E and the 0.7 s puff allow, so the test stops at once on a frame over MAX_FRAME_S. The test owns a temporary
save profile and puts the previous local save files back even on failure.
"""

import json
from pathlib import Path
import sys
import time

import unreal as u

project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(project.parents[1] / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture


measurements = json.loads((project / "Import/measurements.json").read_text(encoding="utf-8"))
spec = measurements["interaction"]["coffee"]
weather = u.EditorAssetLibrary.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("Compose L_Lunden with the kitchen before testing coffee")
capture_enabled = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
MAX_FRAME_S = 0.1  # #3342: the longest frame the timing checks allow (-FixedFps 20: 0.05 s)
u.AutomationScheduler.set_latent_command_timeout(1000)


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "engine": u.SystemLibrary.get_engine_version(), "checks": []}
    out = project / "Saved" / "Coffee2341"
    out.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    deadline = time.monotonic() + 900  # (wall clock: at a fixed step a slow GPU plays slower than real time)
    state = {}

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Coffee test timed out")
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

    def brew(name):
        return state["kitchen"].get_editor_property(name)

    def brew_levels():
        return {"elapsed": brew("Elapsed"), "water": brew("Water"), "coffee": brew("JugCoffee")}

    def play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hands = [c for c in pawn.get_components_by_class(u.ActorComponent)
                         if c.get_class().get_name() == "BPC_LundenHand_C"]
                kitchens = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:coffee")
                if hands and kitchens and hands[0].get_editor_property("HomeReady"):
                    break
            yield from wait()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pawn.get_controller(), kitchen=kitchens[0])

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()

    def stand(target):
        pawn, pc = state["pawn"], state["pc"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(430, target.y, 1.4 + height + 2), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(0.35)
        eye = pc.player_camera_manager.get_camera_location()
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, target))
        yield from seconds(0.25)

    def use(at):
        yield from stand(at)
        pc, game = state["pc"], state["game"]
        u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
        yield
        u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
        yield from seconds(0.35)
        hit = state["hand"].get_editor_property("HitActor")
        result["lastAim"] = {"target": [at.x, at.y, at.z], "handHit": hit.get_actor_label() if hit else None}

    def pressed(tag):
        yield from use(actor(tag).get_actor_location())

    def key(name, seconds_down):
        pc, game = state["pc"], state["game"]
        u.SystemLibrary.execute_console_command(game, f"Input.+key {name} 1", pc)
        yield from seconds(seconds_down)
        u.SystemLibrary.execute_console_command(game, f"Input.-key {name}", pc)

    def pressed_slow(tag, file, frames, fov):
        """E at `tag`, then the game slowed almost to a stop `frames` frames later for a picture (#2875: the 0.7 s puff)."""
        yield from stand(actor(tag).get_actor_location())
        pc, game = state["pc"], state["game"]
        u.SystemLibrary.execute_console_command(game, f"fov {fov}", pc)
        yield from seconds(0.2)
        u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
        yield
        u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
        for _ in range(frames):
            yield
        u.SystemLibrary.execute_console_command(game, "slomo 0.01", pc)
        result["puffAtPicture"] = brew("PuffAge")
        yield
        yield from picture(file)
        u.SystemLibrary.execute_console_command(game, "fov 0", pc)
        u.SystemLibrary.execute_console_command(game, "slomo 1", pc)
        yield from seconds(0.35)

    def zoomed(file, fov):
        """The same view through a narrower lens (#2875: the 13 cm wisps)."""
        pc, game = state["pc"], state["game"]
        u.SystemLibrary.execute_console_command(game, f"fov {fov}", pc)
        yield from seconds(0.2)
        yield from picture(file)
        u.SystemLibrary.execute_console_command(game, "fov 0", pc)
        yield from seconds(0.2)

    def steam_of(index):
        return brew("CupSteams")[index]

    def held():
        hand = state["hand"]
        return hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None

    def picture(file):
        if not capture_enabled:
            return
        target = out / (file + ".png")
        target.unlink(missing_ok=True)
        size = viewport_capture.request(state["game"], target, state["pc"])
        while not target.is_file():
            yield from wait()
        result.setdefault("pictures", {})[target.name] = viewport_capture.verify(target, size)

    try:
        yield from play()
        yield from seconds(0.5)  # (past the frames that stream the map in)
        frame = u.GameplayStatics.get_world_delta_seconds(state["game"])
        result["frameSeconds"] = round(frame, 4)
        if frame > MAX_FRAME_S:
            raise RuntimeError(f"A frame of {frame:.3f} s is longer than the coffee's timing checks allow ({MAX_FRAME_S} s): "
                               "run with -FixedFps 20")
        check("fresh pot cannot start", not brew("Brewing"))
        yield from pressed("coffee:switch")
        check("empty brewer refuses to start via normal input",
              result["lastAim"]["handHit"] == "Coffee power switch" and not brew("Brewing"))
        yield from pressed("carry:coffee-jug")
        check("jug taken from hot plate", held() == brew("Jug"))
        yield from pressed("tap-use:" + spec["tap"])
        yield from pressed("tap-use:" + spec["tap"])
        check("running kitchen tap fills the held jug", brew("JugWater") > 0.99)
        yield from pressed("tap-use:" + spec["tap"])
        tap = actor("tap-use:" + spec["tap"]).get_attach_parent_actor()
        check("normal input shuts the tap with the full jug still in hand",
              not tap.get_editor_property("TargetOpen") and held() == brew("Jug"))
        yield from pressed("coffee:maker")
        check("jug water transfers to tank", brew("Water") > 0.99 and brew("JugWater") < 0.01)
        yield from use(u.Vector(*spec["jug"]["position"]))
        check("jug returned to hot plate", held() is None)
        yield from pressed("coffee:jar")
        check("wooden scoop taken full from jar", held() == brew("Scoop") and brew("ScoopFull"))
        yield from pressed_slow("coffee:maker", "dust-puff", 6, 30)
        check("filter gets one scoop", brew("Grounds") == 1 and not brew("ScoopFull"))
        check("the scoop lets a puff of coffee dust fall into the filter", brew("Puffs") == 1 and
              0 <= brew("PuffAge") < 0.7 and brew("PuffMesh").is_visible(), age=brew("PuffAge"))
        yield from pressed("coffee:jar")
        check("jar refills the held empty scoop", held() == brew("Scoop") and brew("ScoopFull"))
        yield from pressed("coffee:jar")
        check("full scoop hangs back and empties into the jar", held() is None and not brew("ScoopFull"))
        check("the dust puff is over after 0.7 s", brew("PuffAge") < 0 and not brew("PuffMesh").is_visible())
        check("no steam over empty cups", all(level == 0 for level in brew("CupSteamLevel")) and
              not any(c.is_visible() for c in brew("CupSteams")))
        yield from pressed("coffee:switch")
        yield from seconds(4)
        running = brew_levels()
        check("brewing has partly drained and filled", brew("Brewing") and 0.05 < running["coffee"] < 0.7, **running)
        yield from picture("brewing-before-restart")
        before = brew_levels()
        game = state["game"]
        u.MaterialLibrary.set_scalar_parameter_value(game, weather, "PowerAvailable", 0)
        yield from seconds(0.7)
        check("mains loss leaves the timer and both levels at their current values",
              brew("Brewing") and abs(brew("Elapsed") - before["elapsed"]) < 0.1 and
              abs(brew("Water") - before["water"]) < 0.01 and abs(brew("JugCoffee") - before["coffee"]) < 0.01)
        before_stop = brew_levels()
        yield from stop()
        save = u.GameplayStatics.load_game_from_slot(save_isolation.SLOT, 0)
        values = save.get_editor_property("KitchenValues")
        saved = {label: values["l1007.coffee." + key] for label, key in
                 (("elapsed", "Elapsed"), ("water", "Water"), ("coffee", "JugCoffee"))}
        check("the active pot and all quantities were written to the profile",
              values["l1007.coffee.Brewing"] == 1 and
              all(abs(saved[label] - value) < 0.001 for label, value in before_stop.items()),
              beforeStop=before_stop, saved=saved)
        yield from play()
        u.MaterialLibrary.set_scalar_parameter_value(state["game"], weather, "PowerAvailable", 1)
        after = brew_levels()
        startup = u.GameplayStatics.get_time_seconds(state["game"])
        advanced = after["elapsed"] - saved["elapsed"]
        water = max(0, saved["water"] - advanced / (spec["brewSeconds"] - 1))
        coffee = min(1, saved["coffee"] + advanced / (spec["brewSeconds"] - 3))
        check("restart continues the same partially brewed pot", brew("Brewing") and
              0 <= advanced <= startup + 0.2 and abs(after["water"] - water) < 0.01 and
              abs(after["coffee"] - coffee) < 0.01, startupSeconds=startup, advancedSeconds=advanced, **after)
        yield from seconds(spec["brewSeconds"] - after["elapsed"] + 0.8)
        check("brew automatically finishes", not brew("Brewing") and brew("Spent") and
              brew("Water") < 0.01 and brew("JugCoffee") > 0.99)
        yield from pressed("coffee:cabinet")
        check("cup cupboard opens", brew("CabinetOpen"))
        cup_id = spec["cups"][0]["id"]
        yield from pressed("carry:" + cup_id)
        cup = held()
        check("cup taken from cupboard", cup is not None)
        yield from use(u.Vector(*spec["counter"]))
        check("cup put on worktop", held() is None)
        cup_location = cup.get_actor_location()
        yield from pressed("carry:coffee-jug")
        check("brewed jug can be taken", held() == brew("Jug"))
        yield from pressed("carry:" + cup_id)
        check("mug and jug agree on the serving amount", abs(brew("JugCoffee") - 0.75) < 0.001 and
              abs(brew("CupAmounts")[0] - 1) < 0.001)
        level = brew("CupSteamLevel")[0]
        check("freshly poured coffee steams at full strength", level > 0.98 and steam_of(0).is_visible(), level=level)
        game = state["game"]
        start = u.GameplayStatics.get_time_seconds(game)
        yield from seconds(2)
        cooled = brew("CupSteamLevel")[0]
        spent = u.GameplayStatics.get_time_seconds(game) - start
        check("the steam weakens as the coffee cools over CUP_STEAM.seconds",
              abs((level - cooled) - spent / 240) < 0.003, level=level, cooled=cooled, seconds=spent)
        yield from picture("served-coffee")
        yield from zoomed("steam-close", 30)
        yield from stop()
        yield from play()
        restored_cup = actor("carry:" + cup_id).get_attach_parent_actor()
        check("serving and cup placement survive another restart", abs(brew("CupAmounts")[0] - 1) < 0.001 and
              abs(brew("JugCoffee") - 0.75) < 0.001 and
              (restored_cup.get_actor_location() - cup_location).length() < 1)
        yield from seconds(0.2)
        check("the restored cup steams again (as the web's restored contents)", brew("CupSteamLevel")[0] > 0.9)
        if held() is not None:  # the jug came back in the hand with the save
            yield from use(u.Vector(*spec["jug"]["position"]))
        yield from pressed("carry:" + cup_id)
        check("the steaming cup is in the hand", held() == restored_cup)
        before = state["pawn"].get_actor_location()
        yield from key("S", 0.6)
        moved = state["pawn"].get_actor_location() - before
        lean = brew("CupLean")[0]
        check("the steam leans back when the cup moves", lean.length() > 2 and lean.length() <= 6.01 and
              (lean.x * moved.x + lean.y * moved.y) < 0, lean=[lean.x, lean.y, lean.z], moved=[moved.x, moved.y, moved.z])
        yield from picture("steam-in-hand")
        u.log("LUNDEN_COFFEE_PIE_OK")
    finally:
        try:
            if editor.get_game_world():
                yield from stop()
        finally:
            original.restore()
            (out / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
