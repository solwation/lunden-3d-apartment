"""#2562 diagnostic fixture (not a product test): the #2454 portik-l camera, 16 Nov 2026 clear, 14:00 and 18:15,
plus controls: hidden fixed sidelight glass, nearby lights' shadows off, and cameras inside the passage behind the
sidelight. Copy into unreal/Lunden/Content/Python/ (untracked) and run with run-tests -WithRhi. Nothing is saved."""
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

LABEL = os.environ.get("LUNDEN_2562_LABEL", "run")
OUT = PROJECT / "Saved/Pane2562" / LABEL
FOV = 104.50486755371094
CAMS = {  # portik-l: docs/verification/2431/views.json (as #2454); inside: in the passage behind the sidelight
    "portik-l": ((-1440.0, 1200.0, 162.0), 2.0, -120.0),
    "inside": ((-1500.0, 880.0, 162.0), 10.0, 180.0),
    "inside-up": ((-1500.0, 880.0, 162.0), 35.0, 180.0),
}
SHOTS = [("warmup", "portik-l", 14.0, ""), ("portik-l-day", "portik-l", 14.0, ""),
         ("portik-l-dusk", "portik-l", 18.25, ""), ("portik-l-dusk-noside", "portik-l", 18.25, "noside"),
         ("portik-l-dusk-noshadow", "portik-l", 18.25, "noshadow"), ("inside-dusk", "inside", 18.25, ""),
         ("inside-up-dusk", "inside-up", 18.25, ""), ("inside-up-dusk-noshadow", "inside-up", 18.25, "noshadow")]
ONLY = [s for s in os.environ.get("LUNDEN_2562_SHOTS", "").split(",") if s]
if ONLY:
    SHOTS = [s for s in SHOTS if s[0] in ONLY or s[0] == "warmup"]
SIDE = u.Vector(-1612.0, 848.0, 109.0)  # mesh_l0_xm1612_z848_y109 (web P0 - 0.02, sidelight), checked in the log

os.environ["LUNDEN_VIEWPORT_SIZE"] = "1440x810"
if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
    raise RuntimeError("Cannot load the composed world")
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(900)
WEATHER = u.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
VIEW_TAG = "pane2562-view"
_view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.CameraActor, u.Vector(0, 0, 0))
_view.tags = [u.Name(VIEW_TAG)]
_view.camera_component.set_editor_property("field_of_view", FOV)
_view.camera_component.set_editor_property("constrain_aspect_ratio", False)
saved = save_isolation.isolate()
levels.editor_request_begin_play()


def near_meshes(game, centre, radius):
    found = []
    for a in u.GameplayStatics.get_all_actors_of_class(game, u.Actor):
        for c in a.get_components_by_class(u.StaticMeshComponent):
            o, e, _ = u.SystemLibrary.get_component_bounds(c)
            if (o - centre).length() < radius + e.length():
                mats = [c.get_material(i) for i in range(c.get_num_materials())]
                found.append((a, c, [m.get_path_name() if m else None for m in mats],
                              [round(v, 1) for v in (o.x, o.y, o.z, e.x, e.y, e.z)]))
    return found


def near_lights(game, centre, radius):
    found = []
    for a in u.GameplayStatics.get_all_actors_of_class(game, u.Actor):
        for c in a.get_components_by_class(u.LightComponent):
            p = c.get_world_location()
            if isinstance(c, u.DirectionalLightComponent) or (p - centre).length() < radius:
                found.append((a, c))
    return found


@u.AutomationScheduler.add_latent_command
def pane2562():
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
        side = [m for m in near_meshes(game, SIDE, 60.0)]
        info["sideMeshes"] = [[a.get_name(), c.get_name(), m, b] for a, c, m, b in side]
        for name, camname, hour, mode in SHOTS:
            loc, pitch, yaw = CAMS[camname]
            for k, v in (("UseClock", False), ("TimeScale", 0.0), ("Year", 2026), ("Month", 11), ("Day", 16), ("Hour", hour),
                         ("Rain", 0.0), ("Snow", 0.0), ("Wet", 0.0), ("CloudOffsetX", 0.0), ("CloudOffsetY", 0.0)):
                sky.set_editor_property(k, v)
            sky.call_method("UpdateSky")
            pawn.teleport(u.Vector(*loc), u.Rotator(roll=0.0, pitch=0.0, yaw=yaw))
            cam.set_actor_location_and_rotation(u.Vector(*loc), u.Rotator(roll=0.0, pitch=pitch, yaw=yaw), False, False)
            player.set_view_target_with_blend(cam, 0.0)
            undo = []
            if mode == "noside":
                for a, c, m, b in side:
                    if any(p and ("glass" in p.lower() or p.rsplit("_", 1)[-1][:1] == "a") for p in m):
                        c.set_visibility(False)
                        undo.append(("vis", c, a.get_name(), m))
            if mode == "noshadow":
                for a, c in near_lights(game, SIDE, 2500.0):
                    if c.get_editor_property("cast_shadows") and not isinstance(c, u.DirectionalLightComponent):
                        c.set_cast_shadows(False)
                        undo.append(("shadow", c, a.get_name(), c.get_class().get_name()))
            start, frames, settled = time.monotonic(), 0, 0
            while settled < 300 or time.monotonic() - start < 10.0:
                frames += 1
                if player.get_view_target() != cam:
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
                                   "yaw": yaw, "hour": hour, "mode": mode, "changed": [list(x[2:]) for x in undo],
                                   "duskLampsOn": [on, len(lamps)], "settleFrames": frames,
                                   "weather": {n: u.MaterialLibrary.get_scalar_parameter_value(game, WEATHER, n)
                                               for n in ("Daylight", "Night", "PowerAvailable")}}
            for kind, c, *_ in undo:
                if kind == "vis":
                    c.set_visibility(True)
                else:
                    c.set_cast_shadows(True)
        info["lights"] = [[a.get_name(), c.get_class().get_name(), [round(v) for v in (c.get_world_location().x, c.get_world_location().y, c.get_world_location().z)],
                           c.get_editor_property("intensity"), c.get_editor_property("cast_shadows")]
                          for a, c in near_lights(game, SIDE, 2500.0)]
        info["profile"] = {"overall": gus.get_overall_scalability_level(),
                           "r.ShadowQuality": u.SystemLibrary.get_console_variable_int_value("r.ShadowQuality"),
                           "r.Shadow.Virtual.Enable": u.SystemLibrary.get_console_variable_int_value("r.Shadow.Virtual.Enable"),
                           "r.Nanite": u.SystemLibrary.get_console_variable_int_value("r.Nanite")}
        (OUT / "capture.json").write_text(json.dumps(info, indent=2, default=str) + "\n", encoding="utf-8")
        u.log("LUNDEN_PANE2562_OK " + json.dumps(info["profile"]))
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
