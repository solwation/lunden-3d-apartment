"""#3452: place a real cup on the upper floor loft desk, turn and move it via an
isolated bridge, restart PIE offline and retrieve the same cup. -WithRhi for photos."""
import csv
import json
from pathlib import Path
import sys
import tempfile
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/python"))
from png_export import export_png

PIECE = "f-bunk-1-0.7-1.52-0-0"
CHOICE = "loft-desktop-7"
CUP = "coffee-cup-1"
LAYOUT = "/Game/Lunden/Furniture/BP_LundenFurnitureLayout.BP_LundenFurnitureLayout_C"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
RESULTS = PROJECT / "Saved/LoftDesk3452"
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("The composed world is required")
if RHI:
    sky, = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, SKY))
    sky.set_editor_properties({"UseClock": False, "Hour": 12.0, "Month": 6, "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
    view.set_editor_property("tags", ["test:3452-camera"])
u.AutomationScheduler.set_latent_command_timeout(500)


def write_table(folder, filename, packet):
    temporary = folder / (filename + ".tmp")
    with temporary.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(("Key", "SourceString"))
        writer.writerow(("Packet", packet))
    temporary.replace(folder / filename)


def row(piece, revision, location, quat):
    return "\\t".join((piece, str(revision), *(str(v) for v in (location.x, location.y, location.z,
                                                                  quat.x, quat.y, quat.z, quat.w))))


def snapshot(folder, revision, rows):
    write_table(folder, "furniture.csv", f"{revision}\\n" + "\\n".join(row(p, r, l, q) for p, (r, l, q) in rows.items()))


def same_pose(model, location, rotation):
    observed = model.get_actor_rotation().quaternion()
    alignment = abs(observed.x * rotation.x + observed.y * rotation.y +
                    observed.z * rotation.z + observed.w * rotation.w)
    return (model.get_actor_location() - location).length() < 0.1 and alignment > 0.99999


@u.AutomationScheduler.add_latent_command
def test():
    layout = u.load_class(None, LAYOUT)
    if not layout:
        raise RuntimeError("Build the furniture layout receiver before testing")
    isolated_saves = save_isolation.isolate()
    deadline = time.monotonic() + 480
    RESULTS.mkdir(parents=True, exist_ok=True)
    state = {}
    checks = []

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Timed out in the offline furniture test")
        yield

    def wait_frames(seconds):
        game = state["game"]
        reached = u.GameplayStatics.get_time_seconds(game) + seconds
        while u.GameplayStatics.get_time_seconds(game) < reached:
            yield from wait()

    def until(condition, what, seconds=10.0):
        game = state["game"]
        limit = u.GameplayStatics.get_time_seconds(game) + seconds
        while not condition():
            if u.GameplayStatics.get_time_seconds(game) > limit:
                raise RuntimeError("Timed out waiting for " + what)
            yield from wait()

    def check(name, ok, **detail):
        checks.append({"check": name, "ok": bool(ok), **detail})
        u.log(f"LUNDEN_LOFT_DESK {checks[-1]}")
        if not ok:
            raise RuntimeError(f"{name}: {detail}")

    def start():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            receivers = u.GameplayStatics.get_all_actors_of_class(game, layout) if pawn else []
            if receivers:
                break
            yield from wait()
        by_id = {r.get_editor_property("FurnitureId"): r for r in receivers}
        components = {c.get_class().get_name(): c for c in pawn.get_components_by_class(u.ActorComponent)}
        state.update(game=game, pawn=pawn, desk=by_id[PIECE], hand=components["BPC_LundenHand_C"],
                     care=components["BPC_LundenBedCare_C"],
                     network=components["BPC_LundenNetwork_C"], hub=next(r for r in receivers if r.get_editor_property("IsHub")))
        check("no bridge at launch", not state["network"].get_editor_property("SessionPath"))
        yield from until(lambda: state["hand"].get_editor_property("HomeReady"), "restoring inventory", 45)
        state["hub"].call_method("SyncFurnitureLayout")
        yield from wait_frames(1)

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield
        for _ in range(10):
            yield

    def connect(folder):
        session = folder.as_posix().replace("%", "%25").replace(" ", "%20").replace(",", "%2C").replace(")", "%29")
        state["network"].call_method("ConfigureBridge", ("-LundenPlayersBridge=" + session,))
        check("the isolated bridge opens", state["network"].get_editor_property("SessionPath") == folder.as_posix())

    def tagged(tag):
        actor, = u.GameplayStatics.get_all_actors_with_tag(state["game"], tag)
        return actor

    def shot(name, eye, aim):
        if not RHI:
            return
        game = state["game"]
        view = tagged("test:3452-camera")
        capture = view.capture_component2d
        target = u.RenderingLibrary.create_render_target2d(game, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
        target.set_editor_property("target_gamma", 2.2)
        fov = 66.0
        capture.set_editor_properties({"texture_target": target, "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                       "capture_every_frame": False, "capture_on_movement": False, "fov_angle": fov,
                                       "hidden_actors": [state["pawn"]], "always_persist_rendering_state": True})
        view.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, aim), False, True)
        u.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(16):
            capture.capture_scene()
            yield
        (RESULTS / (name + ".png")).unlink(missing_ok=True)
        export_png(u.RenderingLibrary.export_render_target, game, target, RESULTS, name, 960, 600)

    def desk(key):
        return state["desk"].get_editor_property(key)

    def at(x, y, z):
        model = desk("FurnitureActor")
        return model.get_actor_location() + model.get_actor_rotation().quaternion().rotate_vector(u.Vector(x, y, z))

    def aim(target):
        pawn = state["pawn"]
        pc = pawn.get_controller()
        pawn.set_actor_location(at(96, 46, pawn.capsule_component.get_scaled_capsule_half_height() + 3), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from wait_frames(0.35)
        eye = pc.player_camera_manager.get_camera_location()
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, target))
        yield from wait_frames(0.25)
        state["hand"].call_method("Look")

    def hit_name(hand):
        hit = hand.get_editor_property("HitActor")
        return hit.get_name() if hit else None

    def spot(x, y, expect, label):
        point = at(x, y, 73)
        yield from aim(point)
        hand = state["hand"]
        hand.call_method("PlaceSpot")
        pos = hand.get_editor_property("PlaceLocation")
        valid = hand.get_editor_property("PlaceValid")
        check(label, valid == expect and (not expect or (pos - point).length() < 0.3),
              valid=valid, point=point.to_tuple(), result=pos.to_tuple(), yaw=hand.get_editor_property("PlaceRotation").yaw,
              hit=hit_name(hand),
              along=hand.get_editor_property("SpotDistance"), hitDistance=hand.get_editor_property("HitDistance"))

    def cup():
        return tagged("carry:" + CUP).get_attach_parent_actor()

    def verify(label, yaw):
        target = at(-23, 46, 73.1)
        check(label, same_pose(cup(), target, u.Rotator(yaw=yaw).quaternion()),
              expected=target.to_tuple(), actual=cup().get_actor_location().to_tuple(),
              expectedYaw=yaw, yaw=cup().get_actor_rotation().yaw)
        reason = state["desk"].call_method("LoftReason", ("original", CHOICE))
        check("cannot change an occupied desk", not state["desk"].call_method("DeskFree")
              and "Plocka undan" in reason, reason=reason)
        check("another cup cannot use the same point", not state["hand"].call_method("DeskCupClear", (target,)))

    try:
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            yield from start()
            check("original bunk has no desk", desk("LoftChoice") == "original" and not desk("DeskOn"))
            write_table(folder, "furniture-materials.csv", r"1\n" + PIECE + r"\tvariant\t" + CHOICE + r"\t1")
            snapshot(folder, 10, {PIECE: (10, u.Vector(80, 220, 325), u.Rotator().quaternion()),
                                  "f-malm-1-0.7-2.83-0-0": (10, u.Vector(70, 380, 325), u.Rotator().quaternion())})
            connect(folder)
            yield from until(lambda: desk("LoftChoice") == CHOICE, "loft variant", 20)
            hand = state["hand"]
            check("first desk active, second bunk unchanged", desk("DeskOn") and len(hand.get_editor_property("DeskLowA")) > 1
                  and not len(hand.get_editor_property("DeskLowB")) and state["desk"].call_method("DeskFree"))
            index = list(map(str, hand.get_editor_property("ItemTags"))).index(CUP)
            check("cup index comes from coffee", index in hand.get_editor_property("DeskCupIndices"))
            hand.call_method("Take", (index, cup(), tagged("carry:" + CUP)))
            yield from spot(-22, 21, False, "keyboard blocks the cup")
            yield from spot(-16, 46, False, "body exceeds edge")
            # The body fits at 42 but the handle pointing towards the keyboard
            # doesn't. Rotate over the centre, where all eight turns fit.
            yield from spot(-23, 42, False, "body fits but handle crosses free strip")
            check("handle faces keyboard", abs(hand.get_editor_property("PlaceRotation").yaw + 90) < .1)
            yield from spot(-23, 46, True, "free strip beside computer")
            pc = state["pawn"].get_controller()
            # Input events can land together on a long render frame. Stop
            # after four registered 45 degree turns, with a bounded retry.
            for _ in range(8):
                if hand.get_editor_property("PlaceTurn") == 4:
                    break
                u.SystemLibrary.execute_console_command(state["game"], "Input.+key R 1", pc)
                yield from wait_frames(.25)
                u.SystemLibrary.execute_console_command(state["game"], "Input.-key R", pc)
                yield from wait_frames(.25)
            yield from spot(-23, 42, True, "same point with handle turned away from keyboard")
            check("handle turned via R", abs(hand.get_editor_property("PlaceRotation").yaw - 90) < .1,
                  turns=hand.get_editor_property("PlaceTurn"))
            yield from spot(-23, 46, True, "free centre with handle turned")
            hand.call_method("TryUse")
            yield from wait_frames(0.5)
            check("released", hand.get_editor_property("Held") == -1)
            yaw = cup().get_actor_rotation().yaw
            verify("placed", yaw)
            yield from shot("placed", at(35, 54, 105), at(-24, 36, 79))
            care = state["care"]
            top = desk("LoftUpperSpot")
            unit = care.get_editor_property("SpotUnit")[top]
            made = care.get_editor_property("Made")
            care.call_method("Rumple", (unit,))
            check("start making above the placed cup", care.call_method("TryMake", (top,)))
            yield from until(lambda: care.get_editor_property("Made") > made, "making the loft")
            verify("placed cup after making the bed", yaw)
            model = desk("FurnitureActor")
            delta = 180.0
            moved = u.Vector(180, 290, 325)
            rotation = u.Rotator(yaw=model.get_actor_rotation().yaw + delta).quaternion()
            snapshot(folder, 12, {PIECE: (12, moved, rotation)})
            yield from until(lambda: desk("PieceRevision") == 12, "turn and move")
            yield from wait_frames(2.5)
            check("moved bunk", same_pose(model, moved, rotation))
            verify("moved cup", yaw + delta)
            saved = u.GameplayStatics.load_game_from_slot("LundenSave", 0)
            saved_pose, = [v for k, v in saved.get_editor_property("HomeTransforms").items() if str(k).split(":")[-1] == CUP]
            check("saved world transform", same_pose(cup(), saved_pose.translation, saved_pose.rotation),
                  position=saved_pose.translation.to_tuple())
            care.call_method("Rumple", (unit,))
            yield from stop()
            yield from start()
            yield from until(lambda: desk("PieceRevision") == 12 and desk("LoftChoice") == CHOICE, "offline replay")
            check("restored bunk", same_pose(desk("FurnitureActor"), moved, rotation))
            check("offline unmade loft", PIECE + ":loft:0" in state["care"].get_editor_property("Rumpled")
                  and not desk("LoftRumpled").get_editor_property("hidden") and desk("LoftDuvet").get_editor_property("hidden"))
            verify("offline cup", yaw + delta)
            yield from shot("restored", at(35, 54, 105), at(-24, 36, 79))
            box = tagged("carry:" + CUP)
            yield from aim(box.get_actor_location())
            hand = state["hand"]
            hand.call_method("TryUse")
            check("picked up after restart", hand.get_editor_property("Held") == index and state["desk"].call_method("DeskFree"),
                  held=hand.get_editor_property("Held"), hit=hit_name(hand))
            check("can restore after pickup", not state["desk"].call_method("LoftReason", ("original", CHOICE)))
            yield from shot("picked", at(35, 54, 105), at(-24, 36, 79))
            result = {"engine": u.SystemLibrary.get_engine_version(), "piece": PIECE, "checks": checks}
            (RESULTS / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
            u.log(f"LUNDEN_LOFT_DESK_OK {len(checks)} checks")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated_saves, editor)
