"""#2706: from the bank into Höje å, down under the surface, up again and back onto land with the ordinary Windows controls
(W, the mouse look, Left Ctrl), on the stock L_Lunden (-WithRhi). The numbers come from tools/unreal-engine/dive-contract.json
(the web's src/swim.js, SWIM.dive, SWIM.air): the dive's rate and its limit over the bed, being under the surface, the air's
rate holding still, stroking and stroking upstream, the warning, the recovery, and the meter shown and hidden.
#2876 checks accepted own strokes and fully submerged time, their saved fractions and the rows after a restart.
Writes Saved/RiverDive2706/result.json and pictures (with the UI); logs LUNDEN_RIVER_DIVE_OK.
Run with run-tests.ps1 -WithRhi -FixedFps 20 (#3289): at real time a slow frame over the statistics' maxDt (0.1 s) credits
no swim distance, so the first distance check fails with entryMetres 0.
"""

import json
import math
import os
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
STATS = "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"
STATS_WIDGET = "/Game/Lunden/Stats/WBP_LundenStats.WBP_LundenStats_C"
UI = "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C"
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
WORLDS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
ACTORS = u.get_editor_subsystem(u.EditorActorSubsystem)
OUT = PROJECT / "Saved/RiverDive2706"
C = json.loads((REPO / "tools/unreal-engine/dive-contract.json").read_text(encoding="utf-8"))
MAX_DT = json.loads((REPO / "tools/unreal-engine/stats-contract.json").read_text(encoding="utf-8"))["movement"]["maxDt"]
DRY, SURFACE, CLIMB = range(3)
u.AutomationScheduler.set_latent_command_timeout(600)


def game_time():
    world = WORLDS.get_game_world()
    return u.GameplayStatics.get_time_seconds(world) if world else None


def until(get, wait, what):
    # #3289: with -FixedFps the game clock runs slower than the wall clock on a slow GPU, so a wait on the game
    # times out only once `wait` seconds have passed on both clocks (the wall clock alone outside the game).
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
    wall = ACTORS.spawn_actor_from_class(u.StaticMeshActor, middle + u.Vector(0, 0, 20000),
                                         u.Rotator(yaw=math.degrees(math.atan2(cross.y, cross.x))))
    wall.tags = [u.Name("test:2876:swim-wall")]
    wall.static_mesh_component.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cube.Cube"))
    wall.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    wall.static_mesh_component.set_collision_profile_name("BlockAll")
    wall.set_actor_scale3d(u.Vector(.2, 4, 4))
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": [], "shots": {}, "measured": {}}
    isolation = save_isolation.isolate()
    LEVELS.editor_request_begin_play()
    world = pc = None

    def check(name, passed, **details):
        result["checks"].append({"name": name, "pass": bool(passed), **details})
        if not passed:
            raise RuntimeError(f"{name}: {details}")

    def stats():
        return pc.get_component_by_class(u.load_class(None, STATS))

    def movement_total(counter, measure, unit):
        component = stats()
        saved = component.call_method("LoadStats")
        counters = dict(saved.get_editor_property("Counters").items())
        whole = counters.get(counter, 0)
        fraction = saved.get_editor_property(measure + "Remainder")
        pending = component.get_editor_property("Pending" + measure)
        return {unit: whole + fraction + pending, "whole": whole,
                "savedFraction": fraction, "pending": pending, "drawn": counters.get("drawn", 0)}

    def dive_time():
        return movement_total("diveSeconds", "Dive", "seconds")

    def swim_travel():
        return movement_total("swimMetres", "Swim", "metres")

    def expect_time(name, seconds):
        sample = dive_time()
        check(name, abs(sample["seconds"] - seconds) < 1e-5, expectedSeconds=seconds, **sample)
        return sample

    try:
        world = yield from until(WORLDS.get_game_world, 35, "ordinary game map")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), 15, "the ordinary player")
        pc = pawn.get_controller()
        station = yield from until(lambda: (u.GameplayStatics.get_all_actors_with_tag(world, "river-swim:local") or [None])[0], 8, "the swim actor")

        # (a cold start compiles pipeline states for a while: wait until the game runs at a steady pace)
        warm = u.GameplayStatics.get_time_seconds(world) + 2.0
        yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= warm, 240, "the game warmed up")
        # #3289: the statistics credit no swim distance (nor dive time) over a frame longer than movement.maxDt, as the web;
        # a whole-map -WithRhi render is slower than that, so this test needs run-tests.ps1 -FixedFps 20.
        frame = u.GameplayStatics.get_world_delta_seconds(world)
        if frame > MAX_DT:
            raise RuntimeError(f"A frame of {frame:.3f} s is over the statistics' maxDt {MAX_DT} s: run with -FixedFps 20")
        result["frameSeconds"] = round(frame, 4)

        legacy = os.environ.get("LUNDEN_LEGACY_DIVE_STATS_FIXTURE")
        if legacy:
            slot, valid = stats().call_method("Slot")
            if not valid:
                raise RuntimeError("The test player needs a statistics slot")
            save_isolation.slot_file(slot).write_bytes(Path(legacy).read_bytes())
            old = dive_time()
            check("an older statistics save keeps its drawings and starts at zero dive time",
                  old["seconds"] == 0 and old["drawn"] == 4, **old)
            old_swim = swim_travel()
            check("the older save starts with no swimming distance or fractional distance",
                  old_swim["metres"] == 0 and old_swim["drawn"] == 4, **old_swim)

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
        # LastAcross starts at zero until the first SwimSurface tick after entering.
        yield from until(lambda: abs((pawn.get_actor_location() - start).dot(cross)) < 35,
                         20, "swimming out to the middle of the river")
        key(world, pc, "W", False)
        look(pc, opposite(down))
        yield from advance(world, .5)
        surface_eye = eye_over_water()
        check("at the surface: the floating eye, not diving, no meter", abs(surface_eye - C["swim"]["eye"] * 100) <= C["swim"]["bob"] * 100 + 2
              and not get("Diving") and not get("GaugeShown"), eye=surface_eye)
        yield from shot("unreal-surface")
        expect_time("land and surface swimming give zero dive time", 0)
        for dt in (0, -MAX_DT, MAX_DT * 2):
            stats().call_method("AddDiveTime", (dt,))
        expect_time("zero, negative and over-limit steps give zero dive time", 0)

        def distance_over(previous):
            return swim_travel()["metres"] - previous

        before = swim_travel()["metres"]
        place = pawn.get_actor_location()
        yield from advance(world, .6)
        drift = (pawn.get_actor_location() - place).dot(down)
        check("passive current moves the swimmer and adds no swim distance", before > 0 and drift > 10 and abs(distance_over(before)) < 1e-6,
              currentCm=drift, entryMetres=before, newMetres=distance_over(before))
        place = pawn.get_actor_location()
        key(world, pc, "W", True)
        yield from advance(world, .8)
        key(world, pc, "W", False)
        yield from advance(world, .1)
        north = (place - pawn.get_actor_location()).dot(down)
        travelled = distance_over(before)
        check("an upstream W stroke records more than the net upstream displacement",
              north > 12 and .5 < travelled < .95 and travelled * 100 > north + 15,
              netUpstreamCm=north, creditedMetres=travelled)

        signs = []
        for side in ("A", "D"):
            before = swim_travel()["metres"]
            place = pawn.get_actor_location()
            key(world, pc, side, True)
            yield from advance(world, .45)
            key(world, pc, side, False)
            yield from advance(world, .1)
            lateral = (pawn.get_actor_location() - place).dot(cross)
            signs.append(lateral)
            check(f"ordinary {side} records the accepted lateral stroke",
                  abs(lateral) > 20 and abs(distance_over(before) * 100 - abs(lateral)) < 1,
                  lateralCm=lateral, creditedMetres=distance_over(before))
        check("A and D take opposite sides", signs[0] * signs[1] < 0, lateralCm=signs)

        blocker, = u.GameplayStatics.get_all_actors_with_tag(world, "test:2876:swim-wall")
        place = pawn.get_actor_location()
        radius = pawn.capsule_component.get_scaled_capsule_radius()
        blocker.set_actor_location(place + cross * (radius + 12.5), False, True)
        look(pc, cross)
        before = swim_travel()["metres"]
        key(world, pc, "W", True)
        yield from advance(world, .25)
        travelled = distance_over(before)
        lateral = (pawn.get_actor_location() - place).dot(cross)
        check("a partial stroke counts the capsule's collision-approved displacement",
              .005 < travelled < spec["strokeCmPerSec"] * .05 / 100 and abs(travelled * 100 - lateral) < .3,
              acceptedCm=lateral, creditedMetres=travelled)
        before = swim_travel()["metres"]
        yield from advance(world, .5)
        key(world, pc, "W", False)
        yield from advance(world, .1)
        check("holding W into a wall after the partial stroke adds no travel", abs(distance_over(before)) < .001,
              creditedMetres=distance_over(before))
        # A forced position adjustment while swimming is not an input stroke.
        blocker.set_actor_location(middle + u.Vector(0, 0, 20000), False, True)
        before = swim_travel()["metres"]
        pawn.set_actor_location(pawn.get_actor_location() - cross * 30, False, True)
        yield from advance(world, .2)
        check("a position correction at the surface adds no own travel", abs(distance_over(before)) < 1e-6,
              creditedMetres=distance_over(before))
        look(pc, opposite(down))

        # 2. Left Ctrl held: down at SWIM.dive.rate to the bed's limit
        key(world, pc, "LeftControl", True)
        yield from until(lambda: get("Depth") > 0, 5, "Left Ctrl starts the dive")
        d0, t0 = get("Depth"), now()
        def under_surface():
            result["measured"]["firstSubmersion"] = {
                "simulatedSeconds": now() - t0,
                "startDepth": d0,
                **{name: get(name) for name in ("Depth", "MaxDepth", "BedDepth", "DiveWant", "Phase", "LastAcross")},
            }
            return get("Diving")

        yield from until(under_surface, 12, "under the surface")
        first_under = get("UnderSeconds")
        expect_time("the step crossing down through the surface does not count", 0)
        yield from advance(world, max(0, t0 + .5 - now()))
        dive_rate = (get("Depth") - d0) / (now() - t0)
        check("the dive's rate", abs(dive_rate - C["dive"]["rate"] * 100) < 6, cmPerSecond=dive_rate, maxDepth=get("MaxDepth"),
              bedDepth=get("BedDepth"), across=get("LastAcross"))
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
        # The existing air clock includes the first (mixed) frame below the surface. The statistics exclude it.
        expected_time = get("UnderSeconds") - first_under
        check("the ordinary dive included whole and fractional seconds", expected_time > 2 and expected_time % 1 > .01,
              simulatedFullSeconds=expected_time, excludedEntrySeconds=first_under)
        expect_time("only the fully submerged steps count, including during ascent", expected_time)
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
        before_climb = swim_travel()["metres"]
        yield from until(lambda: get("Phase") == DRY, 8, "on the bank")
        key(world, pc, "W", False)
        yield from advance(world, .4)
        check("on land again: walking, the standing eye, no meter", pawn.character_movement.is_moving_on_ground()
              and abs(pawn.get_editor_property("base_eye_height") - standing) < .2 and not get("GaugeShown"))
        check("climbing and walking after the bank leave swim distance unchanged", abs(distance_over(before_climb)) < 1e-6,
              creditedMetres=distance_over(before_climb))
        result["measured"].update({"surfaceEyeCm": surface_eye, "diveCmPerSecond": dive_rate, "riseCmPerSecond": rise,
                                   "underSeconds": get("UnderSeconds"), "airUsed": get("AirUsed"), "drowned": get("Drowned")})
        yield from until(lambda: dive_time()["pending"] == 0, 7, "the ordinary statistics flush")
        flushed = expect_time("surface, climbing and walking leave the time unchanged through the flush", expected_time)
        check("the flush writes full seconds and a positive saved fraction", flushed["whole"] == math.floor(expected_time)
              and 0 < flushed["savedFraction"] < 1 and flushed["pending"] == 0, **flushed)
        yield from until(lambda: swim_travel()["pending"] == 0, 7, "the ordinary swim distance flush")
        saved_swim = swim_travel()
        check("the swim flush saves whole metres and the remaining fractional metre",
              saved_swim["whole"] >= 1 and 0 < saved_swim["savedFraction"] < 1 and saved_swim["drawn"] == (4 if legacy else 0),
              **saved_swim)

        LEVELS.editor_request_end_play()
        yield from until(lambda: not WORLDS.get_game_world(), 75, "closing the ordinary profile")
        world = pc = None
        LEVELS.editor_request_begin_play()
        world = yield from until(WORLDS.get_game_world, 35, "reopening the ordinary game map")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), 15, "the returning player")
        pc = pawn.get_controller()
        yield from advance(world, .6)
        reloaded = expect_time("the same whole and fractional time survives a restart", expected_time)
        check("the restarted profile still has the stored fraction", reloaded == flushed, before=flushed, after=reloaded)
        returned_swim = swim_travel()
        check("the swim distance survives profile restart with its fraction", returned_swim == saved_swim,
              before=saved_swim, after=returned_swim)
        menu = pc.get_component_by_class(u.load_class(None, UI)).get_editor_property("Menu")
        menu.call_method("Open", (False,))
        for _ in range(4):
            yield
        menu.get_editor_property("ExtStats").get_editor_property("on_clicked").broadcast()
        kind = u.load_class(None, STATS_WIDGET)
        widget = yield from until(lambda: next((w for w in u.ObjectIterator(kind)
                                                 if w.get_world() == world and w.is_in_viewport()), None),
                                  12, "opening the ordinary statistics menu")
        seconds = reloaded["whole"]
        row = f"Tid under ytan   {seconds // 60}:{seconds % 60:02}"
        rows = str(widget.get_editor_property("Rows").get_content().get_text()).splitlines()
        check("the statistics menu displays the web's whole m:ss time", row in rows, row=row, rows=rows)
        result["statisticsRow"] = row
        swim_row = f'Simmat   {math.floor(returned_swim["metres"] + .5)} m'
        check("the statistics menu rounds swim distance to the nearest metre", any(line.partition("  ·  ")[0] == swim_row for line in rows), row=swim_row)
        result["swimStatisticsRow"] = swim_row
        yield from shot("unreal-dive-statistics")
        u.log("LUNDEN_RIVER_DIVE_OK " + json.dumps(result["measured"]))
    finally:
        if world and pc and WORLDS.get_game_world() == world:
            for name in ("W", "A", "D", "LeftControl"):
                key(world, pc, name, False)
        if WORLDS.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, WORLDS, timeout=75)
        ACTORS.destroy_actor(wall)
        (OUT / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
        LEVELS.editor_request_end_play()
