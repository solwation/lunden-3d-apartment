"""#2634: the visit flats' room lamps from the real player camera, matched to the web views of #2606.

Copy under Content/Python and run with the game viewport size set (HighResShot at the web size):
    LUNDEN_VIEWPORT_SIZE=960x540 run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_visit_lamps_2634
Each of the four #2606 views (L1004 and L1201, hall and living room; eye, yaw and pitch from
docs/verification/2606/native-after.json) is shot on 15 October 2026 in clear weather at 20:00 with only the view's own
lamps on and with every visit lamp off, and at 14:00 with the lamps off. Shots and the lamps' saved candela, specular
scale and light function go to Saved/VisitLamps2634 (report.json).
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402
import player_view  # noqa: E402  #2620: the player camera's FOV is vertical

OUT = PROJECT / "Saved/VisitLamps2634"
MAP = "/Game/Lunden/Maps/L_Lunden"
NEVER = u.PropertyAccessChangeNotifyMode.NEVER
# docs/verification/2606/native-after.json: the player camera of the matched web views and the view's own lamps
VIEWS = {
    "l1004-living": ([-2092.5, 900.0, 162.2], 108.0, -3.07, ["light_taklampan-l1004-vardagsrum_l0_xm2193_z1002"]),
    "l1004-hall": ([-2375.0, 120.0, 162.2], 90.0, -4.0, ["light_taklampan-l1004-hall_l0_xm2366_z175",
                                                         "light_taklampan-l1004-hall_l0_xm2195_z634"]),
    "l1201-living": ([-3751.8, 1057.0, 802.2], 105.0, -3.07, ["light_taklampan-l1201-vardagsrum_l1_xm3825_z1033"]),
    "l1201-hall": ([-4045.0, 259.0, 802.2], 64.0, -4.0, ["light_taklampan-l1201-hall_l1_xm4028_z254"]),
}
STATES = {"evening": (20.0, True), "evening-off": (20.0, False), "day": (14.0, False)}
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)


def xyz(v):
    return [float(v.x), float(v.y), float(v.z)]


OUT.mkdir(parents=True, exist_ok=True)
for old in OUT.glob("*.png"):
    old.unlink()
u.AutomationScheduler.set_latent_command_timeout(900)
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
              "date": [2026, 10, 15], "weather": "clear", "lamps": {}, "views": {}, "passed": False}
    deadline = time.monotonic() + 840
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

        def one(tag):
            found = u.GameplayStatics.get_all_actors_with_tag(world, tag)
            if len(found) != 1:
                raise RuntimeError(f"{tag}: expected one actor, found {len(found)}")
            return found[0]

        def wait(seconds, frames=3):
            until = u.GameplayStatics.get_time_seconds(world) + seconds
            while frames > 0 or u.GameplayStatics.get_time_seconds(world) < until:
                if time.monotonic() > deadline:
                    raise RuntimeError("PIE capture timed out")
                frames -= 1
                yield

        sky = one("lunden:sky")
        visit = {row["id"]: one("lamp:" + row["id"]) for row in measurements["lights"] if row.get("unit")}
        for lid, lamp in visit.items():
            light = lamp.get_component_by_class(u.PointLightComponent)
            fn = light.get_editor_property("light_function_material")
            report["lamps"][lid] = {"candela": lamp.get_editor_property("Candela"),
                                    "specular": light.get_editor_property("specular_scale"),
                                    "radius": light.get_editor_property("attenuation_radius"),
                                    "lightFunction": fn.get_path_name() if fn else None}

        def sky_at(hour):
            for k, v in (("UseClock", False), ("TimeScale", 0.0), ("Year", 2026), ("Month", 10), ("Day", 15),
                         ("Hour", hour), ("Rain", 0.0), ("Snow", 0.0), ("Wet", 0.0),
                         ("CloudOffsetX", 0.0), ("CloudOffsetY", 0.0)):
                sky.set_editor_property(k, v, NEVER)
            sky.call_method("UpdateSky")

        yield from wait(1.5)
        for view, (eye, yaw, pitch, own) in VIEWS.items():
            for state, (hour, lit) in STATES.items():
                sky_at(hour)
                for lid, lamp in visit.items():
                    lamp.call_method("TurnOn" if lit and lid in own else "TurnOff")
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
                label = f"{view}-{state}"
                image = OUT / (label + ".png")
                expected = viewport_capture.request(world, image, pc)
                while not (image.is_file() and image.stat().st_size > 32):
                    if time.monotonic() > deadline:
                        raise RuntimeError("No game viewport PNG for " + label)
                    yield
                yield from wait(0.2)
                size = viewport_capture.verify(image, expected)
                report["views"][label] = {"eye": xyz(at), "yaw": rot.yaw, "pitch": rot.pitch,
                                          "horizontalFov": player_view.horizontal_fov(camera, *size[:2]), "size": list(size), "hour": hour,
                                          "lampsOn": [lid for lid, lamp in visit.items() if lamp.get_editor_property("IsOn")]}
                u.log("LUNDEN_VISIT_LAMPS_2634 " + label + " " + json.dumps(report["views"][label]))
        report["passed"] = True
    finally:
        (OUT / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(SAVE, EDITOR)
    u.log("LUNDEN_VISIT_LAMPS_2634_OK " + str(len(report["views"])))
