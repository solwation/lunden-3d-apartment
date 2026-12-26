"""#3335: swimming along the whole of Höje å (site.riverSwim.chain), not only #2358's reference reach.

Run with run-tests.ps1 -WithRhi -FixedFps 20 -ExtraArgs -d3d12, as test_river_swim.py. At each of PLACES (web plan x, z:
upstream of the bridges and twice downstream of them) the ordinary player walks from the bank into the water with W, is
carried by the current down its piece, strokes downstream across the joins of several pieces, dives with Left Ctrl and
comes up, and climbs out on the bank it faces. One picture per place from the swimmer's eye looking downstream
(swim-<name>.png), for the web pair from tests/swim-chain-web.cjs. Also: the current stops at the upstream reach's
closed end before the road bridge. The game's save slots are moved aside and put back (save_isolation, #2311).
"""

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

MAP = "/Game/Lunden/Maps/L_Lunden"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
WORLDS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
OUT = PROJECT / "Saved/RiverSwimChain3335"
DRY, SURFACE, CLIMB = range(3)
# web plan (x, z): the same places as tests/swim-chain-web.cjs
PLACES = {"upstream": (244.0, 54.4), "downstream": (-40.0, 147.1), "far-downstream": (-200.0, 215.9)}
u.AutomationScheduler.set_latent_command_timeout(600)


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
    yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= target, span + 8, "gameplay frames")


def floor(world, pawn, point, ceiling=220):
    top, bottom = point + u.Vector(0, 0, ceiling), point - u.Vector(0, 0, 600)
    hit = u.SystemLibrary.line_trace_single_by_profile(world, top, bottom, "Pawn", False, [pawn], u.DrawDebugTrace.NONE, True)
    if isinstance(hit, tuple):
        hit = hit[-1] if hit[0] else None
    parts = hit.to_tuple() if hit else None
    assert parts and parts[0], f"No ordinary pawn floor at {point}"
    return parts[5]


def place(world, pawn, point, ceiling=220):
    contact = floor(world, pawn, point, ceiling)
    half = pawn.capsule_component.get_scaled_capsule_half_height()
    pawn.set_actor_location(u.Vector(contact.x, contact.y, contact.z + half + 3), False, True)
    pawn.character_movement.stop_movement_immediately()
    yield from advance(world, .32)
    assert pawn.character_movement.is_moving_on_ground(), f"No ordinary walking at {contact}"
    return contact.z


def look(pc, heading, pitch=0):
    pc.set_control_rotation(u.Rotator(yaw=math.degrees(math.atan2(heading.y, heading.x)), pitch=pitch, roll=0))


def nearest(chain, x, y):
    """The chain piece nearest (x, y) (Unreal cm, plan) and the point's along / across on it."""
    best = None
    for k, row in enumerate(chain):
        a, b = row["a"], row["b"]
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        t = max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / (length * length)))
        d = math.hypot(x - a[0] - t * dx, y - a[1] - t * dy)
        if best is None or d < best[0]:
            best = (d, k, length)
    return best[1], best[2]


def frame(row):
    a, b = u.Vector(*row["a"]), u.Vector(*row["b"])
    span = u.Vector(b.x - a.x, b.y - a.y, 0)
    length = span.length()
    down = u.Vector(span.x / length, span.y / length, 0)
    return a, b, down, u.Vector(-down.y, down.x, 0), length


@u.AutomationScheduler.add_latent_command
def run():
    assert "-d3d12" in u.SystemLibrary.get_command_line().lower(), "run with run-tests.ps1 -ExtraArgs -d3d12"
    OUT.mkdir(parents=True, exist_ok=True)
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["site"]["riverSwim"]
    chain = spec["chain"]
    editor = u.EditorLoadingAndSavingUtils.load_map(MAP)
    sky, = u.GameplayStatics.get_all_actors_of_class(editor, u.load_class(None, SKY))
    sky.set_editor_properties({"UseClock": False, "Hour": 14., "Month": 6, "Day": 15, "TimeScale": 0.,
                               "Rain": 0., "Snow": 0., "Wet": 0.})
    isolation = save_isolation.isolate()
    LEVELS.editor_request_begin_play()
    world = pc = None
    result = {"places": {}, "checks": []}

    def check(name, passed, **details):
        result["checks"].append({"name": name, "passed": bool(passed), **details})
        if not passed:
            raise AssertionError(f"{name}: {details}")

    try:
        world = yield from until(WORLDS.get_game_world, 35, "ordinary game map")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), 15, "the ordinary player")
        pc = pawn.get_controller()
        stations = yield from until(lambda: u.GameplayStatics.get_all_actors_with_tag(world, "river-swim:local"), 8, "the swim actor")
        station = stations[0]
        warm = u.GameplayStatics.get_time_seconds(world) + 2.0
        yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= warm, 120, "the game warmed up")

        def get(name):
            return station.get_editor_property(name)

        def water_at(point):
            k, _ = nearest(chain, point.x, point.y)
            a, b, down, _, length = frame(chain[k])
            t = max(0.0, min(1.0, (point - a).dot(down) / length))
            return a.z + (b.z - a.z) * t

        def shot(name):
            for _ in range(14):
                yield
            picture = OUT / (name + ".png")
            picture.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(world, f'shot showui filename="{picture.as_posix()}" -nosuffix', pc)
            yield from until(lambda: picture.is_file() and picture.stat().st_size > 32, 12, name)
            return viewport_capture.verify(picture, None)

        for name, (wx, wz) in PLACES.items():
            k, _ = nearest(chain, wx * 100, wz * 100)
            row = chain[k]
            a, b, down, cross, length = frame(row)
            middle = a + (b - a) * .5
            side = 1 if row["bankCm"][1] else -1
            bank_cm = row["bankCm"][1 if side > 0 else 0]
            heading_in = u.Vector(-cross.x * side, -cross.y * side, 0)
            entry = yield from place(world, pawn, middle + cross * (side * (bank_cm + 45)))
            look(pc, heading_in)
            key(world, pc, "W", True)
            yield from until(lambda: get("Phase") == SURFACE, 12, f"{name}: W from the bank into the water")
            key(world, pc, "W", False)
            yield from until(lambda: pawn.get_last_movement_input_vector().length() == 0, 5, "the released W ends the stroke")
            # to the centre line, where tests/swim-chain-web.cjs puts the web swimmer (a correction, as test_river_dive's)
            at = pawn.get_actor_location()
            k_at, _ = nearest(chain, at.x, at.y)
            a_at, _, _, cross_at, _ = frame(chain[k_at])
            pawn.set_actor_location(at - cross_at * (at - a_at).dot(cross_at), False, True)
            yield from advance(world, .2)
            # the current down this piece
            first, t0 = pawn.get_actor_location(), u.GameplayStatics.get_time_seconds(world)
            yield from advance(world, 1.2)
            moved = pawn.get_actor_location() - first
            elapsed = u.GameplayStatics.get_time_seconds(world) - t0
            here = pawn.get_actor_location()
            k_here, _ = nearest(chain, here.x, here.y)
            current_down = frame(chain[k_here])[2]
            check(f"{name}: the current carries the swimmer downstream", abs(moved.dot(current_down) / elapsed - spec["currentCmPerSec"]) < 5
                  and get("Phase") == SURFACE, cmPerSecond=moved.dot(current_down) / elapsed)
            float_eye = pc.player_camera_manager.get_camera_location().z - water_at(here)
            check(f"{name}: the floating eye", abs(float_eye - spec["eyeCm"]) <= spec["bobCm"] + 3, eyeOverWaterCm=float_eye)
            look(pc, current_down, -4)
            picture = yield from shot("swim-" + name)
            # strokes downstream over the next pieces' joins
            start, piece0 = pawn.get_actor_location(), k_here
            key(world, pc, "W", True)
            yield from advance(world, 6.0)
            key(world, pc, "W", False)
            end = pawn.get_actor_location()
            k_end, _ = nearest(chain, end.x, end.y)
            travelled = (end - start).length()
            check(f"{name}: swimming downstream crosses into the next pieces", get("Phase") == SURFACE and k_end > piece0
                  and travelled > 0.8 * 6.0 * (spec["strokeCmPerSec"] + spec["currentCmPerSec"]) * .8,
                  fromPiece=piece0, toPiece=k_end, travelledCm=travelled)
            yield from until(lambda: pawn.get_last_movement_input_vector().length() == 0, 5, "the released W ends the stroke")
            # a dive with Left Ctrl and back up
            key(world, pc, "LeftControl", True)
            yield from until(lambda: get("Depth") > 0, 5, f"{name}: Left Ctrl dives")
            # down to the bed's limit there (river_dive.py diveMax: the eye eyeOverBed over the traced bed)
            yield from until(lambda: get("MaxDepth") > 0 and abs(get("Depth") - get("MaxDepth")) < 1, 8, f"{name}: down to the bed's limit")
            deepest, under = get("Depth"), get("Diving")
            key(world, pc, "LeftControl", False)
            yield from until(lambda: get("Depth") == 0, 8, f"{name}: back at the surface")
            check(f"{name}: dives to the bed's limit and surfaces", deepest > 0 and get("Phase") == SURFACE, depthCm=deepest,
                  bedDepthCm=get("BedDepth"), under=under)
            # out on the bank it faces
            here = pawn.get_actor_location()
            k_out, _ = nearest(chain, here.x, here.y)
            out_row = chain[k_out]
            _, _, _, cross_out, _ = frame(out_row)
            side_out = 1 if out_row["bankCm"][1] else -1
            look(pc, u.Vector(cross_out.x * side_out, cross_out.y * side_out, 0))
            key(world, pc, "W", True)
            yield from until(lambda: get("Phase") == CLIMB, 12, f"{name}: pushing into the bank starts the climb")
            yield from until(lambda: get("Phase") == DRY, 8, f"{name}: the climb reaches the dry bank")
            key(world, pc, "W", False)
            yield from advance(world, .32)
            landing = pawn.get_actor_location()
            ground = floor(world, pawn, landing).z
            check(f"{name}: walking on the dry bank", pawn.character_movement.is_moving_on_ground()
                  and ground >= water_at(landing) + spec["bankDryCm"] - 5, groundOverWaterCm=ground - water_at(landing))
            result["places"][name] = {"piece": k, "entryGroundCm": entry, "floatEyeCm": float_eye, "image": picture,
                                      "downstreamCm": travelled, "pieces": [piece0, k_end], "depthCm": deepest,
                                      "exitOverWaterCm": ground - water_at(landing)}

        # the upstream reach's closed end before the road bridge: the current holds the swimmer there
        tail = next(k for k, row in enumerate(chain) if row["tail"])
        a, b, down, cross, length = frame(chain[tail])
        side = 1 if chain[tail]["bankCm"][1] else -1
        yield from place(world, pawn, a + (b - a) * .5 + cross * (side * (chain[tail]["bankCm"][1 if side > 0 else 0] + 45)))
        look(pc, u.Vector(-cross.x * side, -cross.y * side, 0))
        key(world, pc, "W", True)
        yield from until(lambda: get("Phase") == SURFACE, 12, "W into the water at the bridge's reach end")
        key(world, pc, "W", False)
        yield from advance(world, length / spec["currentCmPerSec"] + 3)
        held = (pawn.get_actor_location() - a).dot(down)
        check("the current stops at the reach's end before the bridge", get("Phase") == SURFACE and held <= length + 2,
              alongCm=held, pieceCm=length)
        result["passed"] = sum(c["passed"] for c in result["checks"])
        (OUT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_RIVER_SWIM_CHAIN_TEST_OK " + json.dumps({"passed": result["passed"]}))
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        if world and pc:
            key(world, pc, "W", False)
            key(world, pc, "LeftControl", False)
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, WORLDS)
