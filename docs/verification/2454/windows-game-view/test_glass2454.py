"""#2454 verification fixture (not a product test): ordinary PIE game viewport on L_Lunden at graphics profile Hög,
16 November 2026, clear, 14:00 and 18:15, the #2431 cameras; writes 1440x810 originals to Saved/Glass2454/<label>/.

Copy into unreal/Lunden/Content/Python/ (untracked) and run with run-tests (D3D12, -RenderOffScreen). Nothing is saved.
Shots: portik-l (Hus L portico door) and facade-a / entrance-c (the same door-glass key in Hus A and C) by day and
dusk; portik-l-dusk-hidden hides every mesh drawing the std_9fb4bf door-glass key for that one shot (control).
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

LABEL = os.environ.get("LUNDEN_2454_LABEL", "run")
OUT = PROJECT / "Saved/Glass2454" / LABEL
FOV = 104.50486755371094
KEY = "9fb4bf"
CAMS = {  # docs/verification/2431/views.json: web (x, z), eye 1.62 m, web yaw -> Unreal -90 - yaw
    "portik-l": ((-1440.0, 1200.0, 162.0), 2.0, -120.0),
    "facade-a": ((-100.0, 1910.0, 162.0), 12.0, 90.0),
    "entrance-c": ((-4650.0, 2320.0, 162.0), 6.0, 180.0),
}
SHOTS = [("warmup", "portik-l", 14.0, False)] + [(c + "-" + p, c, h, False) for p, h in (("day", 14.0), ("dusk", 18.25)) for c in CAMS]
SHOTS.append(("portik-l-dusk-hidden", "portik-l", 18.25, True))
# LUNDEN_2454_SWEEP="a,b,...": also draw the Hus L pane with the unscaled forward instance of the same key (kvarteret's
# std_9fb4bf instance) at these BaseColorFactor alphas, by day and dusk (in-memory MID, nothing saved)
SWEEP = [float(a) for a in os.environ.get("LUNDEN_2454_SWEEP", "").split(",") if a]
for a in SWEEP:
    SHOTS += [(f"portik-l-{p}-a{a:g}", "portik-l", h, a) for p, h in (("day", 14.0), ("dusk", 18.25))]
PANE = "mesh_l0_xm1612_z897_y109"
REF = "/Game/Lunden/Generated/kvarteret/Materials/std_9fb4bf_r5_m30_a35.std_9fb4bf_r5_m30_a35"

os.environ["LUNDEN_VIEWPORT_SIZE"] = "1440x810"
if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
    raise RuntimeError("Cannot load the composed world")
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(900)
WEATHER = u.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
VIEW_TAG = "glass2454-view"
_view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.CameraActor, u.Vector(0, 0, 0))
_view.tags = [u.Name(VIEW_TAG)]
_view.camera_component.set_editor_property("field_of_view", FOV)
_view.camera_component.set_editor_property("constrain_aspect_ratio", False)
saved = save_isolation.isolate()
levels.editor_request_begin_play()


def key_components(game):
    found = []
    for a in u.GameplayStatics.get_all_actors_of_class(game, u.StaticMeshActor):
        c = a.static_mesh_component
        mats = [c.get_material(i) for i in range(c.get_num_materials())]
        if any(m and KEY in m.get_name() for m in mats):
            found.append((a, c, [m.get_path_name() for m in mats if m and KEY in m.get_name()]))
    return found


@u.AutomationScheduler.add_latent_command
def glass2454():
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
        cam, = u.GameplayStatics.get_all_actors_with_tag(game, VIEW_TAG)
        pawn.set_actor_hidden_in_game(True)
        OUT.mkdir(parents=True, exist_ok=True)
        info = {"label": LABEL, "engine": u.SystemLibrary.get_engine_version(), "shots": {}}
        for name, camname, hour, hide in SHOTS:
            loc, pitch, yaw = CAMS[camname]
            for k, v in (("UseClock", False), ("TimeScale", 0.0), ("Year", 2026), ("Month", 11), ("Day", 16), ("Hour", hour),
                         ("Rain", 0.0), ("Snow", 0.0), ("Wet", 0.0), ("CloudOffsetX", 0.0), ("CloudOffsetY", 0.0)):
                sky.set_editor_property(k, v)
            sky.call_method("UpdateSky")
            pawn.teleport(u.Vector(*loc), u.Rotator(roll=0.0, pitch=0.0, yaw=yaw))
            cam.set_actor_location_and_rotation(u.Vector(*loc), u.Rotator(roll=0.0, pitch=pitch, yaw=yaw), False, False)
            player.set_view_target_with_blend(cam, 0.0)
            hidden = []
            alpha = None if isinstance(hide, bool) else hide
            if alpha is not None:
                hide = False
                pane, = [a for a in u.GameplayStatics.get_all_actors_of_class(game, u.StaticMeshActor) if a.get_name() == PANE]
                ref = u.load_asset(REF)
                mid = u.MaterialLibrary.create_dynamic_material_instance(game, ref)
                f = ref.get_vector_parameter_value("BaseColorFactor") if hasattr(ref, "get_vector_parameter_value") else \
                    u.MaterialEditingLibrary.get_material_instance_vector_parameter_value(ref, "BaseColorFactor")
                mid.set_vector_parameter_value("BaseColorFactor", u.LinearColor(f.r, f.g, f.b, alpha))
                original = pane.static_mesh_component.get_material(0)
                pane.static_mesh_component.set_material(0, mid)
                hidden.append(["sweep", alpha, [f.r, f.g, f.b, f.a], ref.get_base_material().get_path_name()])
            if hide:
                for a, c, mats in key_components(game):
                    if (a.get_actor_location() - u.Vector(*loc)).length() < 1500:
                        c.set_visibility(False)
                        hidden.append([a.get_name(), mats])
            start, frames, settled = time.monotonic(), 0, 0
            while settled < 300 or time.monotonic() - start < 10.0:
                frames += 1
                if player.get_view_target() != cam:  # the game may hand the view back to the pawn after a possession
                    player.set_view_target_with_blend(cam, 0.0)
                    cam.set_actor_location_and_rotation(u.Vector(*loc), u.Rotator(roll=0.0, pitch=pitch, yaw=yaw), False, False)
                seen = player.player_camera_manager.get_camera_location()
                settled = settled + 1 if (seen - u.Vector(*loc)).length() < 5 else 0
                if time.monotonic() - start > 180:
                    raise RuntimeError(f"{name}: camera manager at {seen}, expected {loc}")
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
            info["shots"][name] = {"size": list(viewport_capture.verify(target, wanted)), "location": list(loc), "pitch": pitch,
                                   "yaw": yaw, "hour": hour, "hiddenKeyMeshes": hidden, "duskLampsOn": [on, len(lamps)],
                                   "duskLight": sky.get_editor_property("DuskLight"), "settleFrames": frames,
                                   "weather": {n: u.MaterialLibrary.get_scalar_parameter_value(game, WEATHER, n)
                                               for n in ("Daylight", "Night", "PowerAvailable")}}
            for a, c, _ in key_components(game):
                c.set_visibility(True)
            if alpha is not None:
                pane.static_mesh_component.set_material(0, original)
        near = [(a.get_name(), m) for a, c, m in key_components(game)]
        info["keyMeshes"] = near
        info["profile"] = {"overall": gus.get_overall_scalability_level(),
                           "r.ShadowQuality": u.SystemLibrary.get_console_variable_int_value("r.ShadowQuality"),
                           "r.Shadow.Virtual.Enable": u.SystemLibrary.get_console_variable_int_value("r.Shadow.Virtual.Enable"),
                           "r.Nanite": u.SystemLibrary.get_console_variable_int_value("r.Nanite")}
        (OUT / "capture.json").write_text(json.dumps(info, indent=2, default=str) + "\n", encoding="utf-8")
        u.log("LUNDEN_GLASS2454_OK " + json.dumps(info["profile"]))
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
