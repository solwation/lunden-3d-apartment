"""#2837: lines the chat field runs at home, on the ordinary L_Lunden, through BPC_LundenSharedRoom.SendChat (what the
chat field's send calls): each is answered with the web's line, stays at home and does what the line says.
Logs LUNDEN_CHAT_LOCAL_LINES_OK.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
import save_isolation

UWS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
MAP = "/Game/Lunden/Maps/L_Lunden"
ROOM = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom.BPC_LundenSharedRoom_C"
JUMP = json.loads((TOOLS / "spider-contract.json").read_text(encoding="utf-8"))["jumpCm"]
# src/main.js cheats' answers (shared_commands.py, build_spider_suit.py and build_jetpack.py CHEAT)
ON = "Spindelmannendräkten på. Gå in i en yttervägg utomhus för att klättra; klick skjuter nät."
WORN = "Spindelmannendräkten är redan på."
JET = "Jetpacken på. Mellanslag ger lyft."  # outdoors, at the start
UNKNOWN = "Okänt kommando."
FREED = "Föremålet undanlagt. Händerna fria."
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"

u.AutomationScheduler.set_latent_command_timeout(300)


@u.AutomationScheduler.add_latent_command
def chat_local_lines_test():
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("The composed map is required")
    isolation = save_isolation.isolate()
    deadline = time.monotonic() + 240
    checks = []

    def wait(reason):
        if time.monotonic() > deadline:
            raise RuntimeError(f"Timed out while {reason}")
        yield

    def check(label, ok, detail=""):
        if not ok:
            raise RuntimeError(f"{label}: {detail}")
        checks.append(label)

    try:
        LEVELS.editor_request_begin_play()
        while True:
            world = UWS.get_game_world()
            pawn = u.GameplayStatics.get_player_character(world, 0) if world else None
            suits = u.GameplayStatics.get_all_actors_with_tag(world, "spidersuit:controller") if pawn else []
            room = pawn.get_component_by_class(u.load_class(None, ROOM)) if pawn else None
            if suits and room:
                break
            yield from wait("starting the ordinary map")
        suit = suits[0]
        for _ in range(60):
            yield from wait("settling")
        movement = pawn.character_movement
        stock = movement.get_editor_property("jump_z_velocity")
        check("starts without it", not suit.get_editor_property("Worn"))

        def say(line):
            sent = room.call_method("SendChat", (line,))
            return sent, str(room.get_editor_property("ChatNotice"))

        sent, notice = say("/finnsinte")
        check("an unknown command is refused", sent and notice == UNKNOWN, notice)
        sent, notice = say("jetpack")
        check("the other worn line still answers", sent and notice == JET, notice)
        sent, notice = say("  /SpiderMan ")
        check("the line is answered", sent and notice == ON, notice)
        for _ in range(10):
            yield from wait("a few frames")
        check("it is on", suit.get_editor_property("Worn"))
        check("the jump is the web's", abs(movement.get_editor_property("jump_z_velocity") - JUMP) < .1 and JUMP != stock)
        check("gone from its drawer", all(a.get_editor_property("hidden") for a in suit.get_editor_property("Model")))
        sent, notice = say("spiderman")
        check("a second time says so", sent and notice == WORN, notice)

        # #3354: a held thing is put away as on the web: a stored one into its own slot, a loose one at the feet
        hand = pawn.get_component_by_class(u.load_class(None, HAND))
        while not (hand.get_editor_property("HomeReady") and hand.get_editor_property("StoresReady")):
            yield from wait("the hand's homes and stores")
        tags = [str(t) for t in hand.get_editor_property("ItemTags")]
        sizes, homes, places = (list(hand.get_editor_property(n)) for n in ("ItemSizes", "ItemHomeSlots", "ItemPlaces"))
        stored = next(i for i, t in enumerate(tags) if homes[i] >= 0 and places[i] == homes[i] and t.startswith("furn_life_plates_"))
        loose = next(i for i, t in enumerate(tags) if sizes[i] < 0 and i != hand.get_editor_property("FlashlightIndex")
                     and t.startswith("furn_fruit_") and u.GameplayStatics.get_all_actors_with_tag(UWS.get_game_world(), "carry:" + t))
        for i in (stored, loose):
            box = u.GameplayStatics.get_all_actors_with_tag(UWS.get_game_world(), "carry:" + tags[i])[0]
            thing = box.get_attach_parent_actor()
            hand.call_method("Take", (i, thing, box))
            for _ in range(5):
                yield from wait("holding it")
            sent, notice = say("handsfree")
            places = list(hand.get_editor_property("ItemPlaces"))
            at = thing.get_actor_location()
            feet = pawn.get_actor_location().z - pawn.capsule_component.get_scaled_capsule_half_height()
            if i == stored:
                check("a stored thing goes into its own slot", sent and notice == FREED and hand.get_editor_property("Held") == -1
                      and places[i] == homes[i], [notice, places[i], homes[i]])
            else:
                check("a loose thing lies at the feet", sent and notice == FREED and hand.get_editor_property("Held") == -1
                      and abs(at.z - feet) < 2 and (at - pawn.get_actor_location()).length() < 120,
                      [notice, str(at), feet])
        u.log(f"LUNDEN_CHAT_LOCAL_LINES_OK {len(checks)}")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, UWS)
