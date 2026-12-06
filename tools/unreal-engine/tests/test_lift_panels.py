"""#2597: the lifts' panels in Play In Editor on L_Lunden: the lit ring, the pressed look, the floor indicators and the
power cut, with pictures of docs/verification/2597/views.json (the web halves come from capture-web.cjs there).

A press on a call button (the interactable's ToggleDoor, as the player's E) shows its pressed look for LIFT_PANEL.pressMs
and lights its ring until the car is there. Then, for each view, the lift is set to the view's state and held there
(CustomTimeDilation 0; the power-cut view lets the car settle) and a SceneCapture renders the view.

Run: copy this file to unreal/Lunden/Content/Python/ (untracked) and
    run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_lift_panels
Writes Saved/LiftPanels2597/result.json and <view>-unreal.png; logs LUNDEN_LIFT_PANELS_OK.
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
import save_isolation  # noqa: E402  #2311: start without the player's save file

MAP = "/Game/Lunden/Maps/L_Lunden"
MPC = "/Game/Lunden/Lighting/MPC_LundenWeather"
OUT = PROJECT / "Saved/LiftPanels2597"
OUT.mkdir(parents=True, exist_ok=True)
M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
LIFTS = {r["house"]: r for r in M["interaction"]["lifts"]}
BUTTONS = M["interaction"]["liftButtons"]
SPEC = json.loads((REPO / "docs/verification/2597/views.json").read_text(encoding="utf-8"))
W, H = SPEC["viewport"]
HFOV = math.degrees(2 * math.atan(math.tan(math.radians(SPEC["verticalFovDeg"] / 2)) * W / H))
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map(MAP)
if not world:
    raise RuntimeError("Compose L_Lunden first")
world.get_world_settings().set_editor_property(
    "default_game_mode", u.load_class(None, "/Game/Lunden/Player/BP_LundenGameMode.BP_LundenGameMode_C"))
sky, = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"))
for name, value in {"UseClock": False, "Hour": SPEC["hour"], "TimeScale": 0}.items():
    sky.set_editor_property(name, value)
eye = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
eye.tags = [u.Name("test:lift-panel-capture")]
eye.capture_component2d.set_editor_property("capture_every_frame", False)
eye.capture_component2d.set_editor_property("capture_on_movement", False)
u.AutomationScheduler.set_latent_command_timeout(900)
saved_slot = save_isolation.isolate()
levels.editor_request_begin_play()


def one(game, tag):
    found = u.GameplayStatics.get_all_actors_with_tag(game, tag)
    if len(found) != 1:
        raise RuntimeError(f"{tag}: {len(found)} actors")
    return found[0]


def unreal_view(view):
    x, y, z = view["eye"]
    return u.Vector(x * 100, z * 100, y * 100), u.Rotator(roll=0, pitch=view["pitchDeg"], yaw=-90 - view["yawDeg"])


def picture(game, name, at, rot):
    actor = one(game, "test:lift-panel-capture")
    actor.set_actor_location_and_rotation(at, rot, False, True)
    comp = actor.capture_component2d
    pawn = u.GameplayStatics.get_player_character(game, 0)
    target = u.RenderingLibrary.create_render_target2d(game, W, H, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    for field, value in {"hidden_actors": [pawn, *pawn.get_attached_actors(True, True)], "texture_target": target,
                         "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR, "fov_angle": HFOV,
                         "always_persist_rendering_state": True}.items():
        comp.set_editor_property(field, value)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(8):
        comp.capture_scene()
    u.RenderingLibrary.export_render_target(game, target, str(OUT), name + ".png")


@u.AutomationScheduler.add_latent_command
def run():
    result, problems = {"engine": u.SystemLibrary.get_engine_version(), "views": {}, "press": {}}, []
    try:
        deadline = time.monotonic() + 800
        pawn = None
        while not pawn:
            if time.monotonic() > deadline:
                raise RuntimeError("PIE did not possess a pawn")
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            yield
        movement = pawn.character_movement
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        collection = u.load_asset(MPC)
        now = lambda: u.GameplayStatics.get_time_seconds(game)

        def seconds(t):
            end = now() + t
            while now() < end:
                if time.monotonic() > deadline:
                    raise RuntimeError("Lift panel test timed out")
                yield

        def put(view):
            # behind the camera, out of the picture (its avatar parts are not all attached actors)
            x, y, z = view["eye"]
            yaw = math.radians(view["yawDeg"])
            x, z = x + math.sin(yaw) * 0.8, z + math.cos(yaw) * 0.8
            pawn.set_actor_location(u.Vector(x * 100, z * 100, (y - 1.62) * 100 + half + 4), False, True)
            movement.stop_movement_immediately()

        def hidden(tag):
            return one(game, tag).get_editor_property("hidden")

        for house in ("l", "a"):
            row = LIFTS[house]
            lift = one(game, "lift-control:" + house)
            views = [v for v in SPEC["views"] if v["house"] == house]
            put(views[0])
            yield from seconds(3.0)
            if not lift.get_editor_property("Shows") or len(lift.get_editor_property("Rings")) != sum(b["house"] == house for b in BUTTONS):
                problems.append(f"{house}: the lift has no panel parts")
                continue
            # a press on the top landing's call button: the pressed look for pressMs, the ring until the car is there
            top = len(row["stops"]) - 1
            call = next(b["id"] for b in BUTTONS if b["house"] == house and b["kind"] == "call" and b["stop"] == top)
            one(game, "interact:" + call).call_method("ToggleDoor")
            yield
            pressed = not hidden("lift-press:" + call)
            ring = not hidden("lift-ring:" + call)
            yield from seconds(row["panel"]["pressSeconds"] + 0.25)
            released = hidden("lift-press:" + call)
            still = not hidden("lift-ring:" + call)
            result["press"][house] = {"button": call, "pressedShown": pressed, "pressedGone": released, "ringLit": ring,
                                      "ringStaysLit": still}
            if not (pressed and released and ring and still):
                problems.append(f"{house}: press {result['press'][house]}")
            for view in views:
                s = view["state"]
                put(views[0])
                u.MaterialLibrary.set_scalar_parameter_value(game, collection, "PowerAvailable", 1 if s["powered"] else 0)
                lift.set_editor_property("custom_time_dilation", 1.0)
                stops = [p["unreal"][2] for p in row["stops"]]
                if s["powered"]:
                    # ride there the ordinary way: the car waits at the stop below, the view's button is pressed, and the
                    # car is held (CustomTimeDilation 0) once it passes the view's height
                    below = 0 if s["lit"][1] is False else 1
                    for k, v in {"At": below, "Target": -1, "Height": stops[below]}.items():
                        lift.set_editor_property(k, v)
                    yield from seconds(2.0)
                    kind = "car" if s["lit"][1] else "call"
                    button = next(b["id"] for b in BUTTONS if b["house"] == house and b["kind"] == kind and b["stop"] == s["lit"][0])
                    one(game, "interact:" + button).call_method("ToggleDoor")
                    end = now() + 30
                    while lift.get_editor_property("Height") < s["height"] * 100 and now() < end:
                        yield
                    lift.set_editor_property("custom_time_dilation", 0.0)
                    yield from seconds(0.5)
                else:
                    for k, v in {"At": s["at"], "Target": -1, "Height": stops[s["at"]]}.items():
                        lift.set_editor_property(k, v)
                    yield from seconds(2.5)
                at, rot = unreal_view(view)
                picture(game, view["id"] + "-unreal", at, rot)
                result["views"][view["id"]] = {"height": lift.get_editor_property("Height"), "near": lift.get_editor_property("Near"),
                                               "arrow": lift.get_editor_property("Arrow"), "shown": lift.get_editor_property("Shown"),
                                               "powered": lift.get_editor_property("Powered"),
                                               "litRings": [r.get_actor_label() for r in lift.get_editor_property("Rings") if not r.get_editor_property("hidden")]}
                want_arrow = 0 if s["at"] is not None else (1 if s["v"] > 0 else -1)
                got = result["views"][view["id"]]
                if s["powered"] and (got["arrow"] != want_arrow or got["shown"] < 0 or not got["litRings"]):
                    problems.append(f"{view['id']}: {got}")
                if not s["powered"] and (got["shown"] != -1 or got["litRings"]):
                    problems.append(f"{view['id']}: {got}")
            lift.set_editor_property("custom_time_dilation", 1.0)
            u.MaterialLibrary.set_scalar_parameter_value(game, collection, "PowerAvailable", 1)
    except Exception as e:  # noqa: BLE001
        problems.append(f"{type(e).__name__}: {e}")
    finally:
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        if problems:
            u.log_error("LUNDEN_LIFT_PANELS_FAILED " + "; ".join(problems))
        else:
            u.log(f"LUNDEN_LIFT_PANELS_OK {len(result['views'])} views")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
