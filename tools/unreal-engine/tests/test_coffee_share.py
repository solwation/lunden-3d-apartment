"""PIE test of #2775: the coffee cups and the jug in the shared room (BP_LundenCoffee ShareData / ShareLoad, coffee_share.py).

BPC_LundenSharedThings gets the launcher's Shared rows (unreal/Launcher/SharedRoom.cs) from this script, as
test_shared_things. Checks: the cups and the jug have the web's ids (u<i>, j0); a cup a web player put on the coffee table
stands there with their drink (coffee and milk, warm, drunk from); our cup tells the web's cupData with its own pattern; a
cup we take is told as a take (it leaves the web's cabinet); a cup another player holds is gone here; the jug they put
down carries its coffee and ours tells it. Run: copy this file to unreal/Lunden/Content/Python/ (untracked) and
    run-tests.ps1 -Filter Editor.Python.Lunden.test_coffee_share
LUNDEN_COFFEE_SHARE_CAPTURE=<folder> (with -WithRhi) writes a viewport picture of their cup and jug. Logs LUNDEN_COFFEE_SHARE_OK.
"""
import json
import math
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
HEADER = "1\tme0000\t-1\t-1\t1\t"
Q = "%22"
u.AutomationScheduler.set_latent_command_timeout(600)


@u.AutomationScheduler.add_latent_command
def run():
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("Compose L_Lunden first")
    isolated = save_isolation.isolate()
    out = {}
    deadline = time.monotonic() + 400
    levels.editor_request_begin_play()
    try:
        while True:
            if time.monotonic() > deadline:
                raise RuntimeError("PIE did not start")
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            comps = {c.get_class().get_name(): c for c in pawn.get_components_by_class(u.ActorComponent)} if pawn else {}
            coffee = [a for a in u.GameplayStatics.get_all_actors_of_class(game, u.Actor)
                      if a.get_class().get_name() == "BP_LundenCoffee_C"] if game else []
            share, hand = comps.get("BPC_LundenSharedThings_C"), comps.get("BPC_LundenHand_C")
            if share and hand and coffee and share.get_editor_property("Ready") and hand.get_editor_property("HomeReady") \
                    and coffee[0].get_editor_property("CoffeeLoaded"):
                break
            yield
        coffee = coffee[0]
        now = lambda: u.GameplayStatics.get_time_seconds(game)  # noqa: E731

        def settle(t):
            end = now() + t
            while now() < end:
                if time.monotonic() > deadline:
                    raise RuntimeError(f"Coffee share test timed out: {out}")
                yield

        def check(label, ok):
            if not ok:
                raise RuntimeError(f"{label}: {out}")
            u.log("LUNDEN_COFFEE_SHARE_CHECK " + label)

        u.SystemLibrary.clear_timer(share, "Sync")  # this script is the room now
        ids = dict(zip([str(n) for n in share.get_editor_property("ItemIds")], share.get_editor_property("WireIds")))
        out["ids"] = {k: v for k, v in ids.items() if k.startswith("coffee")}
        check("the cups and the jug have the web's ids",
              out["ids"] == {"coffee-jug": "j0", "coffee-cup-1": "u0", "coffee-cup-2": "u1", "coffee-cup-3": "u2"})
        cups, jug = list(coffee.get_editor_property("Cups")), coffee.get_editor_property("Jug")
        designs = [str(d) for d in coffee.get_editor_property("CupDesigns")]

        def step(*rows):
            share.call_method("Step", ("\n".join([HEADER, "things\t1", *rows]),))
            yield from settle(0.3)

        def sent():
            return [str(x) for x in share.get_editor_property("Sent")]

        def shot(name, at):
            capture = os.environ.get("LUNDEN_COFFEE_SHARE_CAPTURE")
            if not capture:
                return
            pc = pawn.get_controller()
            half = pawn.capsule_component.get_scaled_capsule_half_height()
            sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")  # a daylight view, as test_fruit
            sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 13,
                                       "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
            sky.call_method("UpdateSky")
            pawn.set_actor_location(u.Vector(375, 1015, 1.4 + half + 4), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from settle(0.5)
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), at))
            yield from settle(0.5)
            folder = Path(u.Paths.convert_relative_path_to_full(u.Paths.screen_shot_dir()))
            before = set(folder.rglob("*.png"))
            u.SystemLibrary.execute_console_command(game, "shot showui", pc)
            while not (added := set(folder.rglob("*.png")) - before):
                yield from settle(0.1)
            yield from settle(0.5)
            Path(capture).mkdir(parents=True, exist_ok=True)
            shutil.copyfile(max(added, key=lambda p: p.stat().st_mtime), Path(capture) / (name + ".png"))

        def loc(a):
            v = a.get_actor_location()
            return [round(v.x, 1), round(v.y, 1), round(v.z, 1)]

        # 1. A web player's cup of coffee with milk, warm and drunk from, on the coffee table; their cup u2 in their hand;
        # their jug on the table with seven tenths of coffee.
        drink = "{%22a%22:{%22milk%22:0.2,%22coffee%22:0.6},%22u%22:1,%22h%22:0.5,%22g%22:%22cat%22}"
        rows = [f"th\tu1\t1\tworld\t0\t0\t370\t1060\t48.4\t0\t0\t0\t{drink}", "th\tu2\t2\theld\t0\t0",
                f"th\tj0\t3\tworld\t0\t0\t390\t1070\t48.4\t0\t0\t0\t{{{Q}f{Q}:0.7}}"]
        yield from step(*rows)
        yield from settle(0.5)
        amounts, milk, heat = (list(coffee.get_editor_property(n)) for n in ("CupAmounts", "CupMilk", "CupHeat"))
        out.update(at=loc(cups[1]), amount=amounts[1], milk=milk[1], heat=heat[1], jug=coffee.get_editor_property("JugCoffee"))
        check("their cup stands on the table with their drink", math.dist(loc(cups[1]), (370, 1060, 48.4)) < 0.3
              and not cups[1].get_editor_property("hidden") and abs(amounts[1] - 0.8) < 0.01 and abs(milk[1] - 0.2) < 0.01
              and heat[1] > 0.3)
        yield from shot("web-cup-and-jug-on-table", u.Vector(380, 1065, 50))
        told = str(coffee.call_method("ShareData", (cups[1],)))
        out["told"] = told
        check("our copy tells their drink with our pattern",
              told == f"\t{{{Q}a{Q}:{{{Q}milk{Q}:0.2,{Q}coffee{Q}:0.6}},{Q}u{Q}:1,{Q}h{Q}:0.5,{Q}g{Q}:{Q}{designs[1]}{Q}}}")
        check("a cup another player holds is gone", cups[2].get_editor_property("hidden"))
        check("their jug carries its coffee", abs(out["jug"] - 0.7) < 0.01
              and str(coffee.call_method("ShareData", (jug,))) == f"\t{{{Q}f{Q}:0.7}}")
        # 2. We take cup u0 from the cabinet: told as a take (the web's cabinet loses it)
        tags = [str(t) for t in hand.get_editor_property("ItemTags")]
        hand.call_method("Take", (tags.index("coffee-cup-1"), cups[0], list(coffee.get_editor_property("CupBoxes"))[0]))
        yield from settle(0.3)
        yield from step(*rows)
        out["sent"] = sent()[-4:]
        check("our take of a cup is told", "shared\tth\tu0\ttake" in sent())
        # 3. Sent home by the room, their cup is back in our cabinet
        rows.append("th\tu1\t4\thome\t0\t0")
        yield from step(*rows)
        home = list(coffee.get_editor_property("CupHomes"))[1]
        check("their cup sent home is back on its shelf", math.dist(loc(cups[1]), (home.x, home.y, home.z)) < 0.5)
        u.log("LUNDEN_COFFEE_SHARE_OK " + json.dumps(out))
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated, editor)
