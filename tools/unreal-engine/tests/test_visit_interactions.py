"""#2602: use a kitchen switch, cupboard, drawer and mixer with E in each visit flat.

Copy under Content/Python and run run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_visit_interactions.
The test records its actual evening camera poses and screenshots in Saved/VisitInteractions2602.
"""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import player_view  # noqa: E402  #2620: the player camera's FOV is vertical
import save_isolation  # noqa: E402

OUT = PROJECT / "Saved/VisitInteractions2602"
MAP = "/Game/Lunden/Maps/L_Lunden"
DAY = {"Year": 2026, "Month": 10, "Day": 15, "Hour": 20.0}
MEASUREMENTS = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
VISITS = MEASUREMENTS["interaction"]["visits"]
KITCHENS = {
    "L1004": {
        "floor": 0, "cupboard": (-1988, 192, 50), "drawer": (-1962, 299, 82),
        "view": [(-2141, 120), (-1952, 270, 125)],
    },
    "L1201": {
        "floor": 640, "cupboard": (-3671, 654, 690), "drawer": (-3645, 496, 722),
        "view": [(-3755, 454), (-3650, 620, 765)],
    },
}
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)


def one(world, tag):
    found = u.GameplayStatics.get_all_actors_with_tag(world, tag)
    if len(found) != 1:
        raise RuntimeError(f"{tag}: expected one actor, found {len(found)}")
    return found[0]


def xyz(vector):
    return [float(vector.x), float(vector.y), float(vector.z)]


def capture(world, pawn, label):
    camera = u.GameplayStatics.get_player_camera_manager(world, 0)
    actor = one(world, "test:2602-camera")
    at, angle = camera.get_camera_location(), camera.get_camera_rotation()
    actor.set_actor_location_and_rotation(at, angle, False, True)
    target = u.RenderingLibrary.create_render_target2d(world, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    component = actor.capture_component2d
    for field, value in {
        "texture_target": target, "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
        "fov_angle": player_view.capture_fov(camera, target), "always_persist_rendering_state": True,
        "override_custom_near_clipping_plane": True, "custom_near_clipping_plane": 28.0,
        "hidden_actors": [actor, pawn, *pawn.get_attached_actors(True, True)],
    }.items():
        component.set_editor_property(field, value)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(24):
        component.capture_scene()
    u.RenderingLibrary.export_render_target(world, target, str(OUT), label + ".png")
    if not (OUT / (label + ".png")).is_file():
        raise RuntimeError("The rendered screenshot was not written: " + label)
    return {"eye": xyz(at), "yaw": angle.yaw, "pitch": angle.pitch, "horizontalFov": player_view.capture_fov(camera, target)}


def opener(rows, mode, centre):
    return min((row for row in rows if row["mode"] == mode),
               key=lambda row: math.dist(centre, row["pick"]["centre"]["unreal"]))


def setup():
    world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    if not world:
        raise RuntimeError("Compose L_Lunden first")
    sky = one(world, "lunden:sky")
    for field, value in {"UseClock": False, "TimeScale": 0.0, **DAY}.items():
        sky.set_editor_property(field, value)
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    camera = actors.spawn_actor_from_class(u.SceneCapture2D, u.Vector())
    camera.tags = [u.Name("test:2602-camera")]
    camera.capture_component2d.set_editor_property("capture_every_frame", False)
    camera.capture_component2d.set_editor_property("capture_on_movement", False)
    save = save_isolation.isolate()
    try:
        LEVELS.editor_request_begin_play()
    except Exception:
        save.restore()
        raise
    return save


OUT.mkdir(parents=True, exist_ok=True)
u.AutomationScheduler.set_latent_command_timeout(900)
SAVE = setup()


@u.AutomationScheduler.add_latent_command
def run():
    report = {"engine": u.SystemLibrary.get_engine_version(), "lighting": DAY, "units": {}}
    try:
        deadline = time.monotonic() + 780
        pawn = None
        while not pawn:
            if time.monotonic() > deadline:
                raise RuntimeError("PIE did not possess a player")
            world = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(world, 0) if world else None
            yield
        pc = pawn.get_controller()
        half = pawn.capsule_component.get_scaled_capsule_half_height()

        def wait(seconds):
            until = u.GameplayStatics.get_time_seconds(world) + seconds
            while u.GameplayStatics.get_time_seconds(world) < until:
                if time.monotonic() > deadline:
                    raise RuntimeError("PIE interaction test timed out")
                yield

        def aim(at, feet):
            pawn.set_actor_location(u.Vector(*feet), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from wait(0.15)
            x, y, z = (b - a for a, b in zip(xyz(pawn.get_actor_eyes_view_point()[0]), at))
            pc.set_control_rotation(u.Rotator(roll=0, pitch=math.degrees(math.atan2(z, math.hypot(x, y))),
                                              yaw=math.degrees(math.atan2(y, x))))
            yield from wait(0.23)

        def visibility_hit(start, end):
            hit = u.SystemLibrary.line_trace_single(world, start, end, u.TraceTypeQuery.ECC_VISIBILITY, False,
                                                    [pawn], u.DrawDebugTrace.NONE, True)
            if isinstance(hit, tuple):
                hit = hit[-1] if hit[0] else None
            parts = hit.to_tuple() if hit else None
            hit_actor = parts[9] if parts and parts[0] else None
            return hit_actor.get_actor_label() if hit_actor else None

        def use(row, proxy_kind, feet, floor, pause=0.25):
            actor = one(world, "interact:" + row["id"])
            start = actor.get_editor_property("ChangeCount")
            proxy = one(world, proxy_kind + "-use:" + row["id"])
            centre = point = proxy.get_actor_location()
            drawer = proxy_kind == "storage" and row["mode"] == "drawer"
            if drawer:
                # The pick volume includes the drawer behind the counter. Aim at its visible face from standing height.
                movement = u.Vector(*row["open"]["unreal"]) - u.Vector(*row["closed"]["unreal"])
                normal = movement.normal()
                depth = sum(abs(axis) * half_size for axis, half_size in zip(xyz(normal), row["pick"]["halfCm"]))
                point = centre + normal * (depth - 1.5)
            yield from aim(xyz(point), [*feet, floor + half + 4])
            eye = pawn.get_actor_eyes_view_point()[0]
            if drawer:
                report.setdefault("drawerTraces", {})[row["id"]] = {
                    "centre": visibility_hit(eye, centre), "front": visibility_hit(eye, point)}
            u.SystemLibrary.execute_console_command(world, "Input.+key E 1", pc)
            yield
            u.SystemLibrary.execute_console_command(world, "Input.-key E", pc)
            yield from wait(pause)
            if actor.get_editor_property("ChangeCount") != start + 1:
                eye = pawn.get_actor_eyes_view_point()[0]
                direction = u.MathLibrary.get_forward_vector(pc.get_control_rotation())
                label = visibility_hit(eye, eye + direction * 220)
                raise RuntimeError(f"E did not reach {proxy_kind} {row['id']} from {feet}; aimed at {xyz(point)}, hit {label}")
            return actor

        yield from wait(1.5)
        for unit, layout in KITCHENS.items():
            rows, floor = VISITS[unit], layout["floor"]
            switch = next(row for row in rows["switches"] if row["room"] == "Kök / matplats")
            tap = next(row for row in rows["taps"] if row["name"] == "köksblandaren")
            cabinet = opener(rows["storage"], "hinge", layout["cupboard"])
            drawer = opener(rows["storage"], "drawer", layout["drawer"])
            live_lamps = {row["id"]: one(world, "lamp:" + row["id"])
                          for row in MEASUREMENTS["lights"] if row.get("unit")}
            siblings = set(live_lamps) - set(switch["lamps"])
            lamps_on = lambda ids: [lid for lid in ids if live_lamps[lid].get_editor_property("IsOn")]
            x, y, _ = switch["position"]["unreal"]
            nx, ny, _ = switch["normal"]["unreal"]
            switch_feet = (x + 80 * nx, y + 80 * ny)
            feet, at = layout["view"]
            test = report["units"][unit] = {"switch": switch["id"], "linkedLamps": switch["lamps"],
                                             "cupboard": cabinet["id"], "drawer": drawer["id"], "tap": tap["id"]}
            if lamps_on(live_lamps):
                raise RuntimeError("Visit lamps must start off")
            yield from aim(at, [*feet, floor + half + 4])
            test["offView"] = capture(world, pawn, unit + "-off")
            yield from use(switch, "switch", switch_feet, floor, pause=1.0)
            if set(lamps_on(switch["lamps"])) != set(switch["lamps"]) or lamps_on(siblings):
                raise RuntimeError(f"{unit}: switch failed to isolate its own room lamps")
            for lid in switch["lamps"]:
                shade = live_lamps[lid].get_editor_property("ShadeMaterials")
                if len(shade) != 1 or shade[0].get_vector_parameter_value("EmissiveFactor").r <= 0:
                    raise RuntimeError(f"{unit}: the fitting {lid} did not light")
            for label, row in (("cupboard", cabinet), ("drawer", drawer)):
                cx, cy, _ = row["pick"]["centre"]["unreal"]
                actor = yield from use(row, "storage", (cx - 91, cy), floor, pause=row["seconds"] + 0.25)
                here = xyz(actor.get_actor_location())
                desired = row["open"]["unreal"]
                angle = actor.get_actor_rotation()
                if math.dist(here, desired) > 1 or not actor.get_editor_property("TargetOpen"):
                    raise RuntimeError(f"{unit}: {label} failed to reach its web open pose")
                if label == "cupboard":
                    expected = actor.get_editor_property("OpenRotation").quaternion()
                    got = angle.quaternion()
                    if math.dist(xyz(expected.rotate_vector(u.Vector(0, 1, 0))), xyz(got.rotate_vector(u.Vector(0, 1, 0)))) > 0.02:
                        raise RuntimeError(f"{unit}: {label} failed to rotate to its web open pose")
                test[label + "Open"] = here
            px, py, _ = tap["pick"]["unreal"]
            water = one(world, "water:" + tap["id"])
            if not water.get_editor_property("hidden"):
                raise RuntimeError(f"{unit}: water starts running")
            yield from use(tap, "tap", (px - 116, py), floor)
            if water.get_editor_property("hidden"):
                raise RuntimeError(f"{unit}: E did not start water")
            yield from aim(at, [*feet, floor + half + 4])
            test["onView"] = capture(world, pawn, unit + "-on")
            yield from use(tap, "tap", (px - 116, py), floor)
            if not water.get_editor_property("hidden"):
                raise RuntimeError(f"{unit}: E did not stop water")
            yield from use(switch, "switch", switch_feet, floor, pause=1.0)
            if lamps_on(live_lamps):
                raise RuntimeError(f"{unit}: E did not turn the lamps back off")
        allrum = [row for row in VISITS["L1201"]["switches"] if row["room"] == "Allrum"]
        peers = [one(world, "interact:" + row["id"]) for row in allrum]
        if len(peers) < 2:
            raise RuntimeError("L1201 Allrum is missing its switch peers")
        peers[0].call_method("OpenDoor")
        if not all(peer.get_editor_property("TargetOpen") for peer in peers):
            raise RuntimeError("L1201 Allrum switches did not share the on state")
        peers[1].call_method("CloseDoor")
        if any(peer.get_editor_property("TargetOpen") for peer in peers):
            raise RuntimeError("L1201 Allrum switches did not share the off state")
        report["allrumSwitches"] = [row["id"] for row in allrum]
        report["passed"] = True
        u.log("LUNDEN_VISIT_INTERACTIONS_OK 2 switches, 2 cupboards, 2 drawers, 2 taps")
    finally:
        (OUT / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(SAVE, EDITOR)
