"""#2497 verification fixture (not a product test): ordinary PIE game viewport on L_Lunden at graphics profile Hog,
21 June 2026, clear, 14:00, lamps off; the #2428 entrance-a and courtyard cameras and a patio paving view; three frames per
view (TSR jitter differs per frame) to Saved/Paving2497/<label>/<view>-<n>.png.

Copy into unreal/Lunden/Content/Python/ (untracked) and run headless with -RenderOffScreen. Nothing is saved.
LUNDEN_2497_SWEEP="name=Param:value;Param:value,...": also draw MI_LundenExposedPatioPaving through an in-memory instance
with these scalar overrides (each view, three frames).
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

LABEL = os.environ.get("LUNDEN_2497_LABEL", "run")
OUT = PROJECT / "Saved/Paving2497" / LABEL
FOV = 104.50486755371094
PAVING = "/Game/Lunden/Materials/MI_LundenExposedPatioPaving.MI_LundenExposedPatioPaving"
# web (x, z, feetY, yaw, pitch) -> Unreal (100x, 100z, 100(feetY + 1.62)), yaw -90 - web yaw
WEB = {"entrance-a": (6.5, 27, 0, 115, 5), "courtyard": (12.5, 26, 4, 80, -14), "patio-paving": (2.3, 16.4, 0, 0, -30)}
CAMS = {k: ((100 * x, 100 * z, 100 * (f + 1.62)), p, -90.0 - y) for k, (x, z, f, y, p) in WEB.items()}
SWEEP = []
for item in [s for s in os.environ.get("LUNDEN_2497_SWEEP", "").split(",") if s]:
    name, pairs = item.split("=", 1)
    SWEEP.append((name, {k: float(v) for k, v in (p.split(":") for p in pairs.split(";"))}))
FRAMES = 3
AA = os.environ.get("LUNDEN_2497_AA") or None
SHOTS = [("warmup", "entrance-a", None, 0)]
for variant in [("stock", None)] + SWEEP:
    for cam in CAMS:
        SHOTS += [(f"{variant[0]}-{cam}-{n}", cam, variant, n) for n in range(FRAMES)]

if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
    raise RuntimeError("Cannot load the composed world")
os.environ["LUNDEN_VIEWPORT_SIZE"] = "1440x810"
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(1800)
WEATHER = u.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
VIEW_TAG = "paving2497-view"
_view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.CameraActor, u.Vector(0, 0, 0))
_view.tags = [u.Name(VIEW_TAG)]
_view.camera_component.set_editor_property("field_of_view", FOV)
_view.camera_component.set_editor_property("constrain_aspect_ratio", False)
saved = save_isolation.isolate()
levels.editor_request_begin_play()


def paving_components(game):
    found = []
    for a in u.GameplayStatics.get_all_actors_of_class(game, u.StaticMeshActor):
        c = a.static_mesh_component
        for i in range(c.get_num_materials()):
            m = c.get_material(i)
            if m and m.get_path_name() == PAVING:
                found.append((a.get_name(), c, i))
    return found


@u.AutomationScheduler.add_latent_command
def paving2497():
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
        if AA is not None:  # LUNDEN_2497_AA: e.g. 1 = FXAA, the #2428 Linux profile's anti-aliasing
            u.SystemLibrary.execute_console_command(game, f"r.AntiAliasingMethod {AA}", None)
        cam, = u.GameplayStatics.get_all_actors_with_tag(game, VIEW_TAG)
        pawn.set_actor_hidden_in_game(True)
        slots = paving_components(game)
        if not slots:
            raise RuntimeError("no mesh draws " + PAVING)
        OUT.mkdir(parents=True, exist_ok=True)
        ref = u.load_asset(PAVING)
        info = {"label": LABEL, "engine": u.SystemLibrary.get_engine_version(), "shots": {},
                "pavingSlots": [n for n, _, _ in slots], "pavingMaster": ref.get_base_material().get_path_name(),
                "pavingScalars": {n: u.MaterialEditingLibrary.get_material_instance_scalar_parameter_value(ref, n)
                                  for n in ("Joint", "TexelBlur", "FilterBrick", "FilterJoint")}}
        hour, current = 14.0, None
        for name, camname, variant, frame in SHOTS:
            LOC, PITCH, YAW = CAMS[camname]
            for k, v in (("UseClock", False), ("TimeScale", 0.0), ("Year", 2026), ("Month", 6), ("Day", 21), ("Hour", hour),
                         ("Rain", 0.0), ("Snow", 0.0), ("Wet", 0.0), ("CloudOffsetX", 0.0), ("CloudOffsetY", 0.0)):
                sky.set_editor_property(k, v)
            sky.call_method("UpdateSky")
            pawn.teleport(u.Vector(*LOC), u.Rotator(roll=0.0, pitch=0.0, yaw=YAW))
            cam.set_actor_location_and_rotation(u.Vector(*LOC), u.Rotator(roll=0.0, pitch=PITCH, yaw=YAW), False, False)
            player.set_view_target_with_blend(cam, 0.0)
            key = variant[0] if variant else None
            if key != current:
                if variant and variant[1]:
                    mid = u.MaterialLibrary.create_dynamic_material_instance(game, ref)
                    for k, v in variant[1].items():
                        mid.set_scalar_parameter_value(k, v)
                    for _, c, i in slots:
                        c.set_material(i, mid)
                else:
                    for _, c, i in slots:
                        c.set_material(i, ref)
                current = key
            start, frames, settled = time.monotonic(), 0, 0
            need = 300 if frame == 0 else 37  # later frames: same pose, a different TSR jitter phase
            while settled < need or time.monotonic() - start < (10.0 if frame == 0 else 1.0):
                frames += 1
                if player.get_view_target() != cam:  # the game may hand the view back to the pawn after a possession
                    player.set_view_target_with_blend(cam, 0.0)
                    cam.set_actor_location_and_rotation(u.Vector(*LOC), u.Rotator(roll=0.0, pitch=PITCH, yaw=YAW), False, False)
                seen = player.player_camera_manager.get_camera_location()
                settled = settled + 1 if (seen - u.Vector(*LOC)).length() < 5 else 0
                if time.monotonic() - start > 180:
                    raise RuntimeError(f"{name}: camera manager at {seen}, expected {LOC}")
                yield
            target = OUT / f"{name}.png"
            target.unlink(missing_ok=True)
            wanted = viewport_capture.request(game, target, player, (1440, 810))
            t = time.monotonic()
            while not target.is_file() or target.stat().st_size < 24:
                if time.monotonic() - t > 60:
                    raise RuntimeError("No screenshot " + str(target))
                yield
            for _ in range(10):
                yield
            lamps = [a for a in u.GameplayStatics.get_all_actors_with_tag(game, "auto:dusk")]
            on = sum(1 for a in lamps if a.get_editor_property("IsOn"))
            info["shots"][name] = {"size": list(viewport_capture.verify(target, wanted)), "hour": hour, "variant": variant, "camera": [LOC, PITCH, YAW],
                                   "duskLampsOn": [on, len(lamps)], "settleFrames": frames,
                                   "weather": {n: u.MaterialLibrary.get_scalar_parameter_value(game, WEATHER, n)
                                               for n in ("Daylight", "Night", "PowerAvailable")}}
        for _, c, i in slots:
            c.set_material(i, ref)
        info["profile"] = {"overall": gus.get_overall_scalability_level(),
                           "r.ShadowQuality": u.SystemLibrary.get_console_variable_int_value("r.ShadowQuality"),
                           "r.Shadow.Virtual.Enable": u.SystemLibrary.get_console_variable_int_value("r.Shadow.Virtual.Enable"),
                           "r.Nanite": u.SystemLibrary.get_console_variable_int_value("r.Nanite"),
                           "r.AntiAliasingMethod": u.SystemLibrary.get_console_variable_int_value("r.AntiAliasingMethod")}
        (OUT / "capture.json").write_text(json.dumps(info, indent=2, default=str) + "\n", encoding="utf-8")
        u.log("LUNDEN_PAVING2497_OK " + json.dumps(info["profile"]))
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
