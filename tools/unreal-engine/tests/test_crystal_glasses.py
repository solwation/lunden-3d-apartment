"""#3146: the web's crystal glasses in L1007 (the Bestå display cabinet's twelve glasses, the life glasses and the kitchen
cabinets' glasses) are imported on M_LundenGltfCrystal, translucent and two-sided, never on Interchange's default master.

Without a renderer (-nullrhi) it only checks the editor world. With one (-RenderOffScreen) it also takes a game
viewport picture from the #2860 living-room camera (the cabinet beside the patio door, 14:00) to Saved/Crystal3146.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

CRYSTAL = "/Game/Lunden/Generated/ImportMaterials/M_LundenGltfCrystal"
BESTA = "furn_besta_l0_x42_z1055__"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
EYE = u.Vector(171.722, 1009.999, 162.0)  # docs/verification/2860/upholstery.json curtain-saved.png
FORWARD = u.Vector(-0.5136984, 0.8561641, -0.0556507)
RESULTS = PROJECT / "Saved/Crystal3146"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("The composed world is required")


def glass_rows():
    rows = {}
    for actor in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
        if not isinstance(actor, u.StaticMeshActor):
            continue
        component = actor.static_mesh_component
        for i, mi in enumerate(component.get_materials()):
            name = mi.get_name() if mi else ""
            if name.startswith("phys_f5fafb_"):
                rows[actor.get_name() + f"/{i}"] = {
                    "material": name, "master": mi.get_base_material().get_path_name().split(".")[0],
                    "blend": str(mi.get_blend_mode()), "twoSided": bool(mi.is_two_sided()) if hasattr(mi, "is_two_sided") else None,
                    "visible": bool(component.is_visible()) and not actor.is_hidden_ed()}
    return rows


rows = glass_rows()
besta = {k: v for k, v in rows.items() if k.startswith(BESTA)}
bad = {k: v for k, v in rows.items() if v["master"] != CRYSTAL or "TRANSLUCENT" not in v["blend"].upper() or not v["visible"]}
if len(besta) != 12 or bad:
    raise RuntimeError(f"Bestå crystal glasses {len(besta)} of 12; not on {CRYSTAL} or hidden: {dict(list(bad.items())[:4])}")
RESULTS.mkdir(parents=True, exist_ok=True)
(RESULTS / "glasses.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
u.log(f"LUNDEN_CRYSTAL_GLASSES {len(rows)} glass slots on {CRYSTAL} ({len(besta)} in the Bestå cabinet)")

if RHI:
    sky, = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, SKY))
    sky.set_editor_properties({"UseClock": False, "Hour": 14.0, "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    u.AutomationScheduler.set_latent_command_timeout(300)

    @u.AutomationScheduler.add_latent_command
    def test():
        isolated = save_isolation.isolate()
        deadline = time.monotonic() + 260

        def wait():
            if time.monotonic() > deadline:
                raise RuntimeError("Timed out in the crystal view")
            yield

        def frames(game, seconds):
            reached = u.GameplayStatics.get_time_seconds(game) + seconds
            while u.GameplayStatics.get_time_seconds(game) < reached:
                yield from wait()

        try:
            levels.editor_request_begin_play()
            while True:
                game = editor.get_game_world()
                pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
                if pawn:
                    break
                yield from wait()
            yield from frames(game, 2.0)
            controller = pawn.get_controller()
            manager = controller.player_camera_manager
            rotation = u.MathLibrary.make_rot_from_x(FORWARD)
            with viewport_capture.scripted_look(controller):
                for _ in range(3):  # the camera sits above the capsule: correct by the measured offset
                    offset = manager.get_camera_location() - pawn.get_actor_location()
                    pawn.teleport(EYE - offset, u.Rotator(0, 0, rotation.yaw))
                    controller.set_control_rotation(rotation)
                    yield from frames(game, 0.8)
                yield from frames(game, 3.0)
                path = RESULTS / "unreal-cabinet.png"
                path.unlink(missing_ok=True)
                expected = viewport_capture.request(game, path, controller)
                while not path.is_file() or path.stat().st_size < 32:
                    yield from wait()
                size = viewport_capture.verify(path, expected)
            eye = manager.get_camera_location()
            u.log("LUNDEN_CRYSTAL_VIEW " + json.dumps({"eye": [eye.x, eye.y, eye.z], "size": size, "fov": manager.get_fov_angle()}, default=str))
        finally:
            levels.editor_request_end_play()
            yield from save_isolation.restore_after_play(isolated, editor)
