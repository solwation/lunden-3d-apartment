"""#3050: the report's screenshot against the picture on the screen, in daylight (WBP_LundenReport's DrawShot).

In L_Lunden PIE at 14:00 on 15 June, from START in two directions, the panel takes its own picture (DrawShot and WriteShot, the JPEG the
launcher sends) while the menu is open, and the game view is redrawn at the same size without the menu (HighResShot). Both are drawn into one small target and compared: the mean of each channel, and of every block of a grid, so a capture without the post-process
light (black shadows) or with another exposure fails. No launcher, sign-in or network is used.

    copy tools\\unreal-engine\\tests\\test_report_shot.py unreal\\Lunden\\Content\\Python\\   (untracked copy, delete afterwards)
    run-tests.ps1 -Filter Editor.Python.Lunden.test_report_shot -WithRhi
Pictures and numbers: Saved/ReportShot/. Logs LUNDEN_REPORT_SHOT_OK.
"""
import json
from pathlib import Path
import shutil
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

WORLD = "/Game/Lunden/Maps/L_Lunden"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
MENU = "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C"
REPORT = "/Game/Lunden/UI/Report/WBP_LundenReport.WBP_LundenReport_C"
OUT = PROJECT / "Saved/ReportShot"
SMALL, GRID = (160, 90), (8, 5)
MEAN_LIMIT = 8.0  # 0-255, the whole picture's mean per channel (a *guess* above the JPEG's and the grass's own noise)
BLOCK_LIMIT = 24.0  # 0-255, the worst block's mean luminance (a *guess*; leaves and people move between the pictures)
R = u.RenderingLibrary


def wait_for(predicate, seconds, description):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        value = predicate()
        if value:
            return value
        yield
    raise RuntimeError("Timed out waiting for " + description)


def pixels(world, file):
    """The picture file, drawn into SMALL, as rows of (r, g, b)."""
    texture = R.import_file_as_texture2d(world, str(file))
    assert texture, f"Could not read {file}"
    target = R.create_render_target2d(world, *SMALL, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    canvas, _, context = R.begin_draw_canvas_to_render_target(world, target)
    canvas.draw_texture(texture, u.Vector2D(0, 0), u.Vector2D(*SMALL), u.Vector2D(0, 0), u.Vector2D(1, 1),
                        u.LinearColor(1, 1, 1, 1), u.BlendMode.BLEND_OPAQUE, 0, u.Vector2D(0, 0))
    R.end_draw_canvas_to_render_target(world, context)
    read = R.read_render_target(world, target)
    R.release_render_target2d(target)
    assert read and len(read) == SMALL[0] * SMALL[1], f"{len(read or [])} pixels"
    return [(c.r, c.g, c.b) for c in read]


def compare(a, b):
    n = len(a)
    means = [[sum(p[k] for p in image) / n for k in range(3)] for image in (a, b)]
    luminance = lambda p: 0.2126 * p[0] + 0.7152 * p[1] + 0.0722 * p[2]  # noqa: E731
    blocks = {}
    for i in range(n):
        x, y = i % SMALL[0], i // SMALL[0]
        blocks.setdefault((x * GRID[0] // SMALL[0], y * GRID[1] // SMALL[1]), []).append(luminance(a[i]) - luminance(b[i]))
    worst = max((abs(sum(v) / len(v)), k) for k, v in blocks.items())
    return {"screenMean": means[1], "reportMean": means[0], "worstBlock": worst[0], "worstAt": list(worst[1]),
            "meanDifference": max(abs(x - y) for x, y in zip(*means))}


u.AutomationScheduler.set_latent_command_timeout(420)


@u.AutomationScheduler.add_latent_command
def run():
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    authored = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    assert authored, "The composed world is required."
    sky, = u.GameplayStatics.get_all_actors_of_class(authored, u.load_class(None, SKY))
    sky.set_editor_properties({"UseClock": False, "Hour": 14.0, "Month": 6, "Day": 15, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    shutil.rmtree(OUT, ignore_errors=True)
    bridge = OUT / "bridge"
    bridge.mkdir(parents=True)
    isolated = save_isolation.isolate()
    result = {}
    try:
        levels.editor_request_begin_play()
        world = yield from wait_for(editor.get_game_world, 35, "the PIE world")
        pc = yield from wait_for(lambda: u.GameplayStatics.get_player_controller(world, 0), 15, "the player")
        ui = pc.get_component_by_class(u.load_class(None, MENU))
        menu = yield from wait_for(lambda: ui.get_editor_property("Menu"), 10, "the menu")
        start = pc.get_control_rotation().yaw
        for name, turn in (("start", 0), ("behind", 180)):
            if menu.get_editor_property("IsOpen"):
                menu.call_method("Close")
            pc.set_control_rotation(u.Rotator(yaw=start + turn))
            for _ in range(120):
                yield  # (the view streams in and settles)
            # a player's window is at least the report's size, the PIE one is smaller: draw the view at that size once, so that
            # Nanite has streamed its pages before the single capture (#3372)
            warm = OUT / f"{name}-warm.png"
            u.SystemLibrary.execute_console_command(world, f'HighResShot 1280x720 filename="{warm.as_posix()}"', pc)
            yield from wait_for(lambda: warm.exists() and warm.stat().st_size, 20, "the warmed view")
            for _ in range(60):
                yield
            menu.call_method("Open", (False,))
            menu.get_editor_property("ExtReport").get_editor_property("on_clicked").broadcast()
            panel, = [w for w in u.ObjectIterator(u.load_class(None, REPORT)) if w.get_world() == world and w.is_in_viewport()]
            panel.set_editor_property("BridgePath", str(bridge))
            for _ in range(5):
                yield
            file = bridge / f"report-image-{name}.jpg"
            assert panel.call_method("DrawShot"), "DrawShot drew no picture"
            panel.call_method("WriteShot", (name,))
            yield from wait_for(lambda: file.exists() and file.stat().st_size, 10, "the report's picture")
            taken = OUT / f"{name}-screen.png"
            u.SystemLibrary.execute_console_command(world, f'HighResShot 1280x720 filename="{taken.as_posix()}"', pc)
            yield from wait_for(lambda: taken.exists() and taken.stat().st_size, 20, "the screen's picture")
            for _ in range(5):
                yield
            shutil.copyfile(file, OUT / f"{name}-report.jpg")
            result[name] = {**compare(pixels(world, file), pixels(world, taken)), "bytes": file.stat().st_size}
            u.log(f"LUNDEN_REPORT_SHOT {name} {json.dumps(result[name])}")
            panel.get_editor_property("LoginClose").get_editor_property("on_clicked").broadcast()
            yield
        (OUT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        for name, r in result.items():
            assert r["meanDifference"] <= MEAN_LIMIT and r["worstBlock"] <= BLOCK_LIMIT, f"{name}: {r}"
            assert r["bytes"] <= 200 * 1024, f"{name}: {r['bytes']} bytes is over the receiver's 200 KiB"
        u.log("LUNDEN_REPORT_SHOT_OK")
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated, editor)
