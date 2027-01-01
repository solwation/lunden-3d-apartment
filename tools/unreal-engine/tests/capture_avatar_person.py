"""#3530: the earlier figure (left) and Foundry's shared person (right) in the same look, pose and light. Verification only, nothing is saved.

Runs as capture_avatar_looks.py does (PIE with a GPU and no window): copy this file to unreal/Lunden/Content/Python/test_avatar_person_capture.py
(untracked; delete afterwards) and run the automation test Editor.Python.Lunden.test_avatar_person_capture with -RenderOffScreen. Build
build_avatar_looks.py and build_avatar_person.py first. Per case of avatar-person.json it writes
Saved/AvatarPersonCapture/<figure>-<n>[-walk|-sit|-face].png. The person follows the earlier figure's bones (leader pose), so its feet, hands
and head show whether the skeleton, scale and weights are right. Logs LUNDEN_AVATAR_PERSON_CAPTURE_OK."""
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
for folder in ("python", "tests"):
    sys.path.insert(0, str(REPO / "tools/unreal-engine" / folder))
import avatar_person  # noqa: E402
import save_isolation  # noqa: E402

AVATAR = "/Game/Lunden/Avatar/Rig/BP_LundenAvatar.BP_LundenAvatar_C"
FOLDER, OUT = "/Game/Lunden/Avatar/Person/", PROJECT / "Saved/AvatarPersonCapture"
DATA = avatar_person.load()
ROWS = [(f"{name}-{n}{way}", name, case, way) for name, figure in DATA["figures"].items() for n, case in enumerate(figure["cases"])
        for way in (("", "-walk", "-sit", "-face") if n == 0 else ("", "-face"))]
SPACING, BESIDE = 1000.0, 90.0  # cm between the rows, and from the earlier figure to the person
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)

u.EditorLoadingAndSavingUtils.new_blank_map(False)
ground = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(SPACING * len(ROWS) / 2, 0, -10))
ground.static_mesh_component.set_static_mesh(u.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube"))
ground.set_actor_scale3d(u.Vector(10 * len(ROWS) + 20, 40, 0.2))
sun = actors.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(roll=0, pitch=-35, yaw=120))
sun.light_component.set_editor_property("atmosphere_sun_light", True)
actors.spawn_actor_from_class(u.SkyAtmosphere, u.Vector(0, 0, 0))
sky = actors.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 300))
sky.light_component.set_editor_property("real_time_capture", True)
cls = u.load_class(None, AVATAR)
for i, (row, name, case, way) in enumerate(ROWS):
    x = SPACING * (i + 1)
    avatar = actors.spawn_actor_from_class(cls, u.Vector(x - BESIDE / 2, 0, 0), u.Rotator(roll=0, pitch=0, yaw=-90))  # faces -Y
    avatar.tags = [f"shot:{row}"]
    for kind, mesh in DATA["figures"][name]["meshes"].items():
        part = actors.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(x + BESIDE / 2, 0, 0))
        part.skeletal_mesh_component.set_skeletal_mesh_asset(u.EditorAssetLibrary.load_asset(FOLDER + mesh["name"]))
        part.tags = [f"{kind}:{row}"]
    tall = case["fields"]["height"]
    close = way == "-face"
    cam = actors.spawn_actor_from_class(u.SceneCapture2D, u.Vector(x, -170 if close else -420, tall * 0.93 if close else 95), u.Rotator(roll=0, pitch=0, yaw=90))
    cam.tags = [f"cam:{row}"]
saved_slot = save_isolation.isolate()


def tagged(world, kind, prefix):
    return {str(t)[len(prefix):]: a for a in u.GameplayStatics.get_all_actors_of_class(world, kind) for t in a.tags if str(t).startswith(prefix)}


@u.AutomationScheduler.add_latent_command
def capture():
    try:
        levels.editor_request_begin_play()
        deadline, game = time.monotonic() + 60, None
        while not game:
            if time.monotonic() > deadline:
                raise RuntimeError("PIE did not start")
            game = editor.get_game_world()
            yield
        avatars, cams = tagged(game, cls, "shot:"), tagged(game, u.SceneCapture2D, "cam:")
        parts = {kind: tagged(game, u.SkeletalMeshActor, kind + ":") for kind in ("body", "clothes")}
        figures = {}
        for row, name, case, way in ROWS:
            look = [c for c in avatars[row].get_components_by_class(u.ActorComponent) if c.get_name() == "Look"][0]
            if not look.call_method("ApplyLook", (case["code"],)):
                raise RuntimeError("ApplyLook refused " + case["code"])
            avatars[row].call_method("SetMotion", (160.0 if way == "-walk" else 0.0, 0.0, False, 1 if way == "-sit" else 0))
            figures[row] = look.get_editor_property("Figure")
            for kind in parts:
                comp = parts[kind][row].skeletal_mesh_component
                comp.set_leader_pose_component(figures[row], True)
                for morph, weight in case["weights"].items():
                    comp.set_morph_target(morph, weight)
                comp.set_bounds_scale(16.0)
            parts["clothes"][row].skeletal_mesh_component.set_material(0, look.get_editor_property("Mat"))
        for _ in range(45):
            yield
        for row, *_ in ROWS:
            at = figures[row].get_world_location()
            for kind in parts:
                parts[kind][row].set_actor_scale3d(figures[row].get_world_scale())
                parts[kind][row].set_actor_location_and_rotation(u.Vector(at.x + BESIDE, at.y, at.z), figures[row].get_world_rotation(), False, True)
        OUT.mkdir(parents=True, exist_ok=True)
        for row, *_ in ROWS:
            comp = cams[row].capture_component2d
            rt = u.RenderingLibrary.create_render_target2d(game, 800, 800, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
            comp.set_editor_property("texture_target", rt)
            comp.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_TONE_CURVE_HDR)
            comp.set_editor_property("fov_angle", 40.0)
            comp.set_editor_property("capture_every_frame", False)
            pp = comp.get_editor_property("post_process_settings")
            for key, value in (("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL), ("auto_exposure_apply_physical_camera_exposure", False), ("auto_exposure_bias", 0.5)):
                pp.set_editor_property("override_" + key, True)
                pp.set_editor_property(key, value)
            comp.set_editor_property("post_process_settings", pp)
            comp.set_editor_property("post_process_blend_weight", 1.0)
            u.AutomationLibrary.finish_loading_before_screenshot()
            for _ in range(6):
                comp.capture_scene()
                yield
            u.RenderingLibrary.export_render_target(game, rt, str(OUT), row + ".png")
        u.log(f"LUNDEN_AVATAR_PERSON_CAPTURE_OK {len(ROWS)} pictures")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
