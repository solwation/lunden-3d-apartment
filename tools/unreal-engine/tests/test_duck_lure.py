"""#3179: a plain slice of bread in the hand lures a mallard off its baked day on Höje å (src/duckbrain.js DuckBrain.update
with food, duckLureNear), and it walks back to the day (no jump) when the bread is gone; a roosting bird wakes for it.

Copy to Content/Python and run run-tests.ps1 [-WithRhi] with filter Editor.Python.Lunden.test_duck_lure on the composed map.
The slice in the hand is set on BP_LundenSandwich directly, as test_duck_feed.py does. The player stands on the bird's
bank (a dry habitat point of site.riverDucks.lure.grid) 3-6 m from it. Pictures land in Saved/DuckLure3179.
"""

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(project.parents[1] / "tools/unreal-engine/tests"))
sys.path.insert(0, str(project.parents[1] / "tools/unreal-engine/python"))
import save_isolation  # noqa: E402
from png_export import export_png  # noqa: E402

measurements = json.loads((project / "Import/measurements.json").read_text(encoding="utf-8"))
spec = measurements["site"]["riverDucks"]
lure = spec["lure"]
grid = lure["grid"]
SANDWICH = "/Game/Lunden/Kitchen/BP_LundenSandwich.BP_LundenSandwich_C"
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("Compose L_Lunden before testing the mallards")
capture_enabled = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(300)


def bank_points():
    """The dry habitat points of the lure grid (Unreal cm)."""
    nx = grid["nx"]
    return [u.Vector(grid["x0Cm"] + (k % nx) * grid["cellCm"], grid["y0Cm"] + (k // nx) * grid["cellCm"], grid["z"][k])
            for k, c in enumerate(grid["code"]) if c == 1]


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "engine": u.SystemLibrary.get_engine_version(), "checks": []}
    out = project / "Saved" / "DuckLure3179"
    out.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    deadline = time.monotonic() + 280
    state = {}
    banks = bank_points()

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Duck lure test timed out")
        yield

    def seconds(duration):
        game = state["game"]
        end = u.GameplayStatics.get_time_seconds(game) + duration
        while u.GameplayStatics.get_time_seconds(game) < end:
            yield from wait()

    def check(label, ok, **details):
        result["checks"].append({"check": label, "ok": bool(ok), **details})
        if not ok:
            raise RuntimeError(f"{label}: {details}")

    def duck(name):
        return state["duck"].get_editor_property(name)

    def bread(exists=True, in_hand=True):
        s = state["sandwich"]
        s.set_editor_properties({"Exists": exists, "InHand": in_hand, "HasButter": False, "CheeseN": 0, "CucN": 0, "EggN": 0,
                                 "Bites": s.get_editor_property("BitesFull")})
        s.call_method("Place")
        s.call_method("Show")

    def across(a, b):
        return math.hypot(a.x - b.x, a.y - b.y)

    def set_hour(hour):
        sky = state["sky"]
        sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": hour, "TimeScale": 0.0,
                                   "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
        sky.call_method("UpdateSky")

    def stand(low, high):
        """The player on the bird's dry bank, `low`..`high` cm across from it, standing still, looking at it."""
        pawn, bird = state["pawn"], state["bird"]
        at = bird.get_actor_location()
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        spots = sorted((p for p in banks if low <= across(p, at) <= high), key=lambda p: abs(across(p, at) - (low + high) / 2))
        tried = []
        for spot in spots[:12]:
            pawn.set_actor_location(spot + u.Vector(0, 0, height + 10), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from seconds(0.6)
            before = pawn.get_actor_location()
            yield from seconds(0.4)
            now = pawn.get_actor_location()
            walking = pawn.character_movement.movement_mode == u.MovementMode.MOVE_WALKING
            tried.append([round(across(spot, at)), round((now - before).length(), 1), walking])
            if walking and (now - before).length() < 3:
                eye = state["pc"].player_camera_manager.get_camera_location()
                state["pc"].set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, bird.get_actor_location()))
                return spot
        raise RuntimeError(f"No steady bank spot {low}-{high} cm from the mallard: {tried}")

    def picture(file):
        """From the side of the line between the player and the bird, a little above (as test_river_ducks.py)."""
        if not capture_enabled:
            return
        game, bird, pawn = state["game"], state["bird"].get_actor_location(), state["pawn"].get_actor_location()
        mid = (bird + pawn) * 0.5
        line = pawn - bird
        side = u.Vector(-line.y, line.x, 0)
        side = side * (1.0 / max(1.0, math.hypot(side.x, side.y)))
        eye = mid + side * 380 + u.Vector(0, 0, 170)
        view = next(iter(u.GameplayStatics.get_all_actors_with_tag(game, "test:3179-camera")))
        view.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, mid - u.Vector(0, 0, 40)), False, True)
        target = u.RenderingLibrary.create_render_target2d(game, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
        target.set_editor_property("target_gamma", 2.2)
        component = view.capture_component2d
        component.set_editor_properties({"texture_target": target, "fov_angle": 55,
                                         "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                         "hidden_actors": [view], "always_persist_rendering_state": True})
        u.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(24):
            component.capture_scene()
        (out / (file + ".png")).unlink(missing_ok=True)
        export_png(u.RenderingLibrary.export_render_target, game, target, out, file, 960, 600)
        result.setdefault("pictures", []).append(file)
        yield

    try:
        if capture_enabled:
            view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
            view.tags = [u.Name("test:3179-camera")]
            view.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                row = spec["birds"][0]
                patrols = u.GameplayStatics.get_all_actors_with_tag(game, f"river-duck-patrol:{row['id']}")
                sandwich = u.GameplayStatics.get_actor_of_class(game, u.load_class(None, SANDWICH))
                skies = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
                if patrols and sandwich and skies and sandwich.get_editor_property("Loaded"):
                    break
            yield from wait()
        state.update(game=game, pawn=pawn, pc=pawn.get_controller(), duck=patrols[0], sandwich=sandwich, sky=skies[0],
                     bird=patrols[0].get_editor_property("Bird"))
        result["grid"] = {"nx": grid["nx"], "ny": grid["ny"], "bankPoints": len(banks)}
        check("the lure grid reached the mallard", duck("GridNX") == grid["nx"] and len(duck("GridZ")) == grid["nx"] * grid["ny"])
        set_hour(12.0)
        bread(exists=False, in_hand=False)
        yield from seconds(0.5)

        # The day: a plain slice in the hand 3-6 m from the bird on its bank lures it to the player
        spot = yield from stand(300, 600)
        bird = state["bird"]
        start = across(bird.get_actor_location(), pawn.get_actor_location())
        check("without bread the bird keeps to its day", not duck("Off") and duck("Lures") == 0, gap=round(start))
        bread()
        for _ in range(60):
            yield from seconds(0.1)
            mid = across(bird.get_actor_location(), pawn.get_actor_location())
            if mid < start - 50:
                break
        check("bread in the hand lures the bird toward the player", duck("Off") and duck("Luring") and duck("Lures") == 1
              and mid < start - 50, start=round(start), after=round(mid), clip=duck("ActiveClip"))
        pictured = False
        for _ in range(400):
            if not duck("LureMoving"):
                break
            if not pictured and across(bird.get_actor_location(), pawn.get_actor_location()) < 170:
                pictured = True
                yield from picture("lured")  # on its way to the bread
            yield from seconds(0.1)
        near = across(bird.get_actor_location(), state["pc"].player_camera_manager.get_camera_location())
        check("it stops at the player's feet", not duck("LureMoving") and near < lure["stopCm"] + 15, gapCm=round(near, 1))
        result["lured"] = {"startCm": round(start), "stopCm": round(near, 1), "spot": [spot.x, spot.y, spot.z]}
        yield from picture("at-feet")

        # The bread gone: back to the day where the hour puts the bird, without a jump
        bread(exists=False, in_hand=False)
        # (no jump: no frame moves the bird farther than its swim pace over that frame, LureStep's longest step 0.5 s)
        game = state["game"]
        last, then, biggest, worst = bird.get_actor_location(), u.GameplayStatics.get_time_seconds(game), 0.0, 0.0
        for _ in range(3000):
            yield
            now, t = bird.get_actor_location(), u.GameplayStatics.get_time_seconds(game)
            step = math.hypot(now.x - last.x, now.y - last.y)
            biggest = max(biggest, step)
            worst = max(worst, step - lure["swimCmPerSec"] * min(t - then, 0.5) * 1.05)
            last, then = now, t
            if not duck("Off"):
                break
        baked = duck("BakedAt")
        check("without the bread it goes back to its day without a jump", not duck("Off")
              and (bird.get_actor_location() - baked).length() < 2 and worst < 1,
              largestStepCm=round(biggest, 2), overPaceCm=round(worst, 2),
              offCm=round((bird.get_actor_location() - baked).length(), 2))
        result["return"] = {"largestStepCm": round(biggest, 2), "overPaceCm": round(worst, 2)}

        # The night: a roosting bird wakes for the bread and comes; without it, it goes back to sleep
        set_hour(2.0)
        yield from seconds(0.5)
        check("asleep on its roost at 02", duck("ActiveClip") == duck("SleepClip") and not duck("Off"), clip=duck("ActiveClip"))
        yield from stand(250, 500)
        bread()
        yield from seconds(1.0)
        check("bread wakes the roosting bird", duck("Off") and duck("ActiveClip") != duck("SleepClip"), clip=duck("ActiveClip"))
        bread(exists=False, in_hand=False)
        for _ in range(3000):
            yield
            if not duck("Off"):
                break
        yield from seconds(0.3)
        check("and it goes back to sleep on its roost", not duck("Off") and duck("ActiveClip") == duck("SleepClip"),
              clip=duck("ActiveClip"))
        u.log("LUNDEN_DUCK_LURE_PIE_OK " + json.dumps(result))
    finally:
        try:
            if editor.get_game_world():
                levels.editor_request_end_play()
                while editor.get_game_world():
                    yield from wait()
        finally:
            original.restore()
            (out / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
