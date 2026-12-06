"""#2646: the real PIE leg of the two-client shared chores test ("Bädda efter vilan" with a web player).

PlayerBridgeTests.WindowsGameAndWebShareTheChoresLive (opt-in: LUNDEN_TEST_UE_EDITOR and LUNDEN_TEST_CHORES_LIVE=1)
stages this script in the checkout, runs a private local Worker (cloudflare/dev.mjs on loopback, never production), the
launcher's PlayerBridge and a web player (chores-web-client.mjs). Everything between the game and the room travels through
the production components: BPC_LundenTasks, BPC_LundenSharedRoom, the string tables and the launcher's WebSocket. The JSON
files in the bridge folder only synchronise the steps:
  game writes chores-live.json {stage, record, sent}; the C# side writes live-step.json {stage}.
1. ready: the game is in the room (Live) with "Bädda efter vilan" today and has said who it is.
2. rest: a real rest (E) in the L1007 bed: makeBed.rest, our own, told to the room.
3. after the web player made the bed (step `bed`): the task is done and paid once, the bed goal Åsa's.
4. dup: a real E on the rumpled bed makes it: no second reward, nothing told.
5. restart (step `restart`): a restart of PIE: the game says who it is again, re-sends its rest, and the room's list
   changes nothing.
"""
import json
import os
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import save_isolation  # noqa: E402

ROOM = Path(os.environ["LUNDEN_NETWORK_LIVE_DIR"])
SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
NET = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
SPOTS = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["spawn"]["rest"]["spots"]
PICK = ["makeBed", "washDish", "snackClean"]
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)


def publish(stage, **data):
    out = ROOM / "chores-live.json"
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps({"stage": stage, **data}, ensure_ascii=False), encoding="utf-8")
    tmp.replace(out)
    u.log("LUNDEN_CHORES_LIVE " + stage + " " + json.dumps(data, ensure_ascii=False))


def step():
    f = ROOM / "live-step.json"
    try:
        return json.loads(f.read_text(encoding="utf-8"))["stage"] if f.exists() else None
    except (ValueError, OSError):
        return None


u.AutomationScheduler.set_latent_command_timeout(900)


@u.AutomationScheduler.add_latent_command
def live_chores():
    isolation = save_isolation.isolate()
    try:
        lib = u.get_default_object(u.load_class(None, SAVE))
        world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
        world.get_world_settings().set_editor_property(
            "default_game_mode", u.load_class(None, "/Game/Lunden/Player/BP_LundenGameMode.BP_LundenGameMode_C"))
        if not lib.call_method("SetPlayerName", ("Klara", world)):
            raise RuntimeError("Could not name the test profile")
        levels.editor_request_begin_play()
        deadline = time.monotonic() + 840

        def frames(n):
            for _ in range(n):
                yield

        def until(action, reason, timeout=60):
            end = min(time.monotonic() + timeout, deadline)
            while time.monotonic() < end:
                if action():
                    return
                yield
            raise RuntimeError(reason)

        def wait(game, seconds):
            finish = u.GameplayStatics.get_time_seconds(game) + seconds
            yield from until(lambda: u.GameplayStatics.get_time_seconds(game) >= finish, "PIE stopped advancing")

        def pawn_in(old=None):
            while time.monotonic() < deadline:
                game = editor.get_game_world()
                pc = u.GameplayStatics.get_player_controller(game, 0) if game else None
                pawn = pc.get_controlled_pawn() if pc else None
                if pawn and game != old:
                    yield from frames(10)
                    net = pawn.get_component_by_class(u.load_class(None, NET))
                    if net:
                        net.call_method("RefreshProfile")
                    return game, pc
                yield
            raise RuntimeError("no pawn")

        def component(actor, name):
            return next((x for x in actor.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == name), None)

        def record(tasks):
            get = tasks.call_method("LoadTasks").get_editor_property
            return {"goals": sorted(str(x) for x in get("Goals")), "done": sorted(str(x) for x in get("Done")),
                    "shared": sorted(str(x) for x in get("Shared")), "points": {str(k): int(v) for k, v in get("Points").items()},
                    "counts": {str(k): int(v) for k, v in get("Counts").items()}, "key": str(get("HelperKey"))}

        def sent(tasks):
            return [str(x) for x in tasks.get_editor_property("SentShared")]

        def press_e(game, pc):
            u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
            yield
            u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)

        def approach_bed(game, pawn, pc, rest):
            half = pawn.capsule_component.get_scaled_capsule_half_height()
            for index, spot in enumerate(SPOTS):
                if spot["kind"] != "lie" or not spot["item"].startswith("furn_bed_l1_"):
                    continue
                aim = u.Vector(*spot["aim"]["unreal"])
                for dx, dy in ((-140, 0), (0, -135), (0, 135), (-105, -70)):
                    above = aim + u.Vector(dx, dy, 0)
                    hit = u.SystemLibrary.line_trace_single(game, above, above - u.Vector(0, 0, 130),
                                                            u.TraceTypeQuery.ECC_VISIBILITY, False, [pawn], u.DrawDebugTrace.NONE, True)
                    if isinstance(hit, tuple):
                        hit = hit[-1] if hit[0] else None
                    hit = hit.to_tuple() if hit else None
                    if not hit or not hit[0] or not 310 <= hit[5].z <= 345:
                        continue
                    pawn.set_actor_location(hit[5] + u.Vector(0, 0, half + 3), False, True)
                    pawn.character_movement.stop_movement_immediately()
                    yield from wait(game, .15)
                    eye, _ = pawn.get_actor_eyes_view_point()
                    pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, aim))
                    yield from wait(game, .15)
                    if rest.call_method("PickSpot") == index and not pawn.character_movement.is_falling():
                        return index
            raise RuntimeError("no approach to the L1007 bed")

        # 1. in the room with today's set
        game, pc = yield from pawn_in()
        tasks = component(pc, "BPC_LundenTasks_C")
        if not tasks.call_method("Choose", (PICK,)):
            raise RuntimeError("Choose refused the day's set")
        yield from until(lambda: tasks.get_editor_property("Live"), "the game never joined the local room", 180)
        key = record(tasks)["key"]
        yield from until(lambda: f"shared\tch\thi\t{key}" in sent(tasks), "the game never said hi")
        publish("ready", record=record(tasks), sent=sent(tasks), day=str(tasks.call_method("Today")))

        # 2. a real rest in the bed
        yield from until(lambda: step() == "rest", "the web player never came", 120)
        pawn = pc.get_controlled_pawn()
        rest = component(pawn, "BPC_LundenRest_C")
        index = yield from approach_bed(game, pawn, pc, rest)
        yield from press_e(game, pc)
        yield from until(lambda: rest.get_editor_property("Spot") == index and rest.get_editor_property("Alpha") >= 1, "E did not lie down")
        yield from wait(game, .5)
        yield from press_e(game, pc)
        yield from until(lambda: rest.get_editor_property("Spot") == -1, "E did not get up")
        yield from until(lambda: any(s.endswith("\tmakeBed\trest") for s in sent(tasks)), "the rest was never told")
        publish("rest", record=record(tasks), sent=sent(tasks))

        # 3. the web player makes the bed
        yield from until(lambda: step() == "bed", "the web player never made the bed", 120)
        yield from until(lambda: record(tasks)["done"] == ["makeBed"], "the web player's bed never reached the game")
        r = record(tasks)
        if r["counts"].get("makeBed") != 1 or r["shared"] != ["makeBed.bed"] or r["points"].get("makeBed", 0) <= 0:
            raise RuntimeError(f"Bädda efter vilan was not paid once for our rest: {r}")
        publish("paid", record=r, sent=sent(tasks), helped=[str(x) for x in tasks.get_editor_property("HelpedBy")])

        # 4. a real E on the rumpled bed: makes it, pays and tells nothing
        told = len(sent(tasks))
        care = component(pawn, "BPC_LundenBedCare_C")
        made = care.get_editor_property("Made")
        yield from approach_bed(game, pawn, pc, rest)
        yield from press_e(game, pc)
        yield from until(lambda: care.get_editor_property("Made") == made + 1, "E did not make the bed", 10)
        yield from wait(game, 3)
        if record(tasks) != r or len(sent(tasks)) != told:
            raise RuntimeError(f"a repeated bed goal changed something: {record(tasks)} {sent(tasks)[told:]}")
        publish("dup", record=record(tasks), sent=sent(tasks))

        # 5. a restart of the game: hi and the rest again, the room's list changes nothing
        yield from until(lambda: step() == "restart", "no restart step", 120)
        levels.editor_request_end_play()
        yield from until(lambda: editor.get_game_world() is None, "PIE did not stop")
        levels.editor_request_begin_play()
        game, pc = yield from pawn_in(game)
        tasks = component(pc, "BPC_LundenTasks_C")
        yield from until(lambda: tasks.get_editor_property("Live"), "the game never joined the room again", 180)
        yield from until(lambda: any(s.endswith("\tmakeBed\trest") for s in sent(tasks)), "the rest was not re-sent")
        yield from until(lambda: tasks.get_editor_property("SeenRev") >= 2, "the room's list never came after the restart")
        yield from wait(game, 2)
        if record(tasks) != r:
            raise RuntimeError(f"the room's list after the restart changed the record: {record(tasks)}")
        publish("restarted", record=record(tasks), sent=sent(tasks), seen=int(tasks.get_editor_property("SeenRev")))
        yield from until(lambda: step() == "done", "no done step", 120)
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, editor)
