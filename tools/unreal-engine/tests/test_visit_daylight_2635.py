"""#2635: the visit flats' daylight from the real player camera, in #2606's views and measurement areas.

Copy under Content/Python and run with the game viewport size set (HighResShot at the web size):
    LUNDEN_VIEWPORT_SIZE=960x540 run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_visit_daylight_2635
#2606's four visit views (L1004 and L1201, hall and living room) and its L1007 control view are shot on
15 October 2026 at 14:00 in clear weather with every visit lamp off. The camera keeps #2606's 90 degree horizontal
field of view, so #2606's web pictures and crops (docs/verification/2606/crops.json) still apply; the game itself
shows the web's 72 degrees vertical since #2620.
LUNDEN_2635_VARIANTS (JSON list) adds isolation shots: each {"name", "mpc": {scalar: value}, "lights": {component: scale}}
overrides MPC_LundenWeather scalars after UpdateSky (WindowSkyStrength/WindowSunStrength 0 = no window light,
WindowAmbientFill 0 = no hemisphere fill) and scales the sky's directional lights (Sun, Fill). The plain shot is
`<view>-day.png`, a variant `<view>-day-<name>.png`. Shots and readbacks go to Saved/VisitDaylight2635 (report.json).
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
import player_view  # noqa: E402

OUT = PROJECT / "Saved/VisitDaylight2635"
MAP = "/Game/Lunden/Maps/L_Lunden"
MPC = "/Game/Lunden/Lighting/MPC_LundenWeather"
NEVER = u.PropertyAccessChangeNotifyMode.NEVER
FOV = 90.0  # docs/verification/2606/native-after.json: horizontalFov of the measured views
# docs/verification/2606/native-after.json: eye, yaw and pitch of the matched web views and the L1007 control view
VIEWS = {
    "l1004-living": ([-2092.5, 900.0, 162.2], 108.0, -3.07),
    "l1004-hall": ([-2375.0, 120.0, 162.2], 90.0, -4.0),
    "l1201-living": ([-3751.8, 1057.0, 802.2], 105.0, -3.07),
    "l1201-hall": ([-4045.0, 259.0, 802.2], 64.0, -4.0),
    "l1007-control": ([250.0, 820.0, 162.0], 97.0, -4.0),
    "l1007-up": ([250.0, 820.0, 162.0], 60.0, 22.0),  # #2833: the ceiling's edges, the hall and the skirting
    "l1007-skirting": ([250.0, 820.0, 162.0], 150.0, -18.0),
    "l1007-hall": ([250.0, 820.0, 162.0], -60.0, 4.0),
}
VARIANTS = [{"name": ""}] + json.loads(os.environ.get("LUNDEN_2635_VARIANTS") or "[]")
WATCH = ("Daylight", "WindowSkyStrength", "WindowSunStrength", "WindowAmbientFill")
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)


def xyz(v):
    return [float(v.x), float(v.y), float(v.z)]


OUT.mkdir(parents=True, exist_ok=True)
for old in OUT.glob("*.png"):
    old.unlink()
u.AutomationScheduler.set_latent_command_timeout(1500)
if not u.EditorLoadingAndSavingUtils.load_map(MAP):
    raise RuntimeError("Compose L_Lunden first")
SAVE = save_isolation.isolate()
try:
    LEVELS.editor_request_begin_play()
except Exception:
    SAVE.restore()
    raise


@u.AutomationScheduler.add_latent_command
def run():
    measurements = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
    report = {"engine": u.SystemLibrary.get_engine_version(), "sourceCommit": measurements.get("sourceCommit"),
              "date": [2026, 10, 15], "hour": 14.0, "weather": "clear", "variants": VARIANTS, "views": {}, "passed": False}
    deadline = time.monotonic() + 1440
    try:
        pawn = world = None
        while not pawn:
            if time.monotonic() > deadline:
                raise RuntimeError("PIE did not possess a player")
            world = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(world, 0) if world else None
            yield
        pc = pawn.get_controller()
        camera = u.GameplayStatics.get_player_camera_manager(world, 0)
        mpc = u.load_asset(MPC)

        def one(tag):
            found = u.GameplayStatics.get_all_actors_with_tag(world, tag)
            if len(found) != 1:
                raise RuntimeError(f"{tag}: expected one actor, found {len(found)}")
            return found[0]

        current = {}

        def override():
            # The sky's own Tick and the weather keep rewriting the collection and its lights: re-apply every frame
            for name, value in current.get("mpc", {}).items():
                u.MaterialLibrary.set_scalar_parameter_value(world, mpc, name, float(value))
            for name, scale in current.get("lights", {}).items():
                lights[name].set_intensity(base_intensity[name] * float(scale))

        def wait(seconds, frames=3):
            until = u.GameplayStatics.get_time_seconds(world) + seconds
            while frames > 0 or u.GameplayStatics.get_time_seconds(world) < until:
                if time.monotonic() > deadline:
                    raise RuntimeError("PIE capture timed out")
                frames -= 1
                override()
                yield

        sky = one("lunden:sky")
        lights = {c.get_name(): c for c in sky.get_components_by_class(u.DirectionalLightComponent)}
        visit = [one("lamp:" + row["id"]) for row in measurements["lights"] if row.get("unit")]
        base_intensity = {}

        def sky_at(variant):
            for k, v in (("UseClock", False), ("TimeScale", 0.0), ("Year", 2026), ("Month", 10), ("Day", 15),
                         ("Hour", 14.0), ("Rain", 0.0), ("Snow", 0.0), ("Wet", 0.0),
                         ("CloudOffsetX", 0.0), ("CloudOffsetY", 0.0)):
                sky.set_editor_property(k, v, NEVER)
            sky.call_method("UpdateSky")
            base_intensity.update({n: c.intensity for n, c in lights.items()})
            current.clear()
            current.update(variant)
            sky.set_actor_tick_enabled(not (variant.get("mpc") or variant.get("lights")))
            override()

        yield from wait(1.5)
        for lamp in visit:
            lamp.call_method("TurnOff")
        # PlayerController's `fov` command (PlayerCameraManager.SetFOV, not exposed to Python) locks the horizontal
        # angle at the camera manager's default 16:9 shape
        u.SystemLibrary.execute_console_command(world, f"fov {FOV}", pc)
        for view, (eye, yaw, pitch) in VIEWS.items():
            for variant in VARIANTS:
                sky_at(variant)
                # stand the pawn so that its camera is at the recorded eye
                for _ in range(3):
                    at = camera.get_camera_location()
                    offset = [a - b for a, b in zip(eye, xyz(at))]
                    p = pawn.get_actor_location()
                    pawn.set_actor_location(u.Vector(p.x + offset[0], p.y + offset[1], p.z + offset[2]), False, True)
                    pawn.character_movement.stop_movement_immediately()
                    pc.set_control_rotation(u.Rotator(roll=0, pitch=pitch, yaw=yaw))
                    yield from wait(0.3)
                yield from wait(1.0)
                at, rot = camera.get_camera_location(), camera.get_camera_rotation()
                if max(abs(a - b) for a, b in zip(xyz(at), eye)) > 3 or abs((rot.yaw - yaw + 180) % 360 - 180) > 0.2:
                    raise RuntimeError(f"{view}: camera at {xyz(at)} yaw {rot.yaw}, wanted {eye} yaw {yaw}")
                u.AutomationLibrary.finish_loading_before_screenshot()
                label = f"{view}-day" + (f"-{variant['name']}" if variant["name"] else "")
                image = OUT / (label + ".png")
                override()
                params = {n: u.MaterialLibrary.get_scalar_parameter_value(world, mpc, n) for n in WATCH}
                expected = viewport_capture.request(world, image, pc)
                while not (image.is_file() and image.stat().st_size > 32):
                    if time.monotonic() > deadline:
                        raise RuntimeError("No game viewport PNG for " + label)
                    override()
                    yield
                yield from wait(0.2)
                size = viewport_capture.verify(image, expected)
                if abs(player_view.horizontal_fov(camera, *size[:2]) - FOV) > 0.5:
                    raise RuntimeError(f"{label}: horizontal FOV {player_view.horizontal_fov(camera, *size[:2])}, wanted {FOV}")
                after = {n: u.MaterialLibrary.get_scalar_parameter_value(world, mpc, n) for n in WATCH}
                if after != params:
                    raise RuntimeError(f"{label}: weather parameters changed during the shot: {params} -> {after}")
                report["views"][label] = {"eye": xyz(at), "yaw": rot.yaw, "pitch": rot.pitch,
                                          "horizontalFov": player_view.horizontal_fov(camera, *size[:2]),
                                          "size": list(size), "mpc": params,
                                          "lights": {n: c.intensity for n, c in lights.items()},
                                          "lampsOn": [lamp.get_name() for lamp in visit if lamp.get_editor_property("IsOn")]}
                u.log("LUNDEN_VISIT_DAYLIGHT_2635 " + label + " " + json.dumps(report["views"][label]))
        sky.set_actor_tick_enabled(True)
        report["passed"] = True
    finally:
        (OUT / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(SAVE, EDITOR)
    u.log("LUNDEN_VISIT_DAYLIGHT_2635_OK " + str(len(report["views"])))
