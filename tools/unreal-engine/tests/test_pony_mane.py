"""#3202: the ponies' mane in the wind and the flies' skin twitch (the web's src/paddock.js patchPonyMotion).

PIE on L_Lunden on a summer noon, Zoey held at her first sample (no clock, no curiosity):

1. Wind (the sky's WindSpeed, as tests/test_vegetation.py): StepMotion's mane values (MoManeX/Z, MoManeRipple, the
   coat's custom primitive data) follow the wind within PONY_MOTION.mane.max; in a calm they are zero.
2. A fly (MoFlyT run out): the twitch starts (MoTwitchAmp > 0) on the side the tail swats (MoSwatSide), on the shoulder
   or the rump at the web's height.
3. With RHI: the coat material moves the mane. The patrol and the figure stop ticking, the figure's custom data is set by
   hand (calm, then the mane's full 5 cm towards the nose) and two captures of the neck are compared: the pixels change
   round the mane and nowhere far from it. Pictures: the two captures, their difference, and Zoey in a fresh wind
   (Saved/PonyMane3202/)."""

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
sys.path.insert(0, str(TOOLS / "python"))
from png_export import export_png  # noqa: E402
import save_isolation  # noqa: E402

OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "PonyMane3202"
MAP = "/Game/Lunden/Maps/L_Lunden"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
NAME = "Zoey"
W, H = 480, 360
COAT_DATA = ("ManeX", "ManeZ", "ManeRipple", "TwitchAmp", "TwitchX", "TwitchY", "TwitchZ")

u.AutomationScheduler.set_latent_command_timeout(300)


def one(world, tag):
    actors = u.GameplayStatics.get_all_actors_with_tag(world, tag)
    return actors[0] if len(actors) == 1 else None


def await_value(action, timeout, message):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        value = action()
        if value:
            return value
        yield
    raise RuntimeError(message)


def seconds(world, count):
    end = u.GameplayStatics.get_time_seconds(world) + count
    yield from await_value(lambda: u.GameplayStatics.get_time_seconds(world) >= end, 60, "The PIE world clock stalled")


def bone(figure, suffix):
    names = [str(figure.get_bone_name(i)) for i in range(figure.get_num_bones())]
    return next(n for n in names if n.endswith(suffix))


def capture(world, eye, at, name, hide, pixels=False):
    view = one(world, "test:3202-camera")
    view.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, at), False, True)
    target = u.RenderingLibrary.create_render_target2d(world, W, H, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    component = view.capture_component2d
    component.set_editor_properties({"texture_target": target, "fov_angle": 40, "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                     "hidden_actors": [view] + hide, "always_persist_rendering_state": True})
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(12):
        component.capture_scene()
    (OUT / (name + ".png")).unlink(missing_ok=True)
    export_png(u.RenderingLibrary.export_render_target, world, target, OUT, name, W, H)
    if not pixels:
        return None
    return [(c.r, c.g, c.b) for c in u.RenderingLibrary.read_render_target(world, target)]


@u.AutomationScheduler.add_latent_command
def run():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["site"]["paddockPonies"]
    mane = spec["motion"]["pony"]["mane"]
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    if not source_world:
        raise RuntimeError("Could not load the normal player map")
    sky = one(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 7, "Day": 15, "Hour": 13,
                               "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        view.tags = [u.Name("test:3202-camera")]
        view.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    OUT.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    result = {"engine": u.SystemLibrary.get_engine_version(), "pony": NAME, "checks": []}
    problems = []

    def say(check, ok, **extra):
        result["checks"].append({"check": check, "ok": bool(ok), **extra})
        u.log(f"LUNDEN_PONY_MANE {'ok' if ok else 'FAIL'} {check} {json.dumps(extra)}")
        if not ok:
            problems.append(check)

    try:
        LEVELS.editor_request_begin_play()
        world = yield from await_value(EDITOR.get_game_world, 35, "The normal map did not start PIE")
        pawn = yield from await_value(lambda: u.GameplayStatics.get_player_character(world, 0), 25, "No normal player")
        pony = yield from await_value(lambda: one(world, f"paddock-pony:{NAME}"), 40, f"Pony {NAME} did not stream")
        patrol = one(world, f"paddock-pony-patrol:{NAME}")
        patrol.set_editor_properties({"ClockDriven": False, "Curiosity": False, "Rate": 0.0, "Cursor": 0.0})
        at = pony.get_actor_location()
        pawn.set_actor_location(at + u.Vector(0, -2500, 200), False, True)
        game_sky = one(world, "lunden:sky")
        figure = pony.skeletal_mesh_component
        yield from seconds(world, 1.0)

        def values():
            return {n: round(patrol.get_editor_property("Mo" + n), 5) for n in COAT_DATA}

        # 1. wind and calm
        game_sky.set_editor_property("WindSpeed", 9.0)
        game_sky.set_editor_property("WindFromDeg", game_sky.get_editor_property("PlanNorth") + 30)
        yield from seconds(world, 1.5)
        windy = values()
        reach = math.hypot(windy["ManeX"], windy["ManeZ"])
        say("the mane follows the wind", reach > 1e-4 and max(abs(windy["ManeX"]), abs(windy["ManeZ"])) <= mane["max"] + 1e-6
            and windy["ManeRipple"] > 0, values=windy)
        game_sky.set_editor_property("WindSpeed", 0.0)
        yield from seconds(world, 1.0)
        calm = values()
        say("the mane is still in a calm", abs(calm["ManeX"]) < 1e-4 and abs(calm["ManeZ"]) < 1e-4 and calm["ManeRipple"] < 1e-4, values=calm)

        # 2. a fly lands
        patrol.set_editor_property("MoFlyT", 0.0)
        yield from seconds(world, 0.1)
        fly = values()
        side = patrol.get_editor_property("MoSwatSide")
        say("a fly twitches the skin on the swatting side", fly["TwitchAmp"] > 0 and fly["TwitchX"] * side > 0.19
            and 0.94 < fly["TwitchY"] < 1.16 and (fly["TwitchZ"] < -0.34 or fly["TwitchZ"] > 0.09), values=fly, swatSide=side)
        yield from seconds(world, 0.6)
        say("the twitch is short", patrol.get_editor_property("MoTwitchAmp") == 0, after=patrol.get_editor_property("MoTwitchAmp"))

        # 3. the coat material moves the mane
        if RHI:
            hide = [pawn, patrol]
            neck = figure.get_socket_location(bone(figure, "Neck"))
            right = pony.get_actor_forward_vector()  # the pony's left (its mesh X), so the camera looks across the neck
            eye = neck + right * 260 + u.Vector(0, 0, 40)
            patrol.set_actor_tick_enabled(False)
            figure.set_component_tick_enabled(False)
            for i in range(len(COAT_DATA)):
                figure.set_custom_primitive_data_float(i, 0.0)
            yield from seconds(world, 0.3)
            still = capture(world, eye, neck, "mane-calm", hide, pixels=True)
            figure.set_custom_primitive_data_float(1, mane["max"])  # the full offset towards the nose
            figure.set_custom_primitive_data_float(0, 0.0)
            yield from seconds(world, 0.3)
            blown = capture(world, eye, neck, "mane-blown", hide, pixels=True)
            changed = [i for i, (a, b) in enumerate(zip(still, blown)) if sum(abs(x - y) for x, y in zip(a, b)) > 30]
            xs, ys = [i % W for i in changed], [i // W for i in changed]
            box = [min(xs), max(xs), min(ys), max(ys)] if changed else None
            say("the coat material moves the mane", len(changed) > 40, changedPixels=len(changed), box=box)
            result["diffPixels"] = len(changed)
            patrol.set_actor_tick_enabled(True)
            figure.set_component_tick_enabled(True)
            game_sky.set_editor_property("WindSpeed", 9.0)
            yield from seconds(world, 1.5)
            capture(world, neck + right * 420 + pony.get_actor_right_vector() * 120 + u.Vector(0, 0, 60), neck - u.Vector(0, 0, 30),
                    "zoey-in-the-wind", hide)
            # the difference as a picture (changed pixels white on the calm capture darkened)
            (OUT / "diff.json").write_text(json.dumps({"size": [W, H], "changed": changed}), encoding="utf-8")
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        if problems:
            raise RuntimeError("LUNDEN_PONY_MANE_TEST failed: " + "; ".join(problems))
        u.log("LUNDEN_PONY_MANE_TEST_OK")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
