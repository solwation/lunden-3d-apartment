"""#2885: a game started without the launcher's bridge shows the last accepted shared layout and rug textile.

Like the web (src/rearrange.js keeps lunden.furniture.layout: written with every applied state, applied at start before
the first /furniture answer, replaced by the next answer), the hub keeps the launcher's last accepted furniture.csv and
furniture-materials.csv packets in the save's shared settings (furniture_layout.py RestoreLayoutCache/CacheFabricPacket,
furniture_fabric_graph.py RestoreFabricCache). Three game starts on one isolated save:
  1. with a bridge: revision 12 moves the plant and turns the round rug, the rug's textile becomes Sand (surface revision 3);
  2. without a bridge: the cached plant/rug poses and Sand return; then a bridge answers with revision 13 (plant home)
     and textile revision 4 (original), which replace them;
  3. without a bridge again: the replaced cache shows revision 13 and the original textile.
With an RHI the offline start of step 2 is photographed (Saved/Furniture2885). Logs LUNDEN_FURNITURE_OFFLINE_OK."""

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
import viewport_capture

PLANT = "f-zzplant-0-0.37-11.4-0-0"
RUG = "f-rug-1-1.65-2.25-0-0"  # the round bedroom rug, as test_furniture_layout.py
LAYOUT = "/Game/Lunden/Furniture/BP_LundenFurnitureLayout.BP_LundenFurnitureLayout_C"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
RESULTS = PROJECT / "Saved/Furniture2885"
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("The composed world is required")
if RHI:
    sky, = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, SKY))
    sky.set_editor_properties({"UseClock": False, "Hour": 14.0, "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
u.AutomationScheduler.set_latent_command_timeout(300)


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


def textile(folder, choice, revision):
    write_table(folder, "furniture-materials.csv", r"1\n" + RUG + r"\ttextile" + "\\t" + choice + "\\t" + str(revision))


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
    deadline = time.monotonic() + 280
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
        holder, = [r for r in receivers if RUG in list(r.get_editor_property("FabricIds"))]
        state.update(game=game, pawn=pawn, plant=by_id[PLANT], rug=by_id[RUG], holder=holder)
        network = next(c for c in pawn.get_components_by_class(u.ActorComponent)
                       if c.get_class().get_name() == "BPC_LundenNetwork_C")
        state["network"] = network
        check("the game starts without a bridge", not network.get_editor_property("SessionPath"))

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

    def fabric():
        holder = state["holder"]
        index = list(holder.get_editor_property("FabricIds")).index(RUG)
        mesh = holder.get_editor_property("FabricMeshes")[index]
        return (holder.get_editor_property("FabricRevisions")[index], holder.get_editor_property("FabricChoices")[index],
                mesh.get_material(0).get_path_name(), mesh)

    def model(piece):
        return state[piece].get_editor_property("FurnitureActor")

    def shot(name):
        controller = state["pawn"].get_controller()
        path = RESULTS / (name + ".png")
        path.unlink(missing_ok=True)
        expected = viewport_capture.request(state["game"], path, controller)
        while not path.is_file() or path.stat().st_size < 32:
            yield from wait()
        return viewport_capture.verify(path, expected)

    try:
        with tempfile.TemporaryDirectory(prefix="furniture-offline-", dir=PROJECT / "Saved") as directory:
            first, second = Path(directory) / "first", Path(directory) / "second"
            first.mkdir()
            second.mkdir()

            # --- 1. with a bridge: an accepted layout and textile -------------------------------------------------------
            yield from start()
            plant_home = (model("plant").get_actor_location(), model("plant").get_actor_rotation().quaternion())
            rug_home = (model("rug").get_actor_location(), model("rug").get_actor_rotation().quaternion())
            _, _, original_material, _ = fabric()
            turn = model("plant").get_actor_rotation()
            plant_moved = (plant_home[0] + u.Vector(50, -50, 0),
                           u.Rotator(pitch=turn.pitch, yaw=turn.yaw + 45, roll=turn.roll).quaternion())
            # the rug turns in place: a shifted rug would leave the dresser's rug lift behind (the web's
            # reconcileRugSupport rows are not part of this synthetic snapshot)
            rug_turn = model("rug").get_actor_rotation()
            rug_moved = (rug_home[0], u.Rotator(pitch=rug_turn.pitch, yaw=rug_turn.yaw + 30, roll=rug_turn.roll).quaternion())
            connect(first)
            snapshot(first, 12, {PLANT: (12, *plant_moved), RUG: (12, *rug_moved)})
            textile(first, "rug-sand", 3)
            yield from until(lambda: state["plant"].get_editor_property("PieceRevision") == 12
                             and state["rug"].get_editor_property("PieceRevision") == 12 and fabric()[0] == 3,
                             "the bridge's accepted layout")
            sand_material = fabric()[2]
            check("the bridge's layout and Sand are shown", same_pose(model("plant"), *plant_moved)
                  and same_pose(model("rug"), *rug_moved) and sand_material != original_material)
            yield from wait_frames(3.5)  # one more hub sync after the packets: both are cached by now
            yield from stop()

            # --- 2. without a bridge: the cache, then a newer answer replaces it ----------------------------------------
            yield from start()
            # recorded only: the hub's first sync (3 s after BeginPlay) may already have run
            checks.append({"check": "seen at the export pose first", "ok": same_pose(model("plant"), *plant_home)})
            yield from until(lambda: state["plant"].get_editor_property("PieceRevision") == 12
                             and state["rug"].get_editor_property("PieceRevision") == 12 and fabric()[0] == 3,
                             "the cached layout without a bridge")
            revision, choice, material, mesh = fabric()
            check("the offline start shows the cached plant, rug and Sand", same_pose(model("plant"), *plant_moved)
                  and same_pose(model("rug"), *rug_moved) and choice == "rug-sand" and material == sand_material,
                  choice=choice, material=material)
            shots = {}
            if RHI:
                pawn, controller = state["pawn"], state["pawn"].get_controller()
                centre, _ = mesh.get_owner().get_actor_bounds(False)
                half = pawn.capsule_component.get_scaled_capsule_half_height()
                stand = centre + u.Vector(70, 95, 0)  # as test_furniture_layout.py
                pawn.set_actor_location(u.Vector(stand.x, stand.y, centre.z + half + 4), False, True)
                pawn.character_movement.stop_movement_immediately()
                yield from wait_frames(0.7)
                camera = controller.player_camera_manager
                controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), centre))
                yield from wait_frames(2.0)
                shots["rugOffline"] = yield from shot("rug-offline")
                plant = model("plant").get_actor_location()
                feet = plant + u.Vector(186, -145, 0)
                pawn.set_actor_location(u.Vector(feet.x, feet.y, feet.z + half + 4), False, True)
                pawn.character_movement.stop_movement_immediately()
                yield from wait_frames(0.7)
                controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(
                    camera.get_camera_location(), (plant + plant_home[0]) * 0.5 + u.Vector(0, 0, 56)))
                yield from wait_frames(2.0)
                shots["plantOffline"] = yield from shot("plant-offline")
            connect(second)
            snapshot(second, 13, {PLANT: (13, *plant_home), RUG: (12, *rug_moved)})
            textile(second, "original", 4)
            yield from until(lambda: state["plant"].get_editor_property("PieceRevision") == 13 and fabric()[0] == 4,
                             "the newer server answer")
            check("a newer answer replaces the cached plant and textile", same_pose(model("plant"), *plant_home)
                  and fabric()[2] == original_material and same_pose(model("rug"), *rug_moved))
            yield from wait_frames(3.5)
            yield from stop()

            # --- 3. without a bridge again: the replaced cache ----------------------------------------------------------
            yield from start()
            yield from until(lambda: state["rug"].get_editor_property("PieceRevision") == 12
                             and state["plant"].get_editor_property("PieceRevision") == 13 and fabric()[0] == 4,
                             "the replaced cache")
            check("the next offline start shows the newer answer", same_pose(model("plant"), *plant_home)
                  and same_pose(model("rug"), *rug_moved) and fabric()[1] == "original"
                  and fabric()[2] == original_material)
            result = {"engine": u.SystemLibrary.get_engine_version(), "plant": PLANT, "rug": RUG,
                      "checks": checks, "viewportImages": shots}
            (RESULTS / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
            u.log(f"LUNDEN_FURNITURE_OFFLINE_OK {len(checks)} checks")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated_saves, editor)
