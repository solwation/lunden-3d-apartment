"""#2945: the gulls by the sky hour: every gull of the web's flock at the pose the web's own Birds and GullRoost give for that
moment (gull-day.mjs `checks`: circling, gliding down, standing on a roof ridge or a river bank, rising), as a player joining then
sees it; a standing gull flushed by a player walking up and rising away; none at night; with PIE pictures (the web halves:
tests/gulls-web.cjs)."""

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

OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "Gulls2945"
MAP = "/Game/Lunden/Maps/L_Lunden"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
TOL_CM = 8.0  # (the sky's Hour carries the clock: a float hour is a few ms off, a circling gull flies 6-10 m/s)
TOL_DEG = 2.0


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


def axes(rot):
    """The bill (local +Y) and up (local +Z) of a rotator."""
    r = u.Rotator(pitch=rot[0], yaw=rot[1], roll=rot[2]) if isinstance(rot, (list, tuple)) else rot
    return u.MathLibrary.get_right_vector(r), u.MathLibrary.get_up_vector(r)


def angle(a, b):
    return math.degrees(math.acos(max(-1.0, min(1.0, a.dot(b)))))


def picture(world, eye, target, name, fov=30):
    view = one(world, "test:2945g-camera")
    turn = u.MathLibrary.find_look_at_rotation(eye, target)
    view.set_actor_location_and_rotation(eye, turn, False, True)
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
    return {"eyeCm": [eye.x, eye.y, eye.z], "targetCm": [target.x, target.y, target.z], "horizontalFov": fov}


u.AutomationScheduler.set_latent_command_timeout(600)


@u.AutomationScheduler.add_latent_command
def run():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["site"]["smallBirds"]["gulls"]
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    need(source_world, "Could not load the normal player map")
    sky = one(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 7, "Day": 15, "Hour": 13,
                               "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        view.tags = [u.Name("test:2945g-camera")]
        view.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    OUT.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    result = {"engine": u.SystemLibrary.get_engine_version(), "gulls": len(spec["gulls"]), "checks": [], "scenes": []}
    try:
        LEVELS.editor_request_begin_play()
        world = yield from await_value(EDITOR.get_game_world, 35, "The normal map did not start PIE")
        days = yield from await_value(lambda: len(tagged(world, "gulls:day")) == len(spec["gulls"]) and tagged(world, "gulls:day"),
                                      30, "The gulls did not stream")
        pawn = yield from await_value(lambda: u.GameplayStatics.get_player_character(world, 0), 25, "No normal player")
        sky = one(world, "lunden:sky")
        centre = u.Vector(*spec["centreCm"])

        def set_clock(t):
            sky.set_editor_properties({"Hour": t / 3600})
            sky.call_method("UpdateSky")

        def stand(where):
            pawn.set_actor_location(where, False, True)
            pawn.character_movement.stop_movement_immediately()

        def far_from(point):
            """A place near the flock's centre on the ground, at least 30 m across from `point` (no flush)."""
            for dx, dy in ((0, 0), (3000, 0), (-3000, 0), (0, 3000), (0, -3000)):
                p = u.Vector(centre.x + dx, centre.y + dy, 0)
                if u.Vector(p.x - point.x, p.y - point.y, 0).length() > 3000:
                    hit = u.SystemLibrary.line_trace_single(world, p + u.Vector(0, 0, 5000), p - u.Vector(0, 0, 2000),
                                                            u.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [pawn], u.DrawDebugTrace.NONE, True)
                    z = hit.to_tuple()[4].z if hit and hit.to_tuple()[0] else 0
                    return u.Vector(p.x, p.y, z + 120)
            return u.Vector(centre.x, centre.y, 200)

        bird = lambda i: one(world, f"gull:{i}")  # noqa: E731
        day = lambda i: one(world, f"gull-day:{i}")  # noqa: E731
        need(all(bird(i) and day(i) for i in range(len(spec["gulls"]))), "A gull lost its bird or its day")

        # 1. every check pose of the web (a player joining at that moment sees each gull where the web puts it)
        worst_cm = worst_deg = 0.0
        for c in spec["checks"]:
            g = day(c["gull"])
            g.set_editor_properties({"Flushing": False, "FlushK": -1})
            stand(far_from(u.Vector(*c["cm"])))
            set_clock(c["t"])
            yield from seconds(world, .25)
            b = bird(c["gull"])
            if spec["gulls"][c["gull"]]["high"] and b.get_editor_property("hidden"):
                result["checks"].append({"gull": c["gull"], "what": c["what"], "hiddenByCloud": True})  # (birds.js uHigh: the cloud deck)
                continue
            need(not b.get_editor_property("hidden"), f"gull {c['gull']} {c['what']}: hidden by day")
            here = b.get_actor_location()
            off = (here - u.Vector(*c["cm"])).length()
            got, want = axes(b.get_actor_rotation()), axes(c["rot"])
            # (an export before the checks' moments were rounded: `t` is the moment to 0.01 s, so allow the gull's travel in 5 ms)
            set_clock(c["t"] + 0.05)
            yield from seconds(world, .1)
            speed = (b.get_actor_location() - here).length() / 0.05
            allow = TOL_CM + speed * 0.006
            turn = max(angle(got[0], want[0]), angle(got[1], want[1]))
            worst_cm, worst_deg = max(worst_cm, off), max(worst_deg, turn)
            row = {"gull": c["gull"], "what": c["what"], "kind": c["kind"], "t": c["t"], "offCm": round(off, 2), "turnDeg": round(turn, 2),
                   "standing": g.get_editor_property("Standing"), "cmPerS": round(speed, 1)}
            result["checks"].append(row)
            need(off < allow and turn < TOL_DEG, f"gull {c['gull']} {c['what']} at {c['t']} s: {off:.1f} cm, {turn:.1f} deg from the web's pose")
            need(row["standing"] == c["standing"], f"gull {c['gull']} {c['what']}: standing {row['standing']}, the web {c['standing']}")
        result["worstCm"], result["worstDeg"] = round(worst_cm, 2), round(worst_deg, 2)
        u.log(f"LUNDEN_GULLS_CHECKS {len(spec['checks'])} poses, worst {worst_cm:.2f} cm, {worst_deg:.2f} deg")

        # 2. pictures: a gull standing on a roof ridge, one on the river bank, the flock circling over the block
        if RHI:
            for kind in ("roof", "bank"):
                c = next((q for q in spec["checks"] if q["what"] == "stand" and q["kind"] == kind), None)
                if not c:
                    continue
                stand(far_from(u.Vector(*c["cm"])))
                set_clock(c["t"])
                yield from seconds(world, .25)
                at = bird(c["gull"]).get_actor_location()
                look = axes(c["rot"])[0]
                # (the roof from in front and a little above; the bank from above, under the park's crowns)
                eye = at + (u.Vector(look.x * 600 - look.y * 300, look.y * 600 + look.x * 300, 150) if kind == "roof"
                            else u.Vector(look.x * 160, look.y * 160, 260))
                shot = yield from picture(world, eye, at, f"{'1' if kind == 'roof' else '2'}-standing-{kind}", 25 if kind == "roof" else 45)
                result["scenes"].append({"scene": f"standing-{kind}", "gull": c["gull"], "t": c["t"], "camera": shot})
            t = 13 * 3600 + 7
            set_clock(t)
            stand(u.Vector(centre.x, centre.y, 200))
            yield from seconds(world, .25)
            # the lowest circling gull, from behind and above it (the block below)
            i, at = min(((i, bird(i).get_actor_location()) for i, g in enumerate(spec["gulls"])
                         if not g["high"] and not day(i).get_editor_property("InCycle")), key=lambda q: q[1].z)
            eye = at + u.Vector(-1200, -1200, 500)
            shot = yield from picture(world, eye, at, "3-circling", 30)
            result["scenes"].append({"scene": "circling", "gull": i, "t": t, "camera": shot})

        # 3. the flush: the player walks up to a gull standing on the bank; it rises away and back into its circle
        c = next((q for q in spec["checks"] if q["what"] == "stand" and q["kind"] == "bank"), None) or \
            next(q for q in spec["checks"] if q["what"] == "stand")
        g, b = day(c["gull"]), bird(c["gull"])
        g.set_editor_properties({"Flushing": False, "FlushK": -1, "Flushes": 0})
        spot = u.Vector(*c["cm"])
        stand(far_from(spot))
        set_clock(c["t"])
        yield from seconds(world, .3)
        need(g.get_editor_property("Flushes") == 0 and g.get_editor_property("Standing"), "The gull did not stand or flushed with the player away")
        stand(spot + u.Vector(-400, 0, 150))
        yield from await_value(lambda: g.get_editor_property("Flushes") > 0, 10, "Walking up did not flush the standing gull")
        set_clock(c["t"] + 4.5)  # (half the take-off)
        yield from seconds(world, .25)
        half = b.get_actor_location()
        set_clock(c["t"] + 30)
        yield from seconds(world, .25)
        later = b.get_actor_location()
        rose = half.z - spot.z
        need(rose > 100 and not g.get_editor_property("Standing"), f"The flushed gull did not rise: {rose:.0f} cm")
        need((later - spot).length() > 1000, "The flushed gull did not fly off into its circle")
        result["flush"] = {"gull": c["gull"], "kind": c["kind"], "riseCmAtHalf": round(rose, 1), "awayCmAfter30s": round((later - spot).length(), 1)}

        # 4. the night: no gull at 02:00
        set_clock(2 * 3600)
        yield from seconds(world, .5)
        lit = [x for x in tagged(world, "gulls:bird") if not x.get_editor_property("hidden")]
        need(not lit, f"{len(lit)} gulls show at night")
        result["night"] = {"shown": len(lit)}
        (OUT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_GULLS_PIE_OK " + json.dumps({k: result[k] for k in ("gulls", "worstCm", "worstDeg", "flush", "night")}))
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
