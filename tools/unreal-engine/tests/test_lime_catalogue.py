"""#3356: Klossar is Lime's only game. Old scores survive a round and a new PIE session."""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/LimeCatalogue2694"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(420)


@u.AutomationScheduler.add_latent_command
def lime_catalogue():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["clubhouseBlocks"]
    if not u.EditorLoadingAndSavingUtils.load_map(WORLD):
        raise RuntimeError("The composed map is required")
    saves = save_isolation.isolate()
    deadline = time.monotonic() + 380
    results = {"engine": u.SystemLibrary.get_engine_version(), "checks": [], "shots": {}}
    RESULTS.mkdir(parents=True, exist_ok=True)
    state = {}

    def check(name, passed, **details):
        results["checks"].append({"name": name, "pass": bool(passed), **details})
        if not passed:
            raise RuntimeError(f"{name}: {details}")

    def wait(reason):
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out while {reason}: {results['checks'][-3:]}")
        yield

    def frames(seconds, minimum=0):
        end = u.GameplayStatics.get_time_seconds(state["game"]) + seconds
        while minimum > 0 or u.GameplayStatics.get_time_seconds(state["game"]) < end:
            minimum -= 1
            yield from wait("waiting for game frames")

    def get(name):
        return state["receiver"].get_editor_property(name)

    def until(test, message, seconds=3.0):
        end = u.GameplayStatics.get_time_seconds(state["game"]) + seconds
        while not test():
            if u.GameplayStatics.get_time_seconds(state["game"]) > end:
                raise RuntimeError(message + f": session={get('Session')} running={get('Running')} score={get('Score')} rounds={list(zip(get('RoundBoards'), get('RoundScores')))}")
            yield from wait(message)

    def frames_seen(seconds, minimum, seen):
        end = u.GameplayStatics.get_time_seconds(state["game"]) + seconds
        while minimum > 0 or u.GameplayStatics.get_time_seconds(state["game"]) < end:
            minimum -= 1
            seen.append((round(u.GameplayStatics.get_time_seconds(state["game"]), 3), get("Session"), round(get("NextUseAt"), 3)))
            yield from wait("waiting for game frames")

    def key(name, seconds=.08):
        seen = state["seen"] = []
        u.SystemLibrary.execute_console_command(state["game"], f"Input.+key {name} 1", state["player"])
        try:
            # (E as test_clubhouse_blocks presses it: one short pulse; the ordinary controller repeats a held E, and at a
            # loaded editor's few frames a second also reached Lime after its .18 s guard)
            yield from frames_seen(seconds, 0 if name == "E" else 4, seen)
        finally:
            u.SystemLibrary.execute_console_command(state["game"], f"Input.-key {name}", state["player"])
        yield from frames_seen(.12, 2, seen)

    def photo(name):
        if not RHI:
            return
        yield from frames(.5)
        target = RESULTS / (name + ".png")
        target.unlink(missing_ok=True)
        requested = viewport_capture.request(state["game"], target, state["player"], (1280, 720))
        while not target.is_file() or target.stat().st_size < 24:
            yield from wait(f"capturing {name}")
        results["shots"][name] = viewport_capture.verify(target, requested)
        # (the monitor's own canvas too, to read it at full size)
        u.RenderingLibrary.export_render_target(state["game"], get("RenderTarget"), str(RESULTS), name + "-screen")
        yield from frames(.2)

    def start_play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            found = u.GameplayStatics.get_all_actors_with_tag(game, "clubhouse-blocks:receiver") if game else []
            if pawn and len(found) == 1:
                break
            yield from wait("starting normal PIE")
        state.update(game=game, pawn=pawn, player=pawn.get_controller(), receiver=found[0])
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        expected = u.Vector(*spec["screen"]["approach"])
        if not pawn.set_actor_location(expected + u.Vector(45, 0, half + 20), False, True):
            raise RuntimeError("Could not stand in front of Lime")
        yield from frames(.7)
        centre = u.Vector(*spec["screen"]["centre"])
        camera = state["player"].player_camera_manager
        state["player"].set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), centre))
        yield from frames(.2)

    def open_lime(active, message):
        centre = u.Vector(*spec["screen"]["centre"])
        camera = state["player"].player_camera_manager
        state["player"].set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), centre))
        yield from frames(.3)
        eye = camera.get_camera_location()
        end = eye + u.MathLibrary.get_forward_vector(camera.get_camera_rotation()) * 220
        hit = u.SystemLibrary.line_trace_single(state["game"], eye, end, u.TraceTypeQuery.ECC_VISIBILITY, False, [state["pawn"]],
                                               u.DrawDebugTrace.NONE, True)
        fields = (hit[-1] if isinstance(hit, tuple) and hit[0] else hit if not isinstance(hit, tuple) else None)
        fields = fields.to_tuple() if fields else None
        seen = fields[9].get_actor_label() if fields and fields[0] and fields[9] else None
        def opened():
            for a in u.GameplayStatics.get_all_actors_with_tag(state["game"], "clubhouse-blocks:2353"):
                try:
                    return a.get_editor_property("TargetOpen")
                except Exception:
                    continue
        before = opened()
        yield from key("E")
        results.setdefault("aimedAt", []).append({"seen": seen, "doorBefore": before, "doorAfter": opened(),
                                                  "nextUseAt": get("NextUseAt"), "now": u.GameplayStatics.get_time_seconds(state["game"]),
                                                  "session": get("Session"), "ignored": state["player"].is_move_input_ignored(),
                                                  "frames": state["seen"]})
        yield from until(lambda: get("Session") == active, message)

    try:
        yield from start_play()
        yield from open_lime(True, "E did not open Lime")
        yield from photo("unreal-klossar-start")
        # A profile with a historical row. The next normal save must preserve it.
        receiver = state["receiver"]
        receiver.set_editor_properties({"RoundBoards": ["meteoriter"], "RoundScores": [901]})
        receiver.call_method("SubmitRound", ("meteoriter", 902))
        check("no new obsolete round", list(get("RoundScores")) == [901] and not get("RoundsSaved"))
        yield from key("SpaceBar")
        yield from until(lambda: get("Running"), "Space must start Klossar")
        yield from key("Three")
        check("former game key leaves Klossar running", get("Running") and not get("RoundsSaved"))
        yield from key("SpaceBar")
        yield from until(lambda: get("Score") > 0, "hard drop must score")
        yield from photo("unreal-klossar-playing")
        score = get("Score")
        yield from open_lime(False, "E did not leave Lime")
        results["kept"] = list(zip(get("RoundBoards"), get("RoundScores")))
        check("only Klossar updated", results["kept"] == [("meteoriter", 901), ("klossar", score)] and get("RoundsSaved") == 1,
              rounds=results["kept"])
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait("ending PIE")
        yield from start_play()
        check("a new play session starts without rounds", not list(get("RoundBoards")))
        yield from open_lime(True, "E did not open Lime again")
        yield from until(lambda: list(zip(get("RoundBoards"), get("RoundScores"))) == results["kept"], "the profile's rounds were not read back")
        yield from photo("unreal-klossar-reopened")
        check("reopened: the same rounds", list(zip(get("RoundBoards"), get("RoundScores"))) == results["kept"], rounds=results["kept"])
        yield from open_lime(False, "E did not leave Lime at the end")
        u.log("LUNDEN_LIME_CATALOGUE_OK")
    finally:
        (RESULTS / "result.json").write_text(json.dumps(results, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saves, editor)
