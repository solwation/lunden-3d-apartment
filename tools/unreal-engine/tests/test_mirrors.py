"""#2904: every mirror glass of L1007 (and #3110 of the visited flats L1004 and L1201) shows the room when the player looks at it (one shared capture, BP_LundenMirror),
in the ordinary L_Lunden in PIE. Copy to unreal/Lunden/Content/Python/ and run with a GPU:

    run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_mirrors

For each glass: the eye 90 cm in front, the glass picked, wearing M_LundenMirror, the capture at the reflected eye, its
picture as bright as the room; looking away gives the glass its own material back. Row 0 is the hall mirror (#2948).
#3111: SKOGSGRÄNSEN keeps its tint (M_LundenMirrorTint) and shows the picture through it (`Live` 1, 0 again afterwards);
its tint covers about half of the light (TINT_RATIO).
At the hall glass the target, shrunk to 64 px, must be refitted to the viewport (#3137). Brightness is read from the displayed pictures: `glass` is the middle of the glass, `room` the player's whole own view
from the same eye turned round (its middle alone is a black coat in the hall), the player's figure hidden from both.
Pictures (<row>.png, <row>-room.png) and result.json: Saved/Mirrors2904. With `-ExtraArgs -LundenMirrorFigure` the player's
figure stays in the pictures (for result images; the brightness ratio is then not judged)."""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path[:0] = [str(TOOLS / "tests"), str(TOOLS / "python")]
import mirror_glass  # noqa: E402
import png_crop  # noqa: E402
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
MIRROR = "/Game/Lunden/Avatar/Looks/BP_LundenMirror.BP_LundenMirror_C"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
FIGURE = "-lundenmirrorfigure" in u.SystemLibrary.get_command_line().lower()
OUT = PROJECT / "Saved/Mirrors2904"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
HALL = json.loads((TOOLS / "avatar-looks.json").read_text(encoding="utf-8"))["mirror"]
AWAY = 90.0  # cm
# glass / room, displayed luma. The glass copies the room's displayed colours, so about 1, but the two views are framed
# differently (the mirrored eye stands 1.8 m further back): *guess* of the room for that. The black mirrors of the first run
# (UE 5.9, Basic level, 14:00) had 0.00-0.002 in the glass, the one facing the window 0.14, and 0.48-0.75 in the whole views.
RATIO = (.6, 1.6)
# #3111: SKOGSGRÄNSEN's middle: (1 - alpha) of the overlaid picture plus the lit tint (alpha about .4 there): *guess*
TINT_RATIO = (.25, 1.6)


def wait_for(action, reason, timeout=240):  # (a first run compiles shaders while it plays)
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


def picture(game, controller, name):
    path = OUT / f"{name}.png"
    path.unlink(missing_ok=True)
    expected = viewport_capture.request(game, path, controller)
    yield from wait_for(lambda: path.is_file() and path.stat().st_size > 32, f"No picture {name}")
    viewport_capture.verify(path, expected)
    return path


def live(glass):
    """#3111: the tint's Live parameter (its dynamic instance; BP_LundenMirror Activate)."""
    material = glass.get_material(0)
    get = getattr(material, "get_scalar_parameter_value", None) or material.k2_get_scalar_parameter_value
    return get("Live")


def base(material):
    return material.get_base_material().get_name() if material else None


@u.AutomationScheduler.add_latent_command
def mirrors():
    rows = [{"id": "hall", "centre": HALL["centre"], "facing": HALL["normal"], "size": [HALL["width"], HALL["height"]], "tint": ""}] + mirror_glass.all_rows(PROJECT / "Import", HALL["centre"])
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
        figure = yield from wait_for(lambda: mirror.get_editor_property("Avatar"), "No player's figure")
        figure.set_actor_hidden_in_game(not FIGURE)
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
                # (#3110: a visited flat's glass is looked up once a second when the eye comes near; its zone may still stream)
                yield from wait_for(lambda: prop("BestIndex") == index or None, f"{row['id']} was not picked", 30)
                yield from wait(game, .3)
                glass, capture, eye = prop("ActiveGlass"), prop("Capture"), camera.get_camera_location()
                target = capture.get_editor_property("texture_target")
                if RHI and not index:  # #3137: a packaged game's BeginPlay sized the target from a 0 x 0 viewport (64 px)
                    u.RenderingLibrary.resize_render_target2d(target, 64, 64)
                    yield from wait(game, .5)
                    view = u.WidgetLayoutLibrary.get_viewport_size(game)
                    if target.size_x < view.x * .5 - 1 or target.size_y < view.y * .5 - 1:
                        failures.append(f"hall: the target stayed {target.size_x} x {target.size_y} px in a {view.x:.0f} x {view.y:.0f} viewport")
                reflected = eye - normal * (2 * (eye - centre).dot(normal))
                info = {"id": row["id"], "picked": prop("BestIndex"), "want": index, "material": base(glass.get_material(0)), "tint": row["tint"],
                        "eye": [round(v, 1) for v in (eye.x, eye.y, eye.z)], "recent": glass.was_recently_rendered(.25),
                        "missCm": round((capture.get_world_location() - reflected).length(), 2), "target": [target.size_x, target.size_y]}
                if row["tint"]:  # #3111: the tint component is the one in use, its MID showing the picture
                    info["live"] = live(glass)
                if RHI:
                    glass_png = yield from picture(game, controller, f"{index}-{row['id']}")
                controller.set_control_rotation(u.MathLibrary.conv_vector_to_rotator(normal))
                yield from wait(game, .5)
                if index:
                    info["afterwards"] = base(glass.get_material(0))
                if row["tint"]:
                    info["afterwardsLive"] = live(glass)
                if RHI:
                    room_png = yield from picture(game, controller, f"{index}-{row['id']}-room")
                    width, height = row["size"]
                    # px per cm on the glass: the player's 72 degrees vertically (#2620), the middle 60 % of the glass
                    scale = png_crop.rows(glass_png)[1] / 2 / math.tan(math.radians(36)) / AWAY * .3
                    half = (width * scale, min(height, 120) * scale)
                    info["glass"], info["room"] = (round(png_crop.mean(p, *h), 4) for p, h in ((glass_png, half), (room_png, (1e4, 1e4))))
                    info["ratio"] = round(info["glass"] / max(info["room"], 1e-3), 3)
                result["mirrors"].append(info)
                u.log("LUNDEN_MIRROR " + json.dumps(info))
                want_material, band = ("M_LundenMirrorTint", TINT_RATIO) if row["tint"] else ("M_LundenMirror", RATIO)
                if info["picked"] != index or info["material"] != want_material or info["missCm"] > 1 or (row["tint"] and info["live"] != 1):
                    failures.append(f"{row['id']}: not the mirror in use {info}")
                if RHI and not FIGURE and not band[0] <= info["ratio"] <= band[1]:
                    failures.append(f"{row['id']}: the glass is not as bright as the room {info}")
                if index and info["afterwards"] == "M_LundenMirror" or info.get("afterwardsLive", 0) != 0:
                    failures.append(f"{row['id']}: kept the live picture when looking away")
    finally:
        LEVELS.editor_request_end_play()
        result["failures"] = failures
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        yield from save_isolation.restore_after_play(original, EDITOR)
    if failures:
        raise RuntimeError("; ".join(failures))
    u.log(f"LUNDEN_MIRRORS_OK {len(rows)} glasses")
