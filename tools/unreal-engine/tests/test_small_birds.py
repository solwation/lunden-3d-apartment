"""#2945: the small birds' and corvids' loops by the sky hour: the courtyard flock flying in, gliding down and sitting on its spots
as a player joining then sees it, every flock at its baked place, the flock flushed by a player walking up, hidden at night, with
PIE pictures (the web halves: tests/small-birds-web.cjs)."""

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
from png_export import export_png
import capture_warm  # noqa: E402
import save_isolation

OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "SmallBirds2945"
MAP = "/Game/Lunden/Maps/L_Lunden"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
TOL_CM = 4.0


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def tagged(world, tag):
    return list(u.GameplayStatics.get_all_actors_with_tag(world, tag))


def one(world, tag):
    actors = tagged(world, tag)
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


def baked(bird, clock):
    """The exported pose at `clock` s (key, location, rotator, flap, fold), as BP_LundenSmallBird interpolates it."""
    times = bird["times"]
    key = max(i for i, t in enumerate(times) if t <= clock)
    after = min(key + 1, len(times) - 1)
    alpha = 0 if after == key else min(1, max(0, (clock - times[key]) / (times[after] - times[key])))
    a, b = u.Vector(*bird["cm"][key]), u.Vector(*bird["cm"][after])
    turn = [bird["rot"][key][j] + ((bird["rot"][after][j] - bird["rot"][key][j] + 540) % 360 - 180) * alpha for j in range(3)]
    return key, a + (b - a) * alpha, turn, bird["flap"][key], bird["sit"][key]


def picture(world, eye, target, name, fov=30):
    view = one(world, "test:2945-camera")
    angle = u.MathLibrary.find_look_at_rotation(eye, target)
    view.set_actor_location_and_rotation(eye, angle, False, True)
    rt = u.RenderingLibrary.create_render_target2d(world, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
    rt.set_editor_property("target_gamma", 2.2)
    component = view.capture_component2d
    pawn = u.GameplayStatics.get_player_character(world, 0)
    component.set_editor_properties({"texture_target": rt, "fov_angle": fov, "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                     "hidden_actors": [view, pawn], "always_persist_rendering_state": True})
    u.AutomationLibrary.finish_loading_before_screenshot()
    yield from capture_warm.capture(component)  # #3372: a new view streams its Nanite pages first
    (OUT / (name + ".png")).unlink(missing_ok=True)
    export_png(u.RenderingLibrary.export_render_target, world, rt, OUT, name, 960, 600)
    return {"eyeCm": [eye.x, eye.y, eye.z], "targetCm": [target.x, target.y, target.z], "yaw": angle.yaw, "pitch": angle.pitch, "horizontalFov": fov}


u.AutomationScheduler.set_latent_command_timeout(600)


@u.AutomationScheduler.add_latent_command
def run():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["site"]["smallBirds"]
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    need(source_world, "Could not load the normal player map")
    sky = one(source_world, "lunden:sky")
    need(sky, "The sky is missing from the normal player map")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 7, "Day": 15, "Hour": 13,
                               "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        view.tags = [u.Name("test:2945-camera")]
        view.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    OUT.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    result = {"engine": u.SystemLibrary.get_engine_version(), "date": [2026, 7, 15], "flocks": [], "scenes": []}
    try:
        LEVELS.editor_request_begin_play()
        world = yield from await_value(EDITOR.get_game_world, 35, "The normal map did not start PIE")
        flocks = yield from await_value(lambda: len(tagged(world, "small-birds:flock")) == len(spec["flocks"]) and tagged(world, "small-birds:flock"),
                                        30, "The bird flocks did not stream")
        pawn = yield from await_value(lambda: u.GameplayStatics.get_player_character(world, 0), 25, "No normal player")
        sky = one(world, "lunden:sky")
        # #2344: an outdoor cat that is out scares the flocks too (test_outdoor_cats.py): here only the player may
        cat_class = u.load_class(None, "/Game/Lunden/Generated/OutdoorCats/BP_LundenOutdoorCat.BP_LundenOutdoorCat_C")
        for cat in u.GameplayStatics.get_all_actors_of_class(world, cat_class) if cat_class else []:
            cat.set_actor_tick_enabled(False)

        def set_clock(seconds_of_day):
            sky.set_editor_properties({"Hour": seconds_of_day / 3600})
            sky.call_method("UpdateSky")

        def stand(where):
            pawn.set_actor_location(where, False, True)
            pawn.character_movement.stop_movement_immediately()

        def flock_of(i):
            f = spec["flocks"][i]
            return next(a for a in flocks if a.actor_has_tag(f"small-birds-home:{f['name']}") and a.actor_has_tag(f"small-birds:{f['kind']}"))

        def birds_of(i):
            return [(one(world, f"small-bird:{i}:{k}"), one(world, f"small-bird-loop:{i}:{k}")) for k in range(len(spec["flocks"][i]["birds"]))]

        for i, f in enumerate(spec["flocks"]):
            need(len(birds_of(i)) == len(f["birds"]) and all(b and c for b, c in birds_of(i)), f"Flock {f['name']} {f['kind']} lost birds")
            result["flocks"].append({"name": f["name"], "kind": f["kind"], "birds": len(f["birds"]), "loopSeconds": f["length"],
                                     "keys": sum(len(b["times"]) for b in f["birds"]), "stays": len(f["stays"])})

        def check(i, clock, label, eye=None, look=None, fov=30):
            """Flock i at loop clock `clock` (its offset reset: a player joining now), each bird at its baked pose."""
            f = spec["flocks"][i]
            flock_of(i).set_editor_properties({"Offset": 0.0, "CalmUntil": 1e9})
            set_clock(13 * 3600 - (13 * 3600) % f["length"] + clock)
            yield from seconds(world, .3)
            off, sitting, poses = 0.0, 0, []
            for k, (body, _) in enumerate(birds_of(i)):
                key, where, turn, flap, sit = baked(f["birds"][k], clock)
                need(not body.get_editor_property("hidden"), f"{label}: bird {k} is hidden by day")
                here = body.get_actor_location()
                off = max(off, (here - where).length())
                sitting += sit
                poses.append([round(here.x, 1), round(here.y, 1), round(here.z, 1)])
            need(off < TOL_CM, f"{label}: a bird is {off:.1f} cm from its baked pose")
            out = {"scene": label, "flock": f"{f['name']} {f['kind']}", "clock": round(clock, 2), "hour": round(sky.get_editor_property("Hour"), 6),
                   "offBakedCm": round(off, 2), "sitting": sitting, "birds": poses}
            if RHI and eye is not None:
                out["camera"] = yield from picture(world, eye, look, label, fov)
            u.log("LUNDEN_SMALL_BIRDS_SCENE " + json.dumps(out))
            result["scenes"].append(out)
            return out

        def centre(i, clock):
            pts = [baked(b, clock)[1] for b in spec["flocks"][i]["birds"]]
            return u.Vector(sum(p.x for p in pts) / len(pts), sum(p.y for p in pts) / len(pts), sum(p.z for p in pts) / len(pts))

        # the courtyard's small birds: a stay on the ground or a rail, low enough to see from the yard
        court = next(i for i, f in enumerate(spec["flocks"]) if f["kind"] == "sparrow" and f["name"] == "gården")
        f = spec["flocks"][court]
        stay = next(s for s in f["stays"][1:] if s["kind"] in ("ground", "rail")) if any(s["kind"] in ("ground", "rail") for s in f["stays"][1:]) else f["stays"][1]
        spot = u.Vector(*stay["cm"])
        away = spot + u.Vector(-stay["reachCm"] - 600, 400, 0)  # outside the flush reach, inside the home area
        stand(u.Vector(away.x, away.y, spot.z + 200))
        yield from seconds(world, .3)
        # the pictures look from the open courtyard (the flock's home centre side) at the stay
        home = u.Vector(*f["homeCm"])
        towards = u.Vector(home.x - spot.x, home.y - spot.y, 0)
        towards = towards * (1.0 / max(towards.length(), 1.0))
        eye = spot + towards * 900 + u.Vector(0, 0, 170)
        # 1. flying in (a moment after the departure towards the stay), 2. gliding down, 3. sitting on its spots
        start = next(s["until"] for s in f["stays"] if s["until"] < stay["settled"] and s["until"] >= stay["settled"] - 60) if any(
            s["until"] < stay["settled"] for s in f["stays"]) else stay["settled"] - 8
        fly = (start + stay["settled"]) / 2
        landing = stay["settled"] - 1.0
        flying = yield from check(court, fly, "1-flying-in", eye, centre(court, fly), 45)
        need(flying["sitting"] < len(f["birds"]), "1-flying-in: every bird is sitting")
        glide = yield from check(court, landing, "2-gliding-down", eye, centre(court, landing), 30)
        sat = yield from check(court, stay["settled"] + 4, "3-sitting", eye, spot, 20)
        need(sat["sitting"] == len(f["birds"]), "3-sitting: not every bird sits on its spot")
        # every other flock at its baked place too (a player joining sees each flock where everyone else does)
        for i, g in enumerate(spec["flocks"]):
            if i != court:
                yield from check(i, g["stays"][1]["settled"] + 2, f"flock-{g['name']}-{g['kind']}")
        # 5. corvids: the courtyard's jackdaws, crows or magpies on the ground (the walk or the hop), seen from the yard
        crows = [(i, s) for i, g in enumerate(spec["flocks"]) if g["name"] == "gården" and g["kind"] != "sparrow" for s in g["stays"] if s["kind"] == "ground"]
        if crows:
            i, s = crows[0]
            c = u.Vector(*s["cm"])
            side = u.Vector(home.x - c.x, home.y - c.y, 0)
            side = side * (1.0 / max(side.length(), 1.0))
            yield from check(i, s["settled"] + 6, f"5-{spec['flocks'][i]['kind']}-on-the-ground", c + side * 700 + u.Vector(0, 0, 160), c, 25)
        # 4. the flush: the player walks up to the sitting flock; it leaves at once (its clock jumps to the stay's departure)
        flock = flock_of(court)
        flock.set_editor_properties({"Offset": 0.0, "CalmUntil": 0.0, "Flushes": 0})
        set_clock(13 * 3600 - (13 * 3600) % f["length"] + stay["settled"] + 4)
        sky.set_editor_properties({"TimeScale": 1})
        yield from seconds(world, .3)
        need(flock.get_editor_property("Flushes") == 0, "The flock flushed with the player away")
        seated = [b.get_actor_location() for b, _ in birds_of(court)]
        stand(spot + u.Vector(-250, 0, 120))
        flushed = yield from await_value(lambda: flock.get_editor_property("Flushes") > 0, 10, "Walking up did not flush the flock")
        yield from seconds(world, 1.0)
        rising = [b.get_actor_location() for b, _ in birds_of(court)]
        shot = None
        if RHI:  # the take-off, a second after the flush
            c = u.Vector(sum(p.x for p in rising) / len(rising), sum(p.y for p in rising) / len(rising), sum(p.z for p in rising) / len(rising))
            shot = yield from picture(world, eye, c, "4-flushed", 40)
        yield from seconds(world, 2)
        risen = [b.get_actor_location() for b, _ in birds_of(court)]
        moved = sorted((r - s).length() for r, s in zip(risen, seated))
        need(moved[len(moved) // 2] > 150, f"The flushed flock did not leave its spots: median {moved[len(moved) // 2]:.0f} cm")
        out = {"scene": "4-flushed", "flushes": flock.get_editor_property("Flushes"), "offset": round(flock.get_editor_property("Offset"), 2),
               "medianMovedCm": round(moved[len(moved) // 2], 1), "riseCm": round(max(r.z - s.z for r, s in zip(risen, seated)), 1)}
        if shot:
            out["camera"] = shot
        result["scenes"].append(out)
        u.log("LUNDEN_SMALL_BIRDS_SCENE " + json.dumps(out))
        sky.set_editor_properties({"TimeScale": 0})
        # 5. the night: no flock shows at 02:00
        set_clock(2 * 3600)
        yield from seconds(world, .5)
        lit = [b for b in tagged(world, "small-birds:bird") if not b.get_editor_property("hidden")]
        need(not lit, f"{len(lit)} birds show at night")
        result["night"] = {"shown": len(lit)}
        (OUT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_SMALL_BIRDS_PIE_OK " + json.dumps({k: result[k] for k in ("flocks", "night")}))
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
