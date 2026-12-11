"""#2706: from the bank into Höje å, down under the surface, up again and back onto land with the ordinary Windows controls
(W, the mouse look, Left Ctrl), on the stock L_Lunden (-WithRhi). The numbers come from tools/unreal-engine/dive-contract.json
(the web's src/swim.js, SWIM.dive, SWIM.air): the dive's rate and its limit over the bed, being under the surface, the air's
rate holding still, stroking and stroking upstream, the warning, the recovery, and the meter shown and hidden.
Writes Saved/RiverDive2706/result.json and pictures (with the UI); logs LUNDEN_RIVER_DIVE_OK.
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
import viewport_capture

MAP = "/Game/Lunden/Maps/L_Lunden"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
WORLDS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
OUT = PROJECT / "Saved/RiverDive2706"
C = json.loads((REPO / "tools/unreal-engine/dive-contract.json").read_text(encoding="utf-8"))
DRY, SURFACE, CLIMB = range(3)
u.AutomationScheduler.set_latent_command_timeout(300)


def until(get, wait, what):
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        value = get()
        if value:
            return value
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


def look(pc, heading, pitch=0):
    pc.set_control_rotation(u.Rotator(yaw=math.degrees(math.atan2(heading.y, heading.x)), pitch=pitch, roll=0))


def opposite(v):
    return u.Vector(-v.x, -v.y, -v.z)


@u.AutomationScheduler.add_latent_command
def run():
    OUT.mkdir(parents=True, exist_ok=True)
    measurements = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
    spec = measurements["site"]["riverSwim"]
    start, end = [u.Vector(*spec[k]) for k in ("startCm", "endCm")]
    down, cross = [u.Vector(*spec[k]) for k in ("downstream", "crossStream")]
    span = (end - start).dot(down)
    middle = start + (end - start) * .25
    editor = u.EditorLoadingAndSavingUtils.load_map(MAP)
    sky, = u.GameplayStatics.get_all_actors_of_class(editor, u.load_class(None, SKY))
    sky.set_editor_properties({"UseClock": False, "Hour": 14., "Month": 6, "Day": 15, "TimeScale": 0., "Rain": 0., "Snow": 0., "Wet": 0.})
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": [], "shots": {}, "measured": {}}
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
        station = yield from until(lambda: (u.GameplayStatics.get_all_actors_with_tag(world, "river-swim:local") or [None])[0], 8, "the swim actor")

        # (a cold start compiles pipeline states for a while: wait until the game runs at a steady pace)
        warm = u.GameplayStatics.get_time_seconds(world) + 2.0
        yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= warm, 240, "the game warmed up")

        def get(name):
            return station.get_editor_property(name)

        def water_at(point):
            return start.z + ((point - start).dot(down) / span) * (end.z - start.z)

        def eye_over_water():
            camera = pc.player_camera_manager.get_camera_location()
            return camera.z - water_at(camera)

        def now():
            return u.GameplayStatics.get_time_seconds(world)

        def shot(name):
            for _ in range(14):
                yield
            picture = OUT / (name + ".png")
            picture.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(world, f'shot showui filename="{picture.as_posix()}" -nosuffix', pc)
            yield from until(lambda: picture.is_file() and picture.stat().st_size > 32, 12, name)
            result["shots"][name] = viewport_capture.verify(picture, None)

        def rate_over(name, seconds):
            a0, t0 = get("Air"), now()
            yield from advance(world, seconds)
            measured = (a0 - get("Air")) / (now() - t0)
            result["measured"][name] = {"airPerSecond": measured, "AirRate": get("AirRate"), "Up": get("Up"), "Moving": get("Moving")}
            return measured

        # 1. land: the bank north of the reach; W across into the water
        bank = middle + cross * (spec["bankOffsetCm"][1] + 45)
        contact = floor(world, pawn, bank)
        pawn.set_actor_location(u.Vector(contact.x, contact.y, contact.z + pawn.capsule_component.get_scaled_capsule_half_height() + 3), False, True)
        yield from until(lambda: get("Phase") == DRY and pawn.character_movement.is_moving_on_ground(), 8, "standing on the bank")
        yield from advance(world, .4)
        check("on land: dry, no meter", get("Phase") == DRY and not get("GaugeShown"), phase=get("Phase"), shown=get("GaugeShown"))
        standing = pawn.get_editor_property("base_eye_height")
        look(pc, opposite(cross))
        key(world, pc, "W", True)
        yield from until(lambda: get("Phase") == SURFACE, 12, "W enters the river from the bank")
        yield from until(lambda: abs(get("LastAcross")) < 50, 12, "swimming out to the middle of the river")
        key(world, pc, "W", False)
        look(pc, opposite(down))
        yield from advance(world, .5)
        surface_eye = eye_over_water()
        check("at the surface: the floating eye, not diving, no meter", abs(surface_eye - C["swim"]["eye"] * 100) <= C["swim"]["bob"] * 100 + 2
              and not get("Diving") and not get("GaugeShown"), eye=surface_eye)
        yield from shot("unreal-surface")

        # 2. Left Ctrl held: down at SWIM.dive.rate to the bed's limit
        key(world, pc, "LeftControl", True)
        yield from until(lambda: get("Depth") > 0, 5, "Left Ctrl starts the dive")
        d0, t0 = get("Depth"), now()
        yield from advance(world, .5)
        dive_rate = (get("Depth") - d0) / (now() - t0)
        check("the dive's rate", abs(dive_rate - C["dive"]["rate"] * 100) < 6, cmPerSecond=dive_rate, maxDepth=get("MaxDepth"),
              bedDepth=get("BedDepth"), across=get("LastAcross"))
        yield from until(lambda: get("Diving"), 3, "under the surface")
        yield from until(lambda: abs(get("Depth") - get("MaxDepth")) < .5, 5, "down to the bed's limit")
        web = C["reach"][1]
        result["measured"]["bed"] = {"unrealWaterDepthCm": get("BedDepth"), "webWaterDepthCm": web["depth"] * 100,
                                     "unrealMaxDepthCm": get("MaxDepth"), "webMaxDepthCm": web["diveMax"] * 100}
        check("the limit over the bed: diveMax of the traced bed", abs(get("MaxDepth") - max(0, C["swim"]["eye"] * 100 + get("BedDepth") - C["dive"]["eyeOverBed"] * 100)) < .5)
        yield from advance(world, .4)
        under_eye = eye_over_water()
        check("the eye under the surface and the look weighed in", get("EyeUnder") and get("LookWeight") > .99 and get("GaugeShown"),
              eye=under_eye, weight=get("LookWeight"))
        result["measured"]["eyeUnderWaterCm"] = under_eye

        # 3. the air: still, stroking upstream, stroking downstream
        still = yield from rate_over("still", 2.0)
        check("still under: 1 s of air a second", abs(still - 1.0) < .03 and abs(get("AirRate") - 1.0) < 1e-6, rate=still)
        yield from shot("unreal-under")
        key(world, pc, "W", True)
        yield from advance(world, .2)
        up = yield from rate_over("upstream", 1.2)
        key(world, pc, "W", False)
        web_up = next(r for r in C["rates"] if r["name"] == "upstream")["rate"]
        check("stroking straight upstream: x2.4", abs(up - web_up) < .06 and abs(get("Up") - 1) < .01, rate=up)
        look(pc, down)
        yield from advance(world, .1)
        key(world, pc, "W", True)
        yield from advance(world, .2)
        downstream = yield from rate_over("downstream", 1.0)
        key(world, pc, "W", False)
        web_down = next(r for r in C["rates"] if r["name"] == "downstream")["rate"]
        check("stroking downstream: x1.6", abs(downstream - web_down) < .06, rate=downstream)
        look(pc, opposite(down))

        # 4. the warning: the last SWIM.air.warn seconds at the current rate
        station.set_editor_property("Air", 6.0)
        yield from advance(world, .3)
        expected = 1 - get("Air") / (get("AirRate") * C["air"]["warn"])
        check("the warning as airWarning", abs(get("Warn") - expected) < .02 and get("Warn") > 0, warn=get("Warn"), expected=expected)
        result["measured"]["warning"] = {"air": get("Air"), "warn": get("Warn")}
        yield from shot("unreal-air-warning")

        # 5. Left Ctrl released: up at the same rate; the air comes back at SWIM.air.recover
        key(world, pc, "LeftControl", False)
        top = get("Depth")
        yield from until(lambda: get("Depth") < top, 5, "releasing Left Ctrl starts the rise")
        d0, t0 = get("Depth"), now()
        yield from advance(world, .4)
        rise = (d0 - get("Depth")) / (now() - t0)
        check("rising at the dive's rate", abs(rise - C["dive"]["rate"] * 100) < 6, cmPerSecond=rise)
        yield from until(lambda: not get("Diving"), 4, "back at the surface")
        a0, t0 = get("Air"), now()
        yield from advance(world, .3)
        back = (get("Air") - a0) / (now() - t0)
        check("the air comes back at 15 s a second", abs(back - C["air"]["recover"]) < .5 and get("GaugeShown"), rate=back)
        result["measured"]["recoverPerSecond"] = back
        yield from shot("unreal-surfaced")
        yield from until(lambda: get("Depth") == 0 and get("Air") >= C["air"]["seconds"], 6, "full air at the surface")
        yield from advance(world, .2)
        check("full again: the meter hides", not get("GaugeShown"))

        # 6. back onto land: W into the far bank, the climb, walking again
        look(pc, opposite(cross))
        key(world, pc, "W", True)
        yield from until(lambda: get("Phase") == CLIMB, 12, "the climb up the bank")
        yield from until(lambda: get("Phase") == DRY, 8, "on the bank")
        key(world, pc, "W", False)
        yield from advance(world, .4)
        check("on land again: walking, the standing eye, no meter", pawn.character_movement.is_moving_on_ground()
              and abs(pawn.get_editor_property("base_eye_height") - standing) < .2 and not get("GaugeShown"))
        result["measured"].update({"surfaceEyeCm": surface_eye, "diveCmPerSecond": dive_rate, "riseCmPerSecond": rise,
                                   "underSeconds": get("UnderSeconds"), "airUsed": get("AirUsed"), "drowned": get("Drowned")})
        u.log("LUNDEN_RIVER_DIVE_OK " + json.dumps(result["measured"]))
    finally:
        for name in ("W", "LeftControl"):
            if world and pc:
                key(world, pc, name, False)
        (OUT / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
        LEVELS.editor_request_end_play()
