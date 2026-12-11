"""#2671: GPU render captures of Unreal avatars showing gaze, smile, talking/surprise, blink/flush,
rain+jacket, snow+coat+cold breath puff, and hall mirror + remote peer with the same look code; #2672: the greeting wave.
Matches tools/unreal-engine/avatar-gaze-weather.html cameras (600 x 800, 36° close-up / 40° full).

Run with GPU (-RenderOffScreen):
    copy tools\\unreal-engine\\tests\\capture_avatar_gaze_weather.py unreal\\Lunden\\Content\\Python\\test_avatar_gaze_weather_capture.py
    UnrealEditor-Cmd.exe <uproject> -EnablePlugins=PythonAutomationTest
      -ExecCmds="Automation RunTests Editor.Python.Lunden.test_avatar_gaze_weather_capture; Quit"
      -TestExit="Automation Test Queue Empty" -RenderOffScreen -unattended -nosplash -nosound -nop4 -abslog=<log>
Writes Saved/AvatarLifeCapture/unreal-*.png and logs LUNDEN_AVATAR_LIFE_CAPTURE_OK.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

AVATAR = "/Game/Lunden/Avatar/Rig/BP_LundenAvatar.BP_LundenAvatar_C"
OUT = PROJECT / "Saved/AvatarLifeCapture"
WIDTH, HEIGHT = 600, 800
SPACING = 1000.0
SHOTS = [
    ("gaze-smile", "012340100177", True),
    ("talk-surprise", "012340100177", True),
    ("blink-flush", "012340100177", True),
    ("rain-jacket", "012340100177m3", False),
    ("snow-coat-breath", "012340100177m6", False),
    ("wave", "012340100177", False),  # #2672: a greeter's wave 1.0 s in (StartWave, StepGesture)
]

editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)

u.EditorLoadingAndSavingUtils.new_blank_map(False)
ground = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(SPACING * 3.0, 0, -10))
ground.static_mesh_component.set_static_mesh(u.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube"))
ground.set_actor_scale3d(u.Vector(90, 40, 0.2))
sun = actors.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(roll=0, pitch=-35, yaw=120))
sun.light_component.set_editor_property("atmosphere_sun_light", True)
actors.spawn_actor_from_class(u.SkyAtmosphere, u.Vector(0, 0, 0))
sky = actors.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 300))
sky.light_component.set_editor_property("real_time_capture", True)

cls = u.load_class(None, AVATAR)
for i, (name, _code, closeup) in enumerate(SHOTS):
    x = SPACING * (i + 1)
    # Avatar faces -Y (yaw -90); camera on -Y looking +Y (yaw 90)
    av = actors.spawn_actor_from_class(cls, u.Vector(x, 0, 0), u.Rotator(roll=0, pitch=0, yaw=-90))
    av.tags = [f"shot:{name}"]
    if closeup:
        cam = actors.spawn_actor_from_class(u.SceneCapture2D, u.Vector(x, -125, 156), u.Rotator(roll=0, pitch=-1, yaw=90))
    else:
        cam = actors.spawn_actor_from_class(u.SceneCapture2D, u.Vector(x, -320, 105), u.Rotator(roll=0, pitch=-1.2, yaw=90))
    cam.tags = [f"cam:{name}"]

saved_slot = save_isolation.isolate()


def tagged(world, cls_, prefix):
    found = {}
    for a in u.GameplayStatics.get_all_actors_of_class(world, cls_):
        for t in a.tags:
            if str(t).startswith(prefix):
                found[str(t)[len(prefix):]] = a
    return found


def get_look(av):
    return [c for c in av.get_components_by_class(u.ActorComponent) if c.get_name() == "Look"][0]


@u.AutomationScheduler.add_latent_command
def capture():
    try:
        levels.editor_request_begin_play()
        deadline = time.monotonic() + 60
        game = None
        while not game:
            if time.monotonic() > deadline:
                raise RuntimeError("PIE did not start")
            game = editor.get_game_world()
            yield
        avatars, cams = tagged(game, cls, "shot:"), tagged(game, u.SceneCapture2D, "cam:")
        for i, (name, code, _closeup) in enumerate(SHOTS):
            x = SPACING * (i + 1)
            av = avatars[name]
            look = get_look(av)
            if not look.call_method("ApplyLook", (code,)):
                raise RuntimeError("ApplyLook refused " + code)
            av.call_method("SetMotion", (0.0, 0.0, False, 0))
            look.set_editor_property("LifeFrozen", True, u.PropertyAccessChangeNotifyMode.NEVER)  # deterministic state for matched capture
            look.set_editor_property("BlinkWait", 99.0, u.PropertyAccessChangeNotifyMode.NEVER)
            look.set_editor_property("BlinkT", -1.0, u.PropertyAccessChangeNotifyMode.NEVER)
            look.set_editor_property("BlinkValue", 0.0, u.PropertyAccessChangeNotifyMode.NEVER)
            if name == "gaze-smile":
                look.call_method("SetGazeOverride", (True, u.Vector(x + 90.0, -120.0, 162.0)))
                look.call_method("SetExpressionCues", (1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0))
            elif name == "talk-surprise":
                look.call_method("SetExpressionCues", (0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0))
                look.set_editor_property("MouthValue", 0.85, u.PropertyAccessChangeNotifyMode.NEVER)
            elif name == "blink-flush":
                look.set_editor_property("CueRun", 1.0, u.PropertyAccessChangeNotifyMode.NEVER)
                look.set_editor_property("BlinkValue", 1.0, u.PropertyAccessChangeNotifyMode.NEVER)
                look.set_editor_property("BreathFlush", 1.0, u.PropertyAccessChangeNotifyMode.NEVER)
                look.set_editor_property("BreathSheen", 1.0, u.PropertyAccessChangeNotifyMode.NEVER)
            elif name == "rain-jacket":
                look.call_method("SetWeatherOverride", (True, True, 1.0, 0.0, False, 8.0))
                look.call_method("ReadWeather", ())
                look.call_method("StepWeather", (80.0,))
                look.set_editor_property("Wet", 0.95, u.PropertyAccessChangeNotifyMode.NEVER)
            elif name == "snow-coat-breath":
                look.call_method("SetWeatherOverride", (True, True, 0.0, 1.0, False, -6.0))
                look.call_method("ReadWeather", ())
                look.call_method("StepWeather", (100.0,))
                look.set_editor_property("Snow", 0.95, u.PropertyAccessChangeNotifyMode.NEVER)

        for step in range(30):
            for name, _code, _closeup in SHOTS:
                look = get_look(avatars[name])
                if name == "gaze-smile":
                    look.call_method("StepGaze", (0.05,))
                    look.call_method("StepExpression", (0.05,))
                elif name == "talk-surprise":
                    look.call_method("StepExpression", (0.05,))
                elif name == "blink-flush":
                    look.call_method("StepExpression", (0.05,))
                    look.set_editor_property("BlinkValue", 1.0, u.PropertyAccessChangeNotifyMode.NEVER)
                elif name == "wave" and step >= 10:  # 20 steps of 0.05 s: 1.0 s into GHOSTS.wave, as the web reference
                    if step == 10:
                        look.call_method("StartWave", ())
                    look.call_method("StepGesture", (0.05,))
                    look.call_method("StepExpression", (0.05,))
                look.call_method("PushLifeMaterial", ())
            yield

        # Emit cold breath puff on snow-coat-breath and advance 0.35 s so it sits visibly in front of the mouth
        snow_look = get_look(avatars["snow-coat-breath"])
        fig = snow_look.get_editor_property("Figure")
        ht = fig.get_socket_transform("head", u.RelativeTransformSpace.RTS_WORLD)
        mouth_w = ht.transform_location(u.Vector(0.0, -14.0, 4.2))
        snow_look.call_method("EmitPuff", (mouth_w, u.Vector(0.0, -1.0, 0.0), 0.85, 0.5, 1.0))
        for _ in range(10):
            snow_look.call_method("StepBreath", (0.035,))
            # Aim puff directly at the snow capture camera (not player camera)
            cam_loc = cams["snow-coat-breath"].get_actor_location()
            pcomps = snow_look.get_editor_property("PuffComps")
            if len(pcomps) > 0:
                c0 = pcomps[0]
                rot = u.MathLibrary.make_rot_from_z(cam_loc - c0.get_world_location())
                c0.set_world_rotation(rot, False, True)
            yield

        OUT.mkdir(parents=True, exist_ok=True)
        for name, _code, closeup in SHOTS:
            comp = cams[name].capture_component2d
            rt = u.RenderingLibrary.create_render_target2d(game, WIDTH, HEIGHT, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
            comp.set_editor_property("texture_target", rt)
            comp.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_TONE_CURVE_HDR)
            comp.set_editor_property("fov_angle", 36.0 if closeup else 40.0)
            comp.set_editor_property("capture_every_frame", False)
            pp = comp.get_editor_property("post_process_settings")
            pp.set_editor_property("override_auto_exposure_method", True)
            pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
            pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
            pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
            pp.set_editor_property("override_auto_exposure_bias", True)
            pp.set_editor_property("auto_exposure_bias", 0.0)
            comp.set_editor_property("post_process_settings", pp)
            comp.capture_scene()
            yield
            u.RenderingLibrary.export_render_target(game, rt, str(OUT), f"unreal-{name}.png")
            u.log(f"LUNDEN_AVATAR_LIFE_CAPTURE wrote unreal-{name}.png")
        u.log("LUNDEN_AVATAR_LIFE_CAPTURE_OK")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
