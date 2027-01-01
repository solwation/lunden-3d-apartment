"""#3452: both bunks, desk options, clearances, preview and acceptance on a local bridge. Run -WithRhi."""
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
from loft_bedding import check_bedding
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/python"))
from png_export import export_png

PIECE = "f-bunk-1-0.7-1.52-0-0"
CHOICE = "loft-desktop-7"
SECOND = "f-bunk-1-5.05-11.1-0-0"
LAYOUT = "/Game/Lunden/Furniture/BP_LundenFurnitureLayout.BP_LundenFurnitureLayout_C"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
RESULTS = PROJECT / "Saved/Loft3452"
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
        u.log(f"LUNDEN_LOFT {checks[-1]}")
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
        state.update(by_id=by_id, components=components, game=game, pawn=pawn, desk=by_id[PIECE], hand=components["BPC_LundenHand_C"],
                     network=components["BPC_LundenNetwork_C"], hub=next(r for r in receivers if r.get_editor_property("IsHub")))
        check("no bridge at launch", not state["network"].get_editor_property("SessionPath"))
        yield from until(lambda: state["hand"].get_editor_property("HomeReady"), "restoring inventory", 45)
        state["hub"].call_method("SyncFurnitureLayout")
        yield from wait_frames(1)

    def connect(folder):
        session = folder.as_posix().replace("%", "%25").replace(" ", "%20").replace(",", "%2C").replace(")", "%29")
        state["network"].call_method("ConfigureBridge", ("-LundenPlayersBridge=" + session,))
        check("the isolated bridge opens", state["network"].get_editor_property("SessionPath") == folder.as_posix())

    def tagged(tag):
        actor, = u.GameplayStatics.get_all_actors_with_tag(state["game"], tag)
        return actor

    def shot(name, eye, aim, fov=66):
        if not RHI:
            return
        game = state["game"]
        view = tagged("test:3452-camera")
        capture = view.capture_component2d
        target = u.RenderingLibrary.create_render_target2d(game, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8)
        target.set_editor_property("target_gamma", 2.2)
        capture.set_editor_properties({"texture_target": target, "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                       "capture_every_frame": False, "capture_on_movement": False, "fov_angle": fov,
                                       "hidden_actors": [state["pawn"]], "always_persist_rendering_state": True})
        view.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, aim), False, True)
        u.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(16):
            capture.capture_scene()
            yield
        (RESULTS / (name + ".png")).unlink(missing_ok=True)
        export_png(u.RenderingLibrary.export_render_target, game, target, RESULTS, name, 1280, 720)

    def desk(key):
        return state["desk"].get_editor_property(key)

    def at(x, y, z):
        model = desk("FurnitureActor")
        return model.get_actor_location() + model.get_actor_rotation().quaternion().rotate_vector(u.Vector(x, y, z))

    def photo(name):
        # Keep the separate full-body avatar behind the comparison camera.
        pawn = state["pawn"]
        pawn.set_actor_location(at(240, 40, pawn.capsule_component.get_scaled_capsule_half_height() + 4), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from wait_frames(.25)
        # Same local camera and vertical angles as docs/verification/3451/verify.cjs.
        import math
        near = name in ("desk", "laptop")
        if name in ("rumpled", "made"):
            yield from shot(name, at(130, 50, 224), at(0, 0, 163), 78)
            return
        fov = math.degrees(2 * math.atan(math.tan(math.radians(53 if near else 80) / 2) * 16/9))
        yield from shot(name, at(99, 4, 121) if near else at(178, 40, 112),
                        at(-28, 12, 97) if near else at(0, 12, 88), fov)

    def move(piece, x, y, rev=1):
        row = [piece.get_editor_property("FurnitureId"), rev, x, y, 325, 0, 0, 0, 1]
        piece.call_method("ApplyLayoutRow", ("\t".join(map(str, row)), False))

    def aim():
        pawn = state["pawn"]
        pc = pawn.get_controller()
        pawn.set_actor_location(at(117, 18, pawn.capsule_component.get_scaled_capsule_half_height() + 4), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from wait_frames(.5)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), at(0, 0, 150)))
        yield from wait_frames(.4)

    try:
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            yield from start()
            first, second = [state["by_id"][key] for key in (PIECE, SECOND)]
            game, hub = state["game"], state["hub"]
            prop = hub.get_editor_property
            rest, care, room = (state["components"]["BPC_Lunden" + key + "_C"] for key in ("Rest", "BedCare", "SharedRoom"))
            get = rest.get_editor_property
            slots = [i for bed in (first, second) for i in bed.get_editor_property("SeatIndex")]
            def units():
                return [(get("SpotItem")[i], care.get_editor_property("SpotUnit")[i]) for i in slots]
            initial = units()
            check("two original beds per bunk", sum(u[1] >= 0 for u in initial) == 4, spots=initial)
            check("independent rows", len(prop("LoftRows")) == 2 and len(desk("LoftAllowed")) == 25)
            check("blocked at both ends", all(not r.call_method("LoftFree") for r in (first, second)))
            lower = PIECE + ":bed:0"
            care.call_method("Rumple", (list(care.get_editor_property("UnitIds")).index(lower),))
            check("unmade lower berth", lower in care.get_editor_property("Rumpled"))
            yield from photo("original")
            connect(folder)
            room.call_method("SendChat", ("/möblera native-loft-fixture",))
            yield from until(lambda: requests(folder, "unlock"), "local unlock")
            write_table(folder, "furniture-edit.csv", requests(folder, "unlock")[0][1] + r"\tunlocked")
            yield from until(lambda: prop("Editing"), "editing")
            hub.call_method("ApplyFabricPacket", ("1",))

            def command(text):
                room.call_method("SendChat", ("/möblera " + text,))
                u.log("LUNDEN_LOFT_COMMAND " + str([text, prop("StatusText"), desk("LoftChoice"), prop("FabricPreview")]))

            yield from aim()
            command("säng")
            # #3496: without a name the command opens Konfigurera; its lines come with the launcher's answer (none here)
            check("configure opens", prop("ConfigId").startswith("f-bunk-") and prop("ConfigForm") >= 0, id=prop("ConfigId"))
            yield from until(lambda: requests(folder, "form"), "local form request")
            write_table(folder, "furniture-edit.csv", requests(folder, "form")[-1][1] + r"\tinvalid")
            yield from until(lambda: not prop("EditToken"), "form reply clears token")
            hub.call_method("ConfigEnd")
            check("configure closes", desk("LoftChoice") == "original" and not list(prop("ConfigRows")))
            command("säng tom")
            check("obstructed swap refused", desk("LoftChoice") == "original" and "vägen" in prop("StatusText"),
                  status=prop("StatusText"))
            chest = state["by_id"]["f-malm-1-0.7-2.83-0-0"]
            check("dresser blocks", chest.call_method("BlocksLoft", (desk("FurnitureActor"),)))
            move(chest, 70, 380)
            check("wall light still blocks", not first.call_method("LoftFree"))
            move(first, 80, 220)
            check("clear after moving both", first.call_method("LoftFree"))
            yield from aim()
            command("säng tom")
            check("empty preview", desk("LoftChoice") == "loft-none-0", status=prop("StatusText"))
            yield from photo("empty")
            command("avbryt")
            check("cancel", desk("LoftChoice") == "original" and units() == initial)
            yield from aim()
            command("säng bärbar 7")
            check("laptop preview", desk("LoftChoice") == "loft-laptop-7")
            yield from photo("laptop")
            command("avbryt")
            yield from aim()
            command("säng stationär 7")
            check("desktop preview", desk("LoftChoice") == CHOICE)
            pc = state["pawn"].get_controller()
            u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
            yield from wait_frames(.15)
            u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
            yield from until(lambda: requests(folder, "material"), "confirmation via E")
            sent = requests(folder, "material")[0]
            check("outgoing choice and revision", sent[3:] == [PIECE, "variant", CHOICE, "0"], row=sent[3:])
            lines = [r"1", rf"{PIECE}\tvariant\t{CHOICE}\t10", rf"{SECOND}\tvariant\tloft-laptop-7\t10"]
            write_table(folder, "furniture-materials.csv", r"\n".join(lines))
            write_table(folder, "furniture-edit.csv", sent[1] + r"\tapplied")
            yield from until(lambda: not prop("FabricPreview") and second.get_editor_property("DeskOn"), "accepted")
            check("both beds active", desk("LoftChoice") == CHOICE and second.get_editor_property("LoftChoice") == "loft-laptop-7")
            hub.call_method("ApplyFabricPacket", (f"1\n{PIECE}\tvariant\toriginal\t9",))
            check("stale revision ignored", desk("LoftChoice") == CHOICE)
            yield from photo("room")
            yield from photo("desk")
            bedding = yield from check_bedding(game, hub, first, second, photo)
            hub.call_method("ApplyFabricPacket", (f"1\n{PIECE}\tvariant\toriginal\t11\n{SECOND}\tvariant\toriginal\t11",))
            check("all original places restored", units() == initial and not desk("DeskOn") and not second.get_editor_property("DeskOn"),
                  restored=units())
            linen = list(care.get_editor_property("Rumpled"))
            check("independent original duvets", lower in linen and PIECE + ":bed:1" not in linen, rumpled=linen)
            yield from photo("restored")
            result = {"engine": u.SystemLibrary.get_engine_version(), "checks": checks, "bedding": bedding}
            (RESULTS / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
            u.log(f"LUNDEN_LOFT_OK {len(checks)} checks")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated_saves, editor)
