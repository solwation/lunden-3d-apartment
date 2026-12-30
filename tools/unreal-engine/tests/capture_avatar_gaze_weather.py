"""#2671: GPU render captures of Unreal avatars showing gaze, smile, talking/surprise, blink/flush,
rain+jacket, snow+coat+cold breath puff, and hall mirror + remote peer with the same look code; #2672: the greeting wave.
Matches tools/unreal-engine/avatar-gaze-weather.html cameras (600 x 800, 36° close-up / 40° full).

Run with GPU (-RenderOffScreen):
    copy tools\\unreal-engine\\tests\\capture_avatar_gaze_weather.py unreal\\Lunden\\Content\\Python\\test_avatar_gaze_weather_capture.py
    UnrealEditor-Cmd.exe <uproject> -EnablePlugins=PythonAutomationTest
      -ExecCmds="Automation RunTests Editor.Python.Lunden.test_avatar_gaze_weather_capture; Quit"
      -TestExit="Automation Test Queue Empty" -RenderOffScreen -unattended -nosplash -nosound -nop4 -abslog=<log>
Add -LundenSocialPoses to limit the run to #3097 and record the joint probes.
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
    ("hug", "012340100177", False),  # #2672: two players hugging 1.0 s in (StartHug, StepGesture)
    ("idle-cross", "012340100177", False),  # #2348: the living rest's gestures (StepIdle)
    ("idle-pockets", "012340100177", False),
    ("idle-stretch", "012340100177", False),
]
SOCIAL = "-lundensocialposes" in u.SystemLibrary.get_command_line().lower()
if SOCIAL:
    SHOTS = [("standing", "012340100177", False)] + [s for s in SHOTS if s[0] in ("wave", "hug")]

# #2672: the web harness's hug: feet 1.2 m apart, each stepped (1.2 m - HUG.gap) / 2 in at amount 1, facing each other
HUG_GAP_CM = json.loads((REPO / "tools/unreal-engine/avatar-social.json").read_text(encoding="utf-8"))["hug"]["gap"] * 100.0

editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)

u.EditorLoadingAndSavingUtils.new_blank_map(False)
ground = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(SPACING * 3.0, 0, -10))
ground.static_mesh_component.set_static_mesh(u.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube"))
ground.set_actor_scale3d(u.Vector(130, 40, 0.2))
sun = actors.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(roll=0, pitch=-35, yaw=120))
sun.light_component.set_editor_property("atmosphere_sun_light", True)
actors.spawn_actor_from_class(u.SkyAtmosphere, u.Vector(0, 0, 0))
sky = actors.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 300))
sky.light_component.set_editor_property("real_time_capture", True)

cls = u.load_class(None, AVATAR)
for i, (name, _code, closeup) in enumerate(SHOTS):
    x = SPACING * (i + 1)
    # Avatar faces -Y (yaw -90); camera on -Y looking +Y (yaw 90)
    if name == "hug":  # (the camera's right is -X, as the web camera's right is -x: the first figure on the right)
        av = actors.spawn_actor_from_class(cls, u.Vector(x - HUG_GAP_CM / 2, 0, 0), u.Rotator(roll=0, pitch=0, yaw=0))
        other = actors.spawn_actor_from_class(cls, u.Vector(x + HUG_GAP_CM / 2, 0, 0), u.Rotator(roll=0, pitch=0, yaw=180))
        other.tags = ["shot:hug-partner"]
    else:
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


def probe(actor, partner=None):
    """Same local points and axes as avatar-gaze-weather.html, measured from the displayed skeleton."""
    fig = get_look(actor).get_editor_property("Figure")
    joints = {k: fig.get_socket_transform(k, u.RelativeTransformSpace.RTS_COMPONENT)
              for k in ("hips", "torso", "head", "shoulderL", "shoulderR", "elbowR", "handR")}

    def xyz(v):
        return [round(n, 5) for n in (v.x, v.y, v.z)]

    def axis(t, v):
        d = t.transform_location(v) - t.translation
        return xyz(d * (1.0 / d.length()))

    result = {k: xyz(t.translation) for k, t in joints.items()}
    result["fingers"] = axis(joints["handR"], u.Vector(0, 0, -1))
    result["palm"] = axis(joints["handR"], u.Vector(1, 0, 0))
    result["torsoFront"] = axis(joints["torso"], u.Vector(0, 1, 0))
    result["headFront"] = axis(joints["head"], u.Vector(0, 1, 0))
    if partner:
        heads = [get_look(who).get_editor_property("Figure").get_socket_transform("head", u.RelativeTransformSpace.RTS_WORLD)
                 for who in (actor, partner)]
        a, b = [h.transform_location(u.Vector(0, 0, 10)) for h in heads]
        result["neckGap"] = (heads[0].translation - heads[1].translation).length()
        result["headGap"] = (a - b).length()
    return result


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
        shots = [*SHOTS, ("hug-partner", "012340100177", False)]
        for i, (name, code, _closeup) in enumerate(shots):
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
                elif name == "hug" and step >= 10:
                    for who, toward in ((look, avatars["hug-partner"]), (get_look(avatars["hug-partner"]), avatars["hug"])):
                        if step == 10:
                            who.call_method("StartHug", (toward.get_actor_location(), False))
                        who.call_method("StepGesture", (0.05,))
                        who.call_method("StepExpression", (0.05,))
                        who.call_method("PushLifeMaterial", ())
                elif name.startswith("idle-"):
                    for var, val in (("IdleAct", ["idle-cross", "idle-pockets", "idle-stretch"].index(name) + 1), ("IdleActT", 1.3),
                                     ("IdleActDur", 100.0), ("IdleLive", 1.0), ("IdleArmsOn", 1.0), ("IdleW", 0.0), ("IdleWTo", 0.0),
                                     ("IdleGlanceWait", 100.0), ("IdleAfter", 1000.0)):
                        look.set_editor_property(var, val, u.PropertyAccessChangeNotifyMode.NEVER)
                    look.call_method("StepGesture", (0.05,))
                    look.call_method("StepIdle", (0.001,))
                    look.call_method("StepExpression", (0.05,))
                elif name == "wave" and step >= 10:  # 20 steps of 0.05 s: 1.0 s into GHOSTS.wave, as the web reference
                    if step == 10:
                        look.call_method("StartWave", ())
                    look.call_method("StepGesture", (0.05,))
                    look.call_method("StepExpression", (0.05,))
                look.call_method("PushLifeMaterial", ())
            yield

        if SOCIAL:
            samples = []
            for _ in range(10):
                yield
                samples.append(probe(avatars["standing"]))
        else:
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

        # #2672: where the hugging hands are, in each figure's own frame (cm: forward, left, up from its feet)
        for who in ("hug", "hug-partner"):
            av = avatars[who]
            fig = get_look(av).get_editor_property("Figure")
            at, fwd = av.get_actor_location(), av.get_actor_forward_vector()
            left = u.Vector(0, 0, 1).cross(fwd)
            for bone in ("shoulderL", "shoulderR", "handL", "handR", "head"):
                d = fig.get_socket_location(bone) - at
                u.log(f"LUNDEN_HUG_PROBE {who} {bone} forward={u.Vector.dot(d, fwd):.1f} left={u.Vector.dot(d, left):.1f} up={d.z:.1f}")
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
            if SOCIAL:
                record = probe(avatars[name], avatars["hug-partner"] if name == "hug" else None)
                if name == "standing":
                    record["shoulderDepth"] = [round(s["shoulderL"][1] - s["shoulderR"][1], 3) for s in samples]
                u.log(f"LUNDEN_SOCIAL {name}: {record}")
                (OUT / f"unreal-{name}.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
            comp.capture_scene()
            yield
            u.RenderingLibrary.export_render_target(game, rt, str(OUT), f"unreal-{name}.png")
            u.log(f"LUNDEN_AVATAR_LIFE_CAPTURE wrote unreal-{name}.png")
        u.log("LUNDEN_AVATAR_LIFE_CAPTURE_OK")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
