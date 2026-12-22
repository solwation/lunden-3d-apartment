"""#2648: every L1007 rug's shared textile choice in the composed world, through an isolated launcher file bridge.

Checks, with stock E and the ordinary /möblera chat command:
- the accepted state of several rugs is replayed on the right rug only; furniture poses and the other rugs stay;
- an older surface revision never replaces a newer one;
- a preview is local, cancel restores the accepted choice, aiming at another rug restores the first rug's preview;
- E sends the aimed rug's id, surface, choice and that surface's own base revision;
- #2860: the long pile. Lång lugg (the rug's own Lugg surface) shows the shag in the rug's textile and Blågrå långlugg (the
  living-room rug's plush) replaces the flat mesh; either lifts the rug's top for the hand and what stands on the rug by
  PileHeight, cancel and a newer shared revision take it back, and the furniture ends where it began. #3259: a loose thing
  of the hand lying on the rug (the basketball) rises and sinks with it.
Viewport images of three representative rugs go to Saved/Furniture2648 with the results JSON.
"""

import csv
import json
import math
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
LIVING = "f-rug-0-3.9-10.6-0-0"       # vardagsrummets randiga matta, level 0
BATH = "f-rug-0-1.4-7.13-0-0"         # bobble bath mat, level 0
ZIGZAG = "f-rug-1-4.34-2.44-0-0"      # sovrummets sicksackmatta, level 1
ROUND = "f-rug-1-1.65-2.25-0-0"       # #2339's round bedroom rug, level 1
RESULTS = PROJECT / "Saved/Furniture2648"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("The composed world is required")
if RHI:
    sky, = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, SKY))
    sky.set_editor_properties({"UseClock": False, "Hour": 14.0, "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
u.AutomationScheduler.set_latent_command_timeout(240)


def write_table(folder, filename, packet):
    temporary = folder / (filename + ".tmp")
    with temporary.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(("Key", "SourceString"))
        writer.writerow(("Packet", packet))
    temporary.replace(folder / filename)


def materials_table(folder, rows):
    write_table(folder, "furniture-materials.csv",
                r"1\n" + r"\n".join(rf"{rug}\ttextile\t{choice}\t{revision}" for rug, choice, revision in rows))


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
    """Every exported furnishing's pose, by webId tag."""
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
        raise RuntimeError("The rug textile trial aims the stock camera and needs a renderer (-RenderOffScreen -D3D12)")
    isolated_saves = save_isolation.isolate()
    deadline = time.monotonic() + 200
    RESULTS.mkdir(parents=True, exist_ok=True)
    measured = json.loads(MEASUREMENTS.read_text(encoding="utf-8"))
    exported = {row["id"]: row for row in measured["interaction"]["furnitureMaterials"]["surfaces"]}
    floors = [row["unreal"][2] for row in measured["interaction"]["carry"]["floors"]]
    cameras, meshes_seen = {}, {}

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Timed out in the rug textile trial")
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
        # tools/fabric2648browser.cjs photographs the web from the same eye and direction.
        cameras[name + ".png"] = {"eye": [eye.x, eye.y, eye.z], "forward": [forward.x, forward.y, forward.z],
                                  "fov": manager.get_fov_angle(), "materials": {
                                      rug: mesh.get_material(0).get_name() for rug, mesh in meshes_seen.items()}}
        return viewport_capture.verify(path, expected)

    try:
        with tempfile.TemporaryDirectory(prefix="fabric-", dir=PROJECT / "Saved") as directory:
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
            # #2860: the rugs are bound first (the living-room rug has its own catalogue, with Blågrå långlugg); the
            # upholstery surfaces after them have their own test
            all_ids = list(receiver.get_editor_property("FabricIds"))
            ids = all_ids[:sum(c.startswith("matta") for c in receiver.get_editor_property("FabricCatalogues"))]
            if sorted(ids) != sorted(exported):
                raise RuntimeError(f"Bound rugs {ids} differ from the exported catalogue {sorted(exported)}")
            meshes = dict(zip(ids, receiver.get_editor_property("FabricMeshes")))
            meshes_seen.update(meshes)
            catalogue = receiver.get_editor_property("FabricMaterials")
            originals = {rug: mesh.get_material(0) for rug, mesh in meshes.items()}

            def material(rug, choice):
                return originals[rug] if choice == "original" else catalogue[rug + "/" + choice]

            def expect(state, why):
                wrong = {rug: (meshes[rug].get_material(0).get_name(), material(rug, choice).get_name())
                         for rug, choice in state.items() if meshes[rug].get_material(0) != material(rug, choice)}
                if wrong:
                    raise RuntimeError(f"{why}: {wrong}")

            for rug, row in exported.items():
                flat = [choice["id"] for choice in row["choices"] if choice["id"] != "original"]
                missing = [choice for choice in flat if rug + "/" + choice not in catalogue]
                if missing:
                    raise RuntimeError(f"{rug} lacks the exported choices {missing}")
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
            # #2860: the editor compiles a shag swatch instance on first use and draws the default grey grid until then;
            # the pictured one is drawn once, out of sight, before the trial
            warm = receiver.get_editor_property("PileShag")[[all_ids[row] for row in receiver.get_editor_property("PileTextile")].index(LIVING)]
            kept = warm.get_material(0)
            warm.set_material(0, catalogue[LIVING + "|shag/rug-stripe"])
            warm.set_visibility(True)
            yield from wait_frames(game, 8.0)
            warm.set_visibility(False)
            warm.set_material(0, kept)

            # 1. Replay of the accepted shared state: two rugs change, the rest stay original.
            accepted = {rug: "original" for rug in ids}
            materials_table(folder, [(LIVING, "rug-olive", 5), (ZIGZAG, "rug-check", 3)])
            while not receiver.get_editor_property("FabricKnown") or list(receiver.get_editor_property("FabricRevisions"))[ids.index(ZIGZAG)] != 3:
                yield from wait()
            accepted.update({LIVING: "rug-olive", ZIGZAG: "rug-check"})
            expect(accepted, "The shared state did not reach exactly its two rugs")

            # 2. An older revision of the living-room rug is ignored; a new row for the bath mat in the same table applies.
            materials_table(folder, [(LIVING, "rug-sand", 4), (ZIGZAG, "rug-check", 3), (BATH, "rug-bluegrey", 2)])
            while list(receiver.get_editor_property("FabricRevisions"))[ids.index(BATH)] != 2:
                yield from wait()
            accepted[BATH] = "rug-bluegrey"
            expect(accepted, "An older surface revision replaced a newer one")
            revisions = dict(zip(ids, receiver.get_editor_property("FabricRevisions")))
            if revisions[LIVING] != 5:
                raise RuntimeError(f"The living-room rug's revision went back: {revisions}")

            def stand(rug, offset, aim, level):
                # Stand and aim positions are chosen by eye around the furniture standing on each rug.
                centre, _ = meshes[rug].get_owner().get_actor_bounds(False)
                feet = centre + offset
                pawn.set_actor_location(u.Vector(feet.x, feet.y, floors[level] + half + 4), False, True)
                pawn.character_movement.stop_movement_immediately()
                yield from wait_frames(game, 0.7)
                view = u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), centre + aim)
                controller.set_control_rotation(view)
                yield from wait_frames(game, 1.0)

            def press_e():
                u.SystemLibrary.execute_console_command(game, "Input.+key E 1", controller)
                yield from wait_frames(game, 0.12)
                u.SystemLibrary.execute_console_command(game, "Input.-key E", controller)
                yield from wait_frames(game, 0.3)

            def chat(text):
                room.call_method("SendChat", (text,))
                yield from wait_frames(game, 0.3)

            def confirm(rug, choice, base, revision):
                sent = len(requests(folder, "material"))
                yield from press_e()
                until = u.GameplayStatics.get_time_seconds(game) + 2.0
                while len(requests(folder, "material")) == sent and u.GameplayStatics.get_time_seconds(game) < until:
                    yield from wait()
                rows = [row for row in requests(folder, "material") if row[3:5] == [rug, "textile"]]
                if not rows or rows[-1][5:] != [choice, str(base)]:
                    raise RuntimeError(f"E sent {rows[-1][3:] if rows else None} for {rug} {choice} base {base}")
                accepted[rug] = choice
                materials_table(folder, [(r, c, max(dict(zip(ids, receiver.get_editor_property("FabricRevisions")))[r], 1)
                                          if r != rug else revision) for r, c in accepted.items() if c != "original"])
                write_table(folder, "furniture-edit.csv", rows[-1][1] + r"\tapplied")
                while receiver.get_editor_property("FabricPreview") or \
                        dict(zip(ids, receiver.get_editor_property("FabricRevisions")))[rug] != revision:
                    yield from wait()

            # Unlock through the ordinary private command and the launcher's answer.
            room.call_method("SendChat", ("/möblera native-fabric-fixture",))
            unlock = requests(folder, "unlock")
            while not unlock:
                yield from wait()
                unlock = requests(folder, "unlock")
            write_table(folder, "furniture-edit.csv", unlock[0][1] + r"\tunlocked")
            while not receiver.get_editor_property("Editing"):
                yield from wait()

            shots = {}
            # 3. Living room: preview, cancel back to the accepted Olivgrön, preview again and save.
            yield from stand(LIVING, u.Vector(20, -200, 0), u.Vector(110, -40, 0), 0)
            shots["livingAccepted"] = yield from shot(game, controller, "living-accepted")
            yield from chat("/möblera tyg Blågrå ränder")
            if receiver.get_editor_property("FabricId") != LIVING or receiver.get_editor_property("FabricPreview") != "rug-stripe":
                raise RuntimeError("Aiming at the living-room rug did not preview its Blågrå ränder")
            expect({**accepted, LIVING: "rug-stripe"}, "The preview changed another rug")
            shots["livingPreview"] = yield from shot(game, controller, "living-preview")
            yield from chat("/möblera avbryt")
            expect(accepted, "Cancel did not restore the accepted Olivgrön")
            yield from chat("/möblera tyg Blågrå ränder")
            yield from confirm(LIVING, "rug-stripe", 5, 8)
            yield from wait_frames(game, 0.6)
            shots["livingSaved"] = yield from shot(game, controller, "living-saved")

            # 4. Bath mat: a preview left on the living-room rug is restored when another rug is aimed at.
            yield from chat("/möblera tyg Sand")
            expect({**accepted, LIVING: "rug-sand"}, "The second living-room preview did not show")
            yield from stand(BATH, u.Vector(-65, 10, 0), u.Vector(0, 0, 0), 0)
            yield from chat("/möblera tyg Sandrutor")
            if receiver.get_editor_property("FabricId") != BATH:
                raise RuntimeError("Aiming at the bath mat did not select it")
            expect({**accepted, BATH: "rug-check"}, "Switching rugs left the living-room preview or missed the bath mat")
            shots["bathPreview"] = yield from shot(game, controller, "bath-preview")
            yield from confirm(BATH, "rug-check", 2, 9)
            yield from wait_frames(game, 0.6)
            shots["bathSaved"] = yield from shot(game, controller, "bath-saved")

            # 5. Upper floor: the zigzag rug from Sandrutor to Ljusgrå with its own base revision 3.
            yield from stand(ZIGZAG, u.Vector(-100, 175, 0), u.Vector(0, 150, 0), 1)
            shots["zigzagAccepted"] = yield from shot(game, controller, "zigzag-accepted")
            yield from chat("/möblera tyg ljusgrå")
            expect({**accepted, ZIGZAG: "rug-lightgrey"}, "The zigzag rug preview missed")
            yield from confirm(ZIGZAG, "rug-lightgrey", 3, 10)
            yield from wait_frames(game, 0.6)
            shots["zigzagSaved"] = yield from shot(game, controller, "zigzag-saved")

            # 6. #2860: the long pile, on the living-room rug (Blågrå ränder accepted) and the zigzag rug (Ljusgrå).
            get = receiver.get_editor_property
            hand = next(c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C")
            layout_of = {r.get_editor_property("FurnitureId"): r for r in receivers}
            pile_of = {all_ids[row]: k for k, row in enumerate(get("PileTextile"))}
            pile_rows = {all_ids[row]: row for row in get("PileRow")}
            height = get("PileHeight")
            if sorted(pile_of) != sorted(ids) or any(all_ids[pile_rows[rug]] != rug for rug in ids):
                raise RuntimeError(f"Every rug needs its Lugg row: {pile_of} {pile_rows}")

            def heights():
                return {r.get_editor_property("FurnitureId"): r.get_editor_property("FurnitureActor").get_actor_location().z
                        for r in receivers}

            def top(rug):
                return hand.get_editor_property("RugCentre")[layout_of[rug].get_editor_property("RugIndex")[0]].z

            def look(rug):
                k = pile_of[rug]
                tall = get("PileTall")[k]
                return {"flat": get("PileFlat")[k].is_visible(), "shag": get("PileShag")[k].is_visible(),
                        "tall": tall.is_visible() if tall else None, "shagMaterial": get("PileShag")[k].get_material(0).get_name()}

            base_heights = heights()
            base_tops = {rug: top(rug) for rug in (LIVING, ZIGZAG)}
            lifts = {}
            # #3259: a loose thing of the hand put down on the living-room rug's floor rises and sinks with the pile
            # (src/rearrange.js snapshotRugSupport `loose`); the basketball, 0.8 of the rug's half off its centre
            tags = [str(n) for n in hand.get_editor_property("ItemTags")]
            ball_i = next(i for i, n in enumerate(tags) if n.startswith("furn_basketball"))
            ball = u.GameplayStatics.get_all_actors_with_tag(game, "carry:" + tags[ball_i])[0].get_attach_parent_actor()
            spot = layout_of[LIVING].get_editor_property("RugIndex")[0]
            rug_at, rug_half = hand.get_editor_property("RugCentre")[spot], hand.get_editor_property("RugHalf")[spot]
            turn = math.radians(hand.get_editor_property("RugYaw")[spot])  # (rug_*: `half` is the capsule's, for stand)
            ball.set_actor_location(u.Vector(rug_at.x + 0.8 * rug_half.x * math.cos(turn), rug_at.y - 0.8 * rug_half.x * math.sin(turn),
                                             rug_at.z + hand.get_editor_property("RestLift")[ball_i]), False, True)
            ball_base = ball.get_actor_location().z

            def lifted(name, rug, shown, worn=None, up=True, must=()):
                state = look(rug)
                wanted = {"flat": shown == "flat", "shag": shown == "shag",
                          "tall": (shown == "tall") if state["tall"] is not None else None}
                if {key: state[key] for key in wanted} != wanted:
                    raise RuntimeError(f"{name}: {rug} shows {state}, not {shown}")
                if worn and state["shagMaterial"] != catalogue[rug + "|shag/" + worn].get_name():
                    raise RuntimeError(f"{name}: the shag wears {state['shagMaterial']}, not {worn}")
                rise = top(rug) - base_tops[rug]
                if abs(rise - (height if up else 0.0)) > 0.05:
                    raise RuntimeError(f"{name}: the rug's top for the hand rose {rise} cm")
                now = heights()
                rose = {piece: round(now[piece] - base_heights[piece], 3) for piece in now
                        if abs(now[piece] - base_heights[piece]) > 0.01}
                if (not up and rose) or (up and (any(abs(v - height) > 0.05 for v in rose.values())
                                                 or not all(any(part in piece for piece in rose) for part in must))):
                    raise RuntimeError(f"{name}: the pieces moved {rose}")
                ball_rise = ball.get_actor_location().z - ball_base
                if abs(ball_rise - (0.0 if look(LIVING)["flat"] else height)) > 0.05:  # (the living-room rug's own pile)
                    raise RuntimeError(f"{name}: the basketball on the living-room rug rose {ball_rise} cm")
                lifts[name] = {"look": state, "rugTopRise": round(rise, 3), "piecesRose": rose, "ballRose": round(ball_rise, 3)}

            yield from stand(LIVING, u.Vector(20, -200, 0), u.Vector(110, -40, 0), 0)
            yield from wait_frames(game, 1.5)  # (back from the upper floor: one capture showed the view before it settled)
            yield from chat("/möblera tyg Lång lugg")
            if get("FabricId") != LIVING or get("FabricSurface") != "pile" or get("FabricPreview") != "pile-long":
                raise RuntimeError(f"Lång lugg did not preview the living-room rug's Lugg: {get('FabricSurface')} {get('FabricPreview')}")
            lifted("livingLongPreview", LIVING, "shag", "rug-stripe", must=("-coffeetable-",))
            shots["livingLongPreview"] = yield from shot(game, controller, "living-longpile-preview")
            yield from chat("/möblera avbryt")
            lifted("livingLongCancelled", LIVING, "flat", up=False)
            yield from chat("/möblera tyg Blågrå långlugg")
            if get("FabricSurface") != "textile" or get("FabricPreview") != "rug-longpile-bluegrey":
                raise RuntimeError("Blågrå långlugg did not preview the living-room rug's textile")
            lifted("livingTallPreview", LIVING, "tall", must=("-coffeetable-",))
            yield from confirm(LIVING, "rug-longpile-bluegrey", 8, 11)
            yield from wait_frames(game, 0.6)
            lifted("livingTallSaved", LIVING, "tall", must=("-coffeetable-",))
            shots["livingTallSaved"] = yield from shot(game, controller, "living-tall-saved")

            # The shared state lays the shag on the zigzag rug (another client's Lugg, revision 1).
            write_table(folder, "furniture-materials.csv", r"1\n" + rf"{ZIGZAG}\tpile\tpile-long\t1")
            while get("FabricRevisions")[pile_rows[ZIGZAG]] != 1:
                yield from wait()
            lifted("zigzagLongShared", ZIGZAG, "shag", "rug-lightgrey", must=("f-bed-1-",))  # #3182: the double bed too, as on the web
            yield from stand(ZIGZAG, u.Vector(-100, 175, 0), u.Vector(0, 150, 0), 1)
            shots["zigzagLongShared"] = yield from shot(game, controller, "zigzag-longpile-shared")
            # and newer revisions take both back: the furniture is where it began
            write_table(folder, "furniture-materials.csv", r"1\n" + rf"{LIVING}\ttextile\trug-stripe\t12\n{ZIGZAG}\tpile\toriginal\t2")
            while get("FabricRevisions")[pile_rows[ZIGZAG]] != 2 or get("FabricRevisions")[ids.index(LIVING)] != 12:
                yield from wait()
            accepted[LIVING] = "rug-stripe"
            lifted("livingBack", LIVING, "flat", up=False)
            lifted("zigzagBack", ZIGZAG, "flat", up=False)

            expect(accepted, "The final shared state differs")
            after = poses(game)
            moved = sorted(key for key in before if after.get(key) != before[key])
            if moved or len(after) != len(before):
                raise RuntimeError(f"Textile choices moved furniture: {moved[:10]}")
            result = {
                "engine": u.SystemLibrary.get_engine_version(),
                "rugs": ids,
                "choicesPerRug": {rug: len(row["choices"]) for rug, row in exported.items()},
                "unported": {rug: row["unported"] for rug, row in exported.items()},
                "pileHeight": height, "longPile": lifts,
                "accepted": accepted,
                "revisions": dict(zip(ids, receiver.get_editor_property("FabricRevisions"))),
                "staleIgnored": {"rug": LIVING, "kept": 5, "ignored": 4},
                "posesUnchanged": len(before),
                "requests": [row[3:] for row in requests(folder, "material")],
                "viewportImages": shots,
                "cameras": cameras,
                "realInput": "E and /möblera",
            }
            (RESULTS / "fabric.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
            u.log("LUNDEN_FURNITURE_FABRIC_OK " + json.dumps(result["revisions"]))
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated_saves, editor)
