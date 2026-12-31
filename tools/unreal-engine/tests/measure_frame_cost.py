"""#3317/#3318: frame cost of the mirror, the post-process passes, light functions, clouds, actor ticks and the player's
own mirror figure, measured A/B in Play In Editor with the CSV profiler. Copy to unreal/Lunden/Content/Python/test_measure_frame_cost.py and run
with a GPU, off screen and unthrottled:

    run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_measure_frame_cost \\
        -ExtraArgs '-ini:EditorPerProjectUserSettings:[/Script/UnrealEd.EditorPerformanceSettings]:bThrottleCPUWhenNotForeground=False'

Hög (overall scalability 3), the sky's clock stopped (14:00 clear, or 20:00 for the lamps), the player still and the eye
at fixed views (tools-side web views of Tests/views.json, and 1 m in front of the hall mirror). Each variant records
FRAMES frames with `csvprofile` (r.GPUCsvStatsEnabled on) after a short settle, in the order base/variant/base/variant,
and the medians of frame, game thread, render thread and GPU times go to Saved/Perf3317/<label>.json. PIE in the editor
adds its own game-thread and render-thread cost, so the differences between variants are the result, not the totals.
The label comes from Saved/Perf3317/label.txt (default "run"). For #3358 write "instances" to mode.txt there,
set a distinct label per import and compare the two stat dumpave blocks (RenderThread minus EventWait) and mesh
draw calls in the stat scenerendering overlays. The editor can report zero Draw in stat unit and the CSV.
"""
import csv
import glob
import json
import os
from pathlib import Path
import statistics
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path[:0] = [str(TOOLS / "tests")]
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
u.AutomationScheduler.set_latent_command_timeout(900)  # (about 50 profiles of a few seconds each)
MIRROR = "/Game/Lunden/Avatar/Looks/BP_LundenMirror.BP_LundenMirror_C"
OUT = PROJECT / "Saved/Perf3317"
CSV_DIR = PROJECT / "Saved/Profiling/CSV"
LABEL = (OUT / "label.txt").read_text(encoding="utf-8").strip() if (OUT / "label.txt").is_file() else "run"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
HALL = json.loads((TOOLS / "avatar-looks.json").read_text(encoding="utf-8"))["mirror"]
LEVEL = 3  # Hög (build_ui.QUALITY_NAMES)
FRAMES = int(os.environ.get("LUNDEN_PERF_FRAMES", "90"))
MODE = (OUT / "mode.txt").read_text(encoding="utf-8").strip() if (OUT / "mode.txt").is_file() else "all"  # all | ticks
if MODE == "ticks":
    FRAMES = 30
ROUNDS = 2  # base/variant pairs per variant
EYE = 162.0  # cm, the standing eye
# Unreal X = web x * 100, Y = web z * 100, yaw = -90 - web yaw (tools/unreal-engine/coordinates.mjs); Tests/views.json
VIEWS = {
    "mirror": ([HALL["centre"][0] - 100.0, HALL["centre"][1], EYE], 0.0, 0.0),
    "living-room": ([250.0, 820.0, EYE], 97.0, -4.0),
    "patio": ([230.0, 1610.0, EYE], -82.0, 12.0),
    "courtyard": ([-300.0, 2200.0, 600.0], 170.0, -10.0),  # #2279
}


def wait_for(action, reason, timeout=240):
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


def median(rows, name):
    values = [float(r[name]) for r in rows if r.get(name) not in (None, "")]
    return round(statistics.median(values), 3) if values else None


def read_csv(path):
    with open(path, newline="", encoding="utf-8", errors="replace") as handle:
        rows = list(csv.reader(handle))
    if not rows:
        return [], []
    header = rows[0]
    frames = []
    for row in rows[1:]:
        if not row or row[0].startswith("[") or len(row) < len(header) // 2:
            break
        first = 1 if header[0] == "EVENTS" else 0  # (the events column is empty on most frames)
        try:
            float(row[first])
        except (ValueError, IndexError):
            break
        frames.append(dict(zip(header, row)))
    return header, frames


def profile(game):
    """FRAMES frames of the CSV profiler: medians of the main times and of the GPU passes over 0.05 ms."""
    before = set(glob.glob(str(CSV_DIR / "*.csv")))
    u.SystemLibrary.execute_console_command(game, f"csvprofile frames={FRAMES}")
    path = yield from wait_for(lambda: next(iter(set(glob.glob(str(CSV_DIR / "*.csv"))) - before), None),
                               "No CSV written", 120)
    start = u.SystemLibrary.get_frame_count()
    yield from wait_for(lambda: u.SystemLibrary.get_frame_count() >= start + FRAMES + 10, "Too few frames", 300)
    end, size = time.monotonic() + 60, -1
    while True:  # (written at the end of the capture, and held open until then: wait until it is closed and stable)
        yield from wait(game, .5)
        try:
            now = os.path.getsize(path)
            with open(path, "a"):
                pass
        except (PermissionError, OSError):
            now = -2
        if now > 0 and now == size:
            break
        size = now
        if time.monotonic() > end:
            raise RuntimeError(f"CSV not finished: {path} ({now} bytes)")
    header, frames = read_csv(path)
    if not frames:
        u.log_warning("LUNDEN_PERF_CSV_EMPTY " + Path(path).read_text(encoding="utf-8", errors="replace")[:600])
    keep = {"frames": len(frames)}
    if not getattr(profile, "logged", False):
        profile.logged = True
        u.log("LUNDEN_PERF_COLUMNS " + ",".join(n for n in header if "Time" in n or "draw" in n.lower() or n.startswith("GPU/")))
    for name in ("FrameTime", "GameThreadTime", "RenderThreadTime", "RHIThreadTime", "GPUTime"):
        if name in header:
            keep[name] = median(frames, name)
    if MODE == "instances":
        for name in header:
            if name == "RHI/DrawCalls" or name.endswith("_CriticalPath"):
                keep[name] = median(frames, name)
    passes = {}
    for name in header:
        if name.startswith("GPU/") or name.startswith("Exclusive/GameThread/"):
            value = median(frames, name)
            if value is not None and value >= 0.05:
                passes[name] = value
    keep["detail"] = dict(sorted(passes.items(), key=lambda kv: -kv[1])[:25])
    Path(path).unlink(missing_ok=True)
    return keep


def blendables(game):
    """Every post-process component's blendables (the sky's Weather and the per-zone volumes): (component, settings)."""
    found = []
    for actor in u.GameplayStatics.get_all_actors_of_class(game, u.Actor):
        for comp in actor.get_components_by_class(u.PostProcessComponent):
            found.append(comp)
        if isinstance(actor, u.PostProcessVolume):
            found.append(actor)
    return found


def set_weights(holders, pick, weight):
    """Weight of every blendable whose object name passes `pick`; returns the names touched."""
    touched = []
    for holder in holders:
        settings = holder.get_editor_property("settings")
        wb = settings.get_editor_property("weighted_blendables")
        items = list(wb.array)
        for item in items:
            obj = item.get_editor_property("object")
            name = obj.get_name() if obj else ""
            if obj and pick(name):
                item.set_editor_property("weight", weight)
                touched.append(name)
        wb.array = items
        settings.set_editor_property("weighted_blendables", wb)
        holder.set_editor_property("settings", settings)
    return sorted(set(touched))


@u.AutomationScheduler.add_latent_command
def measure():
    OUT.mkdir(parents=True, exist_ok=True)
    result = {"label": LABEL, "frames": FRAMES, "level": LEVEL, "views": {}}
    settings = u.GameUserSettings.get_game_user_settings()
    original_level = settings.get_overall_scalability_level()
    settings.set_overall_scalability_level(LEVEL)
    settings.apply_non_resolution_settings()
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
        for command in ("t.MaxFPS 0", "r.VSync 0", "r.GPUCsvStatsEnabled 1"):
            u.SystemLibrary.execute_console_command(game, command)
        yield from wait(game, 3)
        pawn.character_movement.disable_movement()
        pawn.set_actor_enable_collision(False)
        avatar = yield from wait_for(lambda: mirror.get_editor_property("Avatar"), "No player's figure")
        camera = u.GameplayStatics.get_player_camera_manager(game, 0)
        result["viewport"] = list(u.WidgetLayoutLibrary.get_viewport_size(game).to_tuple())
        result["overallScalability"] = settings.get_overall_scalability_level()
        holders = blendables(game)
        console = lambda command: u.SystemLibrary.execute_console_command(game, command)  # noqa: E731
        me = {pawn.get_path_name(), controller.get_path_name(), sky.get_path_name(), mirror.get_path_name()}
        ticking = [a for a in u.GameplayStatics.get_all_actors_of_class(game, u.Actor)
                   if a.get_class().get_path_name().startswith("/Game/Lunden/") and a.is_actor_tick_enabled()
                   and a.get_path_name() not in me and "BP_LundenLamp" not in a.get_class().get_name()]
        result["tickingLundenActors"] = len(ticking)
        result["tickingClasses"] = sorted({a.get_class().get_name() for a in ticking})
        figure = [c for c in avatar.get_components_by_class(u.SkeletalMeshComponent)]

        def at_time(hour):
            sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": hour, "TimeScale": 0,
                                       "Rain": 0, "Snow": 0, "Wet": 0})
            sky.call_method("UpdateSky")

        def look(view):
            where, yaw, pitch = VIEWS[view]
            controller.set_control_rotation(u.Rotator(roll=0.0, pitch=pitch, yaw=yaw))
            for _ in range(2):
                pawn.set_actor_location(pawn.get_actor_location() + (u.Vector(*where) - camera.get_camera_location()), False, True)
                yield from wait(game, .2)

        def ab(view, name, on, off):
            """base/variant pairs; `on` applies the variant, `off` takes it back."""
            rows = {"base": [], "variant": []}
            for _ in range(ROUNDS):
                yield from wait(game, 1.0)
                rows["base"].append((yield from profile(game)))
                on()
                yield from wait(game, 1.0)
                rows["variant"].append((yield from profile(game)))
                off()
            summary = {}
            for key in ("FrameTime", "GameThreadTime", "RenderThreadTime", "GPUTime"):
                base = [r[key] for r in rows["base"] if r.get(key) is not None]
                var = [r[key] for r in rows["variant"] if r.get(key) is not None]
                if base and var:
                    summary[key] = {"base": round(statistics.mean(base), 3), "variant": round(statistics.mean(var), 3),
                                    "saved": round(statistics.mean(base) - statistics.mean(var), 3)}
            entry = {"summary": summary, "rows": rows}
            result["views"].setdefault(view, {})[name] = entry
            u.log(f"LUNDEN_PERF {LABEL} {view} {name} {json.dumps(summary)}")
            (OUT / f"{LABEL}.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")

        noop = lambda: None  # noqa: E731
        if MODE == "instances":
            # #3358: same fixed views in separately imported copies of the world.
            with viewport_capture.scripted_look(controller):
                at_time(14)
                for view in ("living-room", "courtyard"):
                    yield from look(view)
                    yield from wait(game, 4)
                    rows = []
                    for _ in range(3):
                        rows.append((yield from profile(game)))
                    result["views"][view] = rows
                    for overlay in (False, True):
                        if overlay:
                            console("stat unit")
                            console("stat scenerendering")
                            console("stat dumpave -num=45 -ms=0.1 -depth=2")
                            start = u.SystemLibrary.get_frame_count()
                            yield from wait_for(lambda: u.SystemLibrary.get_frame_count() > start + 60,
                                                "No stat frames")
                        target = OUT / (f"{LABEL}-{view}" + ("-stats" if overlay else "") + ".png")
                        target.unlink(missing_ok=True)
                        if overlay:
                            console(f'shot showui filename="{target.as_posix()}" -nosuffix')
                            expected = None
                        else:
                            expected = viewport_capture.request(game, target, controller)
                        yield from wait_for(target.exists, "Missing frame capture")
                        yield from wait(game, .5)
                        viewport_capture.verify(target, expected)
                    console("stat scenerendering")
                    console("stat unit")
            return
        if MODE == "mirror":
            # The capture's cost by size and rate: the mirror's own tick (full viewport at Hög) against the same capture
            # driven from here, at the full and at a smaller size, every frame or every other frame.
            capture = mirror.get_editor_property("Capture")
            target = capture.get_editor_property("texture_target")
            state = {"n": 0, "every": 1}

            def drive(_delta):
                state["n"] += 1
                if state["n"] % state["every"] == 0:
                    capture.capture_scene()

            def manual(scale, every):
                def on():
                    mirror.set_actor_tick_enabled(False)
                    view = u.WidgetLayoutLibrary.get_viewport_size(game)
                    u.RenderingLibrary.resize_render_target2d(target, int(view.x * scale), int(view.y * scale))
                    state["every"] = every
                    state["handle"] = u.register_slate_post_tick_callback(drive)

                def off():
                    u.unregister_slate_post_tick_callback(state.pop("handle"))
                    mirror.set_actor_tick_enabled(True)
                return on, off

            with viewport_capture.scripted_look(controller):
                at_time(14)
                yield from look("mirror")
                yield from wait(game, 1.5)
                result["mirrorTarget"] = [target.size_x, target.size_y]
                yield from ab("mirror", "captureOff", lambda: mirror.set_actor_tick_enabled(False), lambda: mirror.set_actor_tick_enabled(True))
                yield from ab("mirror", "manualFull", *manual(1.0, 1))
                yield from ab("mirror", "manualThreeQuarter", *manual(0.75, 1))
                yield from ab("mirror", "manualHalf", *manual(0.5, 1))
                yield from ab("mirror", "manualFullEveryOther", *manual(1.0, 2))
            return
        if MODE == "ticks":
            # The game thread's TickActors per class: groups of classes first, then each class of a costly group
            with viewport_capture.scripted_look(controller):
                at_time(14)
                yield from look("living-room")
                yield from wait(game, 1.5)
                by_class = {}
                for actor in ticking:
                    by_class.setdefault(actor.get_class().get_name(), []).append(actor)
                names = sorted(by_class)

                def tick_cost(classes):
                    actors = [a for n in classes for a in by_class[n]]
                    base = (yield from profile(game))
                    for a in actors:
                        a.set_actor_tick_enabled(False)
                    yield from wait(game, .3)
                    off = (yield from profile(game))
                    for a in actors:
                        a.set_actor_tick_enabled(True)
                    key = "Exclusive/GameThread/TickActors"
                    return round((base["detail"].get(key) or 0) - (off["detail"].get(key) or 0), 2), base["detail"].get(key)

                costs = {}
                for i in range(0, len(names), 10):
                    group = names[i:i + 10]
                    saved, base = yield from tick_cost(group)
                    u.log(f"LUNDEN_PERF_TICKS group {saved} ms of {base}: {group}")
                    if saved > 3.0:
                        for name in group:
                            costs[name] = (yield from tick_cost([name]))[0]
                            u.log(f"LUNDEN_PERF_TICKS class {name} {costs[name]} ms ({len(by_class[name])} actors)")
                result["tickCosts"] = dict(sorted(costs.items(), key=lambda kv: -kv[1]))
            return
        with viewport_capture.scripted_look(controller):
            at_time(14)
            yield from look("mirror")
            yield from wait(game, 1.5)
            result["mirrorTarget"] = [mirror.get_editor_property("Capture").get_editor_property("texture_target").size_x,
                                      mirror.get_editor_property("Capture").get_editor_property("texture_target").size_y]
            yield from ab("mirror", "captureOff", lambda: mirror.set_actor_tick_enabled(False), lambda: mirror.set_actor_tick_enabled(True))
            yield from ab("mirror", "baseline", noop, noop)  # the noise floor: the same state twice
            yield from look("living-room")
            yield from wait(game, 1.5)
            weights = lambda pick: (lambda: set_weights(holders, pick, 0.0), lambda: set_weights(holders, pick, 1.0))  # noqa: E731
            yield from ab("living-room", "allPostProcessOff", *weights(lambda n: True))
            yield from ab("living-room", "precipitationOff", *weights(lambda n: "Precip" in n))
            yield from ab("living-room", "aoOff", *weights(lambda n: "AO" in n))
            yield from ab("living-room", "windowLightOff", *weights(lambda n: "Window" in n))
            yield from ab("living-room", "lundenTicksOff", lambda: [a.set_actor_tick_enabled(False) for a in ticking],
                          lambda: [a.set_actor_tick_enabled(True) for a in ticking])
            yield from ab("living-room", "mirrorFigureAnimOff", lambda: [c.set_component_tick_enabled(False) for c in figure],
                          lambda: [c.set_component_tick_enabled(True) for c in figure])
            yield from look("patio")
            yield from wait(game, 1.5)
            yield from ab("patio", "allPostProcessOff", *weights(lambda n: True))
            yield from ab("patio", "cloudsOff", lambda: console("r.VolumetricCloud 0"), lambda: console("r.VolumetricCloud 1"))
            yield from ab("patio", "lundenTicksOff", lambda: [a.set_actor_tick_enabled(False) for a in ticking],
                          lambda: [a.set_actor_tick_enabled(True) for a in ticking])
            result["blendables"] = set_weights(holders, lambda n: True, 1.0)
            at_time(20)
            yield from look("living-room")
            yield from wait(game, 3.0)  # (the lamps fade in)
            yield from ab("living-room-20h", "lightFunctionsOff", lambda: console("ShowFlag.LightFunctions 0"),
                          lambda: console("ShowFlag.LightFunctions 2"))
    finally:
        LEVELS.editor_request_end_play()
        (OUT / f"{LABEL}.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        yield from save_isolation.restore_after_play(original, EDITOR)
        settings.set_overall_scalability_level(original_level)
        settings.apply_non_resolution_settings()
    u.log("LUNDEN_PERF_OK " + json.dumps({k: v for k, v in result.items() if k != "views"}))
