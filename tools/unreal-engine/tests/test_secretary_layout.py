"""#3422. Move the secretary by a launcher layout snapshot, reload it from the offline cache,
then turn and move it again with things out. Compare the contents with the exported positions,
including the hidden finds. Play against isolated save and bridge files. Use -WithRhi for photos."""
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

PIECE = "f-secretary-0-5.5-9.35-0-0"
CAR = "furn_secretary_trinket_0_0"
PAPER = "furn_secretary_trinket_0_1"
TOP = ("furn_secretary_cactus", "furn_secretary_owl")
DATA = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]
YUCCA = next(i for i, plant in enumerate(DATA["watering"]["plants"]) if plant["id"] == "thing:yuccapalmen:sekretären")
SOIL = DATA["watering"]["plants"][YUCCA]["soil"][0]["actorId"]
STORES = {s["id"]: s for s in DATA["carry"]["stores"] if s["id"].startswith("secretaryDrawer")}
ITEMS = {item["id"]: (i, item["store"]) for i, item in enumerate(DATA["carry"]["items"])
         if item.get("store", {}).get("id") in STORES}
FLAP = next(r["id"] for r in DATA["storage"] if r["name"] == "sekretären" and r["id"].startswith("furn_secretary_"))
LAYOUT = "/Game/Lunden/Furniture/BP_LundenFurnitureLayout.BP_LundenFurnitureLayout_C"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
RESULTS = PROJECT / "Saved/Secretary3422"
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("The composed world is required")
if RHI:
    sky, = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, SKY))
    sky.set_editor_properties({"UseClock": False, "Hour": 12.0, "Month": 6, "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
    view.set_editor_property("tags", ["test:3422-camera"])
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
        u.log(f"LUNDEN_SECRETARY_LAYOUT {checks[-1]}")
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
                     watering=components["BPC_LundenWatering_C"], shared=components["BPC_LundenSharedThings_C"], network=components["BPC_LundenNetwork_C"])
        check("no bridge at launch", not state["network"].get_editor_property("SessionPath"))
        for r in receivers:
            if r.get_editor_property("IsHub"):
                u.log("LUNDEN_SECRETARY_LAYOUT initial HomeReady=" + str(state["hand"].get_editor_property("HomeReady")))
                r.call_method("SyncFurnitureLayout")  # exercise an early cache hit even on a fast test machine
                break
        yield from until(lambda: state["hand"].get_editor_property("HomeReady"), "restoring inventory", 45)
        state["shared"].call_method("Resolve")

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

    def thing(name):
        return tagged("carry:" + name).get_attach_parent_actor()

    def front(name):
        return tagged("interact:" + ITEMS[name][1]["front"])

    def shot(name, eye, aim):
        if not RHI:
            return
        game = state["game"]
        view = tagged("test:3422-camera")
        capture = view.capture_component2d
        target = u.RenderingLibrary.create_render_target2d(game, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
        target.set_editor_property("target_gamma", 2.2)
        # Match the web's 72 degree vertical view at 16:10. Preserve the pre-fix
        # horizontal angle for the direct comparison after joining the room.
        fov = 83.0 if name == "welcome" else 98.5932
        capture.set_editor_properties({"texture_target": target, "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                       "capture_every_frame": False, "capture_on_movement": False, "fov_angle": fov,
                                       "hidden_actors": [state["pawn"]], "always_persist_rendering_state": True})
        eye = u.Vector(*eye)
        view.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, u.Vector(*aim)), False, True)
        u.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(16):
            capture.capture_scene()
            yield
        (RESULTS / (name + ".png")).unlink(missing_ok=True)
        export_png(u.RenderingLibrary.export_render_target, game, target, RESULTS, name, 960, 600)

    def verify(label, outside=()):
        model = state["desk"].get_editor_property("FurnitureActor")
        bad = []
        worst = turn_error = 0
        for name, (_, store) in ITEMS.items():
            if name in outside:
                continue
            pose = STORES[store["id"]]["slots"][store["slot"]]
            at = u.Vector(*pose["location"]["unreal"]) - u.Vector(550, 935, 0)
            expected = model.get_actor_location() + model.get_actor_rotation().quaternion().rotate_vector(u.Vector(at.y, -at.x, at.z))
            actor = thing(name)
            error = (actor.get_actor_location() - expected).length()
            worst = max(worst, error)
            axis = pose["axes"]["x"]
            forward = model.get_actor_rotation().quaternion().rotate_vector(u.Vector(axis[1], -axis[0], axis[2]))
            drift = (actor.get_actor_forward_vector() - forward).length()
            turn_error = max(turn_error, drift)
            if error > .2 or drift > .01 or actor.get_attach_parent_actor() != front(name):
                bad.append(name)
        check(label, not bad and len(STORES) == 8 and len(ITEMS) > 11, count=len(ITEMS)-len(outside),
              maxErrorCm=round(worst, 4), maxAxisError=round(turn_error, 5), wrong=bad)

    def move(folder, revision, xyz, yaw):
        pose = (u.Vector(*xyz), u.Rotator(yaw=yaw).quaternion())
        snapshot(folder, revision, {PIECE: (revision, *pose)})
        yield from arrived(revision, pose)

    def arrived(revision, pose):
        desk = state["desk"]
        yield from until(lambda: desk.get_editor_property("PieceRevision") == revision, "layout revision")
        yield from wait_frames(1)
        check("layout applied", same_pose(desk.get_editor_property("FurnitureActor"), *pose), revision=revision)

    def door(actor, opened):
        actor.call_method("OpenDoor" if opened else "CloseDoor")
        yield from wait_frames(1)
        check("front", actor.get_editor_property("TargetOpen") == opened, opened=opened)

    def saved(label):
        saved_game = u.GameplayStatics.load_game_from_slot("LundenSave", 0)
        rows = {str(k): [round(x, 2) for x in v.translation.to_tuple()]
                for k, v in saved_game.get_editor_property("HomeTransforms").items() if "furn_secretary" in str(k)}
        check("no loose drawer contents, " + label,
              all(k.split(":")[-1] in TOP for k in rows), placements=rows)

    def tops(label):
        model = state["desk"].get_editor_property("FurnitureActor")
        errors = {name: round((thing(name).get_actor_location() - model.get_actor_location()
                               - model.get_actor_rotation().quaternion().rotate_vector(offset)).length(), 3)
                  for name, offset in state["tops"].items()}
        for key, actual in (("yucca", tagged(SOIL).get_actor_location()),
                            ("wateringTarget", state["watering"].get_editor_property("PlantCentres")[YUCCA])):
            expected = u.MathLibrary.transform_location(model.get_actor_transform(), state[key])
            errors[key] = round((actual - expected).length(), 3)
        points = state["watering"].get_editor_property("SoilPoints")
        stream_at = u.MathLibrary.transform_location(model.get_actor_transform(), state["stream"])
        errors["waterStream"] = round((points[YUCCA] - stream_at).length(), 3)
        errors["otherPots"] = round(max((point - state["soil"][i]).length()
                                        for i, point in enumerate(points) if i != YUCCA), 3)
        check("top, " + label, max(errors.values()) < .2, errorsCm=errors, streamCm=[round(v, 3) for v in points[YUCCA].to_tuple()])

    def welcome():
        # An empty welcome returns things without a row to their home slot.
        state["shared"].call_method("Begin")
        state["shared"].call_method("Finish")
        yield from wait_frames(.5)

    def room(revision, mode, *pose, wire="t18"):
        state["shared"].call_method("Apply", (["th", wire, str(revision), mode, "0", "0", *map(str, pose)],))

    try:
        with tempfile.TemporaryDirectory(prefix="desk-", dir=PROJECT / "Saved") as directory:
            folder = Path(directory)
            yield from start()
            verify("at export")
            state["tops"] = {name: u.MathLibrary.inverse_transform_location(
                state["desk"].get_editor_property("FurnitureActor").get_actor_transform(), thing(name).get_actor_location())
                for name in TOP}
            frame = state["desk"].get_editor_property("FurnitureActor").get_actor_transform()
            state["soil"] = list(state["watering"].get_editor_property("SoilPoints"))
            state["stream"] = u.MathLibrary.inverse_transform_location(frame, state["soil"][YUCCA])
            state["yucca"] = u.MathLibrary.inverse_transform_location(frame, tagged(SOIL).get_actor_location())
            state["wateringTarget"] = u.MathLibrary.inverse_transform_location(
                frame, state["watering"].get_editor_property("PlantCentres")[YUCCA])
            connect(folder)
            yield from move(folder, 12, (315, 885, 0), 0)
            yield from shot("wall", (439, 978, 87), (545, 910, 78))
            verify("after move")
            tops("after move")
            saved("after move")
            yield from welcome()
            verify("first welcome")
            tops("first welcome")
            # Move only two centimetres. The drawers still overlap the old footprint.
            yield from move(folder, 13, (317, 885, 0), 0)
            verify("short move")
            yield from move(folder, 14, (315, 885, 0), 0)
            saved("short move")
            yield from stop()

            yield from start()
            yield from arrived(14, (u.Vector(315, 885, 0), u.Rotator().quaternion()))
            yield from shot("offline", (439, 978, 87), (545, 910, 78))
            verify("from cache")
            tops("from cache")
            saved("from cache")
            # Reproduce the old offline replay: all 29 drawer items saved in
            # world coordinates at the moved slots, including the hidden finds.
            for name, (index, _) in ITEMS.items():
                state["hand"].call_method("RememberHome", (True, index, thing(name), False))
            old = u.GameplayStatics.load_game_from_slot("LundenSave", 0).get_editor_property("HomeTransforms")
            check("legacy placements", set(ITEMS) <= {str(k).split(":")[-1] for k in old})
            yield from stop()
            yield from start()
            yield from arrived(14, (u.Vector(315, 885, 0), u.Rotator().quaternion()))
            verify("second offline start")
            tops("second offline start")
            saved("second offline start")
            yield from welcome()
            yield from shot("welcome", (439, 978, 87), (545, 910, 78))
            verify("after welcome")
            tops("after welcome")
            saved("after welcome")
            drawer = front(CAR)
            yield from door(drawer, True)
            yield from shot("top", (303, 976, 143), (315, 898, 101))
            yield from shot("drawer", (313, 953, 91), (318, 919, 58))
            car = thing(CAR)
            at = car.get_actor_location()
            check("car in open drawer", at.y > 910 and abs(at.x - 315) < .2, y=at.y)
            hand = state["hand"]
            hand.call_method("Take", (ITEMS[CAR][0], car, tagged("carry:" + CAR)))
            check("taken", hand.get_editor_property("Held") == ITEMS[CAR][0])
            hand.call_method("PutInSlot", (hand.get_editor_property("ItemHomeSlots")[ITEMS[CAR][0]],))
            back = (car.get_actor_location() - at).length()
            check("put back", hand.get_editor_property("Held") == -1 and back < .2, errorCm=back)
            yield from door(drawer, False)
            flap = tagged("interact:" + FLAP)
            yield from door(flap, True)
            for group, store in STORES.items():
                if group == ITEMS[CAR][1]["id"]:
                    continue
                small = tagged("interact:" + store["front"])
                initial = small.get_actor_location()
                members = {key: thing(key).get_actor_location() for key, (_, item) in ITEMS.items() if item["id"] == group}
                yield from door(small, True)
                travel = small.get_actor_location() - initial
                check(group + " rides out", travel.y > 1 and all(
                    (thing(key).get_actor_location() - pos - travel).length() < .2 for key, pos in members.items()),
                    distanceCm=round(travel.y, 3), count=len(members))
                if group == "secretaryDrawer3":
                    yield from shot("crayons", (332, 927, 135), (335, 915, 93))
                yield from door(small, False)
            yield from door(flap, False)
            verify("after opening")
            yield from door(drawer, True)
            paper = thing(PAPER)
            hand.call_method("Take", (ITEMS[PAPER][0], paper, tagged("carry:" + PAPER)))
            yield from door(drawer, False)
            hand.call_method("PutInSlot", (hand.get_editor_property("ItemHomeSlots")[ITEMS[PAPER][0]],))
            check("closed drawer refuses a return", hand.get_editor_property("Held") == ITEMS[PAPER][0])
            room(1, "held", wire="t47")  # owl
            room(1, "world", 400, 940, 1, 0, 0, 0)
            connect(folder)
            yield from move(folder, 15, (280, 810, 0), -45)
            verify("second move", (CAR, PAPER))
            check("still held", hand.get_editor_property("Held") == ITEMS[PAPER][0]
                  and paper.get_attach_parent_actor() == u.GameplayStatics.get_player_camera_manager(state["game"], 0))
            check("held by another player", thing(TOP[1]).get_editor_property("hidden"))
            room(2, "home", wire="t47")
            tops("room returns the owl")
            yield from door(drawer, True)
            hand.call_method("PutInSlot", (hand.get_editor_property("ItemHomeSlots")[ITEMS[PAPER][0]],))
            yield from door(drawer, False)
            check("left outside", (car.get_actor_location() - u.Vector(400, 940, 1)).length() < .2
                  and car.get_attach_parent_actor() is None)
            room(2, "home")
            verify("room return")
            room(3, "held")
            check("taken remotely", car.get_editor_property("hidden"))
            room(4, "home")
            verify("back from other hand")
            tops("after second move")
            saved("after second move")
            state["shared"].call_method("Step", ("1\tme0000\t-1\t-1\t1\t\nthings\t5\nth\tt18\t5\theld\t0\t0\nth\tt47\t5\theld\t0\t0",))
            check("peer holds car and owl", all(thing(key).get_editor_property("hidden") for key in (CAR, TOP[1])))
            state["shared"].call_method("Offline")
            check("both visible on disconnect", all(not thing(key).get_editor_property("hidden") for key in (CAR, TOP[1])))
            verify("disconnected")
            tops("disconnect")
            result = {"engine": u.SystemLibrary.get_engine_version(), "piece": PIECE, "checks": checks}
            (RESULTS / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
            u.log(f"LUNDEN_SECRETARY_LAYOUT_OK {len(checks)} checks")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated_saves, editor)
