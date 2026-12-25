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
HEADER = "1\t\t-1\t-1\t7\t"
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

    def prompt(device="keyboard"):
        """The HUD's use prompt as shown (None while hidden), with the keyboard or the pad as the last device."""
        pad = next(c for c in state["pawn"].get_components_by_class(u.ActorComponent)
                   if c.get_class().get_name() == "BPC_LundenGamepad_C")
        hud = next(c for c in state["pc"].get_components_by_class(u.ActorComponent)
                   if c.get_class().get_name() == "BPC_LundenUI_C").get_editor_property("Hud")
        tags = [t for t in pad.get_editor_property("component_tags") if str(t) != "Lunden.Pad"]
        wear = lambda t: pad.set_editor_property("component_tags", t, u.PropertyAccessChangeNotifyMode.NEVER)
        wear(tags + ([u.Name("Lunden.Pad")] if device == "pad" else []))
        hud.call_method("UpdateUsePrompt", (0.1,))
        words = str(hud.get_editor_property("UsePromptLabel").get_content().get_text())
        wear(tags)
        return words if hud.get_editor_property("UsePromptVisible") else None

    def rest_of():
        return next(c for c in state["pawn"].get_components_by_class(u.ActorComponent)
                    if c.get_class().get_name() == "BPC_LundenRest_C")

    def at_ceiling():
        eye = state["pc"].player_camera_manager.get_camera_location()
        yield from aim(eye + u.Vector(0, 0, 400))  # nothing for the hand, no door, no seat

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
        # standing with an empty tub and nothing in focus, E does nothing (the web: no useLabel, not resting)
        yield from at_ceiling()
        yield from press("E")
        check("standing with the tub empty, E does nothing", held() == index("furn_popcorn_0") and bites() == 0
              and rest_of().get_editor_property("Spot") < 0 and not rest_of().get_editor_property("SnackBite"))

        yield from use_on("CasePick")
        check("filling again takes the waste mark off", bites() == 6 and "waste:package" not in tags() and prop("Portions") == 4)
        # E on the case with a full tub is still the cart's (the web's "tubFull"), never a bite
        yield from use_on("CasePick")
        check("E aimed at the cart with a full tub is the cart's, not a bite", bites() == 6 and prop("Portions") == 4)
        # standing with popcorn and nothing in focus, E eats (main.js keydown: the held useLabel "Ät" when nothing is focused;
        # rest_use.py: the press nothing else took). The desktop prompt stays hidden, as the web's simple action (#3154)
        yield from at_ceiling()
        out["standingPrompt"] = [prompt(), prompt("pad")]
        check("standing with popcorn, no prompt", out["standingPrompt"] == [None, None]
              and state["pawn"].root_component.component_has_tag("lunden:popcorn-held"))
        yield from press("E")
        check("standing with popcorn, E eats", bites() == 5 and held() == index("furn_popcorn_0")
              and rest_of().get_editor_property("Spot") < 0 and not rest_of().get_editor_property("SnackBite"))
        yield from shot("standing-e-bite")
        floor = state["pawn"].get_actor_location() + u.Vector(-45, 90, 0)
        hand.call_method("Release", (u.Vector(floor.x, floor.y, 0.2), u.Rotator(), False))
        yield from settle(0.8)
        check("a tub can be put down", held() < 0 and not list(prop("Actors"))[0].get_editor_property("hidden"))
        yield from shot("tub-on-floor")
        yield from use_on("StackPick")
        check("the stack gives a second tub while the first stands", held() == index("furn_popcorn_1"))

        # the shared room: rows as the launcher writes them, and what the game tells it (BPC_LundenSharedThings)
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

        yield from step()  # the welcome: every tub not told of goes home, the one in the hand is ours
        hand.call_method("Release", (u.Vector(floor.x + 25, floor.y, 0.2), u.Rotator(), False))
        yield from settle(0.5)
        yield from step()
        check("an empty tub put down is told without contents",
              sent()[-1].startswith("shared\tth\tm1\tput\t") and len(sent()[-1].split("\t")) == 10)
        yield from step(f"th\tm2\t1\tworld\t0\t0\t{floor.x + 50}\t{floor.y}\t0.2\t0\t0\t0\t{{%22b%22:3}}")
        tub = list(prop("Actors"))[2]
        check("a tub another player put down lies there with its popcorn",
              bites(2) == 3 and not tub.get_editor_property("hidden")
              and (tub.get_actor_location() - u.Vector(floor.x + 50, floor.y, 0.2)).length() < 1)
        yield from aim(tub.get_actor_location() + u.Vector(0, 0, 8))
        yield from press("E")
        yield from step()
        check("it is taken with its popcorn", held() == index("furn_popcorn_2") and bites(2) == 3
              and sent()[-1] == "shared\tth\tm2\ttake")
        yield from shot("tub-from-the-room")
        hand.call_method("Release", (u.Vector(floor.x + 50, floor.y, 0.2), u.Rotator(), False))
        yield from settle(0.5)
        yield from step()
        check("put down again it is told with its popcorn",
              sent()[-1].startswith("shared\tth\tm2\tput\t") and sent()[-1].split("\t")[-1] == "{%22b%22:3}")
        yield from step("th\tm0\t2\theld\t0\t0")
        yield from use_on("StackPick")
        check("the stack skips a tub another player holds", held() == index("furn_popcorn_3"))

        # seated in the BIO: a left click or E at the screen eats; with the tub empty it opens the film choice; with the tub
        # empty or the hand empty, E elsewhere stands up
        yield from use_on("CasePick")
        tub_index = [index(f"furn_popcorn_{t}") for t in range(4)].index(held())
        rest = rest_of()
        seat = [str(x) for x in rest.get_editor_property("SpotItem")].index("clubhouse:biostol 7")
        rest.call_method("BeginRest", (seat,))
        yield from settle(2.0)
        data = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
        screen = u.Vector(*data["interaction"]["cinema"]["screen"]["centre"])
        yield from aim(screen)
        before = bites(tub_index)
        yield from press("LeftMouseButton")
        check("seated, a left click at the screen eats",
              bites(tub_index) == before - 1 and not state["pc"].get_editor_property("show_mouse_cursor"))
        yield from shot("seated-bite")
        # the screen's long reach from the seats (BP_LundenCinema.ReachScreen, main.js #1567: PLAYROOM.furniture.cinema.reach):
        # with popcorn the screen is not reached (a click eats); with the tub empty E opens the film choice from both rows
        cinema, = find(state["game"], "BP_LundenCinema_C")
        root = state["pawn"].root_component
        reached = lambda: root.component_has_tag("lunden:screen-reach")
        cursor = lambda: state["pc"].get_editor_property("show_mouse_cursor")
        check("seated with popcorn the screen is not reached",
              root.component_has_tag("lunden:snack") and not reached() and not cursor())
        # the web's desktop prompt seated with popcorn is the way up only (main.js updateFocus: the seated line replaces it)
        out["seatedPrompt"] = [prompt(), prompt("pad")]
        check("seated with popcorn the prompt is the way up", out["seatedPrompt"] == ["Mellanslag – res dig", "A – res dig"])
        # E eats too and keeps the seat (main.js keydown: the held useLabel "Ät" before standUp; rest_use.py SnackBite)
        left = bites(tub_index)
        yield from press("E")
        check("seated with popcorn, E eats and the seat is kept",
              bites(tub_index) == left - 1 and rest.get_editor_property("Spot") == seat
              and not rest.get_editor_property("SnackBite") and not cursor())
        yield from shot("seated-e-bite")
        for _ in range(left - 1):
            yield from bite()
        yield from settle(0.3)

        def from_seat(name, label):
            spot = [str(x) for x in rest.get_editor_property("SpotItem")].index(name)
            if rest.get_editor_property("Spot") != spot:
                rest.call_method("StandUp")
                yield from settle(1.5)
                rest.call_method("BeginRest", (spot,))
                yield from settle(2.0)
            yield from aim(screen)
            eye = state["pc"].player_camera_manager.get_camera_location()
            out.setdefault("screenCm", {})[label] = round((screen - eye).length())
            out.setdefault("longReach", {})[label] = reached()
            # the back row (about 4 m) needs the long reach; the front row is about 2.2 m off, where the hand's own trace
            # (220 cm) may meet the pick box's face first and the ordinary use opens it
            check(f"from the {label} the screen is aimed at", rest.get_editor_property("Spot") == spot
                  and (reached() or label == "front row"))
            if label == "back row":
                yield from shot("seated-screen-targeted")
            yield from press("E")
            dialog = cinema.get_editor_property("Dialog")
            check(f"E from the {label} opens the film choice and the seat is kept",
                  cursor() and dialog and dialog.is_in_viewport() and rest.get_editor_property("Spot") == spot)
            if label == "back row":
                yield from shot("seated-empty-film-choice")
            dialog.get_editor_property("CloseButton").on_clicked.broadcast()
            yield from settle(0.8)
            check(f"the film choice closes back to the {label}", not cursor() and rest.get_editor_property("Spot") == spot)

        check("with the tub empty the screen is no snack", bites(tub_index) == 0 and not root.component_has_tag("lunden:snack"))
        yield from from_seat("clubhouse:biostol 7", "back row")
        yield from from_seat("clubhouse:biostol 2", "front row")

        def e_stands(label):
            eye = state["pc"].player_camera_manager.get_camera_location()
            yield from aim(eye + u.Vector(0, 0, 400))  # the ceiling: nothing for the hand
            yield from press("E")
            check(label, rest.get_editor_property("Spot") < 0 and not rest.get_editor_property("SnackBite"))

        yield from e_stands("seated with the tub empty, E stands up")
        yield from shot("seated-e-empty-tub-stands")
        front = [str(x) for x in rest.get_editor_property("SpotItem")].index("clubhouse:biostol 2")
        spot_at = state["pawn"].get_actor_location()
        half = state["pawn"].capsule_component.get_scaled_capsule_half_height()
        hand.call_method("Release", (u.Vector(spot_at.x + 40, spot_at.y, spot_at.z - half + 1), u.Rotator(), False))
        yield from settle(0.5)
        rest.call_method("BeginRest", (front,))
        yield from settle(2.0)
        check("seated again with an empty hand", held() < 0 and rest.get_editor_property("Spot") == front)
        yield from e_stands("seated with an empty hand, E stands up")
        out["portions"], out["stack"] = prop("Portions"), prop("Stack")
        yield from stop()

        yield from play()
        control, hand = state["control"], state["hand"]
        check("the case, the stack and the tub are kept over a restart",
              prop("Portions") == out["portions"] and prop("Stack") == out["stack"] and shown("CaseParts") == 2 * out["portions"])
        u.log("LUNDEN_POPCORN_OK " + json.dumps(out, ensure_ascii=False))
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated, editor)
