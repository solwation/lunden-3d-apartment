"""#2525: Auto's graphics level with real frame times in a rendered L_Lunden PIE session (Windows editor, GPU).

For each frame target (60, then 30) the HUD's regulator runs on the real HUD tick (SetAutoLive turns it on: under
automation it stays idle), starting at Hög: first a loaded view (high over the block, the whole site in view) for
LOADED_S, then a light view (close to an L1007 wall) for LIGHT_S, with the editor's frame cap off (UNCAPPED). Every second the script records the regulator's last
window mean (AutoLastMs), the level and the wall-clock time per editor frame. "shot showui" pictures: each view at
the end of its run, and the settings page in Auto at 60 FPS (start) and with a manual level at 30 FPS (end).
Stage as Content/Python/test_auto_quality_measure.py (untracked) and run the single automation test with a GPU and
-RenderOffScreen. Writes Saved/Automation/auto-quality-<id>/measure.json and logs LUNDEN_AUTO_MEASURE_OK.
"""
import json
from pathlib import Path
import struct
import sys
import time
import uuid

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
HUD_COMPONENT = "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C"
SAVE_LIBRARY = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
LOADED_S, LIGHT_S = 30.0, 40.0
UNCAPPED = ("t.MaxFPS 0", "r.VSync 0", "t.IdleWhenNotForeground 0")
VIEWS = {  # Unreal cm / degrees; the start is at (287.5, -1200), L1007 spans x 0..575, y 0..1270
    "loaded": (u.Vector(287.5, -3200.0, 2600.0), u.Rotator(roll=0, pitch=-28.0, yaw=90.0)),
    "light": (u.Vector(480.0, 640.0, 140.0), u.Rotator(roll=0, pitch=-10.0, yaw=0.0)),
}
SHOTS = PROJECT / "Saved/Screenshots"
OUTPUT = PROJECT / "Saved/Automation" / ("auto-quality-" + uuid.uuid4().hex)
OUTPUT.mkdir(parents=True)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
if not u.EditorLoadingAndSavingUtils.load_map(MAP):
    raise RuntimeError("The composed L_Lunden is required")
camera = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.CameraActor, u.Vector(0, 0, 100))
camera.root_component.set_mobility(u.ComponentMobility.MOVABLE)
camera.tags = [u.Name("auto-quality-camera")]
gus = u.GameUserSettings.get_game_user_settings()
original_level = gus.get_overall_scalability_level()
saved_slot = save_isolation.isolate()


@u.AutomationScheduler.add_latent_command
def measure():
    try:
        levels.editor_request_begin_play()
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            game = editor.get_game_world()
            pc = u.GameplayStatics.get_player_controller(game, 0) if game else None
            if pc and pc.get_controlled_pawn() and pc.get_components_by_class(u.load_class(None, HUD_COMPONENT)) \
                    and u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky"):
                break
            yield
        else:
            raise RuntimeError("PIE did not start with BPC_LundenUI and the composed sky")
        for command in UNCAPPED:  # the editor's PIE otherwise holds 60 fps, which hides the load
            u.SystemLibrary.execute_console_command(game, command)
        warm = time.monotonic() + 10
        while time.monotonic() < warm:  # streaming and shader warm-up
            yield
        ui = pc.get_components_by_class(u.load_class(None, HUD_COMPONENT))[0]
        hud, menu = ui.get_editor_property("Hud"), ui.get_editor_property("Menu")
        cam = [a for a in u.GameplayStatics.get_all_actors_with_tag(game, "auto-quality-camera")][0]
        pc.set_view_target_with_blend(cam, 0)
        save_lib = u.get_default_object(u.load_class(None, SAVE_LIBRARY))

        def setting(key):
            return save_lib.call_method("GetSetting", (key, "missing", game))[0]

        def shot(name):  # capture_ui.py's: "shot showui", then wait for a complete PNG
            before = set(SHOTS.rglob("*.png")) if SHOTS.exists() else set()
            u.SystemLibrary.execute_console_command(game, "shot showui")
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                yield
                made = set(SHOTS.rglob("*.png")) - before
                if len(made) != 1:
                    continue
                path, = made
                try:
                    with path.open("rb") as picture:
                        if picture.read(8) != b"\x89PNG\r\n\x1a\n":
                            continue
                        header = picture.read(8)
                        while len(header) == 8:
                            size, kind = struct.unpack(">I4s", header)
                            picture.seek(size, 1)
                            crc = picture.read(4)
                            if len(crc) == 4 and kind == b"IEND" and size == 0:
                                break
                            header = picture.read(8)
                        else:
                            continue
                    path.replace(OUTPUT / (name + ".png"))
                except (FileNotFoundError, PermissionError):
                    continue
                return
            raise RuntimeError("No completed screenshot for " + name)

        def settings_shot(name):
            menu.call_method("Open", (False,))
            menu.call_method("ShowSettings")
            for _ in range(20):
                yield
            labels = {n: str(menu.get_editor_property(n).get_content().get_text()) for n in ("BtnQualityLabel", "BtnTargetLabel")}
            yield from shot(name)
            menu.call_method("Close")
            for _ in range(10):
                yield
            return labels

        while setting("graphics.mode") != "auto":
            menu.call_method("CycleQuality")
        hud.call_method("AutoStep", (3,))
        settings = {"autoAt60": (yield from settings_shot("settings-auto-60"))}
        result = {"engine": u.SystemLibrary.get_engine_version(), "rhi": u.SystemLibrary.get_rendering_device_name()
                  if hasattr(u.SystemLibrary, "get_rendering_device_name") else None,
                  "resolution": [gus.get_screen_resolution().x, gus.get_screen_resolution().y], "runs": []}
        for target in (60, 30):
            if round(1 / hud.get_editor_property("AutoBudget")) != target:
                menu.call_method("ToggleTarget")
            hud.call_method("SetAutoLive", (True,))
            hud.call_method("AutoStep", (3,))
            for view, seconds in (("loaded", LOADED_S), ("light", LIGHT_S)):
                location, rotation = VIEWS[view]
                cam.set_actor_location_and_rotation(location, rotation, False, True)
                samples, frames, last = [], 0, time.monotonic()
                start = last
                next_sample = start + 1.0
                while time.monotonic() - start < seconds:
                    yield
                    frames += 1
                    now = time.monotonic()
                    if now >= next_sample:
                        samples.append({"t": round(now - start, 2), "frameMs": round(1000 * (now - last) / frames, 2),
                                        "windowMs": round(hud.get_editor_property("AutoLastMs"), 2),
                                        "level": gus.get_overall_scalability_level(),
                                        "trial": hud.get_editor_property("AutoTrial")})
                        frames, last, next_sample = 0, now, next_sample + 1.0
                yield from shot(f"view-{target}-{view}")
                tail = samples[len(samples) // 2:]
                run = {"target": target, "view": view, "seconds": seconds, "saved": setting("graphics.auto"),
                       "finalLevel": gus.get_overall_scalability_level(),
                       "medianFrameMsSecondHalf": sorted(s["frameMs"] for s in tail)[len(tail) // 2] if tail else None,
                       "steps": hud.get_editor_property("AutoSteps"), "samples": samples}
                result["runs"].append(run)
                u.log("LUNDEN_AUTO_MEASURE " + json.dumps({k: v for k, v in run.items() if k != "samples"}))
        menu.call_method("CycleQuality")  # Auto -> Lägsta, a manual level; the target stays 30
        menu.call_method("CycleQuality")  # Låg
        settings["manualAt30"] = yield from settings_shot("settings-manual-30")
        result["settings"] = settings
        result["savedAtEnd"] = {k: setting(k) for k in ("graphics.mode", "graphics.quality", "graphics.auto", "graphics.fps")}
        u.log("LUNDEN_AUTO_MEASURE settings " + json.dumps(result["settings"], ensure_ascii=False))
        (OUTPUT / "measure.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log(f"LUNDEN_AUTO_MEASURE output {OUTPUT}")
        u.log("LUNDEN_AUTO_MEASURE_OK")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
        gus.set_overall_scalability_level(original_level)
        gus.apply_non_resolution_settings()
