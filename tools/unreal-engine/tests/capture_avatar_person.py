"""#3530: the earlier figure (left) and Foundry's shared person (right) in the same look, pose and light. Verification only, nothing is saved.

Runs as capture_avatar_looks.py does (PIE with a GPU and no window): copy this file to unreal/Lunden/Content/Python/test_avatar_person_capture.py
(untracked; delete afterwards) and run the automation test Editor.Python.Lunden.test_avatar_person_capture with -RenderOffScreen. Build
build_avatar_looks.py and build_avatar_person.py first. For three whole looks per figure (the cases of avatar-person-pieces.json, with their hair,
beard, clothes and accessories) it writes Saved/AvatarPersonCapture/<figure>-<n>[-walk|-sit|-face|-back].png. The person follows the earlier figure's bones (leader pose), so its feet, hands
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
FOLDER, OUT = "/Game/Lunden/Generated/AvatarPerson/", PROJECT / "Saved/AvatarPersonCapture"
DATA, PIECES = avatar_person.load(), avatar_person.load(avatar_person.PIECES)
CASES = {name: [c for c in PIECES["cases"] if c["wear"]["figure"] == name and "lacks" not in c["wear"]][:3] for name in DATA["figures"]}
ROWS = [(f"{name}-{n}{way}", name, case, way) for name, cases in CASES.items() for n, case in enumerate(cases)
        for way in (("", "-walk", "-sit", "-face", "-back") if n == 0 else ("", "-face"))]
SLOTS = {p["mesh"]: p["slots"] for p in PIECES["pieces"]}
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
    for n, mesh in enumerate([DATA["figures"][name]["meshes"]["body"]["name"]] + case["wear"]["pieces"]):
        part = actors.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(x + BESIDE / 2, 0, 0))
        part.skeletal_mesh_component.set_skeletal_mesh_asset(u.EditorAssetLibrary.load_asset(FOLDER + mesh))
        part.tags = [f"part:{row}:{n}"]
    tall = case["fields"]["height"]
    close, behind = way in ("-face", "-back"), way == "-back"
    cam = actors.spawn_actor_from_class(u.SceneCapture2D, u.Vector(x, (170 if behind else -170) if close else -420, tall * 0.93 if close else 95), u.Rotator(roll=0, pitch=0, yaw=-90 if behind else 90))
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
        parts = {}
        for name, actor in tagged(game, u.SkeletalMeshActor, "part:").items():
            parts.setdefault(name.split(":")[0], []).append(actor)
        figures = {}
        for row, name, case, way in ROWS:
            look = [c for c in avatars[row].get_components_by_class(u.ActorComponent) if c.get_name() == "Look"][0]
            if not look.call_method("ApplyLook", (case["code"],)):
                raise RuntimeError("ApplyLook refused " + case["code"])
            avatars[row].call_method("SetMotion", (160.0 if way == "-walk" else 0.0, 0.0, False, 1 if way == "-sit" else 0))
            figures[row] = look.get_editor_property("Figure")
            worn = case["wear"]
            for part in parts[row]:
                comp = part.skeletal_mesh_component
                comp.set_leader_pose_component(figures[row], True)
                for morph, weight in worn["morphs"].items():
                    comp.set_morph_target(morph, weight)
                comp.set_bounds_scale(16.0)
                slots = SLOTS.get(comp.get_skeletal_mesh_asset().get_name(), DATA["slots"])
                for index, slot in enumerate(slots):
                    if slot in ("M_LundenLook", "M_LundenHair"):
                        comp.set_material(index, look.get_editor_property("Mat" if slot == "M_LundenLook" else "HairMat"))
                    elif slot in ("M_LundenPersonSkin", "M_LundenPersonEyes"):
                        mat = comp.create_dynamic_material_instance(index)
                        for name2, value in worn["skin" if slot.endswith("Skin") else "eyes"].items():
                            if isinstance(value, list):
                                mat.set_vector_parameter_value(name2, u.LinearColor(*(value + [1.0])[:4]))
                            else:
                                mat.set_scalar_parameter_value(name2, value)
        for _ in range(45):
            yield
        for row, *_ in ROWS:
            at = figures[row].get_world_location()
            for part in parts[row]:
                part.set_actor_scale3d(figures[row].get_world_scale())
                part.set_actor_location_and_rotation(u.Vector(at.x + BESIDE, at.y, at.z), figures[row].get_world_rotation(), False, True)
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
