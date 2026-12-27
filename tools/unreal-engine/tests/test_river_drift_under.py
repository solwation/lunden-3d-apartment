"""#2969: the specks a diver sees drifting with the current under the surface of Höje å (the web's #1952 RiverDriftUnder,
RIVER_DRIFT.under), on the stock L_Lunden (-WithRhi -FixedFps 20), with the ordinary Windows controls (W, Left Ctrl, the view).
Numbers: tools/unreal-engine/drift-contract.json.
  1. into the river at the reference reach (#2358): at the surface the specks are not drawn;
  2. Left Ctrl down at test_river_mussels.py's clump: with the eye under the surface `Drift` is shown with its `count` instances,
     standing at the eye, its frame the swim chain's there (the eye's station along the flow, the flow's direction, the wet half
     width); the picture with the specks differs from the one without them, and two pictures a few seconds apart differ (they
     drift);
  3. back up: hidden again.
Writes Saved/RiverDrift2969/result.json and pictures (with the UI); logs LUNDEN_RIVER_DRIFT_OK.
"""

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

MAP = "/Game/Lunden/Maps/L_Lunden"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
WORLDS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
OUT = PROJECT / "Saved/RiverDrift2969"
C = json.loads((REPO / "tools/unreal-engine/drift-contract.json").read_text(encoding="utf-8"))
SURFACE = 1
OFFSET = 45.0
u.AutomationScheduler.set_latent_command_timeout(900)


def game_time():
    world = WORLDS.get_game_world()
    return u.GameplayStatics.get_time_seconds(world) if world else None


def until(get, wait, what):
    deadline, started = time.monotonic() + wait, game_time()
    while True:
        value = get()
        if value:
            return value
        played = game_time()
        if time.monotonic() >= deadline and (started is None or played is None or played - started >= wait):
            break
        yield
    raise RuntimeError(f"Timed out: {what}")


def key(world, pc, name, down):
    u.SystemLibrary.execute_console_command(world, f"Input.+key {name} 1" if down else f"Input.-key {name}", pc)


def advance(world, span):
    target = u.GameplayStatics.get_time_seconds(world) + span
    yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= target, span + 10, "gameplay frames")


def floor(world, pawn, point, ceiling=220):
    hit = u.SystemLibrary.line_trace_single_by_profile(world, point + u.Vector(0, 0, ceiling), point - u.Vector(0, 0, 400), "Pawn", False,
                                                       [pawn], u.DrawDebugTrace.NONE, True)
    if isinstance(hit, tuple):
        hit = hit[-1] if hit[0] else None
    parts = hit.to_tuple() if hit else None
    assert parts and parts[0], f"No ordinary pawn floor at {point}"
    return parts[5]


def flat(v):
    return math.hypot(v.x, v.y)


def specks(a, b):
    """The pixels (every second one each way) whose colour differs by more than 12 (of 255) in a channel between two PNGs of
    the same paused frame, one with the specks and one without: where the specks are drawn. Returns (share, set of pixels)."""
    import png_moved
    wa, ha, sa, ra = png_moved.pixels(a)
    wb, hb, sb, rb = png_moved.pixels(b)
    n, hits = 0, set()
    for y in range(0, min(ha, hb), 2):
        p, q = ra[y], rb[y]
        for x in range(0, min(wa, wb), 2):
            i, j = x * sa, x * sb
            n += 1
            if max(abs(p[i] - q[j]), abs(p[i + 1] - q[j + 1]), abs(p[i + 2] - q[j + 2])) > 12:
                hits.add((x, y))
    return len(hits) / max(n, 1), hits


@u.AutomationScheduler.add_latent_command
def run():
    OUT.mkdir(parents=True, exist_ok=True)
    measurements = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
    spec = measurements["site"]["riverSwim"]
    del measurements
    clump = json.loads((REPO / "docs/verification/2969/mussels/unreal-result.json").read_text(encoding="utf-8"))["measured"]["clump"]
    start, end = [u.Vector(*spec[k]) for k in ("startCm", "endCm")]
    down, cross = [u.Vector(*spec[k]) for k in ("downstream", "crossStream")]
    middle = start + (end - start) * .25
    editor = u.EditorLoadingAndSavingUtils.load_map(MAP)
    sky, = u.GameplayStatics.get_all_actors_of_class(editor, u.load_class(None, SKY))
    sky.set_editor_properties({"UseClock": False, "Hour": 14., "Month": 6, "Day": 15, "TimeScale": 0., "Rain": 0., "Snow": 0., "Wet": 0.})
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": [], "shots": {}, "measured": {}}
    isolation = save_isolation.isolate()
    LEVELS.editor_request_begin_play()
    world = pc = None

    def check(name, passed, **details):
        result["checks"].append({"name": name, "pass": bool(passed), **details})
        if not passed:
            raise RuntimeError(f"{name}: {details}")

    try:
        world = yield from until(WORLDS.get_game_world, 35, "ordinary game map")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), 15, "the ordinary player")
        pc = pawn.get_controller()
        swim = yield from until(lambda: (u.GameplayStatics.get_all_actors_with_tag(world, "river-swim:local") or [None])[0], 8, "the swim actor")
        drift = swim.get_editor_property("Drift")
        warm = u.GameplayStatics.get_time_seconds(world) + 2.0
        yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= warm, 240, "the game warmed up")

        def camera():
            return pc.player_camera_manager.get_camera_location()

        def shot(name):
            for _ in range(14):
                yield
            picture = OUT / (name + ".png")
            picture.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(world, f'shot showui filename="{picture.as_posix()}" -nosuffix', pc)
            yield from until(lambda: picture.is_file() and picture.stat().st_size > 32, 12, name)
            result["shots"][name] = {"size": list(viewport_capture.verify(picture, None)), "eye": list(camera().to_tuple()),
                                     "rotation": list(pc.get_control_rotation().to_tuple())}
            return picture

        # 1. into the water from the bank: at the surface no specks
        bank = middle + cross * (spec["bankOffsetCm"][1] + 45)
        contact = floor(world, pawn, bank)
        pawn.set_actor_location(u.Vector(contact.x, contact.y, contact.z + pawn.capsule_component.get_scaled_capsule_half_height() + 3), False, True)
        yield from until(lambda: pawn.character_movement.is_moving_on_ground(), 8, "standing on the bank")
        pc.set_control_rotation(u.Rotator(yaw=math.degrees(math.atan2(-cross.y, -cross.x)), pitch=0, roll=0))
        key(world, pc, "W", True)
        yield from until(lambda: swim.get_editor_property("Phase") == SURFACE, 12, "W enters the river from the bank")
        yield from advance(world, .8)
        key(world, pc, "W", False)
        yield from advance(world, .5)
        check("at the surface the specks are not drawn", not swim.get_editor_property("EyeUnder") and not drift.is_visible(),
              under=swim.get_editor_property("EyeUnder"), visible=drift.is_visible())

        # 2. down at the clump: the specks drawn round the eye, drifting with the current
        spot = u.Vector(*clump[0])
        p = spot - down * OFFSET
        pawn.set_actor_location(u.Vector(p.x, p.y, pawn.get_actor_location().z), False, True)
        yield from advance(world, .3)
        key(world, pc, "LeftControl", True)
        yield from until(lambda: swim.get_editor_property("EyeUnder"), 12, "Left Ctrl takes the eye under the surface")
        yield from until(lambda: abs(swim.get_editor_property("Depth") - swim.get_editor_property("MaxDepth")) < 1, 8, "down at the bed")
        pc.set_control_rotation(u.Rotator(yaw=math.degrees(math.atan2(down.y, down.x)), pitch=-8, roll=0))
        yield from advance(world, .3)
        eye = camera()
        at = drift.get_world_location()
        data = [swim.get_editor_property(name) for name in ("DriftSc", "DriftDX", "DriftDY", "DriftAcross", "DriftWater", "DriftHalf")]
        result["measured"].update({"eye": list(eye.to_tuple()), "data": data, "instances": drift.get_instance_count()})
        check("under the surface the specks are drawn: every instance, at the eye", drift.is_visible() and swim.get_editor_property("DriftOn")
              and drift.get_instance_count() == C["count"] and (at - eye).length() < 30, visible=drift.is_visible(),
              count=drift.get_instance_count(), off=(at - eye).length())
        sc = eye.x * data[1] + eye.y * data[2] if len(data) >= 6 else None
        check("the frame handed to the material: the eye's station, the flow downstream, under the water line, the wet half width",
              len(data) >= 6 and abs(data[0] - sc) < 50 and data[1] * down.x + data[2] * down.y > 0.9 and data[4] > 0 and data[5] > 100,
              data=data, sc=sc)
        # the same frame with and without the specks (the game paused: nothing else moves), now and 2 s later
        # (the temporal anti-aliasing's jitter goes on while paused: it is off for the pair, so only the specks differ)
        aa = u.SystemLibrary.get_console_variable_int_value("r.AntiAliasingMethod")

        def pair(name):
            u.SystemLibrary.execute_console_command(world, "r.AntiAliasingMethod 0", pc)
            u.GameplayStatics.set_game_paused(world, True)
            on = yield from shot(name)
            drift.set_visibility(False, False)
            off = yield from shot(name + "-off")
            drift.set_visibility(True, False)
            u.GameplayStatics.set_game_paused(world, False)
            u.SystemLibrary.execute_console_command(world, f"r.AntiAliasingMethod {aa}", pc)
            return specks(on, off)

        share, first = yield from pair("unreal-drift")
        yield from advance(world, 2.0)
        later, second = yield from pair("unreal-drift-later")
        same = len(first & second) / max(1, min(len(first), len(second)))
        result["measured"].update({"specksShare": share, "laterShare": later, "samePixels": same})
        check("the specks are drawn in the picture (the same paused frame without them differs)", share > 0.0003 and later > 0.0003,
              share=share, later=later)
        check("they drift: 2 s later the specks are mostly elsewhere", same < 0.5, same=same)

        # 3. back up: hidden again
        key(world, pc, "LeftControl", False)
        yield from until(lambda: not swim.get_editor_property("EyeUnder"), 12, "back up at the surface")
        yield from advance(world, .2)
        check("back at the surface the specks are hidden", not drift.is_visible() and not swim.get_editor_property("DriftOn"))
        u.log("LUNDEN_RIVER_DRIFT_OK " + json.dumps(result["measured"]))
    finally:
        if world and pc and WORLDS.get_game_world() == world:
            u.GameplayStatics.set_game_paused(world, False)
            for name in ("W", "LeftControl"):
                key(world, pc, name, False)
        if WORLDS.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, WORLDS, timeout=75)
        (OUT / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
        LEVELS.editor_request_end_play()
