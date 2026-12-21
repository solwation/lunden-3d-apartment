"""#3233: laying the Spider-Man suit down and its saved place (spider_keep.py), on L_Lunden in PIE.

1. Worn in the courtyard (Wear), E with nothing in focus (looking up) lays it SPIDER.drop in front of the feet, folded and
   seen, its pick answering there; the stock jump is back.
2. A new game has it there; E looking at it puts it on (the ordinary use button); a new game has it on; laid down once
   more and the drawer's state comes back only through the save.
Run:  copy tools\\unreal-engine\\tests\\test_spider_keep.py unreal\\Lunden\\Content\\Python\\   (untracked copy)
      run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_spider_keep
Writes Saved/SpiderKeep3233/result.json and pictures; logs LUNDEN_SPIDER_KEEP_TEST_OK.
"""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
C = lambda p: u.load_class(None, f"{p}.{p.rsplit('/', 1)[1]}_C")  # noqa: E731
PEER, NETWORK, PEERS = ("/Game/Lunden/Network/" + n for n in ("BP_LundenPeer", "BPC_LundenNetwork", "BPC_LundenNetworkPeers"))
SAVE, STATS = "/Game/Lunden/Save/BFL_LundenSave", "/Game/Lunden/Stats/BPC_LundenStats"
LOOK = "012340100177"
SPOT = (-2500.0, 2250.0, 40.0)  # cm: the courtyard, open overhead (test_jetpack.py)
OUT = PROJECT / "Saved/SpiderKeep3233"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()

u.AutomationScheduler.set_latent_command_timeout(800)
source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
u.GameplayStatics.get_all_actors_with_tag(source_world, "lunden:sky")[0].set_editor_properties(
    {"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14.0, "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
result, failures = {"checks": {}, "shots": {}}, []


def check(name, ok, detail=""):
    result["checks"][name] = {"ok": bool(ok), "detail": detail}
    u.log(f"LUNDEN_SPIDER_KEEP {name}: {'ok' if ok else 'FAILED'} {detail}")
    if not ok:
        failures.append(f"{name}: {detail}")


def wait_for(action, reason, timeout=40.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        found = action()
        if found:
            return found
        yield
    raise RuntimeError(reason)


original = save_isolation.isolate()


@u.AutomationScheduler.add_latent_command
def run():
    try:
        OUT.mkdir(parents=True, exist_ok=True)
        for old in OUT.glob("*.png"):
            old.unlink()
        state = {}

        def start():
            """A game on the saved profile; its pieces in `state`."""
            LEVELS.editor_request_begin_play()
            game = yield from wait_for(EDITOR.get_game_world, "No PIE world", 90.0)
            pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(game, 0), "No production pawn", 90.0)
            control = pawn.get_controller()
            suit = (yield from wait_for(lambda: u.GameplayStatics.get_all_actors_with_tag(game, "spidersuit:controller"), "No suit"))[0]
            yield from wait_for(lambda: suit.get_editor_property("Loaded"), "The suit's save was not read")
            state.update(game=game, pawn=pawn, control=control, suit=suit)

        def stop():
            LEVELS.editor_request_end_play()
            yield from wait_for(lambda: EDITOR.get_game_world() is None, "PIE did not end", 90.0)
            for _ in range(20):
                yield

        yield from start()
        prop = lambda n: state["suit"].get_editor_property(n)  # noqa: E731
        clock = lambda: u.GameplayStatics.get_time_seconds(state["game"])  # noqa: E731

        def seconds(n):
            end = clock() + n
            yield from wait_for(lambda: clock() >= end, "PIE stopped advancing", n * 12 + 60)

        def shot(name):
            if RHI:
                path = OUT / (name + ".png")
                u.SystemLibrary.execute_console_command(state["game"], f'shot showui filename="{path.as_posix()}" -nosuffix', state["control"])
                yield from wait_for(lambda: path.is_file() and path.stat().st_size > 32, "no picture " + name)
                result["shots"][name] = path.name

        def again():
            yield from stop()
            yield from start()
            yield from seconds(1.0)

        def tap_e():  # one frame: a console-held key reads as "just pressed" on every frame it is held (test_use_once)
            u.SystemLibrary.execute_console_command(state["game"], "Input.+key E 1", state["control"])
            t = clock()
            yield from wait_for(lambda: clock() > t, "PIE stopped")
            u.SystemLibrary.execute_console_command(state["game"], "Input.-key E", state["control"])
            yield from seconds(.3)

        root = lambda: prop("FoldRoot")  # noqa: E731
        drawer_at = root().get_actor_location()
        check("in_the_drawer", prop("State") == 0 and not prop("Worn") and not prop("Down"))
        pawn, control = state["pawn"], state["control"]
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(*SPOT) + u.Vector(0, 0, half + 5), False, True)
        yield from seconds(1.0)
        stock_jump = pawn.character_movement.get_editor_property("jump_z_velocity")
        state["suit"].call_method("Wear")
        yield from seconds(.5)
        check("worn", prop("Worn") and prop("State") == 1, f"jump {pawn.character_movement.get_editor_property('jump_z_velocity')}")
        control.set_control_rotation(u.Rotator(yaw=0, pitch=40))
        feet = pawn.get_actor_location() - u.Vector(0, 0, half)
        yield from tap_e()
        yield from wait_for(lambda: prop("Down"), "E did not lay it down")
        at = root().get_actor_location()
        ahead = (at - feet)
        result["laid"] = {"at": [at.x, at.y, at.z], "feet": [feet.x, feet.y, feet.z]}
        check("laid_in_front", not prop("Worn") and abs(ahead.x - 50) < 3 and abs(ahead.y) < 3 and abs(ahead.z) < 6
              and not prop("Model")[0].get_editor_property("hidden") and prop("Pick").get_actor_enable_collision()
              and abs(pawn.character_movement.get_editor_property("jump_z_velocity") - stock_jump) < .01, json.dumps(result["laid"]))
        control.set_control_rotation(u.Rotator(yaw=0, pitch=-60))
        yield from seconds(.3)
        yield from shot("spider-suit-laid-down")
        yield from seconds(1.0)

        yield from again()
        check("still_there", prop("Down") and prop("State") == 2 and (root().get_actor_location() - at).length() < .5
              and not prop("Model")[0].get_editor_property("hidden"), f"{(root().get_actor_location() - at).length():.2f} cm")
        pawn, control = state["pawn"], state["control"]
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        trail = result.setdefault("rootTrail", [])
        mark = lambda w: trail.append([w, round(root().get_actor_location().x, 1), round(prop("FoldRoot").get_attach_parent_actor().get_actor_label() if prop("FoldRoot").get_attach_parent_actor() else "-", 1) if False else str(prop("FoldRoot").get_attach_parent_actor())[-40:]])  # noqa: E731
        mark("restart")
        pawn.set_actor_location(at + u.Vector(-120, 0, half + 5), False, True)
        mark("pawn placed")
        yield from seconds(1.0)
        mark("1 s later")
        eye = control.player_camera_manager.get_camera_location()
        look = u.MathLibrary.find_look_at_rotation(eye, prop("Pick").get_actor_location())
        control.set_control_rotation(look)
        yield from seconds(.3)
        mark("looking")
        yield from tap_e()
        mark("after E")
        hand = next(c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C")
        aimed = hand.get_editor_property("HitActor")
        loc = lambda a: [round(c, 1) for c in (a.get_actor_location().x, a.get_actor_location().y, a.get_actor_location().z)]  # noqa: E731
        result["aim"] = {"hand": aimed.get_actor_label() if aimed else None, "pickCollides": prop("Pick").get_actor_enable_collision(),
                         "pick": loc(prop("Pick")), "root": loc(root()), "pickParent": str(prop("Pick").get_attach_parent_actor().get_actor_label()), "trail": trail}
        yield from wait_for(lambda: prop("Worn"), "E on the laid-down suit did not put it on: " + json.dumps(result["aim"]), 8.0)
        check("put_on_where_it_lay", prop("Worn") and not prop("Down") and prop("Model")[0].get_editor_property("hidden"))
        yield from seconds(.5)
        yield from again()
        check("still_worn", prop("Worn") and prop("State") == 1 and prop("Model")[0].get_editor_property("hidden"))
        if failures:
            raise RuntimeError("; ".join(failures)[:1800])
        u.log("LUNDEN_SPIDER_KEEP_TEST_OK")
    finally:
        (OUT / "result.json").write_text(json.dumps({**result, "failures": failures}, indent=1), encoding="utf-8")
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
