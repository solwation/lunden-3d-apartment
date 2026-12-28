"""#3074: a drawing taped on the fridge or freezer keeps clear of the issue post-its and the changelog note (-WithRhi).

src/posters.js spot() refuses a sheet whose rectangle would overlap the changelog note (overNote, half 0.1 x 0.13 m) or a
`reserved` area (the post-its' plane, #340), within 8 cm of its depth. In PIE on L_Lunden with a private
-LundenTodoBridge= directory (run-tests.ps1 -ExtraArgs) holding a 12-note table written here:

1. the post-its are up: with a sheet in the hand, a spot on the fridge door just under the notes is refused
   (OverNote) and one further down is taken; photos of the preview at both;
2. a spot on the freezer door just under the changelog note is refused, as on the web;
3. the table gone (no notes, as the web with an empty list): the spot under the notes' place is taken again.
Writes Saved/DrawingNotes3074/result.json and the photos; logs LUNDEN_DRAWING_NOTES_PIE_OK.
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

MAP = "/Game/Lunden/Maps/L_Lunden"
VIEWER = "/Game/Lunden/Drawings/BPC_LundenDrawings.BPC_LundenDrawings_C"
RESULTS = PROJECT / "Saved/DrawingNotes3074"
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
STAND = u.Vector(150, 200, 325 + 100)  # Sovrum 3, south of the desk (test_drawings.py)
DESK = u.Vector(193.0, 85.5, 401.2)  # drawing_hand.DESK
HALF_SHEET_H = 29.7 / 2
NOTES_HALF_H = 50 * (4 * 0.076 + 3 * 0.012 + 2 * 0.008)  # TODO_NOTES' full block (drawing_hand.RESERVED)
u.AutomationScheduler.set_latent_command_timeout(400)


def table(count=12):
    """A todo.csv as TodoBridge.Table writes it (the keys the door reads), `count` plain notes."""
    def row(key, value):
        return '"' + key + '","' + str(value).replace('"', '""') + '"\n'
    text = "Key,SourceString\n" + row("Source", "Publicerade ärenden") + row("Count", count) + row("Total", count)
    for i in range(count):
        r, c = divmod(i, 3)
        for key, value in (("X", 0.008 + c * 0.088 + 0.038), ("Y", 0.008 + r * 0.088 + 0.038), ("N", 3000 + i),
                           ("Text", f"Lapp {i + 1}"), ("Size", 0), ("Kind", ""), ("Progress", 0), ("Color", i % 4),
                           ("Row", r), ("Col", c), ("Dx", 0), ("Dy", 0), ("Tilt", 0),
                           ("Url", f"https://github.com/solwation/lunden-3d-apartment/issues/{3000 + i}")):
            text += row(f"{key}{i}", value)
    return text + row("Stamp", f"test3074-{count}")


@u.AutomationScheduler.add_latent_command
def drawing_notes():
    path = u.SystemLibrary.parse_param_value(u.SystemLibrary.get_command_line(), "-LundenTodoBridge=")
    if not path:
        raise RuntimeError("The test needs a dedicated -LundenTodoBridge directory (run-tests.ps1 -ExtraArgs)")
    for encoded, decoded in (("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")):
        path = path.replace(encoded, decoded)
    bridge = Path(path)
    bridge.mkdir(parents=True, exist_ok=True)
    current = bridge / "todo.csv"
    current.write_text(table(), encoding="utf-8")
    assert "-nullrhi" not in u.SystemLibrary.get_command_line().lower(), "Run with -WithRhi"
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("The normal composed world is required")
    RESULTS.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    deadline = time.monotonic() + 380
    report = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": [], "shots": []}
    viewer_cls = u.load_class(None, VIEWER)
    state = {}

    def wait(reason):
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out while {reason}: {report}")
        yield

    def frames(count):
        for _ in range(count):
            yield from wait("letting the game run")

    def check(label, ok, **details):
        report["checks"].append({"check": label, "ok": bool(ok), **details})
        u.log(f"LUNDEN_DRAWING_NOTES_CHECK {label}: {bool(ok)} {json.dumps(details, ensure_ascii=False, default=str)[:700]}")
        if not ok:
            raise RuntimeError(f"{label}: {details}")

    def until(condition, reason, limit=10.0):
        end = time.monotonic() + limit
        while not condition():
            if time.monotonic() > end:
                raise RuntimeError(f"{reason}: {report}")
            yield from wait(reason)

    def result(answer):
        return bool(answer[0] if isinstance(answer, tuple) else answer)

    def aim_from(stand, target):
        pawn, pc = state["pawn"], state["pc"]
        pawn.set_actor_location(stand, False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(6)
        eye = pc.player_camera_manager.get_camera_location()
        look = u.MathLibrary.find_look_at_rotation(eye, target)
        pc.set_control_rotation(u.Rotator(roll=0, pitch=look.pitch, yaw=look.yaw))
        yield from frames(6)

    def spot_at(name, target):
        """Stand 90 cm in front of `target` on the door (the doors face -y) and ask FindSpot and OverNote."""
        height = state["pawn"].capsule_component.get_scaled_capsule_half_height()
        yield from aim_from(u.Vector(target.x, target.y - 90, height + 5), target)
        viewer = state["viewer"]
        valid = result(viewer.call_method("FindSpot"))
        over = result(viewer.call_method("OverNote"))
        hit = viewer.get_editor_property("HitActor")
        out = {"valid": valid, "over": over, "surface": viewer.get_editor_property("Surface"),
               "hit": hit.get_actor_label() if hit else None, "spot": str(viewer.get_editor_property("Spot")),
               "target": str(target)}
        report.setdefault("spots", {})[name] = out
        return out

    def photo(name):
        output = RESULTS / (name + ".png")
        output.unlink(missing_ok=True)
        yield from frames(20)  # the preview follows the aim every tick
        u.SystemLibrary.execute_console_command(state["game"], f'HighResShot 1280x720 filename="{output.as_posix()}"', state["pc"])
        for _ in range(240):
            if output.is_file() and output.stat().st_size > 1000:
                break
            yield from wait("taking a photo")
        yield from frames(10)
        report["shots"].append(name)

    try:
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            picks = u.GameplayStatics.get_all_actors_with_tag(game, "todo-notes:pick") if pawn else []
            notes = u.GameplayStatics.get_all_actors_with_tag(game, "changelog-note:paper") if pawn else []
            if pawn and len(picks) == 1 and len(notes) == 1:
                break
            yield from wait("starting L1007 with its fridge notes")
        pc = pawn.get_controller()
        state.update(game=game, pawn=pawn, pc=pc, pick=picks[0], note=notes[0], viewer=pc.get_component_by_class(viewer_cls))
        if not state["viewer"]:
            raise RuntimeError("The player controller has no BPC_LundenDrawings")
        sky = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        if sky:
            sky[0].set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Hour": 13.0, "Rain": 0.0, "Snow": 0.0})
            sky[0].call_method("UpdateSky")
        yield from until(lambda: state["pick"].get_actor_enable_collision(), "the post-its going up (pick box on)")
        viewer = state["viewer"]
        with viewport_capture.scripted_look(pc):
            # a sheet in the hand (the desk's drawing mode, T), as test_drawings.py take_sheet
            for attempt in range(10):  # (the desk sheet comes a moment after BeginPlay)
                yield from aim_from(STAND, DESK)
                if result(viewer.call_method("TryUse")) and viewer.get_editor_property("Drawing"):
                    break
                hit = viewer.get_editor_property("HitActor")
                report.setdefault("deskTries", []).append({"eye": str(pc.player_camera_manager.get_camera_location()),
                                                           "hit": hit.get_actor_label() if hit else None,
                                                           "distance": viewer.get_editor_property("HitDistance"),
                                                           "deskSheet": bool(viewer.get_editor_property("DeskSheet"))})
                yield from frames(30)
            else:
                raise RuntimeError(f"E at the desk did not start the drawing mode: {report.get('deskTries')}")
            yield from frames(3)
            viewer.call_method("Stroke", (u.Vector2D(200, 300), u.Vector2D(600, 300)))
            viewer.call_method("TakeDrawing")
            yield from frames(4)
            check("a sheet in the hand", viewer.get_editor_property("Holding"))
            centre = state["pick"].get_actor_location()  # the post-its' block centre (on the closed fridge door)
            near = centre - u.Vector(0, 0, NOTES_HALF_H + 10)  # the sheet's top would reach 5 cm over the block
            far = centre - u.Vector(0, 0, NOTES_HALF_H + HALF_SHEET_H + 6)  # clear by 6 cm
            s = yield from spot_at("fridgeNear", near)
            check("under the post-its: refused (overNote)", not s["valid"] and s["over"] and s["surface"] == "fridge", **s)
            yield from photo("fridge-near-notes")
            s = yield from spot_at("fridgeFar", far)
            check("further down the fridge door: taken", s["valid"] and not s["over"] and s["surface"] == "fridge", **s)
            yield from photo("fridge-below-notes")
            paper = state["note"].get_actor_location()
            s = yield from spot_at("freezerNear", paper - u.Vector(0, 0, 13 + 10))
            check("under the changelog note: refused (overNote)", not s["valid"] and s["over"], **s)
            yield from photo("freezer-near-note")
            # 3. no table: no post-its, nothing reserved (the web with an empty list has no todo area)
            current.unlink()
            yield from until(lambda: not state["pick"].get_actor_enable_collision(), "the post-its coming down", 8.0)
            s = yield from spot_at("fridgeNearWithoutNotes", near)
            check("no post-its: the same spot is taken", s["valid"] and not s["over"], **s)
        report["ok"] = True
        u.log("LUNDEN_DRAWING_NOTES_PIE_OK " + json.dumps(report, ensure_ascii=False, default=str)[:3000])
    finally:
        (RESULTS / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        current.unlink(missing_ok=True)
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, EDITOR)
