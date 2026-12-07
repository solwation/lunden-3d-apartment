"""Verify layout replay and normal preview/placement in the composed world using an isolated bridge."""

import csv
import json
import os
from pathlib import Path
import sys
import tempfile
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
MEASUREMENTS = Path(os.environ.get("LUNDEN_FURNITURE_MEASUREMENTS", str(PROJECT / "Import/measurements.json")))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

PIECE = "f-zzplant-0-0.37-11.4-0-0"
ROUND_RUG = "f-rug-1-1.65-2.25-0-0"
LAYOUT = "/Game/Lunden/Furniture/BP_LundenFurnitureLayout.BP_LundenFurnitureLayout_C"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
RESULTS = PROJECT / "Saved/Furniture2339"
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("The composed world is required")
if RHI:
    sky, = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, SKY))
    sky.set_editor_properties({"UseClock": False, "Hour": 14.0, "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
u.AutomationScheduler.set_latent_command_timeout(180)


def write_table(folder, filename, packet):
    temporary = folder / (filename + ".tmp")
    with temporary.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(("Key", "SourceString"))
        writer.writerow(("Packet", packet))
    temporary.replace(folder / filename)


def write_snapshot(folder, revision, location, rotation):
    row = (PIECE, str(revision), str(location.x), str(location.y), str(location.z),
           str(rotation.x), str(rotation.y), str(rotation.z), str(rotation.w))
    packet = f"{revision}\\n" + "\\t".join(row)
    write_table(folder, "furniture.csv", packet)


def request(folder, verb, previous=""):
    for path in folder.glob("game-*.csv"):
        try:
            raw = path.read_bytes()
            text = raw.decode("utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig")
            rows = csv.DictReader(text.splitlines())
            packet = next((row["SourceString"] for row in rows if row.get("Key") == "Packet"), "")
        except (OSError, UnicodeError, csv.Error):
            continue
        fields = packet.replace("\\t", "\t").split("\t")
        if len(fields) >= 3 and fields[0] == "furniture-edit" and fields[1] != previous and fields[2] == verb:
            return fields
    return None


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
    deadline = time.monotonic() + 125
    RESULTS.mkdir(parents=True, exist_ok=True)

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Timed out waiting for the furniture layout replay")
        yield

    def wait_frames(game, seconds):
        reached = u.GameplayStatics.get_time_seconds(game) + seconds
        while u.GameplayStatics.get_time_seconds(game) < reached:
            yield from wait()

    def shot(game, controller, name):
        path = RESULTS / (name + ".png")
        path.unlink(missing_ok=True)
        expected = viewport_capture.request(game, path, controller)
        while not path.is_file() or path.stat().st_size < 32:
            yield from wait()
        return viewport_capture.verify(path, expected)

    try:
        with tempfile.TemporaryDirectory(prefix="furniture-", dir=PROJECT / "Saved") as directory:
            folder = Path(directory)
            levels.editor_request_begin_play()
            while True:
                game = editor.get_game_world()
                pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
                receivers = u.GameplayStatics.get_all_actors_of_class(game, layout) if pawn else []
                if receivers:
                    break
                yield from wait()
            # #2647: one receiver per movable piece; the plant's is also the hub that holds the unlocked state.
            receiver, = [r for r in receivers if r.get_editor_property("FurnitureId") == PIECE]
            if not receiver.get_editor_property("IsHub"):
                raise RuntimeError("The plant's receiver is no longer the hub this test unlocks")
            model = receiver.get_editor_property("FurnitureActor")
            if not model or not model.actor_has_tag("webId:" + PIECE):
                raise RuntimeError("The layout receiver does not own the measured web furniture")
            network = next(component for component in pawn.get_components_by_class(u.ActorComponent)
                           if component.get_class().get_name() == "BPC_LundenNetwork_C")
            session = folder.as_posix().replace("%", "%25").replace(" ", "%20").replace(",", "%2C").replace(")", "%29")
            network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + session,))
            if network.get_editor_property("SessionPath") != folder.as_posix():
                raise RuntimeError("The normal launcher argument did not open the isolated bridge")
            original = model.get_actor_location()
            destination = original + u.Vector(50, -50, 0)
            initial = model.get_actor_rotation()
            measured = json.loads(MEASUREMENTS.read_text(encoding="utf-8"))
            authored, = (row["unreal"] for row in measured["furnishing"]["items"] if row["webId"] == PIECE)
            if (original - u.Vector(*authored["location"])).length() > 0.1:
                raise RuntimeError("The actor's starting pivot differs from the exported world pose")
            axes = (model.get_actor_forward_vector(), model.get_actor_right_vector(), model.get_actor_up_vector())
            for axis, observed in zip("xyz", axes):
                if (observed - u.Vector(*authored["axes"][axis])).length() > 0.001:
                    raise RuntimeError(f"The actor's starting {axis} axis differs from the export")
            moved = u.Rotator(pitch=initial.pitch, yaw=initial.yaw + 45, roll=initial.roll).quaternion()
            original_rotation = initial.quaternion()
            shots = {}
            if RHI:
                controller = pawn.get_controller()
                feet = original + u.Vector(186, -145, 0)
                half = pawn.capsule_component.get_scaled_capsule_half_height()
                pawn.set_actor_location(u.Vector(feet.x, feet.y, feet.z + half + 4), False, True)
                pawn.character_movement.stop_movement_immediately()
                camera = controller.player_camera_manager
                yield from wait_frames(game, 0.7)
                view = u.MathLibrary.find_look_at_rotation(camera.get_camera_location(),
                                                          (original + destination) * 0.5 + u.Vector(0, 0, 56))
                controller.set_control_rotation(view)
                yield from wait_frames(game, 2.0)
                shots["before"] = yield from shot(game, controller, "plant-before")
            write_snapshot(folder, 12, destination, moved)
            while receiver.get_editor_property("PieceRevision") != 12:
                yield from wait()
            if not same_pose(model, destination, moved):
                raise RuntimeError("The actor's position or rotation differs from the accepted layout")
            if RHI:
                yield from wait_frames(game, 1.0)
                shots["after"] = yield from shot(game, controller, "plant-after")
            requests = (csv.DictReader(file.read_text(encoding="utf-8-sig").splitlines())
                        for file in folder.glob("game-*.csv"))
            if not any(row.get("SourceString") == "furniture" for request in requests for row in request):
                raise RuntimeError("The normal furniture timer did not send a bridge request")
            write_snapshot(folder, 11, original, original_rotation)
            while not receiver.get_editor_property("LastPacket").startswith("11\n"):
                yield from wait()
            if not same_pose(model, destination, moved):
                raise RuntimeError("A stale layout overrode the newer pose")
            write_snapshot(folder, 13, original, original_rotation)
            while receiver.get_editor_property("PieceRevision") != 13:
                yield from wait()
            if not same_pose(model, original, original_rotation):
                raise RuntimeError("A newer layout could not restore the authored pose")
            edit_result = None
            if RHI:
                room, = [component for component in pawn.get_components_by_class(u.ActorComponent)
                         if component.get_class().get_name() == "BPC_LundenSharedRoom_C"]
                room.call_method("SendChat", ("/möblera native-preview-fixture",))
                unlock = request(folder, "unlock")
                while unlock is None:
                    yield from wait()
                    unlock = request(folder, "unlock")
                if unlock[3:] != ["native-preview-fixture"]:
                    raise RuntimeError("The private command did not use the correct launcher exchange")
                write_table(folder, "furniture-edit.csv", unlock[1] + r"\tunlocked")
                while not receiver.get_editor_property("Editing"):
                    yield from wait()

                def look(point):
                    view = u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), point)
                    controller.set_control_rotation(view)
                    yield from wait_frames(game, 0.3)

                def press_e():
                    u.SystemLibrary.execute_console_command(game, "Input.+key E 1", controller)
                    yield from wait_frames(game, 0.12)
                    u.SystemLibrary.execute_console_command(game, "Input.-key E", controller)
                    yield from wait_frames(game, 0.3)

                parts = receiver.get_editor_property("FurnitureParts")
                meshes = [actor for actor in parts if (mesh := actor.get_component_by_class(u.StaticMeshComponent))
                          and mesh.static_mesh]
                pot = min(meshes, key=lambda actor: actor.get_actor_bounds(False)[0].z)
                yield from look(pot.get_actor_bounds(False)[0])
                eye = camera.get_camera_location()
                direction = u.MathLibrary.get_forward_vector(camera.get_camera_rotation())
                end = eye + direction * receiver.get_editor_property("Reach")
                def visible_target(complex_surface):
                    hit = u.SystemLibrary.line_trace_single(game, eye, end, u.TraceTypeQuery.ECC_VISIBILITY,
                                                           complex_surface, [pawn], u.DrawDebugTrace.NONE, True)
                    if isinstance(hit, tuple):
                        hit = hit[-1] if hit[0] else None
                    fields = hit.to_tuple() if hit else None
                    return fields[9] if fields and fields[0] else None

                simple = visible_target(False)
                target = visible_target(True)
                simple_label = simple.get_actor_label() if simple else None
                if target not in parts:
                    label = target.get_actor_label() if target else None
                    raise RuntimeError(f"Aiming at {pot.get_actor_label()} hit {label!r} with complex visibility"
                                       f" and {simple_label!r} with simple visibility")
                yield from press_e()
                if not receiver.get_editor_property("Previewing"):
                    raise RuntimeError(f"Normal E hit {target.get_actor_label()} but did not select the plant")
                yield from look(eye + u.Vector(0, 0, 200))
                yield from press_e()
                if (receiver.get_editor_property("ValidSpot") or not receiver.get_editor_property("Previewing")
                        or request(folder, "move") is not None):
                    raise RuntimeError("Normal E did not reject placement away from the floor")
                room.call_method("SendChat", ("/möblera vrid",))
                yield from look(destination + u.Vector(45, -28, 0))
                if not receiver.get_editor_property("ValidSpot"):
                    raise RuntimeError("The plant preview rejected the empty floor next to the original")
                preview = receiver.get_editor_property("PreviewRoot")
                for part in receiver.get_editor_property("PreviewParts"):
                    mesh = part.get_component_by_class(u.StaticMeshComponent)
                    if not mesh.get_editor_property("disallow_nanite"):
                        raise RuntimeError("The translucent furniture preview requires raster rendering")
                preview_at = preview.get_actor_location()
                preview_quat = preview.get_actor_rotation().quaternion()
                grid = measured["interaction"]["carry"]["floorGrid"]
                if any(abs(axis - round(axis / grid) * grid) > 0.001 for axis in (preview_at.x, preview_at.y)):
                    raise RuntimeError("The preview missed the exported floor grid")
                edit_rotation = u.Rotator(pitch=initial.pitch, yaw=initial.yaw - 45, roll=initial.roll).quaternion()
                if not same_pose(model, original, original_rotation) or not same_pose(preview, preview_at, edit_rotation):
                    raise RuntimeError("Preview changed the original or missed the web's 45-degree rotation")
                shots["preview"] = yield from shot(game, controller, "plant-preview")
                yield from press_e()
                confirmed = request(folder, "move")
                while confirmed is None:
                    yield from wait()
                    confirmed = request(folder, "move")
                expected = [preview_at.x, preview_at.y, preview_at.z, preview_quat.x, preview_quat.y, preview_quat.z, preview_quat.w]
                if confirmed[3:5] != [PIECE, "13"] or any(abs(float(value) - wanted) > 0.001
                     for value, wanted in zip(confirmed[5:], expected, strict=True)):
                    raise RuntimeError("The stock E placement sent a different revision or transform")

                write_snapshot(folder, 14, preview_at, preview_quat)
                write_table(folder, "furniture-edit.csv", confirmed[1] + r"\tapplied")
                while receiver.get_editor_property("Previewing"):
                    yield from wait()
                if not same_pose(model, preview_at, preview_quat):
                    raise RuntimeError("The accepted launcher state did not replace the preview with the plant")
                shots["confirmed"] = yield from shot(game, controller, "plant-placed")
                edit_result = {"base": 13, "accepted": 14, "previewMatchesPlacement": True,
                               "invalidAimBlocked": True, "floorGridCm": grid, "selectedPart": target.get_actor_label(),
                               "simpleTraceHit": simple_label,
                               "transform": expected, "realInput": "E"}
            textile_result = None
            if RHI:
                # #2648: every rug is bound; this flow keeps using the round bedroom rug.
                material_id = ROUND_RUG
                if not any(row["id"] == material_id for row in measured["interaction"]["furnitureMaterials"]["surfaces"]):
                    raise RuntimeError("The round rug is not in the exported material catalogue")
                bound = list(receiver.get_editor_property("FabricIds"))
                if material_id not in bound:
                    raise RuntimeError("The round rug is not bound to the approved material catalogue")
                textile_mesh = receiver.get_editor_property("FabricMeshes")[bound.index(material_id)]
                surface = textile_mesh.get_owner()
                starting = textile_mesh.get_material(0)
                write_table(folder, "furniture-materials.csv", r"1\n" + material_id + r"\ttextile\toriginal\t2")
                while not receiver.get_editor_property("FabricKnown"):
                    yield from wait()
                centre, _ = surface.get_actor_bounds(False)
                upper = measured["interaction"]["carry"]["floors"][1]["unreal"][2]
                stand = centre + u.Vector(70, 95, 0)
                pawn.set_actor_location(u.Vector(stand.x, stand.y, upper + half + 4), False, True)
                pawn.character_movement.stop_movement_immediately()
                yield from wait_frames(game, 0.7)
                yield from look(centre)
                room.call_method("SendChat", ("/möblera tyg Sand",))
                if receiver.get_editor_property("FabricPreview") != "rug-sand" or textile_mesh.get_material(0) == starting:
                    raise RuntimeError("The approved Sand choice did not change the actual rug's local preview")
                room.call_method("SendChat", ("/möblera avbryt",))
                if receiver.get_editor_property("FabricPreview") or textile_mesh.get_material(0) != starting:
                    raise RuntimeError("Cancelling the material preview did not restore the genuine original rug")
                yield from wait_frames(game, 0.6)
                shots["fabricOriginal"] = yield from shot(game, controller, "rug-original")
                room.call_method("SendChat", ("/möblera tyg Sand",))
                yield from wait_frames(game, 0.6)
                shots["fabricPreview"] = yield from shot(game, controller, "rug-preview")
                yield from wait_frames(game, 0.3)
                yield from press_e()
                saved_fabric = request(folder, "material")
                until = u.GameplayStatics.get_time_seconds(game) + 2.0
                while saved_fabric is None and u.GameplayStatics.get_time_seconds(game) < until:
                    yield from wait()
                    saved_fabric = request(folder, "material")
                if saved_fabric is None:
                    state = {name: receiver.get_editor_property(name) for name in
                             ("Editing", "FabricPreview", "FabricBase", "StatusText")}
                    state["pending"] = bool(receiver.get_editor_property("EditToken"))
                    state["busy"] = receiver.call_method("Busy", ())
                    state["reflectedUse"] = receiver.call_method("TryFurniture", ())
                    yield from wait_frames(game, 0.2)
                    state["reflectedUseSentMaterial"] = request(folder, "material") is not None
                    raise RuntimeError(f"Normal E did not send the active textile preview: {state}")
                if saved_fabric[3:] != [material_id, "textile", "rug-sand", "2"]:
                    raise RuntimeError("The material save used a different surface, choice or revision")
                write_table(folder, "furniture-materials.csv", r"1\n" + material_id + r"\ttextile\trug-sand\t3")
                write_table(folder, "furniture-edit.csv", saved_fabric[1] + r"\tapplied")
                while receiver.get_editor_property("FabricPreview"):
                    yield from wait()
                if receiver.get_editor_property("FabricRevision") != 3 or textile_mesh.get_material(0) == starting:
                    raise RuntimeError("The accepted colour was not reapplied when the preview ended")
                yield from wait_frames(game, 0.6)
                shots["fabricApplied"] = yield from shot(game, controller, "rug-applied")
                textile_result = {"material": material_id, "choice": "rug-sand", "base": 2, "accepted": 3,
                                  "cancelRestoredOriginal": True, "realInput": "E"}
            result = {
                "engine": u.SystemLibrary.get_engine_version(),
                "piece": PIECE,
                "originalCm": [original.x, original.y, original.z],
                "destinationCm": [destination.x, destination.y, destination.z],
                "turnDegrees": 45,
                "accepted": 12,
                "rejectedStale": 11,
                "restored": 13,
                "viewportImages": shots,
                "edit": edit_result,
                "fabric": textile_result,
            }
            (RESULTS / "poses.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
            u.log("LUNDEN_FURNITURE_LAYOUT_OK revision 12, stale 11 ignored, revision 13 restored")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated_saves, editor)
