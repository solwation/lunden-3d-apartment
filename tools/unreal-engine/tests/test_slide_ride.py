"""#2708: the courtyard slide ride (src/slidemovement.js) with the ordinary Windows controls on the stock L_Lunden (-WithRhi).

W up to the ladder, the view on the ladder's pick box ("Klättra upp och åk rutschkanan · E"), E: the ride climbs the ladder,
sits on the deck, slides down the chute and puts the player off past its end, walking again. The feet and the eye along the
way are compared with tools/unreal-engine/slide-contract.json's ride from the ladder (the web's slideSample) at the same
ride time, after the approach leg (which starts wherever the player stood); the view at the start (east, R.pitch down), the
phases in order, the exit spot, walking and the standing eye again. Then a ride cancelled with Space halfway (back where it
began) and E from the wrong side (the web's blocked line). Pictures on the ladder, on the deck, in the chute and after it.
Writes Saved/SlideRide2708/result.json; logs LUNDEN_SLIDE_RIDE_OK.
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
import viewport_capture  # noqa: E402

C = json.loads((REPO / "tools/unreal-engine/slide-contract.json").read_text(encoding="utf-8"))
MAP = "/Game/Lunden/Maps/L_Lunden"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
OUT = PROJECT / "Saved/SlideRide2708"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(300)
world = u.EditorLoadingAndSavingUtils.load_map(MAP)
sky, = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, SKY))
sky.set_editor_properties({"UseClock": False, "Hour": 14., "Month": 6, "Day": 15, "TimeScale": 0., "Rain": 0., "Snow": 0., "Wet": 0.})
# #3044: an obstacle for the free-path check, kept far below the world until the test puts it between a player and the ladder
block = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, -20000))
block.static_mesh_component.set_static_mesh(u.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube.Cube"))
block.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)  # (the test moves it in play)
block.static_mesh_component.set_collision_profile_name("BlockAll")
block.set_actor_scale3d(u.Vector(0.1, 1.2, 0.3))  # (30 cm high: in the way of the feet, not of the view)
block.tags = [u.Name("test:slide-block")]
result = {"engine": u.SystemLibrary.get_engine_version(), "checks": {}, "samples": [], "shots": {}}
failures = []


def check(name, ok, **detail):
    result["checks"][name] = {"ok": bool(ok), **detail}
    u.log(f"LUNDEN_SLIDE_RIDE {name}: {'ok' if ok else 'FAILED'} {detail}")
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


def expected(t):
    """The web's eye (Unreal cm) at ride time t on the ride from the ladder (linear between the 0.05 s samples)."""
    s = C["rides"][0]["samples"]
    i = min(int(t / .05), len(s) - 2)
    a, b, k = s[i], s[i + 1], (t - s[i]["t"]) / .05
    return [a["eyeAt"][j] + (b["eyeAt"][j] - a["eyeAt"][j]) * max(0, min(1, k)) for j in range(3)], b["phase"]


@u.AutomationScheduler.add_latent_command
def run():
    OUT.mkdir(parents=True, exist_ok=True)
    LEVELS.editor_request_begin_play()
    game = pc = None
    try:
        game = yield from until(EDITOR.get_game_world, 60, "PIE world")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(game, 0), 20, "the player")
        pc = pawn.get_controller()
        slide = yield from until(lambda: (u.GameplayStatics.get_all_actors_with_tag(game, "slide-ride:courtyard") or [None])[0], 10, "the slide ride")

        def now():
            return u.GameplayStatics.get_time_seconds(game)

        def wait(seconds):
            end = now() + seconds
            yield from until(lambda: now() >= end, seconds + 30, "game time")

        def key(name, down):
            u.SystemLibrary.execute_console_command(game, f"Input.+key {name} 1" if down else f"Input.-key {name}", pc)

        def tap(name):
            key(name, True)
            yield
            yield
            key(name, False)

        def get(name):
            return slide.get_editor_property(name)

        def eye_at():
            return pawn.get_actor_location() + u.Vector(0, 0, pawn.get_editor_property("base_eye_height"))

        def look_at(point):
            d = point - pc.player_camera_manager.get_camera_location()
            pc.set_control_rotation(u.Rotator(yaw=math.degrees(math.atan2(d.y, d.x)), pitch=math.degrees(math.atan2(d.z, math.hypot(d.x, d.y))), roll=0))

        def shot(name, each=None, pause=False):
            if pause:  # (the ride stands still for the picture: the editor draws ~8 frames a second here)
                u.GameplayStatics.set_game_paused(game, True)
                result["shots"][name + "@"] = {"elapsed": get("Elapsed"), "phase": get("Phase"), "eye": str(eye_at()),
                                               "camera": str(pc.player_camera_manager.get_camera_location())}
            for _ in range(12):
                if each:
                    each()
                yield
            picture = OUT / (name + ".png")
            picture.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(game, f'shot showui filename="{picture.as_posix()}" -nosuffix', pc)
            yield from until(lambda: picture.is_file() and picture.stat().st_size > 32, 15, name)
            result["shots"][name] = viewport_capture.verify(picture, None)
            if pause:
                u.GameplayStatics.set_game_paused(game, False)

        def place(x, y, yaw):
            half = pawn.capsule_component.get_scaled_capsule_half_height()
            pawn.set_actor_location(u.Vector(x, y, 3 + half), False, True)
            pc.set_control_rotation(u.Rotator(yaw=yaw, pitch=0, roll=0))

        warm = now() + 2.0
        yield from until(lambda: now() >= warm, 240, "warm-up")
        L = C["layout"]
        ladder, deck = u.Vector(*L["ladder"]["unreal"]), u.Vector(*L["deck"]["unreal"])
        standing = pawn.get_editor_property("base_eye_height")

        # 1. W from three metres west of the ladder, up to it; the view on its pick box: the web's words
        place(ladder.x - 300, ladder.y, 0)
        yield from wait(0.6)
        key("W", True)
        yield from until(lambda: pawn.get_actor_location().x >= ladder.x - 60, 10, "walking up to the ladder")
        key("W", False)
        yield from wait(0.4)
        look_at(u.Vector(*C["picks"][0]["centre"]))
        yield from wait(0.3)
        words = f"{C['texts']['verb']} {C['texts']['name']} · E"
        check("prompt", get("LastLine") == words, line=get("LastLine"))
        start_feet = pawn.get_actor_location() - u.Vector(0, 0, pawn.capsule_component.get_scaled_capsule_half_height())
        yield from shot("unreal-ladder")

        # 2. E: the ride, sampled every frame against the web's path
        yield from tap("E")
        yield from until(lambda: get("Active"), 3, "E starts the ride")
        view = pc.get_control_rotation()
        check("view_east_down", abs(view.yaw - C["view"]["yaw"]) < .5 and abs(view.pitch - C["view"]["pitch"]) < .5,
              yaw=view.yaw, pitch=view.pitch)
        phases, track, shots = [], {"worst": 0.0}, {"sit": False, "slide": False}

        def sample():
            if not get("Active"):
                return
            t, at, phase = get("Elapsed"), eye_at(), get("Phase")
            if not phases or phases[-1] != phase:
                phases.append(phase)
            if t >= C["slide"]["ride"]["approach"] + .02:
                want, _ = expected(t)
                miss = math.dist([at.x, at.y, at.z], want)
                track["worst"] = max(track["worst"], miss)
                cam = pc.player_camera_manager.get_camera_location()  # (what the player sees: the last drawn frame)
                seen = math.dist([cam.x, cam.y, cam.z], want)
                track["camera"] = max(track.get("camera", 0.0), seen)
                result["samples"].append({"t": round(t, 3), "phase": phase, "eye": [round(at.x, 1), round(at.y, 1), round(at.z, 1)],
                                          "camera": [round(cam.x, 1), round(cam.y, 1), round(cam.z, 1)],
                                          "web": [round(v, 1) for v in want], "missCm": round(miss, 2), "cameraMissCm": round(seen, 2)})
        while get("Active"):
            sample()
            t, phase = get("Elapsed"), get("Phase")
            if t >= 1.8 and not shots["sit"]:  # (the web's pictures: slide-web.cjs at 1.8 s and 2.2 s into the ride)
                shots["sit"] = True
                yield from shot("unreal-deck", pause=True)
            elif t >= 2.2 and not shots["slide"]:
                shots["slide"] = True
                yield from shot("unreal-chute", pause=True)
            else:
                yield
        worst = track["worst"]
        check("path_matches_web", worst < 4.0 and len(result["samples"]) >= 15, worstCm=round(worst, 2), samples=len(result["samples"]))
        check("camera_follows", track.get("camera", 99) < 4.0, worstCm=round(track.get("camera", 99), 2))
        check("phases", [p for p in phases if p not in ("start",)] == ["approach", "climb", "sit", "slide", "runout", "exit"], phases=phases)
        end = pawn.get_actor_location() - u.Vector(0, 0, pawn.capsule_component.get_scaled_capsule_half_height())
        exit0 = C["exits"][0]
        check("exit_spot", get("Ended") == "complete" and math.hypot(end.x - exit0[0], end.y - exit0[1]) < 3 and abs(end.z - exit0[2]) < 32,
              ended=get("Ended"), feet=[end.x, end.y, end.z])
        yield from wait(0.4)
        moving = pawn.character_movement.is_moving_on_ground()
        check("walking_again", moving and abs(pawn.get_editor_property("base_eye_height") - standing) < .1 and pawn.get_actor_enable_collision(),
              eye=pawn.get_editor_property("base_eye_height"), standing=standing, moving=moving, collision=pawn.get_actor_enable_collision())
        before = pawn.get_actor_location()
        key("W", True)
        yield from wait(0.6)
        key("W", False)
        check("walks_off", (pawn.get_actor_location() - before).length() > 50)
        look_at(deck + u.Vector(0, 0, 60))
        yield from shot("unreal-after")

        # 3. cancelled with Space in the climb: back where it began
        place(ladder.x - 60, ladder.y, 0)
        yield from wait(0.6)
        look_at(u.Vector(*C["picks"][0]["centre"]))
        yield from wait(0.3)
        here = pawn.get_actor_location()
        yield from tap("E")
        yield from until(lambda: get("Active") and get("Elapsed") > 0.9, 5, "into the climb")
        yield from tap("SpaceBar")
        yield from until(lambda: not get("Active"), 3, "Space cancels")
        yield from wait(0.3)
        back = pawn.get_actor_location()
        check("cancel_returns", get("Ended") == "abort" and math.hypot(back.x - here.x, back.y - here.y) < 3 and pawn.character_movement.is_moving_on_ground(),
              ended=get("Ended"), moved=math.hypot(back.x - here.x, back.y - here.y))

        # 4. E from the chute's side, east of the deck: the web's blocked line
        place(deck.x + 120, deck.y + 90, 180)
        yield from wait(0.6)
        look_at(u.Vector(*C["picks"][1]["centre"]))
        yield from wait(0.3)
        yield from tap("E")
        yield from wait(0.3)
        check("blocked", get("Ended") == "blocked" and not get("Active") and get("LastLine") == C["texts"]["blocked"], line=get("LastLine"), ended=get("Ended"))
        # 5. (#3044) something in the way between the feet and the ladder's foot: the web's free-path test refuses the start
        # (Begin called directly: the aim and E are step 1's)
        place(ladder.x - 60, ladder.y, 0)
        yield from wait(0.6)
        wall, = u.GameplayStatics.get_all_actors_with_tag(game, "test:slide-block")
        wall.set_actor_location(u.Vector(ladder.x - 20, ladder.y, 15), False, True)
        yield from wait(0.3)
        shut = slide.call_method("Begin")
        check("path_blocked", not shut and not get("Active"), started=shut, wall=str(wall.get_actor_location()))
        if get("Active"):
            slide.call_method("Cancel")
        wall.set_actor_location(u.Vector(0, 0, -20000), False, True)
        yield from wait(0.3)
        free = slide.call_method("Begin")
        check("path_free_again", bool(free) and get("Active"), started=free)
        slide.call_method("Cancel")
        yield from wait(0.3)
        result["startFeet"] = [start_feet.x, start_feet.y, start_feet.z]
    except Exception as e:
        failures.append(f"exception: {e!r}")
        raise
    finally:
        if game and pc:
            for name in ("W", "E", "SpaceBar"):
                u.SystemLibrary.execute_console_command(game, f"Input.-key {name}", pc)
        LEVELS.editor_request_end_play()
        u.get_editor_subsystem(u.EditorActorSubsystem).destroy_actor(block)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_SLIDE_RIDE_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_SLIDE_RIDE_OK")
