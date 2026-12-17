"""#2860: the web's `klädsel` choices on L1007's upholstery, cushions and bed linen in the composed world, through an
isolated launcher file bridge (the same receiver as the rugs, test_furniture_fabric.py).

Checks, with stock E and the ordinary /möblera chat command:
- every exported upholstery surface is bound with all its material slots and every catalogue choice;
- the accepted state of several surfaces is replayed on the right surface only; furniture poses stay;
- an older surface revision never replaces a newer one;
- a preview on the aimed sofa surface is local, cancel restores the accepted choice, E sends that surface's id, name,
  choice and own base revision; a second surface on the double bed's linen saves likewise;
- every exported curtain is bound with the `gardin` catalogue on all its panels; the living room's curtain, aimed at
  through its pick box, previews, cancels and saves a choice (the curtain light controller wraps the shown material in a
  dynamic instance, so materials compare by their parent).
Viewport images go to Saved/Furniture2860 with the results JSON.
"""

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

LAYOUT = "/Game/Lunden/Furniture/BP_LundenFurnitureLayout.BP_LundenFurnitureLayout_C"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
SOFA = "f-sofa-0-4.09-11.615-0-0"            # level 0, the living room's corner sofa
ARMCHAIR = "f-armchair-0-0.78-8.38-0-0"      # level 0
BED = "f-bed-1-4.35-2.55-0-0"                # level 1, the double bed (IDANÄS) and its linen
CURTAIN = "f-curtain-living-room"            # level 0, the living room's south window (src/config.js CURTAINS)
RESULTS = PROJECT / "Saved/Furniture2860"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("The composed world is required")
if RHI:
    sky, = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, SKY))
    sky.set_editor_properties({"UseClock": False, "Hour": 14.0, "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
u.AutomationScheduler.set_latent_command_timeout(420)


def write_table(folder, filename, packet):
    temporary = folder / (filename + ".tmp")
    with temporary.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(("Key", "SourceString"))
        writer.writerow(("Packet", packet))
    temporary.replace(folder / filename)


def materials_table(folder, rows):
    write_table(folder, "furniture-materials.csv",
                r"1\n" + r"\n".join(rf"{piece}\t{surface}\t{choice}\t{revision}" for (piece, surface), choice, revision in rows))


def requests(folder, verb):
    found = []
    for path in folder.glob("game-*.csv"):
        try:
            raw = path.read_bytes()
            text = raw.decode("utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig")
            rows = csv.DictReader(text.splitlines())
            packet = next((row["SourceString"] for row in rows if row.get("Key") == "Packet"), "")
        except (OSError, UnicodeError, csv.Error):
            continue
        fields = packet.replace("\\t", "\t").split("\t")
        if len(fields) >= 3 and fields[0] == "furniture-edit" and fields[2] == verb:
            found.append(fields)
    return found


def poses(game):
    result = {}
    for actor in u.GameplayStatics.get_all_actors_of_class(game, u.Actor):
        tags = [str(tag) for tag in actor.tags if str(tag).startswith("webId:f-")]
        if tags:
            t = actor.get_actor_transform()
            result[tags[0] + "|" + actor.get_actor_label()] = [round(v, 3) for v in (
                t.translation.x, t.translation.y, t.translation.z,
                t.rotation.x, t.rotation.y, t.rotation.z, t.rotation.w)]
    return result


@u.AutomationScheduler.add_latent_command
def test():
    layout = u.load_class(None, LAYOUT)
    if not layout:
        raise RuntimeError("Build the furniture layout receiver before testing")
    if not RHI:
        raise RuntimeError("The upholstery trial aims the stock camera and needs a renderer (-RenderOffScreen -D3D12)")
    isolated_saves = save_isolation.isolate()
    deadline = time.monotonic() + 380
    RESULTS.mkdir(parents=True, exist_ok=True)
    measured = json.loads(MEASUREMENTS.read_text(encoding="utf-8"))
    exported = measured["interaction"]["furnitureMaterials"]["upholstery"]
    curtains = measured["interaction"]["furnitureMaterials"]["curtains"]
    floors = [row["unreal"][2] for row in measured["interaction"]["carry"]["floors"]]
    cameras = {}

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Timed out in the upholstery trial")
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
        manager = controller.player_camera_manager
        eye = manager.get_camera_location()
        forward = u.MathLibrary.get_forward_vector(manager.get_camera_rotation())
        cameras[name + ".png"] = {"eye": [eye.x, eye.y, eye.z], "forward": [forward.x, forward.y, forward.z],
                                  "fov": manager.get_fov_angle()}
        return viewport_capture.verify(path, expected)

    try:
        with tempfile.TemporaryDirectory(prefix="upholstery-", dir=PROJECT / "Saved") as directory:
            folder = Path(directory)
            levels.editor_request_begin_play()
            while True:
                game = editor.get_game_world()
                pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
                receivers = u.GameplayStatics.get_all_actors_of_class(game, layout) if pawn else []
                if receivers:
                    break
                yield from wait()
            receiver, = [r for r in receivers if list(r.get_editor_property("FabricIds"))]
            receiver.call_method("ResolveFabricLate")  # #2860: the patio's slots (once; SyncFabric also calls it)
            prop = receiver.get_editor_property
            keys = list(zip(prop("FabricIds"), prop("FabricSurfaces")))
            catalogues = list(prop("FabricCatalogues"))
            bound = [key for key, catalogue in zip(keys, catalogues) if catalogue == "klädsel"]
            wanted = [(row["id"], row["surface"]) for row in exported["surfaces"]]
            if sorted(bound) != sorted(wanted):
                raise RuntimeError(f"Bound upholstery {sorted(set(wanted) - set(bound))[:8]} missing, "
                                   f"{sorted(set(bound) - set(wanted))[:8]} extra")
            hung = [key for key, catalogue in zip(keys, catalogues) if catalogue == "gardin"]
            if sorted(hung) != sorted((row["id"], row["surface"]) for row in curtains["surfaces"]):
                raise RuntimeError(f"Bound curtains {sorted(hung)} differ from the export")
            slot_meshes, slot_elements = list(prop("FabricSlotMeshes")), list(prop("FabricSlotElements"))
            slot_of, slot_keys = list(prop("FabricSlotOf")), list(prop("FabricSlotKeys"))
            catalogue = prop("FabricMaterials")
            slots = {key: [j for j, owner in enumerate(slot_of) if owner == i] for i, key in enumerate(keys)}

            def base(material):
                # the curtain light controller (build_curtains.py) shows a dynamic instance of the chosen material
                return material.get_editor_property("parent") if isinstance(material, u.MaterialInstanceDynamic) else material

            originals = {j: base(slot_meshes[j].get_material(slot_elements[j])) for j in range(len(slot_of))}
            choice_ids = [c["id"] for c in exported["choices"] if c["id"] != "original"]
            offered = {"klädsel": choice_ids, "gardin": [c["id"] for c in curtains["choices"] if c["id"] != "original"]}
            missing = [(slot_keys[j], c) for j in range(len(slot_of)) for c in offered.get(catalogues[slot_of[j]], [])
                       if slot_keys[j] + "/" + c not in catalogue]
            if missing:
                raise RuntimeError(f"Upholstery slots lack choices: {missing[:6]}")
            for row in curtains["surfaces"]:
                panels = len(slots[(row["id"], row["surface"])])
                if panels < sum(len(s["nodes"]) for s in row["slots"]):
                    raise RuntimeError(f"{row['id']} binds {panels} panels")
            for key in wanted:
                exported_slots = sum(len(s["nodes"]) for row in exported["surfaces"]
                                     if (row["id"], row["surface"]) == key for s in row["slots"])
                if len(slots[key]) < exported_slots:
                    raise RuntimeError(f"{key} binds {len(slots[key])} slots of {exported_slots} exported nodes")

            def material(j, choice):
                return originals[j] if choice == "original" else catalogue[slot_keys[j] + "/" + choice]

            def expect(state, why):
                wrong = {}
                for key, choice in state.items():
                    for j in slots[key]:
                        if base(slot_meshes[j].get_material(slot_elements[j])) != material(j, choice):
                            wrong[f"{key}#{j}"] = (slot_meshes[j].get_material(slot_elements[j]).get_name(),
                                                   material(j, choice).get_name())
                if wrong:
                    raise RuntimeError(f"{why}: {wrong}")

            def revision(key):
                return list(prop("FabricRevisions"))[keys.index(key)]

            network = next(component for component in pawn.get_components_by_class(u.ActorComponent)
                           if component.get_class().get_name() == "BPC_LundenNetwork_C")
            session = folder.as_posix().replace("%", "%25").replace(" ", "%20").replace(",", "%2C").replace(")", "%29")
            network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + session,))
            if network.get_editor_property("SessionPath") != folder.as_posix():
                raise RuntimeError("The normal launcher argument did not open the isolated bridge")
            controller = pawn.get_controller()
            camera = controller.player_camera_manager
            half = pawn.capsule_component.get_scaled_capsule_half_height()
            room, = [component for component in pawn.get_components_by_class(u.ActorComponent)
                     if component.get_class().get_name() == "BPC_LundenSharedRoom_C"]
            before = poses(game)
            accepted = {key: "original" for key in bound + hung}
            duvet = (BED, "linen-duvet")

            # 1. Replay: the sofa's textile, the duvet and a patio surface (#2860: bound at run time) change, the rest stay
            # original.
            patio = next((row["id"], row["surface"]) for row in exported["surfaces"] if row["zone"] != "l1007")
            materials_table(folder, [((SOFA, "textile"), "upholstery-olive", 5), (duvet, "upholstery-check", 3),
                                     (patio, "upholstery-sand", 2)])
            while not prop("FabricKnown") or revision(duvet) != 3 or revision(patio) != 2:
                yield from wait()
            accepted.update({(SOFA, "textile"): "upholstery-olive", duvet: "upholstery-check", patio: "upholstery-sand"})
            expect(accepted, "The shared state did not reach exactly its three surfaces")

            # 2. An older revision of the sofa's textile is ignored; the armchair's row in the same table applies.
            materials_table(folder, [((SOFA, "textile"), "upholstery-sand", 4), (duvet, "upholstery-check", 3),
                                     ((ARMCHAIR, "textile"), "upholstery-charcoal", 2)])
            while revision((ARMCHAIR, "textile")) != 2:
                yield from wait()
            accepted[(ARMCHAIR, "textile")] = "upholstery-charcoal"
            expect(accepted, "An older surface revision replaced a newer one")
            if revision((SOFA, "textile")) != 5:
                raise RuntimeError("The sofa textile's revision went back")

            def press_e():
                u.SystemLibrary.execute_console_command(game, "Input.+key E 1", controller)
                yield from wait_frames(game, 0.12)
                u.SystemLibrary.execute_console_command(game, "Input.-key E", controller)
                yield from wait_frames(game, 0.3)

            def chat(text):
                room.call_method("SendChat", (text,))
                yield from wait_frames(game, 0.3)

            def aim_at(key, name, level, offsets):
                """Stand around the surface's first part and look at it until /möblera tyg selects that piece."""
                part = slot_meshes[slots[key][0]]
                centre, _ = part.get_owner().get_actor_bounds(False)
                for offset in offsets:
                    feet = centre + offset
                    pawn.set_actor_location(u.Vector(feet.x, feet.y, floors[level] + half + 4), False, True)
                    pawn.character_movement.stop_movement_immediately()
                    yield from wait_frames(game, 0.6)
                    controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), centre))
                    yield from wait_frames(game, 0.8)
                    yield from chat("/möblera tyg " + name)
                    if prop("FabricId") == key[0] and prop("FabricPreview"):
                        return (prop("FabricId"), prop("FabricSurface"))
                    yield from chat("/möblera avbryt")
                raise RuntimeError(f"No stand position selected {key}: {prop('FabricId')}/{prop('FabricSurface')} {prop('StatusText')}")

            def confirm(key, choice, base, new_revision):
                sent = len(requests(folder, "material"))
                yield from press_e()
                until = u.GameplayStatics.get_time_seconds(game) + 2.0
                while len(requests(folder, "material")) == sent and u.GameplayStatics.get_time_seconds(game) < until:
                    yield from wait()
                rows = [row for row in requests(folder, "material") if tuple(row[3:5]) == key]
                if not rows or rows[-1][5:] != [choice, str(base)]:
                    raise RuntimeError(f"E sent {rows[-1][3:] if rows else None} for {key} {choice} base {base}")
                accepted[key] = choice
                materials_table(folder, [(k, c, new_revision if k == key else max(revision(k), 1))
                                         for k, c in accepted.items() if c != "original"])
                write_table(folder, "furniture-edit.csv", rows[-1][1] + r"\tapplied")
                while prop("FabricPreview") or revision(key) != new_revision:
                    yield from wait()

            room.call_method("SendChat", ("/möblera native-upholstery-fixture",))
            unlock = requests(folder, "unlock")
            while not unlock:
                yield from wait()
                unlock = requests(folder, "unlock")
            write_table(folder, "furniture-edit.csv", unlock[0][1] + r"\tunlocked")
            while not prop("Editing"):
                yield from wait()

            shots = {}
            # 3. Sofa: whichever of its surfaces the aim hits (the frame's textile or a cushion) previews Blågrå ränder.
            sofa = yield from aim_at((SOFA, "textile"), "Blågrå ränder", 0,
                                     [u.Vector(0, -230, 60), u.Vector(60, -200, 40), u.Vector(-80, -220, 60)])
            yield from chat("/möblera avbryt")
            expect(accepted, "Cancel did not restore the accepted choices")
            shots["sofaAccepted"] = yield from shot(game, controller, "sofa-accepted")
            yield from chat("/möblera tyg Blågrå ränder")
            if (prop("FabricId"), prop("FabricSurface")) != sofa or prop("FabricPreview") != "upholstery-stripe":
                raise RuntimeError("The second sofa preview missed")
            expect({**accepted, sofa: "upholstery-stripe"}, "The sofa preview changed another surface")
            shots["sofaPreview"] = yield from shot(game, controller, "sofa-preview")
            yield from chat("/möblera avbryt")
            expect(accepted, "Cancel did not restore the sofa's accepted choice")
            yield from chat("/möblera tyg Blågrå ränder")
            sofa_base = revision(sofa)
            yield from confirm(sofa, "upholstery-stripe", sofa_base, sofa_base + 3)
            yield from wait_frames(game, 0.6)
            shots["sofaSaved"] = yield from shot(game, controller, "sofa-saved")

            # 4. The double bed's linen, upstairs: Antracit, saved with its own base revision.
            bed = yield from aim_at(duvet, "Antracit", 1,
                                    [u.Vector(0, 230, 80), u.Vector(-200, 120, 80), u.Vector(200, 120, 80),
                                     u.Vector(0, -230, 80)])
            bed_base = revision(bed)
            yield from confirm(bed, "upholstery-charcoal", bed_base, bed_base + 4)
            yield from wait_frames(game, 0.6)
            shots["bedSaved"] = yield from shot(game, controller, "bed-saved")

            # 5. The living room's curtain: aimed through its pick box, Blågrå ränder previews on every panel, cancel
            # restores it, Salviagrön is saved with the curtain's own base revision.
            hanging = yield from aim_at((CURTAIN, "textile"), "Blågrå ränder", 0,
                                        [u.Vector(0, -220, -120), u.Vector(-120, -200, -120), u.Vector(120, -200, -120)])
            expect({**accepted, hanging: "curtain-stripe"}, "The curtain preview missed a panel or changed another surface")
            yield from wait_frames(game, 0.6)
            shots["curtainPreview"] = yield from shot(game, controller, "curtain-preview")
            yield from chat("/möblera avbryt")
            expect(accepted, "Cancel did not restore the curtain")
            yield from chat("/möblera tyg Salviagrön")
            if (prop("FabricId"), prop("FabricSurface")) != hanging or prop("FabricPreview") != "curtain-sage":
                raise RuntimeError(f"The curtain preview missed: {prop('FabricId')} {prop('FabricPreview')}")
            curtain_base = revision(hanging)
            yield from confirm(hanging, "curtain-sage", curtain_base, curtain_base + 2)
            yield from wait_frames(game, 0.8)
            shots["curtainSaved"] = yield from shot(game, controller, "curtain-saved")

            # 6. The patio (#2860): its surface is found at run time in its own sub-level; the aim selects it, Blågrå
            # ränder previews, and cancel restores the replayed Sand.
            outside = yield from aim_at(patio, "Blågrå ränder", 0,
                                        [u.Vector(0, -200, 60), u.Vector(200, 0, 60), u.Vector(0, 200, 60),
                                         u.Vector(-200, 0, 60)])
            expect({**accepted, outside: "upholstery-stripe"}, "The patio preview missed or changed another surface")
            yield from wait_frames(game, 0.6)
            shots["patioPreview"] = yield from shot(game, controller, "patio-preview")
            yield from chat("/möblera avbryt")
            expect(accepted, "Cancel did not restore the patio surface")
            yield from wait_frames(game, 0.6)
            shots["patioAccepted"] = yield from shot(game, controller, "patio-accepted")

            expect(accepted, "The final shared state differs")
            after = poses(game)
            moved = sorted(key for key in before if after.get(key) != before[key])
            if moved or len(after) != len(before):
                raise RuntimeError(f"Upholstery choices moved furniture: {moved[:10]}")
            result = {
                "engine": u.SystemLibrary.get_engine_version(),
                "surfaces": len(bound),
                "slots": sum(len(slots[key]) for key in bound),
                "choices": len(choice_ids),
                "accepted": {"/".join(k): c for k, c in accepted.items() if c != "original"},
                "staleIgnored": {"surface": SOFA + "/textile", "kept": 5, "ignored": 4},
                "selected": {"sofa": "/".join(sofa), "bed": "/".join(bed), "curtain": "/".join(hanging),
                             "patio": "/".join(outside)},
                "curtains": len(hung), "curtainSlots": sum(len(slots[key]) for key in hung),
                "posesUnchanged": len(before),
                "requests": [row[3:] for row in requests(folder, "material")],
                "viewportImages": shots,
                "cameras": cameras,
                "realInput": "E and /möblera",
            }
            (RESULTS / "upholstery.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            u.log("LUNDEN_FURNITURE_UPHOLSTERY_OK " + json.dumps(result["accepted"], ensure_ascii=False))
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated_saves, editor)
