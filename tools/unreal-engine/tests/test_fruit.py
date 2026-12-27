"""PIE test of #2341: eating the fruit from the bowl (BP_LundenFruit, build_fruit.py).

Run with -WithRhi. LUNDEN_FRUIT_CAPTURE=<folder> writes viewport pictures of the bites.
#2774: after the restart, the shared room (BPC_LundenSharedThings fed the launcher's Shared rows by this script, as
test_shared_things): our bites are told as src/fruit.js shareData, a web player's bitten pear shows the same bites, eaten up
it is gone and sent home it is whole; a welcome's home row does not bring an eaten piece back; our bite is told as a put.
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
    capture = os.environ.get("LUNDEN_FRUIT_CAPTURE")
    isolated = save_isolation.isolate()
    state, out = {}, {}
    deadline = time.monotonic() + 500

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError(f"Fruit test timed out: {out}")
        yield

    def settle(seconds):
        start = u.GameplayStatics.get_time_seconds(state["game"])
        while u.GameplayStatics.get_time_seconds(state["game"]) - start < seconds:
            yield from wait()

    def check(label, ok):
        if not ok:
            raise RuntimeError(f"{label}: {out}")
        u.log("LUNDEN_FRUIT_CHECK " + label)

    def play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hand = next((c for c in pawn.get_components_by_class(u.ActorComponent)
                             if c.get_class().get_name() == "BPC_LundenHand_C"), None)
                fruit = [a for a in u.GameplayStatics.get_all_actors_of_class(game, u.Actor)
                         if a.get_class().get_name() == "BP_LundenFruit_C"]
                if hand and hand.get_editor_property("HomeReady") and fruit and fruit[0].get_editor_property("Loaded"):
                    break
                if fruit and u.GameplayStatics.get_time_seconds(game) > 8:
                    out["notLoaded"] = {n: len(fruit[0].get_editor_property(n)) for n in ("FruitTags", "Actors", "Boxes", "Parts")}
                    piece = u.GameplayStatics.get_all_actors_with_tag(game, "furn_fruit_0")
                    out["notLoaded"]["first"] = [(a.get_class().get_name(), [c.get_class().get_name() for c in a.get_components_by_class(u.ActorComponent)],
                                                  [b.get_class().get_name() for b in a.get_attached_actors(True, True)]) for a in piece]
                    out["notLoaded"]["hand"] = bool(hand) and hand.get_editor_property("HomeReady")
                    raise RuntimeError(f"The fruit never loaded: {out}")
            yield from wait()
        pc = pawn.get_controller()
        state.update(game=game, pawn=pawn, hand=hand, pc=pc, control=fruit[0])
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 13,
                                   "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
        sky.call_method("UpdateSky")
        yield from settle(1.0)

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()

    def press(key):
        game, pc = state["game"], state["pc"]
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", pc)
        yield
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", pc)
        yield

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

    def actor(slot):
        return state["control"].get_editor_property("Actors")[slot]

    def mesh(slot):
        return state["control"].get_editor_property("Parts")[slot].get_editor_property("static_mesh")

    def taken(slot):
        return state["control"].get_editor_property("Taken")[slot]

    def held():
        return state["hand"].get_editor_property("Held")

    def take(slot):
        hand, control = state["hand"], state["control"]
        index = [str(n) for n in hand.get_editor_property("ItemTags")].index(f"furn_fruit_{slot}")
        hand.call_method("Take", (index, control.get_editor_property("Actors")[slot], control.get_editor_property("Boxes")[slot]))
        yield from settle(0.3)
        check(f"fruit {slot} is in the hand", held() == index)

    def bite(key="RightMouseButton"):
        yield from press(key)
        yield from settle(0.8)

    try:
        yield from play()
        pawn, pc = state["pawn"], state["pc"]
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(365, 1000, 1.4 + half + 4), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from settle(0.5)
        camera = pc.player_camera_manager
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), u.Vector(150, 1000, 140)))
        yield from settle(0.3)

        control = state["control"]
        names = ["apple", "orange", "apple", "pear", "clementine", "apple", "banana", "banana", "banana"]
        whole = {slot: mesh(slot) for slot in range(9)}
        meshes, start = control.get_editor_property("Meshes"), control.get_editor_property("Start")

        # the apple: four bites to its core
        yield from take(0)
        yield from shot("apple-whole")
        yield from bite()
        check("a right click takes a bite", taken(0) == 1 and mesh(0) == meshes[start[0]])
        yield from bite("LeftMouseButton")
        check("a left click with nothing aimed at bites too", taken(0) == 2 and mesh(0) == meshes[start[0] + 1] and held() >= 0)
        yield from shot("apple-two-bites")
        yield from bite()
        yield from bite()
        tags = [str(t) for t in actor(0).root_component.component_tags]
        out["core"] = tags
        check("four bites leave the core, for the food bin",
              taken(0) == 4 and held() >= 0 and "waste:food" in tags and "name:äppelskrutten" in tags)
        yield from shot("apple-core")
        yield from bite()
        check("the core is not eaten", taken(0) == 4 and control.get_editor_property("Chews") == 4)
        home = control.get_editor_property("Homes")[0]
        state["hand"].call_method("Release", (home, u.Rotator(), True))
        yield from settle(1.0)
        check("a core put back stays in the bowl, as on the web",
              held() < 0 and taken(0) == 4 and not actor(0).get_editor_property("hidden"))
        yield from shot("core-in-bowl")
        yield from take(0)
        world = state["pawn"].get_world()
        waste = u.GameplayStatics.get_all_actors_of_class(
            world, u.load_class(None, "/Game/Lunden/Kitchen/BP_LundenWaste.BP_LundenWaste_C"))[0]
        food = list(waste.get_editor_property("BinBoxes"))[0]
        used = waste.call_method("UseWaste", (food, actor(0), True))
        out["waste"] = str(used)
        state["hand"].call_method("Release", (home, u.Rotator(), True))
        yield from settle(1.0)
        check("a core thrown into the food bin is gone", taken(0) == 5 and actor(0).get_editor_property("hidden"))

        # the clementine: three bites and it is eaten
        yield from take(4)
        for _ in range(3):
            yield from bite()
        check("three bites eat the clementine, the hand is empty",
              taken(4) == 3 and held() < 0 and actor(4).get_editor_property("hidden"))

        # the banana: peeled by the first bite
        yield from take(6)
        yield from bite()
        check("the first bite peels the banana", taken(6) == 1 and mesh(6) != whole[6])
        yield from shot("banana-peeled")
        yield from bite()
        yield from shot("banana-bitten")
        out["taken"] = [taken(s) for s in range(9)]
        yield from stop()

        yield from play()
        check("the bites are kept over a restart",
              taken(0) == 5 and taken(4) == 3 and taken(6) == 2 and actor(0).get_editor_property("hidden")
              and actor(4).get_editor_property("hidden")
              and mesh(6) == state["control"].get_editor_property("Meshes")[state["control"].get_editor_property("Start")[6] + 1])

        # #2774: the shared room
        control, pawn = state["control"], state["pawn"]
        share = next(c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenSharedThings_C")
        while not share.get_editor_property("Ready"):
            yield from settle(0.2)
        u.SystemLibrary.clear_timer(share, "Sync")  # this script is the room now
        told = {slot: str(control.call_method("ShareData", (actor(slot),))) for slot in (0, 1, 4, 6)}
        out["told"] = told
        check("our bites are told as the web's shareData", told == {0: "\t{%22b%22:4,%22e%22:1}", 1: "", 4: "\t{%22b%22:3,%22e%22:1}",
                                                                   6: "\t{%22b%22:2}"})
        header = "1\tme0000\t-1\t-1\t1\t"

        def step(*rows):
            share.call_method("Step", ("\n".join([header, "things\t1", *rows]),))
            yield from settle(0.2)

        def sent():
            return [str(x) for x in share.get_editor_property("Sent")]

        meshes, start = control.get_editor_property("Meshes"), control.get_editor_property("Start")
        pear = mesh(3)
        h = control.get_editor_property("Homes")[3]
        where = f"{h.x + 30}\t{h.y}\t{h.z}\t0\t0\t0"
        rows = [f"th\tq3\t1\tworld\t0\t0\t{where}\t{{%22b%22:2,%22s%22:[[0.01,0.03,0.02],[-0.02,0.03,0.01]]}}"]
        yield from step(*rows)
        yield from settle(1.0)
        out["sentAfterWelcome"] = sent()
        check("a web player's pear shows its two bites", taken(3) == 2 and mesh(3) == meshes[start[3] + 1]
              and not actor(3).get_editor_property("hidden"))
        check("a welcome's home row does not bring an eaten piece back",
              actor(0).get_editor_property("hidden") and actor(4).get_editor_property("hidden"))
        check("our bitten banana is told after the welcome", any(x.startswith("shared\tth\tq6\tput\t") and x.endswith("\t{%22b%22:2}")
                                                                 for x in sent()))
        cam = state["pc"].player_camera_manager
        state["pc"].set_control_rotation(u.MathLibrary.find_look_at_rotation(cam.get_camera_location(), actor(3).get_actor_location()))
        yield from settle(0.3)
        yield from shot("shared-pear-two-bites")
        rows.append(f"th\tq3\t2\tworld\t0\t0\t{where}\t{{%22b%22:4,%22e%22:1}}")
        yield from step(*rows)
        check("eaten up there, gone here", taken(3) == 5 and actor(3).get_editor_property("hidden"))
        rows.append("th\tq3\t3\thome\t0\t0")
        yield from step(*rows)
        check("sent home it is whole again", taken(3) == 0 and mesh(3) == pear and not actor(3).get_editor_property("hidden"))
        yield from take(5)
        yield from bite()
        state["hand"].call_method("Release", (control.get_editor_property("Homes")[5], u.Rotator(), True))
        yield from settle(0.5)
        yield from step(*rows)
        out["sentAfterBite"] = sent()[-3:]
        check("our bite is told as a put", taken(5) == 1 and sent()[-1].startswith("shared\tth\tq5\tput\t")
              and sent()[-1].endswith("\t{%22b%22:1}"))
        u.log("LUNDEN_FRUIT_OK " + json.dumps(out, ensure_ascii=False))
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated, editor)
