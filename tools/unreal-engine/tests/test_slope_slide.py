"""#3043: sliding down steep ground in the Höje å valley (#1281, src/farwalk.js slideAt, src/player.js Player.slideStep) on the
stock L_Lunden (-WithRhi -FixedFps 20).

tools/unreal-engine/slope-contract.json's spots in three bands of gradient. The drawn ground (the site collision) departs
from the web's groundY in places by some decimetres, so the test first runs the web's rule (slideAt / slideStep, every
0.05 s, the frame time of -FixedFps 20) on Unreal's own ground, traced, from each candidate, and takes the first that
slides at least a metre there (steep: gradient over 1.0, steeper than Unreal's default walkable floor; between: ~0.8,
which Unreal's walk used to climb) or stays within the gentle band (~0.5). The player is put down there with no input and
its feet followed for 3 s: the steep and between spots slide down the fall line at up to slideSpeed and come to rest
where the rule does; the gentle one stays put. Then W straight up the steep bank for 1.5 s gains no height, and the
walkable floor angle is the contract's on the valley's ground and the player's own again on the courtyard. The contract's
probes (449 spots over the slide zone) say how often the traced ground decides as the web's does. Pictures before and
during the slide.
Writes Saved/SlopeSlide3043/result.json; logs LUNDEN_SLOPE_SLIDE_OK.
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
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

C = json.loads((REPO / "tools/unreal-engine/slope-contract.json").read_text(encoding="utf-8"))
MAP = "/Game/Lunden/Maps/L_Lunden"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
OUT = PROJECT / "Saved/SlopeSlide3043"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(300)
world = u.EditorLoadingAndSavingUtils.load_map(MAP)
sky, = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, SKY))
sky.set_editor_properties({"UseClock": False, "Hour": 14., "Month": 6, "Day": 15, "TimeScale": 0., "Rain": 0., "Snow": 0., "Wet": 0.})
result = {"engine": u.SystemLibrary.get_engine_version(), "checks": {}, "runs": {}, "shots": {}}
failures = []
FIXTURE = {f["name"]: f for f in C["fixtures"]}


def check(name, ok, **detail):
    result["checks"][name] = {"ok": bool(ok), **detail}
    u.log(f"LUNDEN_SLOPE_SLIDE {name}: {'ok' if ok else 'FAILED'} {detail}")
    if not ok:
        failures.append(f"{name}: {detail}")


def until(get, wait, what):
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        value = get()
        if value:
            return value
        yield
    raise RuntimeError(f"Timed out: {what}")


def off_path(point, pts):
    """The horizontal distance (cm) from `point` to a path (Unreal [X, Y, Z] points, as a polyline)."""
    best = math.inf
    for a, b in zip(pts, pts[1:] or pts):
        ax, ay, bx, by = a[0], a[1], b[0], b[1]
        dx, dy = bx - ax, by - ay
        k = 0.0 if dx * dx + dy * dy < 1e-9 else max(0.0, min(1.0, ((point[0] - ax) * dx + (point[1] - ay) * dy) / (dx * dx + dy * dy)))
        best = min(best, math.hypot(point[0] - ax - k * dx, point[1] - ay - k * dy))
    return best


U, W = C["unreal"], C["walk"]


def in_zone(x, y):
    """slope_slide.py InZone: south of SplitY, or east of OpenX and south of the upstream zone's edge in that column."""
    edge = U["zoneEdgeY"]
    i = max(0, min(len(edge) - 1, round((x - U["openX"]) / 100)))
    return y > U["splitY"] or (x >= U["openX"] and y >= edge[i])


@u.AutomationScheduler.add_latent_command
def run():
    OUT.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()  # (the game starts at START, and the user's save stays theirs)
    LEVELS.editor_request_begin_play()
    game = pc = None
    try:
        game = yield from until(EDITOR.get_game_world, 60, "PIE world")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(game, 0), 20, "the player")
        pc = pawn.get_controller()
        slope = yield from until(lambda: (u.GameplayStatics.get_all_actors_with_tag(game, "slope-slide:1281") or [None])[0], 10, "the slope slide")
        move = pawn.character_movement

        def now():
            return u.GameplayStatics.get_time_seconds(game)

        def wait(seconds):
            end = now() + seconds
            yield from until(lambda: now() >= end, seconds + 30, "game time")

        def key(name, down):
            u.SystemLibrary.execute_console_command(game, f"Input.+key {name} 1" if down else f"Input.-key {name}", pc)

        def get(name):
            return slope.get_editor_property(name)

        def half():
            return pawn.capsule_component.get_scaled_capsule_half_height()

        def feet():
            at = pawn.get_actor_location()
            return [at.x, at.y, at.z - half()]

        def place(xyz, yaw, pitch=-10):
            move.stop_movement_immediately()
            pawn.set_actor_location(u.Vector(xyz[0], xyz[1], xyz[2] + 3 + half()), False, True)
            pc.set_control_rotation(u.Rotator(yaw=yaw, pitch=pitch, roll=0))

        def shot(name):
            for _ in range(8):
                yield
            picture = OUT / (name + ".png")
            picture.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(game, f'shot showui filename="{picture.as_posix()}" -nosuffix', pc)
            yield from until(lambda: picture.is_file() and picture.stat().st_size > 32, 15, name)
            result["shots"][name] = viewport_capture.verify(picture, None)

        warm = now() + 2.0
        yield from until(lambda: now() >= warm, 240, "warm-up")
        result["baseWalkable"] = get("BaseWalkable")  # (the player's own, read before its first change)

        def ground(x, y, z):
            """The site's ground collision under (x, y) near height z (slope_slide.py Ground), else None."""
            above = u.Vector(x, y, z + 100)
            hit = u.SystemLibrary.line_trace_single(game, above, above - u.Vector(0, 0, 300), u.TraceTypeQuery.ECC_VISIBILITY,
                                                    False, [pawn], u.DrawDebugTrace.NONE, True)
            if isinstance(hit, tuple):
                hit = hit[-1] if hit[0] else None
            hit = hit.to_tuple() if hit else None
            if not hit or not hit[0] or not hit[9] or not hit[9].actor_has_tag("derived:site-collision"):
                return None
            return hit[5].z

        def slope_at(x, y, z):
            h = U["sampleCm"]
            q = [ground(x + h, y, z), ground(x - h, y, z), ground(x, y + h, z), ground(x, y - h, z)]
            if None in q:
                return None
            gx, gy = (q[0] - q[1]) / (2 * h), (q[2] - q[3]) / (2 * h)
            return gx, gy, math.hypot(gx, gy)

        def rule(x, y, z, seconds=3.0, dt=0.05):
            """slideAt / slideStep with no input on the traced ground, every dt: Unreal [X, Y, Z] feet."""
            v, sliding, d, out, t = 0.0, False, None, [], 0.0
            while t <= seconds + 1e-9:
                z = ground(x, y, z) if ground(x, y, z) is not None else z
                out.append([x, y, z])
                q = slope_at(x, y, z) if in_zone(x, y) else None
                limit = W["maxSlope"] * (W["slideOut"] if sliding else 1)
                if q and q[2] > limit:
                    sliding, d = True, (-q[0] / q[2], -q[1] / q[2])
                    v = min(U["slideSpeedCm"], v + U["slideAccelCm"] * dt)
                else:
                    sliding = False
                    v = max(0.0, v - 2 * U["slideAccelCm"] * dt) if d else 0.0
                if d:
                    x, y = x + d[0] * v * dt, y + d[1] * v * dt
                t += dt
            return out

        # the probes: how often the traced ground decides as the web's
        agree = measured = 0
        for probe in C["probes"]:
            x, y, z = probe["unreal"]
            q = slope_at(x, y, z)
            if q is None:
                continue
            measured += 1
            agree += (q[2] > W["maxSlope"]) == probe["slides"]
        result["probes"] = {"measured": measured, "agree": agree, "of": len(C["probes"])}
        check("probes_agree", measured > 0.9 * len(C["probes"]) and agree > 0.75 * measured, **result["probes"])

        def choose(name):
            """The first candidate that slides at least a metre under the rule on Unreal's ground (gentle: within its band)."""
            tried = result.setdefault("tried", {}).setdefault(name, [])
            for f in FIXTURE[name]["candidates"]:
                x, y, z = f["startUnreal"]
                q = slope_at(x, y, z)
                if q is None:
                    tried.append({"start": f["startUnreal"], "unrealSlope": None})
                    continue
                path = rule(x, y, z)
                travel = math.hypot(path[-1][0] - x, path[-1][1] - y)
                tried.append({"start": f["startUnreal"], "webSlope": f["webSlope"], "unrealSlope": round(q[2], 3),
                              "ruleTravelCm": round(travel, 1), "webTravelCm": round(f["travel"] * 100, 1)})
                if name == "gentle" and 0.4 < q[2] < W["maxSlope"] * W["slideOut"] and travel == 0:
                    return f, q, path
                # (steep: steeper than Unreal's default walkable floor, tan 44.765 degrees)
                if name == "steep" and q[2] > 0.995 and travel > 60 or name == "between" and W["maxSlope"] < q[2] < .95 and travel > 100:
                    return f, q, path
            return None, None, None

        def ride(f, seconds=3.0, picture=None):
            """Put down on the spot with no input; the feet every frame for `seconds`."""
            down = f["downhill"]
            side = math.degrees(math.atan2(down[1], down[0])) + 90  # (looking across the fall line)
            place(f["startUnreal"], side)
            track, seen, fastest, start = [], False, 0.0, now()
            took = picture is None
            while now() - start < seconds:
                p = feet()
                track.append({"t": round(now() - start, 3), "feet": [round(v, 1) for v in p], "sliding": get("Sliding"),
                              "v": round(get("SlideV"), 1), "slope": round(get("Slope"), 3)})
                seen = seen or get("Sliding")
                fastest = max(fastest, get("SlideV"))
                if not took and now() - start >= 0.35:
                    took = True
                    u.GameplayStatics.set_game_paused(game, True)
                    yield from shot(picture)
                    u.GameplayStatics.set_game_paused(game, False)
                yield
            return track, seen, fastest

        # 1. the steep bank and 2. between the web's limit and Unreal's default walkable floor
        chosen = {}
        for name in ("steep", "between", "gentle"):
            f, q, path = choose(name)
            chosen[name] = f
            result["runs"][name] = {"start": f and f["startUnreal"], "webSlope": f and f["webSlope"], "unrealSlope": q and round(q[2], 3),
                                    "rule": path and [[round(v, 1) for v in p] for p in path[::2]]}
            check(f"{name}_spot", f is not None, candidates=len(FIXTURE[name]["candidates"]))
        if None in chosen.values():
            raise RuntimeError("no spot for every band: " + ", ".join(k for k, v in chosen.items() if v is None))
        f = chosen["steep"]
        place(f["startUnreal"], math.degrees(math.atan2(f["downhill"][1], f["downhill"][0])) + 90)
        move.disable_movement()  # (still for the picture before)
        yield from wait(0.4)
        yield from shot("unreal-steep-before")
        move.set_movement_mode(u.MovementMode.MOVE_WALKING)
        for name in ("steep", "between"):
            f = chosen[name]
            if f is None:
                continue
            track, seen, fastest = yield from ride(f, picture="unreal-steep-sliding" if name == "steep" else None)
            result["runs"][name]["track"] = track
            want = rule(*f["startUnreal"])
            end, rest = track[-1]["feet"], want[-1]
            worst = max(off_path(s["feet"], want) for s in track)
            web = max(off_path(s["feet"], [x["unreal"] for x in f["samples"]]) for s in track)
            miss = math.hypot(end[0] - rest[0], end[1] - rest[1])
            check(f"{name}_slides", seen and abs(fastest - U["slideSpeedCm"]) < 1, sliding=seen, fastest=round(fastest, 1))
            check(f"{name}_path", worst < 15, worstCm=round(worst, 1), offWebPathCm=round(web, 1))
            check(f"{name}_rest", miss < 20 and not track[-1]["sliding"], missCm=round(miss, 1),
                  travelCm=round(math.hypot(end[0] - f["startUnreal"][0], end[1] - f["startUnreal"][1]), 1),
                  ruleTravelCm=round(math.hypot(rest[0] - f["startUnreal"][0], rest[1] - f["startUnreal"][1]), 1),
                  webTravelCm=round(f["travel"] * 100, 1))
            check(f"{name}_walkable", get("Steep") and abs(move.get_walkable_floor_angle() - U["walkableDeg"]) < .01,
                  angle=move.get_walkable_floor_angle())

        # 3. the gentle slope: no slide
        f = chosen["gentle"]
        if f is not None:
            track, seen, _ = yield from ride(f, 1.5)
            result["runs"]["gentle"]["track"] = track
            start = f["startUnreal"]
            moved = max(math.hypot(s["feet"][0] - start[0], s["feet"][1] - start[1]) for s in track)
            check("gentle_stays", not seen and moved < 5, movedCm=round(moved, 1), slope=track[-1]["slope"])

        # 4. W straight up the steep bank: no height gained
        f = chosen["steep"]
        up = math.degrees(math.atan2(-f["downhill"][1], -f["downhill"][0]))
        place(f["startUnreal"], up, 0)
        yield from wait(0.15)
        top = feet()[2]
        highest = top
        key("W", True)
        end_at = now() + 1.5
        while now() < end_at:
            highest = max(highest, feet()[2])
            yield
        key("W", False)
        check("no_climb", highest - top < 6, gainedCm=round(highest - top, 1))

        # 5. off the valley (the courtyard, north of z 60 m): the player's own walkable floor again
        place([-2800, 3000, 20], 0)
        yield from wait(0.5)
        check("courtyard_own_angle", not get("Steep") and abs(move.get_walkable_floor_angle() - result["baseWalkable"]) < .01
              and result["baseWalkable"] < 50, angle=move.get_walkable_floor_angle(), base=result["baseWalkable"])
    except Exception as e:
        failures.append(f"exception: {e!r}")
        raise
    finally:
        if game and pc:
            u.SystemLibrary.execute_console_command(game, "Input.-key W", pc)
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_SLOPE_SLIDE_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_SLOPE_SLIDE_OK")
