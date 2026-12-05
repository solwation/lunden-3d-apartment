"""#2437 verification fixture (not a product test): ordinary PIE game viewport on L_Lunden at graphics profile Hög,
21 June 2026 14:00 clear, locked cameras; writes 640x360 originals to Saved/Crown2437/<LUNDEN_2437_LABEL>/.

Copy into unreal/Lunden/Content/Python/ (untracked) and run with run-tests (D3D12, -RenderOffScreen). Nothing is saved.
Shots: courtyard and entrance-a (the #2437 cameras), entrance-a-sun (the four #2438 building parts' CastShadow off only
for that shot, the user-approved equivalent-sun grass check) and campus-schoolyard (other zone, same leaf material).
"""
import json
import os
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

LABEL = os.environ.get("LUNDEN_2437_LABEL", "run")
OUT = PROJECT / "Saved/Crown2437" / LABEL
FOV = 104.50486755371094
SHOTS = [  # name, location (cm), pitch, yaw
    ("courtyard", (1250.0, 2600.0, 562.0), -14.0, -170.0),
    ("entrance-a", (650.0, 2700.0, 162.0), 5.0, 155.0),
    ("entrance-a-sun", (650.0, 2700.0, 162.0), 5.0, 155.0),
    # docs/verification/2603 campus-schoolyard: web (60, -108) feet 6.789 m + ~1.6 m eye, yaw 129 -> Unreal 141
    ("campus-schoolyard", (6000.0, -10800.0, 839.0), -3.0, 141.0),
]
ARCH = ("mesh_l0_xm3059_z3497_y600", "mesh_l0_xm3059_z3497_y600_2", "mesh_l1_xm3059_z3497_y1307",
        "mesh_loggiarails_l0_xm3059_z3498_y653")

os.environ["LUNDEN_VIEWPORT_SIZE"] = "640x360"
if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
    raise RuntimeError("Cannot load the composed world")
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(600)
VIEW_TAG = "crown2437-view"
_view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.CameraActor, u.Vector(0, 0, 0))
_view.tags = [u.Name(VIEW_TAG)]
_view.camera_component.set_editor_property("field_of_view", FOV)
_view.camera_component.set_editor_property("constrain_aspect_ratio", False)
saved = save_isolation.isolate()
levels.editor_request_begin_play()


def cvar(game, name):
    return u.SystemLibrary.get_console_variable_int_value(name)


@u.AutomationScheduler.add_latent_command
def crown2437():
    try:
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            skies = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky") if pawn else []
            if skies:
                break
            yield
        else:
            raise RuntimeError("PIE did not load the player and the sky")
        sky, player = skies[0], pawn.get_controller()
        gus = u.GameUserSettings.get_game_user_settings()
        gus.set_overall_scalability_level(3)
        gus.apply_settings(False)
        for k, v in (("UseClock", False), ("TimeScale", 0.0), ("Year", 2026), ("Month", 6), ("Day", 21), ("Hour", 14.0),
                     ("Rain", 0.0), ("Snow", 0.0), ("Wet", 0.0), ("CloudOffsetX", 0.0), ("CloudOffsetY", 0.0)):
            sky.set_editor_property(k, v)
        sky.call_method("UpdateSky")
        cam, = u.GameplayStatics.get_all_actors_with_tag(game, VIEW_TAG)
        pawn.set_actor_hidden_in_game(True)
        arch = [a for a in u.GameplayStatics.get_all_actors_of_class(game, u.StaticMeshActor) if a.get_name() in ARCH]
        OUT.mkdir(parents=True, exist_ok=True)
        info = {"label": LABEL, "engine": u.SystemLibrary.get_engine_version(), "archFound": sorted(a.get_name() for a in arch),
                "shots": {}}
        for name, loc, pitch, yaw in SHOTS:
            pawn.teleport(u.Vector(*loc), u.Rotator(roll=0.0, pitch=0.0, yaw=yaw))
            cam.set_actor_location_and_rotation(u.Vector(*loc), u.Rotator(roll=0.0, pitch=pitch, yaw=yaw), False, False)
            player.set_view_target_with_blend(cam, 0.0)
            sun = name.endswith("-sun")
            for a in arch:
                a.static_mesh_component.set_cast_shadow(not sun)
            sky.call_method("UpdateSky")
            start, frames = time.monotonic(), 0
            while time.monotonic() - start < 8.0 or frames < 240:
                frames += 1
                yield
            target = OUT / f"{name}.png"
            target.unlink(missing_ok=True)
            wanted = viewport_capture.request(game, target, player, (640, 360))
            t = time.monotonic()
            while not target.is_file() or target.stat().st_size < 24:
                if time.monotonic() - t > 60:
                    raise RuntimeError("No screenshot " + str(target))
                yield
            for _ in range(10):
                yield
            info["shots"][name] = {"size": list(viewport_capture.verify(target, wanted)), "location": list(loc),
                                   "pitch": pitch, "yaw": yaw, "fov": FOV, "archCastShadow": not sun,
                                   "settleFrames": frames}
        for a in arch:
            a.static_mesh_component.set_cast_shadow(True)
        info["profile"] = {"overall": gus.get_overall_scalability_level(), "r.ShadowQuality": cvar(game, "r.ShadowQuality"),
                           "r.Shadow.Virtual.Enable": cvar(game, "r.Shadow.Virtual.Enable"),
                           "rhi": u.SystemLibrary.get_rhi_name() if hasattr(u.SystemLibrary, "get_rhi_name") else None}
        info["sky"] = {k: sky.get_editor_property(k) for k in ("Year", "Month", "Day", "Hour", "Rain", "Snow", "Wet", "CloudCover", "WindSpeed")}
        veg = u.load_asset("/Game/Lunden/Seasons/MPC_LundenVegetation")
        info["vegetationMonth"] = u.MaterialLibrary.get_scalar_parameter_value(game, veg, "Month")
        leaf = u.load_asset("/Game/Lunden/Vegetation/M_LundenFoliage")
        info["leafShadingModel"] = str(leaf.get_editor_property("shading_model"))
        mi = u.load_asset("/Game/Lunden/Vegetation/MI_LundenLeaf")
        info["leafOpticalOpacity"] = u.MaterialEditingLibrary.get_material_instance_scalar_parameter_value(mi, "OpticalOpacity")
        (OUT / "capture.json").write_text(json.dumps(info, indent=2, default=str) + "\n", encoding="utf-8")
        u.log("LUNDEN_CROWN2437_OK " + json.dumps(info, default=str))
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
