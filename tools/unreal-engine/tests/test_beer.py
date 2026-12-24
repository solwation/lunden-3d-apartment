"""PIE test of #2341: drinking a beer from the fridge (BP_LundenDrinks, drinks_beer.py), and the open microwave taking
nothing but a plate, as the web's cavity pick box.

Run with -WithRhi. LUNDEN_BEER_CAPTURE=<folder> writes viewport pictures.
"""
import json
import os
from pathlib import Path
import shutil
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
u.AutomationScheduler.set_latent_command_timeout(600)


@u.AutomationScheduler.add_latent_command
def run():
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("Compose L_Lunden first")
    capture = os.environ.get("LUNDEN_BEER_CAPTURE")
    isolated = save_isolation.isolate()
    state, out = {}, {}
    deadline = time.monotonic() + 500

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError(f"Beer test timed out: {out}")
        yield

    def settle(seconds):
        start = u.GameplayStatics.get_time_seconds(state["game"])
        while u.GameplayStatics.get_time_seconds(state["game"]) - start < seconds:
            yield from wait()

    def check(label, ok):
        if not ok:
            out["ml"] = list(state["drinks"].get_editor_property("BeerMl"))
            out["held"] = state["hand"].get_editor_property("Held")
            raise RuntimeError(f"{label}: {out}")
        u.log("LUNDEN_BEER_CHECK " + label)

    def find(game, name):
        return [a for a in u.GameplayStatics.get_all_actors_of_class(game, u.Actor) if a.get_class().get_name() == name]

    def play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hand = next((c for c in pawn.get_components_by_class(u.ActorComponent)
                             if c.get_class().get_name() == "BPC_LundenHand_C"), None)
                drinks = find(game, "BP_LundenDrinks_C")
                if hand and hand.get_editor_property("HomeReady") and drinks and drinks[0].get_editor_property("Loaded"):
                    break
                if drinks and u.GameplayStatics.get_time_seconds(game) > 15:
                    raise RuntimeError(f"The drinks never loaded: {len(drinks[0].get_editor_property('Beers'))} beers")
            yield from wait()
        pc = pawn.get_controller()
        state.update(game=game, pawn=pawn, hand=hand, pc=pc, drinks=drinks[0])
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 13,
                                   "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
        sky.call_method("UpdateSky")
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(365, 1000, 1.4 + half + 4), False, True)
        pawn.character_movement.stop_movement_immediately()
        state["pc"].set_control_rotation(u.Rotator(pitch=-10, yaw=180))
        yield from settle(1.0)

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()

    def press(key, after=0.9):
        game, pc = state["game"], state["pc"]
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", pc)
        yield
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", pc)
        yield
        yield from settle(after)

    def shot(name):
        if not capture:
            return
        folder = Path(u.Paths.convert_relative_path_to_full(u.Paths.screen_shot_dir()))
        before = set(folder.rglob("*.png"))
        u.SystemLibrary.execute_console_command(state["game"], "shot showui", state["pc"])
        while not (added := set(folder.rglob("*.png")) - before):
            yield from wait()
        yield from settle(0.5)
        Path(capture).mkdir(parents=True, exist_ok=True)
        shutil.copyfile(max(added, key=lambda p: p.stat().st_mtime), Path(capture) / (name + ".png"))

    def beer(name):
        return list(state["drinks"].get_editor_property(name))

    def held():
        return state["hand"].get_editor_property("Held")

    def take(i):
        drinks = state["drinks"]
        index = [str(t) for t in state["hand"].get_editor_property("ItemTags")].index(f"furn_fridge_beer_{i}")
        state["hand"].call_method("Take", (index, drinks.get_editor_property("Beers")[i], drinks.get_editor_property("BeerBoxes")[i]))
        yield from settle(0.5)
        return index

    try:
        yield from play()
        drinks, hand = state["drinks"], state["hand"]
        full = beer("BeerMl")
        out["full"] = full
        check("four full beers", len(full) == 4 and min(full) > 100 and full == beer("BeerFull"))

        index = yield from take(0)
        yield from press("LeftMouseButton", 0.25)
        yield from shot("sip")
        yield from settle(0.8)
        check("a click takes a fifth and the beer stays in the hand",
              abs(beer("BeerMl")[0] - full[0] * 0.8) < 0.01 and held() == index and drinks.get_editor_property("BeerGulps") == 1)
        for _ in range(4):
            yield from press("LeftMouseButton")
        check("five gulps empty it", beer("BeerMl")[0] == 0 and drinks.get_editor_property("BeerGulps") == 5)
        yield from shot("empty-in-hand")
        tags = [str(t) for t in drinks.get_editor_property("Beers")[0].root_component.component_tags]
        out["tags"] = tags
        check("the empty one is package waste under the web's name",
              "waste:package" in tags and any(t in ("name:den tomma burken", "name:den tomma flaskan") for t in tags))

        waste, = find(state["game"], "BP_LundenWaste_C")
        package = list(waste.get_editor_property("BinBoxes"))[1]
        used = waste.call_method("UseWaste", (package, drinks.get_editor_property("Beers")[0], True))
        out["waste"] = str(used)
        home = hand.get_editor_property("HomeLocation")[index]
        hand.call_method("Release", (home, hand.get_editor_property("HomeRotation")[index], True))
        yield from settle(1.0)
        thing = drinks.get_editor_property("Beers")[0]
        check("thrown away it is gone, full again", beer("BeerAway")[0] and beer("BeerMl")[0] == full[0]
              and held() < 0 and thing.get_editor_property("hidden")
              and all(a.get_editor_property("hidden") for a in thing.get_attached_actors(True, True)
                      if a.get_class().get_name() == "StaticMeshActor"))
        fridge = drinks.get_editor_property("Fridge")
        fridge.set_editor_property("TargetOpen", True)
        yield from settle(1.0)
        check("back on the shelf when the fridge is opened", not beer("BeerAway")[0] and not thing.get_editor_property("hidden"))

        index = yield from take(1)
        yield from press("LeftMouseButton")
        second = beer("BeerMl")[1]
        yield from stop()
        yield from play()
        drinks, hand = state["drinks"], state["hand"]
        check("the millilitres are kept over a restart", abs(beer("BeerMl")[1] - second) < 0.01 and second < full[1])

        # the open microwave takes a plate only: a beer aimed at it does not go onto the turntable
        microwave, = find(state["game"], "BP_LundenMicrowave_C")
        door = microwave.get_editor_property("Door")
        door.set_editor_property("TargetOpen", True)
        turntable = microwave.get_editor_property("Turntable")
        cavity = microwave.get_editor_property("CavityBox")
        yield from settle(1.5)
        if held() < 0:
            yield from take(1)
        thing = drinks.get_editor_property("Beers")[1]
        used = microwave.call_method("UseMicrowave", (cavity, thing, True))
        out["microwave"] = str(used)
        check("the microwave takes a plate only", not used[0] and not used[1]
              and u.Vector.distance(thing.get_actor_location(), turntable) > 4)
        u.log("LUNDEN_BEER_OK " + json.dumps(out, ensure_ascii=False))
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated, editor)
