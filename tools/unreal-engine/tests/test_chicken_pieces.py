"""PIE test of #2341: breaking pieces off the cooked chicken and eating them (BP_LundenChickenPieces), and the bird in the
shared room ('i0', BPC_LundenSharedThings fed the launcher's rows by this script).

Run with -WithRhi. LUNDEN_CHICKEN_CAPTURE=<folder> writes viewport pictures.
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
HEADER = "1\t\t-1\t-1\t7\t"  # a Shared table's first row, as the launcher writes it
u.AutomationScheduler.set_latent_command_timeout(900)


@u.AutomationScheduler.add_latent_command
def run():
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("Compose L_Lunden first")
    capture = os.environ.get("LUNDEN_CHICKEN_CAPTURE")
    isolated = save_isolation.isolate()
    state, out = {}, {}
    deadline = time.monotonic() + 800

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError(f"Chicken test timed out: {out}")
        yield

    def settle(seconds):
        start = u.GameplayStatics.get_time_seconds(state["game"])
        while u.GameplayStatics.get_time_seconds(state["game"]) - start < seconds:
            yield from wait()

    def check(label, ok):
        if not ok:
            out["state"] = list(state["control"].get_editor_property("State"))
            out["held"] = state["hand"].get_editor_property("Held")
            raise RuntimeError(f"{label}: {out}")
        u.log("LUNDEN_CHICKEN_CHECK " + label)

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
                control, oven = find(game, "BP_LundenChickenPieces_C"), find(game, "BP_LundenOven_C")
                if hand and hand.get_editor_property("HomeReady") and control and control[0].get_editor_property("Loaded") and oven:
                    break
                if control and u.GameplayStatics.get_time_seconds(game) > 15:
                    out["notLoaded"] = {"birdParts": len(control[0].get_editor_property("BirdParts")),
                                        "bird": str(control[0].get_editor_property("Bird")), "oven": bool(oven)}
                    raise RuntimeError(f"The pieces never loaded: {out}")
            yield from wait()
        pc = pawn.get_controller()
        state.update(game=game, pawn=pawn, hand=hand, pc=pc, control=control[0], oven=oven[0])
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 13,
                                   "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
        sky.call_method("UpdateSky")
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(250, 1068, 1.4 + half + 4), False, True)
        pawn.character_movement.stop_movement_immediately()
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
        yield from settle(0.8)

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

    def aim(target):
        camera = state["pc"].player_camera_manager
        for _ in range(2):
            state["pc"].set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), target))
            yield from settle(0.3)

    def prop(name):
        return list(state["control"].get_editor_property(name))

    def part(i):
        return state["control"].get_editor_property("BirdParts")[i]

    def held():
        return state["hand"].get_editor_property("Held")

    def index(tag):
        return [str(t) for t in state["hand"].get_editor_property("ItemTags")].index(tag)

    def place_bird():
        hand, control = state["hand"], state["control"]
        hand.call_method("Take", (index("furn_fridge_chicken"), control.get_editor_property("Bird"), control.get_editor_property("BirdBox")))
        yield from settle(0.3)
        hand.call_method("Release", (u.Vector(250, 1000, 100), u.Rotator(), False))
        yield from settle(0.6)

    def use_on(i):
        yield from aim(part(i).get_world_location())
        yield from press("E")

    def eat():
        for _ in range(2):
            yield from press("RightMouseButton")

    try:
        yield from play()
        control, oven, hand = state["control"], state["oven"], state["hand"]
        check("the bird's eleven meshes are found", len(prop("BirdParts")) == 11)

        # raw: E on a leg takes the whole bird, as ever
        yield from place_bird()
        yield from use_on(3)
        check("a raw bird is taken whole", held() == index("furn_fridge_chicken") and prop("State") == [0] * 7)
        hand.call_method("Release", (u.Vector(250, 1000, 100), u.Rotator(), False))
        oven.set_editor_property("ChickenCook", oven.get_editor_property("CookSeconds"))
        oven.call_method("SaveOven")
        yield from settle(1.0)
        yield from aim(part(1).get_world_location())
        yield from shot("cooked-whole")

        # cooked: a leg comes off into the hand
        yield from use_on(3)
        out["heldAfterLeg"] = held()
        check("E on a leg of the cooked bird breaks it off", held() == index("furn_chickenpiece_0") and prop("State")[0] == 1
              and not any(part(i).is_visible() for i in (3, 4, 5)) and all(part(i).is_visible() for i in (1, 7, 6, 10)))
        yield from aim(part(1).get_world_location())
        thing = hand.get_editor_property("HeldActor")
        out["scale"] = thing.get_actor_scale3d().x
        check("the piece in the hand is its full size", abs(out["scale"] - 1.0) < 0.001)
        yield from shot("leg-in-hand")
        yield from eat()
        check("two bites eat it and the hand is empty", held() < 0 and prop("State")[0] == 2 and prop("Bites")[0] == 2)

        # a piece sent home whole goes back on the bird
        yield from use_on(8)
        check("the other leg breaks off", held() == index("furn_chickenpiece_1") and prop("State")[1] == 1)
        home = control.get_editor_property("Homes")[1]
        hand.call_method("Release", (home, u.Rotator(), True))
        yield from settle(0.8)
        check("a piece sent home whole is back on the bird", prop("State")[1] == 0 and part(7).is_visible() and held() < 0)

        # the body only once the limbs are off: before that the whole bird is taken
        yield from use_on(1)
        out["heldAtBody"] = held()
        check("the body takes the whole bird while limbs are on it", held() == index("furn_fridge_chicken"))
        hand.call_method("Release", (u.Vector(250, 1000, 100), u.Rotator(), False))
        yield from settle(0.6)

        for mesh, piece in ((8, 1), (6, 2), (10, 3)):
            yield from use_on(mesh)
            check(f"piece {piece} breaks off", held() == index(f"furn_chickenpiece_{piece}"))
            yield from eat()
        check("the four limbs are eaten", prop("State")[:4] == [2] * 4)
        yield from shot("limbs-gone")
        before = part(1).get_editor_property("relative_scale3d").x
        yield from use_on(1)
        check("then a bit of the body comes off and it shrinks",
              held() == index("furn_chickenpiece_4") and part(1).get_editor_property("relative_scale3d").x < before - 0.001)
        yield from shot("body-bit-in-hand")
        yield from eat()
        check("the bit is eaten", prop("State")[4] == 2)
        yield from stop()

        yield from play()
        control, oven, hand = state["control"], state["oven"], state["hand"]
        check("the eaten pieces are kept over a restart",
              prop("State")[:5] == [2] * 5 and not part(3).is_visible() and not part(6).is_visible() and part(1).is_visible())
        renewals = control.get_editor_property("Renewals")
        for piece in (5, 6):
            yield from use_on(1)
            check(f"body bit {piece} comes off", held() == index(f"furn_chickenpiece_{piece}"))
            yield from eat()
        yield from settle(1.0)
        check("the last bit eaten brings a new raw bird, whole",
              prop("State") == [0] * 7 and control.get_editor_property("Renewals") == renewals + 1
              and oven.get_editor_property("ChickenCook") == 0 and all(part(i).is_visible() for i in range(1, 11)))

        # the shared room: rows as the launcher writes them, and what the game tells it
        share = next(c for c in state["pawn"].get_components_by_class(u.ActorComponent)
                     if c.get_class().get_name() == "BPC_LundenSharedThings_C")
        u.SystemLibrary.clear_timer(share, "Sync")  # this script is the launcher's table now
        rows = []

        def step(*more):
            rows.extend(more)
            share.call_method("Step", ("\n".join([HEADER, "things\t1", *rows]),))
            yield from settle(0.3)

        def sent():
            return [str(x) for x in share.get_editor_property("Sent")]

        bird = control.get_editor_property("Bird")
        renewals = control.get_editor_property("Renewals")
        yield from step()  # the welcome
        check("the raw whole bird carries nothing", not any("\ti0\t" in c and c.count("\t") > 9 for c in sent()))
        # another player's bird: cooked a bit past golden, a leg and a wing off it, one bit of the body gone
        there = "{%22c%22:1.5,%22k%22:0.3,%22g%22:5,%22l%22:2}"
        yield from step(f"th\ti0\t1\tworld\t0\t0\t250\t1000\t100\t0\t0\t0\t{there}")
        out["fromRoom"] = {"state": prop("State"), "cook": oven.get_editor_property("ChickenCook")}
        check("the room's bird lies there, cooked as there, with the same parts off it",
              (bird.get_actor_location() - u.Vector(250, 1000, 100)).length() < 1 and not bird.get_editor_property("hidden")
              and abs(oven.get_editor_property("ChickenCook") - 15) < 0.01 and not oven.get_editor_property("ChickenOnTray")
              and prop("State") == [3, 0, 3, 0, 3, 0, 0] and not any(part(i).is_visible() for i in (3, 4, 5, 6))
              and part(7).is_visible() and part(10).is_visible() and part(1).is_visible()
              and control.get_editor_property("Renewals") == renewals)
        yield from aim(part(1).get_world_location())
        yield from shot("shared-from-the-room")
        # we break the other leg off: the room hears the bird with it gone, nothing else changed
        yield from use_on(8)
        yield from step()
        check("a leg broken off here is told with the bird",
              held() == index("furn_chickenpiece_1") and prop("State")[1] == 1
              and sent()[-1].startswith("shared\tth\ti0\tput\t") and sent()[-1].split("\t")[-1] == there.replace("%22g%22:5", "%22g%22:7"))
        out["told"] = sent()[-1]
        yield from eat()
        count = len(sent())
        yield from step()
        check("eating the piece tells nothing more", prop("State")[1] == 2 and len(sent()) == count)
        # another player takes the bird: hidden here; they eat it up and their new raw bird goes home: ours is whole
        yield from step("th\ti0\t2\theld\t0\t0")
        check("a bird another player holds is hidden here", bird.get_editor_property("hidden"))
        yield from step("th\ti0\t3\thome\t0\t0")
        check("sent home by the room it is raw and whole again",
              prop("State") == [0] * 7 and oven.get_editor_property("ChickenCook") == 0 and not bird.get_editor_property("hidden")
              and all(part(i).is_visible() for i in range(1, 11)))
        yield from aim(bird.get_actor_location())
        yield from shot("shared-sent-home")
        u.log("LUNDEN_CHICKEN_OK " + json.dumps(out, ensure_ascii=False))
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated, editor)
