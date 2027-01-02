"""#2291: pictures of BP_LundenAvatar in web looks, front on, for web vs Unreal pairs with
tools/unreal-engine/avatar-looks.html (same camera: 4.2 m in front, 0.95 m up, pitched 2° down, 40° horizontal field
of view, 600 x 800). Verification only, nothing is saved.

A PIE automation test (the figure follows the animated Body only in a playing world) that needs frames, so it runs the
editor with a GPU and no window instead of run-tests.ps1 (which adds -nullrhi), as capture_avatar_rig.py does:
    copy this file to unreal/Lunden/Content/Python/test_avatar_looks_capture.py (untracked; delete afterwards)
    UnrealEditor-Cmd.exe <uproject> -EnablePlugins=PythonAutomationTest
        -ExecCmds="Automation RunTests Editor.Python.Lunden.test_avatar_looks_capture; Quit" -TestExit="Automation Test Queue Empty"
        -RenderOffScreen -unattended -nosplash -nosound -nop4 -abslog=<log>
On a temporary lit level (not L_Lunden) one avatar per shot gets Look.ApplyLook(code) and SetMotion; a SceneCapture2D
in front of it writes Saved/AvatarLooksCapture/unreal-<code>[-walk|-face].png. Logs LUNDEN_AVATAR_LOOKS_CAPTURE_OK.
#2348: a line CODE:face in Saved/avatar-looks-shots.txt is a close-up of the head (0.55 m in front, 1.6 m up, level;
avatar-looks.html?face=1); CODE:hands the hands (0.9 m in front, 0.85 m up, level; ?hands=1); CODE:side the head in
profile (0.55 m to the side, 1.6 m up; ?side=1); CODE:sit / CODE:sitfront seated (SetMotion pose 1, no chair; ?sit=1 /
?sit=front): the skirt on the lap; CODE:walk mid-stride (?walk=1). #3530: with ?person=1 the page shows Foundry's shared person.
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
import player_view  # noqa: E402  #2620: the player camera's FOV is vertical
import save_isolation  # noqa: E402

AVATAR = "/Game/Lunden/Avatar/Rig/BP_LundenAvatar.BP_LundenAvatar_C"
OUT = PROJECT / "Saved/AvatarLooksCapture"
WIDTH, HEIGHT, FOV = 600, 800, 40.0
EVERYTHING = "012340100177c267u26k6e2o2w2l2j2n12b2r2t2y2h2a2g12q21f51x1i2z33v1p11m22"
# (code, walking): the web's samples (avatar-parts.json), standing, and one at the player's walk (160 cm/s)
SHOTS = [("310231011188", False), ("310231011177g34q53", False), (EVERYTHING, False), ("000000000100", False),
         ("444321113200", False), (EVERYTHING, True)]
if (REPO / "unreal/Lunden/Saved/avatar-looks-shots.txt").exists():  # #2348: other codes for one run (one per line, standing)
    SHOTS = [(c.split(":")[0], "face" if c.endswith(":face") else "hands" if c.endswith(":hands") else "side" if c.endswith(":side") else "sit" if c.endswith(":sit")
              else "sitfront" if c.endswith(":sitfront") else c.endswith(":walk"))
             for c in (REPO / "unreal/Lunden/Saved/avatar-looks-shots.txt").read_text().split() if c.strip()]
MIRROR_LOOK = SHOTS[min(2, len(SHOTS) - 1)][0]


def shot_name(code, walk):
    return code + ("-walk" if walk is True else "-face" if walk == "face" else "-hands" if walk == "hands" else "-side" if walk == "side" else f"-{walk}" if walk in ("sit", "sitfront") else "")


SPACING = 1000.0
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)

u.EditorLoadingAndSavingUtils.new_blank_map(False)
ground = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(SPACING * 3.5, 0, -10))
ground.static_mesh_component.set_static_mesh(u.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube"))
ground.set_actor_scale3d(u.Vector(90, 40, 0.2))
sun = actors.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(roll=0, pitch=-35, yaw=120))
sun.light_component.set_editor_property("atmosphere_sun_light", True)
actors.spawn_actor_from_class(u.SkyAtmosphere, u.Vector(0, 0, 0))
sky = actors.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 300))
sky.light_component.set_editor_property("real_time_capture", True)
cls = u.load_class(None, AVATAR)
for i, (code, walk) in enumerate(SHOTS):
    x = SPACING * (i + 1)  # clear of the origin, where PIE puts the default pawn
    name = shot_name(code, walk)
    # the figure faces -Y, towards a camera on -Y looking +Y
    avatar = actors.spawn_actor_from_class(cls, u.Vector(x, 0, 0), u.Rotator(roll=0, pitch=0, yaw=-90))
    avatar.tags = [f"shot:{name}"]
    face = walk == "face"  # #2348: the head close up
    hands = walk == "hands"  # #2348: the hands close up (the metal of rings, bracelets and watches)
    if walk == "sit":  # #2348: seated, from the side (?sit=1: 1.8 m, 0.7 m up)
        cam = actors.spawn_actor_from_class(u.SceneCapture2D, u.Vector(x + 180, 0, 70), u.Rotator(roll=0, pitch=0, yaw=180))
    elif walk == "sitfront":  # from the front (?sit=front: 2.2 m, 0.9 m up, looking at 0.6 m)
        cam = actors.spawn_actor_from_class(u.SceneCapture2D, u.Vector(x, -220, 90),
                                            u.Rotator(roll=0, pitch=-math.degrees(math.atan2(0.3, 2.2)), yaw=90))
    elif walk == "side":  # #2348: the head in profile, 0.55 m to the figure's side (the nose's form; ?side=1)
        cam = actors.spawn_actor_from_class(u.SceneCapture2D, u.Vector(x + 55, 0, 160), u.Rotator(roll=0, pitch=0, yaw=180))
    else:
        cam = actors.spawn_actor_from_class(u.SceneCapture2D, u.Vector(x, -55 if face else -90 if hands else -420, 160 if face else 85 if hands else 95),
                                            u.Rotator(roll=0, pitch=0 if face or hands else -2, yaw=90))
    cam.tags = [f"cam:{name}"]
# The mirror: BP_LundenMirror (as Level_LundenMirror places it, facing -X) on a wall, the player 0.8 m in front of it
# (avatar-looks.json mirror.view); a SceneCapture2D takes the player's own view, the player's figure hidden from it.
MIRROR = "/Game/Lunden/Avatar/Looks/BP_LundenMirror.BP_LundenMirror_C"
DATA = json.loads((REPO / "tools/unreal-engine/avatar-looks.json").read_text(encoding="utf-8"))
GLASS = u.Vector(-500, 0, DATA["mirror"]["centre"][2])
FRONT = DATA["mirror"]["centre"][0] - DATA["mirror"]["view"]["unreal"][0]  # 80 cm
# the game's own player (BP_LundenGameMode, world-levels.json gameMode): a first-person character at the web's eye height
mode = json.loads((REPO / "tools/unreal-engine/world-levels.json").read_text(encoding="utf-8"))["gameMode"]
u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world().get_world_settings().set_editor_property(
    "default_game_mode", u.load_class(None, mode))
wall = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(GLASS.x + 6, 0, 150))
wall.static_mesh_component.set_static_mesh(u.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube"))
wall.set_actor_scale3d(u.Vector(0.1, 4, 3))
actors.spawn_actor_from_class(u.load_class(None, MIRROR), GLASS, u.Rotator(roll=0, pitch=0, yaw=180))
view = actors.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, 0, 0))
view.tags = ["cam:mirror-view"]
saved_slot = save_isolation.isolate()


def tagged(world, cls_, prefix):
    found = {}
    for a in u.GameplayStatics.get_all_actors_of_class(world, cls_):
        for t in a.tags:
            if str(t).startswith(prefix):
                found[str(t)[len(prefix):]] = a
    return found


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
        shots = []
        for code, walk in SHOTS:
            name = shot_name(code, walk)
            look = [c for c in avatars[name].get_components_by_class(u.ActorComponent) if c.get_name() == "Look"][0]
            if not look.call_method("ApplyLook", (code,)):
                raise RuntimeError("ApplyLook refused " + code)
            avatars[name].call_method("SetMotion", (160.0 if walk is True else 0.0, 0.0, False, 1 if walk in ("sit", "sitfront") else 0))
            if walk == "face":  # the web's figure looks straight ahead: here the eyes and head turn to the close camera
                look.call_method("SetGazeOverride", (True, cams[name].get_actor_location()))
            elif walk == "side":  # in profile the figure looks straight ahead, as the web's
                ahead = avatars[name].get_actor_location()
                look.call_method("SetGazeOverride", (True, u.Vector(ahead.x, ahead.y - 300, 160)))
        for _ in range(45):
            yield
        for code, walk in SHOTS:  # #2348: a seated figure's cameras keep their distance from its hips across and in front
            if walk in ("sit", "sitfront"):
                name = shot_name(code, walk)
                look = [c for c in avatars[name].get_components_by_class(u.ActorComponent) if c.get_name() == "Look"][0]
                hips = look.get_editor_property("Figure").get_socket_location("hips")
                base = avatars[name].get_actor_location()
                at = u.Vector(hips.x + 180, hips.y, 70) if walk == "sit" else u.Vector(hips.x, hips.y - 220, 90)
                cams[name].set_actor_location(u.Vector(at.x, at.y, at.z + base.z), False, False)
        for code, walk in SHOTS:  # the profile aims at the head bone across (the figure's idle pose leans its head forward)
            if walk == "side":
                name = shot_name(code, walk)
                meshes = [c for c in avatars[name].get_components_by_class(u.SkeletalMeshComponent) if c.does_socket_exist("head")]
                u.log(f"LUNDEN_AVATAR_LOOKS_CAPTURE side meshes {[c.get_name() for c in meshes]}")
                head = sorted(meshes, key=lambda c: "Figure" not in c.get_name())[0].get_socket_location("head")
                cams[name].set_actor_location(u.Vector(head.x + 70, head.y - 7, 162), False, False)  # (the face 7 cm ahead of the bone, a little wider than the web's 0.55 m)
        OUT.mkdir(parents=True, exist_ok=True)
        for code, walk in SHOTS:
            name = shot_name(code, walk)
            comp = cams[name].capture_component2d
            rt = u.RenderingLibrary.create_render_target2d(game, WIDTH, HEIGHT, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
            comp.set_editor_property("texture_target", rt)
            comp.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_TONE_CURVE_HDR)
            comp.set_editor_property("fov_angle", FOV)
            comp.set_editor_property("capture_every_frame", False)
            pp = comp.get_editor_property("post_process_settings")
            pp.set_editor_property("override_auto_exposure_method", True)
            pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
            pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
            pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
            pp.set_editor_property("override_auto_exposure_bias", True)
            pp.set_editor_property("auto_exposure_bias", 0.5)
            comp.set_editor_property("post_process_settings", pp)
            comp.set_editor_property("post_process_blend_weight", 1.0)
            u.AutomationLibrary.finish_loading_before_screenshot()
            for _ in range(6):
                comp.capture_scene()
                yield
            u.RenderingLibrary.export_render_target(game, rt, str(OUT), f"unreal-{name}.png")
            look = [c for c in avatars[name].get_components_by_class(u.ActorComponent) if c.get_name() == "Look"][0]
            figure = look.get_editor_property("Figure")
            base = avatars[name].get_actor_location()
            head = figure.get_socket_location("head") - base
            pieces = [c for c in look.get_editor_property("PieceComps") if c.get_editor_property("skeletal_mesh_asset")]
            shots.append({"code": code, "walk": walk, "pieces": len(pieces) + 1, "headBoneZ": round(head.z, 1),
                          "figureScale": round(look.get_editor_property("FigureScale").z, 4)})
            if walk is True:  # #3530: how far ahead (the figure faces -Y) each knee is of its thigh joint, and the hem's stride morphs
                shots[-1]["ahead"] = [round(figure.get_socket_location("thigh" + side).y - figure.get_socket_location("knee" + side).y, 1) for side in "LR"]
                shots[-1]["stride"] = [round(figure.get_morph_target(name), 3) for name in ("stride_l", "stride_r")]
            if walk in ("sit", "sitfront"):  # #2348: the skirt's lap morphs as StepSkirt set them from the seated pose
                skirt = json.loads((REPO / "tools/unreal-engine/avatar-parts.json").read_text(encoding="utf-8"))["shape"]["forms"]["skirt"]["morphs"]
                shots[-1]["skirt"] = {n: round(figure.get_morph_target(n), 3) for n in skirt}
                kd = figure.get_socket_location("kneeL") - figure.get_socket_location("thighL")
                shots[-1]["kneeFromThigh"] = [round(kd.x, 1), round(kd.y, 1), round(kd.z, 1)]
            u.log(f"LUNDEN_AVATAR_LOOKS_CAPTURE {json.dumps(shots[-1])}")
        # the mirror, in the last look of SHOTS
        game_mirror = u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, MIRROR))[0]
        mine_ = game_mirror.get_editor_property("Avatar")
        look = [c for c in mine_.get_components_by_class(u.ActorComponent) if c.get_name() == "Look"][0]
        look.call_method("ApplyLook", (MIRROR_LOOK,))
        pawn = u.GameplayStatics.get_player_pawn(game, 0)
        pc = u.GameplayStatics.get_player_controller(game, 0)
        pawn.teleport(u.Vector(GLASS.x - FRONT, 0, 100.0), u.Rotator(roll=0, pitch=0, yaw=0))
        pc.set_control_rotation(u.Rotator(roll=0, pitch=0, yaw=0))
        for _ in range(60):
            yield
        cam = u.GameplayStatics.get_player_camera_manager(game, 0)
        vcam = tagged(game, u.SceneCapture2D, "cam:")["mirror-view"]
        vcam.set_actor_location_and_rotation(cam.get_camera_location(), cam.get_camera_rotation(), False, True)
        comp = vcam.capture_component2d
        mrt = game_mirror.get_editor_property("Capture").get_editor_property("texture_target")
        rt = u.RenderingLibrary.create_render_target2d(game, mrt.size_x * 2, mrt.size_y * 2, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
        comp.set_editor_property("texture_target", rt)
        comp.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_TONE_CURVE_HDR)
        comp.set_editor_property("fov_angle", player_view.capture_fov(cam, rt))
        comp.set_editor_property("capture_every_frame", False)
        comp.set_editor_property("hidden_actors", [mine_])
        u.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(8):
            comp.capture_scene()
            yield
        u.RenderingLibrary.export_render_target(game, rt, str(OUT), "unreal-mirror.png")
        feet = pawn.get_nav_agent_location()
        shots.append({"mirror": MIRROR_LOOK, "camera": [round(v, 1) for v in (cam.get_camera_location().x, cam.get_camera_location().y,
                      cam.get_camera_location().z)], "feetZ": round(feet.z, 1), "rt": [rt.size_x, rt.size_y]})
        u.log(f"LUNDEN_AVATAR_LOOKS_CAPTURE {json.dumps(shots[-1])}")
        (OUT / "capture.json").write_text(json.dumps({"engine": u.SystemLibrary.get_engine_version(), "width": WIDTH,
            "height": HEIGHT, "fov": FOV, "camera": "4.2 m in front, 0.95 m up, pitched 2 degrees down", "shots": shots},
            indent=1) + "\n", encoding="utf-8")
        u.log("LUNDEN_AVATAR_LOOKS_CAPTURE_OK")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
