"""#2845: a moved chair, stool or armchair takes its place to sit along (furniture_seats.py), on the composed L_Lunden.

A shared layout from an isolated bridge moves every bound seat 40 cm and turns it a quarter. Each spot's eye, aim, yaw and
shared body root must stand as before in the piece's own frame. Then the player walks to the moved armchair, sits with E at its new
place (and not where it stood), and the layout's way back restores the authored spots. Copy to Content/Python and run
run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_furniture_seats. Writes Saved/Seats2845; logs LUNDEN_FURNITURE_SEATS_OK.
"""
import csv
import json
import math
from pathlib import Path
import sys
import tempfile
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

OUT = PROJECT / "Saved/Seats2845"
OUT.mkdir(parents=True, exist_ok=True)
M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
SPOTS = M["spawn"]["rest"]["spots"]
ARMCHAIR = "f-armchair-0-0.78-8.38-0-0"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
sky, = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"))
sky.set_editor_properties({"UseClock": False, "Hour": 14.0, "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
eye_actor = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
eye_actor.tags = [u.Name("test:seats-capture")]
eye_actor.capture_component2d.set_editor_property("capture_every_frame", False)
eye_actor.capture_component2d.set_editor_property("capture_on_movement", False)
saves = save_isolation.isolate()
u.AutomationScheduler.set_latent_command_timeout(300)


@u.AutomationScheduler.add_latent_command
def run():
    deadline = time.monotonic() + 280
    result = {}

    def tick():
        if time.monotonic() > deadline:
            raise RuntimeError("The furniture seats test timed out")
        yield

    try:
        with tempfile.TemporaryDirectory(prefix="seats-", dir=PROJECT / "Saved") as directory:
            folder = Path(directory)
            levels.editor_request_begin_play()
            receivers = []
            while not receivers:
                yield from tick()
                game = editor.get_game_world()
                pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
                receivers = u.GameplayStatics.get_all_actors_of_class(
                    game, u.load_class(None, "/Game/Lunden/Furniture/BP_LundenFurnitureLayout.BP_LundenFurnitureLayout_C")) if pawn else []
            pc, camera = pawn.get_controller(), u.GameplayStatics.get_player_camera_manager(game, 0)
            parts = {c.get_class().get_name(): c for c in pawn.get_components_by_class(u.ActorComponent)}
            rest, network = parts["BPC_LundenRest_C"], parts["BPC_LundenNetwork_C"]

            def seconds(t):
                end = u.GameplayStatics.get_time_seconds(game) + t
                while u.GameplayStatics.get_time_seconds(game) < end:
                    yield from tick()

            yield from seconds(1)
            path = folder.as_posix().replace("%", "%25").replace(" ", "%20").replace(",", "%2C").replace(")", "%29")
            network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + path,))
            seats = [r for r in receivers if len(r.get_editor_property("SeatIndex"))]
            assert len(seats) == 11, [r.get_editor_property("FurnitureId") for r in seats]

            def layout(revision, poses):
                rows = ["\\t".join([r.get_editor_property("FurnitureId"), str(revision), *map(str, (at.x, at.y, at.z, q.x, q.y, q.z, q.w))])
                        for r, (at, q) in poses.items()]
                with (folder / "furniture.tmp").open("w", encoding="utf-8-sig", newline="") as output:
                    csv.writer(output).writerows((("Key", "SourceString"), ("Packet", f"{revision}\\n" + "\\n".join(rows))))
                (folder / "furniture.tmp").replace(folder / "furniture.csv")
                while any(r.get_editor_property("PieceRevision") != revision for r in poses):
                    yield from tick()

            def spots(r):
                return [(i, rest.get_editor_property("SpotEye")[i], rest.get_editor_property("SpotAim")[i], rest.get_editor_property("SpotYaw")[i],
                         rest.get_editor_property("SpotStartYaw")[i], network.get_editor_property("RootBases")[i]) for i in r.get_editor_property("SeatIndex")]

            def wrong(r, turn, shift, home):
                """Every spot against the exported one, turned `turn` degrees round the piece's home and shifted."""
                bad = []
                for i, eye, aim, yaw, start, base in spots(r):
                    s = SPOTS[i]
                    for name, got, was in (("eye", eye, s["eye"]), ("aim", aim, s["aim"]), ("root", base, {"unreal": s["networkRoot"]["baseCm"]})):
                        x, y, z = (a - b for a, b in zip(was["unreal"], (home.x, home.y, home.z)))
                        c, n = math.cos(math.radians(turn)), math.sin(math.radians(turn))
                        want = u.Vector(home.x + shift.x + c * x - n * y, home.y + shift.y + n * x + c * y, home.z + z)
                        if (got - want).length() > .1:
                            bad.append((name, i, str(got), str(want)))
                    for name, got, was in (("yaw", yaw, s["yaw"]), ("startYaw", start, s["startYaw"])):
                        if abs((got - was - turn + 180) % 360 - 180) > .01:
                            bad.append((name, i, got, was + turn))
                return bad

            models = {r: r.get_editor_property("FurnitureActor") for r in seats}
            homes = {r: (a.get_actor_location(), a.get_actor_rotation()) for r, a in models.items()}
            assert not any(wrong(r, 0, u.Vector(), homes[r][0]) for r in seats)
            shift = u.Vector(40, 0, 0)
            turned = lambda rot, by: u.Rotator(pitch=rot.pitch, yaw=rot.yaw + by, roll=rot.roll).quaternion()  # noqa: E731

            chair, = [r for r in seats if r.get_editor_property("FurnitureId") == ARMCHAIR]
            spot = chair.get_editor_property("SeatIndex")[0]
            old_eye = rest.get_editor_property("SpotEye")[spot]
            half = pawn.capsule_component.get_scaled_capsule_half_height()

            def picture(name, at, look):
                if not RHI:
                    return
                shot, = u.GameplayStatics.get_all_actors_with_tag(game, "test:seats-capture")
                target = u.RenderingLibrary.create_render_target2d(game, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8)
                target.set_editor_property("target_gamma", 2.2)
                for field, v in {"texture_target": target, "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR, "fov_angle": 85.0,
                                 "always_persist_rendering_state": True}.items():
                    shot.capture_component2d.set_editor_property(field, v)
                shot.set_actor_location_and_rotation(at, u.MathLibrary.find_look_at_rotation(at, look), False, True)
                u.AutomationLibrary.finish_loading_before_screenshot()
                for _ in range(10):
                    shot.capture_component2d.capture_scene()
                u.RenderingLibrary.export_render_target(game, target, str(OUT), name + ".png")

            def press_e():
                u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
                yield from seconds(.15)
                u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
                yield from seconds(1.6)

            def use(point, where):
                pawn.set_actor_location(u.Vector(where.x, where.y, half + 3), False, True)
                pawn.character_movement.stop_movement_immediately()
                yield from seconds(.6)
                pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), point))
                yield from seconds(.3)
                yield from press_e()

            above = u.Vector(330, 900, 165)
            picture("before", above, old_eye + u.Vector(40, 0, -60))
            yield from layout(21, {r: (homes[r][0] + shift * (2 if r == chair else 1), turned(homes[r][1], 90)) for r in seats})
            bad = {r.get_editor_property("FurnitureId"): b for r in seats if (b := wrong(r, 90, shift * (2 if r == chair else 1), homes[r][0]))}
            assert not bad, bad
            picture("moved", above, old_eye + u.Vector(40, 0, -60))
            new_eye, new_aim = rest.get_editor_property("SpotEye")[spot], rest.get_editor_property("SpotAim")[spot]
            facing = math.radians(rest.get_editor_property("SpotYaw")[spot])  # (from the front: the back and arms stop the view ray)
            yield from use(new_aim, u.Vector(new_aim.x + 100 * math.cos(facing), new_aim.y + 100 * math.sin(facing), 0))
            result["sat"] = {"spot": rest.get_editor_property("Spot"), "eye": str(camera.get_camera_location()), "want": str(new_eye)}
            assert rest.get_editor_property("Spot") == spot and (camera.get_camera_location() - new_eye).length() < 6, result["sat"]
            picture("seated", above, old_eye + u.Vector(40, 0, -60))
            yield from press_e()
            assert rest.get_editor_property("Spot") < 0
            yield from layout(22, {r: (homes[r][0], homes[r][1].quaternion()) for r in seats})
            bad = {r.get_editor_property("FurnitureId"): b for r in seats if (b := wrong(r, 0, u.Vector(), homes[r][0]))}
            assert not bad, bad
            result["pieces"] = sorted(r.get_editor_property("FurnitureId") for r in seats)
            u.log("LUNDEN_FURNITURE_SEATS_OK " + json.dumps(result))
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saves, editor)
