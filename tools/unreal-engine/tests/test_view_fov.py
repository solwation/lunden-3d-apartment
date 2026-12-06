"""#2620: the player's view has the web's vertical field of view (src/config.js PLAYER.fov, camera.fov 72) at the
viewport's own aspect ratio, as three.js's PerspectiveCamera does.

Plays L_Lunden in Play In Editor and projects points at known angles from the player's camera to the screen: a point
half-way up the web's vertical half angle lands a quarter of the viewport height from the top, and a point half-way
out to the horizontal half angle that 72 degrees vertical gives at this viewport's width/height lands a quarter of the
width from the right edge. Needs a viewport (run-tests.ps1 -WithRhi). Run: copy this file to
unreal/Lunden/Content/Python/ (untracked) and
    run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_view_fov
Writes Saved/ViewFov2620/result.json; logs LUNDEN_VIEW_FOV_OK.
"""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402  #2311: start without the player's save file
import player_view  # noqa: E402  #2620: the player camera's FOV and aspect ratio

MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/ViewFov2620"
OUT.mkdir(parents=True, exist_ok=True)
WANT = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["spawn"]["player"]["fov"]
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map(MAP)
if not world:
    raise RuntimeError("Compose L_Lunden first")
world.get_world_settings().set_editor_property(
    "default_game_mode", u.load_class(None, "/Game/Lunden/Player/BP_LundenGameMode.BP_LundenGameMode_C"))
saved_slot = save_isolation.isolate()
levels.editor_request_begin_play()


@u.AutomationScheduler.add_latent_command
def run():
    result = {"engine": u.SystemLibrary.get_engine_version(), "wantVerticalFov": WANT}
    try:
        deadline = time.monotonic() + 240
        pawn = None
        while not pawn:
            if time.monotonic() > deadline:
                raise RuntimeError("PIE did not possess a pawn")
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            yield
        pc = pawn.get_controller()
        pc.set_control_rotation(u.Rotator(roll=0, pitch=0, yaw=30))
        for _ in range(30):
            yield
        camera = u.GameplayStatics.get_player_camera_manager(game, 0)
        width, height = pc.get_viewport_size()
        if width < 16 or height < 16:
            raise RuntimeError(f"No viewport ({width}x{height}): run with -WithRhi")
        eye, rot = camera.get_camera_location(), camera.get_camera_rotation()
        forward, right, up = (u.MathLibrary.get_forward_vector(rot), u.MathLibrary.get_right_vector(rot),
                              u.MathLibrary.get_up_vector(rot))
        tan_v = math.tan(math.radians(WANT) / 2)
        tan_h = tan_v * width / height
        distance = 1000.0
        probes = {"up": (0.0, 0.5 * tan_v, (width / 2, height / 4)), "right": (0.5 * tan_h, 0.0, (3 * width / 4, height / 2)),
                  "corner": (tan_h * 0.9, -tan_v * 0.9, (width * 0.95, height * 0.95))}
        result.update(viewport=[width, height], cameraFov=camera.get_fov_angle(),
                      horizontalFov=math.degrees(2 * math.atan(tan_h)), probes={})
        problems = []
        for name, (x, y, want) in probes.items():
            point = eye + forward * distance + right * (distance * x) + up * (distance * y)
            screen = u.GameplayStatics.project_world_to_screen(pc, point, False)
            if isinstance(screen, tuple):  # (ok, position) or position alone, depending on the binding
                screen = screen[-1] if screen[0] else None
            ok = screen is not None
            if not ok:
                problems.append(f"{name}: not on screen")
                continue
            got = [round(screen.x, 2), round(screen.y, 2)]
            result["probes"][name] = {"got": got, "want": [round(v, 2) for v in want]}
            if not ok or max(abs(got[0] - want[0]), abs(got[1] - want[1])) > 1.5:
                problems.append(f"{name}: screen {got}, want {want}")
        got_vertical = math.degrees(2 * math.atan(player_view.vertical_tan(camera)))
        result["verticalFov"] = got_vertical
        if abs(got_vertical - WANT) > 1e-3:
            problems.append(f"camera vertical FOV {got_vertical} != {WANT}")
        result["problems"] = problems
        if problems:
            raise RuntimeError("; ".join(problems))
        u.log("LUNDEN_VIEW_FOV " + json.dumps(result))
        u.log("LUNDEN_VIEW_FOV_OK")
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
