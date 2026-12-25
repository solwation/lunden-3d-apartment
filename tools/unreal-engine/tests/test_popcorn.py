"""PIE test of #2352: the popcorn cart in the playhouse entry (BP_LundenPopcorn).

Run with -WithRhi. LUNDEN_POPCORN_CAPTURE=<folder> writes viewport pictures.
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
u.AutomationScheduler.set_latent_command_timeout(900)


@u.AutomationScheduler.add_latent_command
def run():
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("Compose L_Lunden first")
    capture = os.environ.get("LUNDEN_POPCORN_CAPTURE")
    isolated = save_isolation.isolate()
    state, out = {}, {}
    deadline = time.monotonic() + 800

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError(f"Popcorn test timed out: {out}")
        yield

    def settle(seconds):
        start = u.GameplayStatics.get_time_seconds(state["game"])
        while u.GameplayStatics.get_time_seconds(state["game"]) - start < seconds:
            yield from wait()

    def check(label, ok):
        if not ok:
            out["bites"] = list(state["control"].get_editor_property("Bites"))
            out["portions"] = state["control"].get_editor_property("Portions")
            out["held"] = state["hand"].get_editor_property("Held")
            raise RuntimeError(f"{label}: {out}")
        u.log("LUNDEN_POPCORN_CHECK " + label)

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
                control = find(game, "BP_LundenPopcorn_C")
                if hand and hand.get_editor_property("HomeReady") and control and control[0].get_editor_property("Loaded"):
                    break
            yield from wait()
        pc = pawn.get_controller()
        state.update(game=game, pawn=pawn, hand=hand, pc=pc, control=control[0])
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 13,
                                   "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
        sky.call_method("UpdateSky")
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        case = state["control"].get_editor_property("CasePick").get_actor_location()
        pawn.set_actor_location(u.Vector(case.x + 105, case.y - 5, half + 4), False, True)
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
        return state["control"].get_editor_property(name)

    def bites(t=0):
        return list(prop("Bites"))[t]

    def held():
        return state["hand"].get_editor_property("Held")

    def index(tag):
        return [str(t) for t in state["hand"].get_editor_property("ItemTags")].index(tag)

    def use_on(pick):
        yield from aim(prop(pick).get_actor_location())
        yield from press("E")

    def bite():
        yield from press("RightMouseButton")

    def shown(name):
        return sum(1 for part in prop(name) if part.is_visible())

    def tags(t=0):
        return [str(x) for x in list(prop("Actors"))[t].root_component.get_editor_property("component_tags")]

    try:
        yield from play()
        control, hand = state["control"], state["hand"]
        check("the cart starts empty with a stack of eight", shown("CaseParts") == 0 and shown("StackParts") == 8
              and prop("Portions") == 0 and all(list(prop("Actors"))[t].get_editor_property("hidden") for t in range(4)))

        yield from use_on("StackPick")
        check("E on the stack gives an empty tub", held() == index("furn_popcorn_0") and prop("Stack") == 7
              and shown("Kernels") == 0 and shown("StackParts") == 7)
        yield from use_on("CasePick")
        check("an empty case fills nothing", bites() == 0 and prop("Portions") == 0)
        yield from use_on("BinPick")
        check("E on the bin throws the tub away", held() < 0 and list(prop("Actors"))[0].get_editor_property("hidden"))

        yield from use_on("ButtonPick")
        check("E on the button starts popping", prop("Popping") and prop("Portions") == 6)
        yield from settle(5.0)
        check("the case is full after four seconds", not prop("Popping") and shown("CaseParts") == 12)
        yield from shot("case-popped")

        yield from use_on("StackPick")
        yield from use_on("CasePick")
        check("E on the case fills the tub", held() == index("furn_popcorn_0") and bites() == 6 and prop("Portions") == 5
              and shown("Kernels") == 6 and shown("CaseParts") == 10)
        yield from aim(prop("CasePick").get_actor_location() + u.Vector(0, 120, -5))
        yield from shot("tub-full")
        yield from bite()
        check("the right button takes a bite", bites() == 5 and shown("Kernels") == 5)
        yield from press("LeftMouseButton")
        yield from settle(0.5)
        check("a left click with no other use is a bite", bites() == 4)
        yield from bite()
        yield from shot("tub-half")
        yield from bite()
        yield from bite()
        yield from bite()
        yield from bite()
        check("six bites empty the tub and it is package waste", bites() == 0 and shown("Kernels") == 0
              and "waste:package" in tags())

        yield from use_on("CasePick")
        check("filling again takes the waste mark off", bites() == 6 and "waste:package" not in tags() and prop("Portions") == 4)
        floor = state["pawn"].get_actor_location() + u.Vector(-45, 90, 0)
        hand.call_method("Release", (u.Vector(floor.x, floor.y, 0.2), u.Rotator(), False))
        yield from settle(0.8)
        check("a tub can be put down", held() < 0 and not list(prop("Actors"))[0].get_editor_property("hidden"))
        yield from shot("tub-on-floor")
        yield from use_on("StackPick")
        check("the stack gives a second tub while the first stands", held() == index("furn_popcorn_1"))
        yield from stop()

        yield from play()
        control, hand = state["control"], state["hand"]
        check("the case, the stack and the tub are kept over a restart",
              prop("Portions") == 4 and bites(0) == 6 and prop("Stack") == 5 and shown("CaseParts") == 8)
        u.log("LUNDEN_POPCORN_OK " + json.dumps(out, ensure_ascii=False))
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated, editor)
