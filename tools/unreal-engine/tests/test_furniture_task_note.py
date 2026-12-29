"""#3415. Editor.Python.Lunden.test_furniture_task_note -WithRhi.

Aim and press E through the same screen point before/after hiding furniture
and after restarting PIE. Use a private profile for both visits.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

OUT = PROJECT / "Saved/FurnitureTaskNote3415"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
G = u.GameplayStatics
WINDOW = u.load_class(None, "/Game/Lunden/Tasks/WBP_LundenTasks.WBP_LundenTasks_C")
TRACE = u.TraceTypeQuery.ECC_VISIBILITY if hasattr(u.TraceTypeQuery, "ECC_VISIBILITY") else u.TraceTypeQuery.TRACE_TYPE_QUERY1
u.AutomationScheduler.set_latent_command_timeout(600)


def component(owner, kind):
    return next(c for c in owner.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == kind + "_C")


def get(obj, key):
    return obj.get_editor_property(key)


@u.AutomationScheduler.add_latent_command
def run():
    assert u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "result.json").unlink(missing_ok=True)
    deadline = time.monotonic() + 555
    result = {"engine": u.SystemLibrary.get_engine_version(), "shots": {}, "checks": []}
    saved = save_isolation.isolate()

    def frame():
        if time.monotonic() > deadline:
            raise RuntimeError("Task note timeout " + str(result))
        yield

    def wait(seconds):
        until = G.get_time_seconds(game) + seconds
        while G.get_time_seconds(game) < until:
            yield from frame()

    def check(label, passed, **data):
        result["checks"].append({"check": label, **data})
        u.log("LUNDEN_FURNITURE_TASK_NOTE_STEP " + json.dumps(result["checks"][-1]))
        assert passed, (label, data)

    def shot(name):
        if "-nullrhi" in u.SystemLibrary.get_command_line().lower():
            return
        path = OUT / (name + ".png")
        path.unlink(missing_ok=True)
        size = viewport_capture.request(game, path, pc)
        while not path.exists() or path.stat().st_size < 24:
            yield from frame()
        result["shots"][name] = viewport_capture.verify(path, size)
        u.log("LUNDEN_FURNITURE_TASK_NOTE_SHOT " + name)

    def actor(tag):
        item, = G.get_all_actors_with_tag(game, tag)
        return item

    def toggle(off):
        menu.call_method("Open", (False,))
        menu.call_method("ShowSettings")
        menu.call_method("ToggleFurniture")
        check("menu off=" + str(off), get(menu, "FurnitureOff") == off)
        menu.call_method("Close")
        assert not G.is_game_paused(game)

    def trace(start, end):
        hit = u.SystemLibrary.line_trace_single(game, start, end, TRACE, False, [pawn], u.DrawDebugTrace.NONE, True)
        if isinstance(hit, tuple):
            hit = hit[-1] if hit[0] else None
        fields = hit.to_tuple() if hit else None
        return fields if fields and fields[0] else None

    def aim(opened):
        point = note.get_actor_location()
        normal = note.get_actor_forward_vector() * (1 if opened else -1)
        spot = point + normal * 75
        floor = trace(spot, spot - u.Vector(0, 0, 260))
        assert floor
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        assert pawn.set_actor_location(floor[5] + u.Vector(0, 0, half + 3), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from wait(.4)
        eye = pc.player_camera_manager.get_camera_location()
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, point))
        yield from wait(.4)
        hit = trace(eye, eye + (point - eye) * 1.3)
        return hit[9] if hit else None

    def press():
        u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
        yield from frame()
        u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
        yield from wait(.7)

    def windows():
        return [w for w in u.ObjectIterator(WINDOW) if w.get_world() == game and w.is_in_viewport()]

    def probe(name, off):
        if not get(coffee, "CabinetOpen"):
            hit = yield from aim(False)
            check(name + " shut door", hit == grip, hit=hit.get_actor_label() if hit else None)
            yield from press()
        check(name + " open", get(coffee, "CabinetOpen") and not windows())
        hit = yield from aim(True)
        yield from shot(name)
        state = {k: [get(a, "hidden"), a.get_actor_enable_collision()] for k, a in pieces.items()}
        before = get(note, "Papers")
        yield from press()
        made = windows()
        papers = get(note, "Papers") - before
        read = len(made) == 1 and get(made[0], "FromNote")
        check(name + " E", (not made and hit != pick and papers == 0) if off else (read and hit == pick and papers == 1),
              state=state, hit=hit.get_actor_label() if hit else None, read=read, papers=papers,
              cabinetOpen=get(coffee, "CabinetOpen"))
        if off:
            check(name + " all parts disabled", all(flags == [True, False] for flags in state.values()))
            check(name + " E closes door", hit == grip and not get(coffee, "CabinetOpen"))
        else:
            check(name + " visible", not get(note, "hidden"))
            made[0].call_method("CloseTasks")
            yield from wait(.3)
        return state

    try:
        for replay in (False, True):
            u.log("LUNDEN_FURNITURE_TASK_NOTE_START replay=" + str(replay))
            LEVELS.editor_request_begin_play()
            while True:
                game = EDITOR.get_game_world()
                pawn = G.get_player_character(game, 0) if game else None
                if pawn and G.get_all_actors_with_tag(game, "task-note:note"):
                    break
                yield from frame()
            pc = pawn.get_controller()
            hand = component(pawn, "BPC_LundenHand")
            for _ in range(20):
                yield from frame()
            menu = component(pc, "BPC_LundenUI").get_editor_property("Menu")
            if get(menu, "IsOpen"):
                menu.call_method("Close")

            while not (get(menu, "FurnitureReady") and get(hand, "HomeReady")):
                yield from frame()
            yield from wait(.8)
            check("startup off=" + str(replay), get(menu, "FurnitureOff") == replay)
            coffee, grip = actor("lunden:coffee"), actor("coffee:cabinet")
            pieces = {key: actor("task-note:" + key) for key in ("note", "pick", "use")}
            note, pick = pieces["note"], pieces["pick"]
            if replay:
                yield from probe("restart", True)
                toggle(False)
                yield from wait(.8)
                restored = yield from probe("restored", False)
                check("all original flags restored", restored == initial)
            else:
                initial = yield from probe("visible", False)
                toggle(True)
                yield from wait(.8)
                yield from probe("off", True)
            LEVELS.editor_request_end_play()
            while EDITOR.get_game_world():
                yield from frame()
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, EDITOR)
    (OUT / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    u.log("LUNDEN_FURNITURE_TASK_NOTE_OK " + json.dumps(result["shots"]))
