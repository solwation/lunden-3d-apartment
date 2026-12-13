"""#2904: every mirror glass of L1007 shows the room when the player looks at it (one shared capture, BP_LundenMirror),
in the ordinary L_Lunden in PIE. Copy to unreal/Lunden/Content/Python/ and run with a GPU:

    run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_mirrors

For each glass: the eye 90 cm in front, the glass picked, wearing M_LundenMirror, the capture at the reflected eye, its
picture not black; looking away gives the glass its own material back. Row 0 is the hall mirror (#2948): `recent` (was the
glass drawn by the hidden game viewport), `mean` (the picture from ordinary play) and `forced` (after an explicit
CaptureScene) tell a capture that never ran from one that renders black. Pictures and result.json: Saved/Mirrors2904."""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path[:0] = [str(TOOLS / "tests"), str(TOOLS / "python")]
import mirror_glass  # noqa: E402
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
MIRROR = "/Game/Lunden/Avatar/Looks/BP_LundenMirror.BP_LundenMirror_C"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
OUT = PROJECT / "Saved/Mirrors2904"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
HALL = json.loads((TOOLS / "avatar-looks.json").read_text(encoding="utf-8"))["mirror"]
AWAY = 90.0  # cm


def wait_for(action, reason, timeout=60):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        outcome = action()
        if outcome:
            return outcome
        yield
    raise RuntimeError(reason)


def wait(game, seconds):
    until = u.GameplayStatics.get_time_seconds(game) + seconds
    yield from wait_for(lambda: u.GameplayStatics.get_time_seconds(game) >= until, "PIE stopped advancing")


def brightness(game, target):
    """Mean linear luminance on a 7 x 7 grid of the render target."""
    total = 0.0
    for i in range(7):
        for k in range(7):
            c = u.RenderingLibrary.read_render_target_raw_pixel(game, target, int(target.size_x * (i + .5) / 7), int(target.size_y * (k + .5) / 7))
            total += .2126 * c.r + .7152 * c.g + .0722 * c.b
    return total / 49


def base(material):
    return material.get_base_material().get_name() if material else None


@u.AutomationScheduler.add_latent_command
def mirrors():
    rows = [{"id": "hall", "centre": HALL["centre"], "facing": HALL["normal"]}] + mirror_glass.rows(PROJECT / "Import/l1007.glb", HALL["centre"])
    OUT.mkdir(parents=True, exist_ok=True)
    result, failures = {"engine": u.SystemLibrary.get_engine_version(), "mirrors": []}, []
    LEVELS.load_level(MAP)
    original = save_isolation.isolate()
    try:
        LEVELS.editor_request_begin_play()
        game = yield from wait_for(EDITOR.get_game_world, "No PIE world")
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(game, 0), "No player")
        controller = pawn.get_controller()
        mirror = yield from wait_for(lambda: next(iter(u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, MIRROR))), None),
                                     "The mirror did not stream")
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14, "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
        sky.call_method("UpdateSky")
        yield from wait(game, 2)
        pawn.character_movement.disable_movement()
        pawn.set_actor_enable_collision(False)
        camera = u.GameplayStatics.get_player_camera_manager(game, 0)
        prop = mirror.get_editor_property
        with viewport_capture.scripted_look(controller):
            for index, row in enumerate(rows):
                centre, normal = u.Vector(*row["centre"]), u.Vector(*row["facing"])
                look = u.MathLibrary.conv_vector_to_rotator(normal * -1)
                controller.set_control_rotation(look)
                for _ in range(2):  # the second time with the camera's real offset from the pawn
                    pawn.set_actor_location(pawn.get_actor_location() + (centre + normal * AWAY - camera.get_camera_location()), False, True)
                    yield from wait(game, .2)
                yield from wait(game, 1.2)
                glass, capture, eye = prop("ActiveGlass"), prop("Capture"), camera.get_camera_location()
                target = capture.get_editor_property("texture_target")
                reflected = eye - normal * (2 * (eye - centre).dot(normal))
                info = {"id": row["id"], "picked": prop("BestIndex"), "want": index, "material": base(glass.get_material(0)),
                        "eye": [round(v, 1) for v in (eye.x, eye.y, eye.z)], "recent": glass.was_recently_rendered(.25),
                        "missCm": round((capture.get_world_location() - reflected).length(), 2), "target": [target.size_x, target.size_y]}
                if RHI:
                    info["mean"] = round(brightness(game, target), 5)
                    path = OUT / f"{index}-{row['id']}.png"
                    path.unlink(missing_ok=True)
                    expected = viewport_capture.request(game, path, controller)
                    yield from wait_for(lambda: path.is_file() and path.stat().st_size > 32, f"No picture of {row['id']}")
                    viewport_capture.verify(path, expected)
                    capture.capture_scene()
                    yield
                    info["forced"] = round(brightness(game, target), 5)
                if index:
                    controller.set_control_rotation(u.MathLibrary.conv_vector_to_rotator(normal))
                    yield from wait(game, .3)
                    info["afterwards"] = base(glass.get_material(0))
                result["mirrors"].append(info)
                u.log("LUNDEN_MIRROR " + json.dumps(info))
                if info["picked"] != index or info["material"] != "M_LundenMirror" or info["missCm"] > 1:
                    failures.append(f"{row['id']}: not the mirror in use {info}")
                if RHI and info["mean"] <= .001:
                    failures.append(f"{row['id']}: black picture {info}")
                if index and info["afterwards"] == "M_LundenMirror":
                    failures.append(f"{row['id']}: kept the live picture when looking away")
    finally:
        LEVELS.editor_request_end_play()
        result["failures"] = failures
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        yield from save_isolation.restore_after_play(original, EDITOR)
    if failures:
        raise RuntimeError("; ".join(failures))
    u.log(f"LUNDEN_MIRRORS_OK {len(rows)} glasses")
