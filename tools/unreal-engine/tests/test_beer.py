"""PIE test of #2341: drinking a beer from the fridge (BP_LundenDrinks, drinks_beer.py), its life portion, the lighter beer
riding higher in the hand, the cleaning codes throwing the empties away, and the open microwave taking nothing but a
plate, as the web's cavity pick box.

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
        # (#3343: the balloon's basket beers follow the fridge's four in the same arrays)
        fridge = [i for i, (up, lounge) in enumerate(zip(beer("BeerBalloon"), beer("BeerLounge"))) if not up and not lounge]  # (#3413)
        check("four full beers", fridge == [0, 1, 2, 3] and min(full) > 100 and full == beer("BeerFull"))

        # a life short first: a 4.5 m fall onto the Nerf target's lawn costs ceil(max / 2) (test_combat's way; Lives
        # cannot be set on an instance), the offline heal held off so only the beer gives life back
        pawn, game = state["pawn"], state["game"]
        combat = pawn.get_component_by_class(u.load_class(None, "/Game/Lunden/Combat/BPC_LundenCombat.BPC_LundenCombat_C"))
        combat.set_editor_property("HealSeconds", 100000.0, u.PropertyAccessChangeNotifyMode.NEVER)
        top = pawn.get_editor_property("MaxLives")
        nerf = [a for a in u.GameplayStatics.get_all_actors_with_tag(game, "nerf:controller")
                if len(a.get_editor_property("Blasters")) == 3][0]
        centre, normal = nerf.get_editor_property("FaceCentre"), nerf.get_editor_property("FaceNormal")
        mid = centre + normal * 250
        hit = u.SystemLibrary.line_trace_single(game, u.Vector(mid.x, mid.y, centre.z + 100), u.Vector(mid.x, mid.y, centre.z - 500),
                                                u.TraceTypeQuery.ECC_VISIBILITY, True, [pawn], u.DrawDebugTrace.NONE, True)
        data = hit.to_tuple() if hit is not None and not isinstance(hit, tuple) else (hit[-1].to_tuple() if hit and hit[0] else None)
        floor_z = data[4].z if data and data[0] else centre.z - 150
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(mid.x, mid.y, floor_z + half + 450), False, True)
        pawn.character_movement.stop_movement_immediately()
        while pawn.get_editor_property("Lives") >= top:
            yield from wait()
        yield from settle(3.0)  # (the landing's hurt and cover pass)
        hurt = pawn.get_editor_property("Lives")
        out["hurt"] = hurt
        pawn.set_actor_location(u.Vector(365, 1000, 1.4 + half + 4), False, True)
        pawn.character_movement.stop_movement_immediately()
        state["pc"].set_control_rotation(u.Rotator(pitch=-10, yaw=180))
        yield from settle(1.0)
        index = yield from take(0)
        yield from shot("full-in-hand")
        thing = drinks.get_editor_property("Beers")[0]
        rest = hand.get_editor_property("HeldLocation")[index]

        def lifted():
            return thing.root_component.get_editor_property("relative_location").z - rest.z

        out["lift0"] = lifted()
        check("a full beer sits at its held place", abs(lifted()) < 0.01)
        yield from press("LeftMouseButton", 0.25)
        yield from shot("sip")
        yield from settle(0.8)
        check("a click takes a fifth and the beer stays in the hand",
              abs(beer("BeerMl")[0] - full[0] * 0.8) < 0.01 and held() == index and drinks.get_editor_property("BeerGulps") == 1)
        out["lift1"] = lifted()
        check("a fifth lighter it rides BEER_CAN.lift / 5 higher", abs(lifted() - 0.4) < 0.02
              and abs(drinks.get_editor_property("BeerLifted") - 0.4) < 0.02)
        check("no life before the serving is finished", state["pawn"].get_editor_property("Lives") == hurt
              and drinks.get_editor_property("BeerPortions") == 0)
        for _ in range(4):
            yield from press("LeftMouseButton")
        check("five gulps empty it", beer("BeerMl")[0] == 0 and drinks.get_editor_property("BeerGulps") == 5)
        out["lift5"] = lifted()
        check("empty it rides the whole BEER_CAN.lift higher", abs(lifted() - 2.0) < 0.02)
        out["lives"] = state["pawn"].get_editor_property("Lives")
        check("the finished serving gives one life back", out["lives"] == hurt + 1 and drinks.get_editor_property("BeerPortions") == 1
              and abs(beer("BeerDrunk")[0] - full[0]) < 0.01)
        yield from press("LeftMouseButton")
        check("an empty beer gives nothing more", state["pawn"].get_editor_property("Lives") == hurt + 1
              and drinks.get_editor_property("BeerPortions") == 1)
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
        check("back on the shelf when the fridge is opened", not beer("BeerAway")[0] and not thing.get_editor_property("hidden")
              and beer("BeerDrunk")[0] == 0)

        # the cleaning codes (cheatclean.js cleanHome): the empty beer in the hand is thrown away, a full one stays
        index = yield from take(2)
        for _ in range(5):
            yield from press("LeftMouseButton")
        check("a new serving is a new portion", drinks.get_editor_property("BeerPortions") == 2
              and state["pawn"].get_editor_property("Lives") == hurt + 2)
        drinks.call_method("CleanUp", (False,))
        yield from settle(0.5)
        check("the cleaning code throws the empty beer away", beer("BeerAway")[2] and beer("BeerMl")[2] == full[2] and held() < 0
              and drinks.get_editor_property("BeerCleaned") == 1 and not beer("BeerAway")[1] and not beer("BeerAway")[3])

        index = yield from take(1)
        yield from press("LeftMouseButton")
        second = beer("BeerMl")[1]
        yield from stop()
        yield from play()
        drinks, hand = state["drinks"], state["hand"]
        check("the millilitres are kept over a restart", abs(beer("BeerMl")[1] - second) < 0.01 and second < full[1]
              and abs(beer("BeerDrunk")[1] - full[1] / 5) < 0.01 and beer("BeerAway")[2])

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
