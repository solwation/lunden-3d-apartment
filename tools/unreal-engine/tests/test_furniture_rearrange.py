"""#2647: wall-anchored pieces and a carried group in the composed world, with real E and chat input.

The painting (a wall piece, src/rearrange.js `picture`) and the TV bench with the TV on it (src/furnituregroups.js
`groupFor`) are selected with E, previewed, turned with `/möblera vrid`, cancelled, placed and saved through the
normal launcher file exchange (an isolated bridge folder stands in for the launcher, as in test_furniture_layout.py).
The test checks rejection on disallowed surfaces, that an older layout never replaces a newer one, the conflict path,
`/möblera återställ`, and that a second game start replays the saved poses. Results go to Saved/Furniture2647."""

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

PAINTING = "f-painting-0-5.5-11.35-0-0"
BENCH = "f-byas-0-4.25-8.01-0-0"
TV = "f-tv-0-4.25-8-0-0"
SOFA = "f-sofa-0-4.09-11.615-0-0"
LAYOUT = "/Game/Lunden/Furniture/BP_LundenFurnitureLayout.BP_LundenFurnitureLayout_C"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
RESULTS = PROJECT / "Saved/Furniture2647"
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("The composed world is required")
sky, = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, SKY))
sky.set_editor_properties({"UseClock": False, "Hour": 14.0, "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
u.AutomationScheduler.set_latent_command_timeout(600)


def write_table(folder, filename, packet):
    temporary = folder / (filename + ".tmp")
    with temporary.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(("Key", "SourceString"))
        writer.writerow(("Packet", packet))
    temporary.replace(folder / filename)


def snapshot(folder, revision, rows):
    """The launcher's furniture.csv: revision, then one Unreal row per piece (FurniturePose.AppendUnrealRow)."""
    lines = [str(revision)] + ["\\t".join([piece, str(rev), *(repr(float(v)) for v in pose)])
                               for piece, (rev, pose) in sorted(rows.items())]
    write_table(folder, "furniture.csv", "\\n".join(lines))


def requests(folder):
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
        if len(fields) >= 3 and fields[0] == "furniture-edit":
            found.append(fields)
    return found


def pose(actor):
    at, q = actor.get_actor_location(), actor.get_actor_rotation().quaternion()
    return [at.x, at.y, at.z, q.x, q.y, q.z, q.w]


def same(a, b, tolerance=0.1):
    alignment = abs(sum(x * y for x, y in zip(a[3:], b[3:])))
    return math.dist(a[:3], b[:3]) < tolerance and alignment > 0.99999


def web_wall_quat(normal, turns):
    """src/rearrange.js picture placement in the web basis, converted like FurniturePose.AppendUnrealRow."""
    n = (normal.x, normal.z, normal.y)  # Unreal (x, y, z) is web (x, z, y)
    # THREE.Quaternion.setFromUnitVectors((0, 0, 1), n)
    r = 1 + n[2]
    if r < 1e-6:  # opposite: three.js turns half a turn about (0, -1, 0)
        q1 = (0.0, -1.0, 0.0, 0.0)
    else:
        q1 = (-n[1], n[0], 0.0, r)
        length = math.sqrt(sum(v * v for v in q1))
        q1 = tuple(v / length for v in q1)
    half = math.radians(45 * turns) / 2
    q2 = (0.0, 0.0, math.sin(half), math.cos(half))
    x1, y1, z1, w1 = q1
    x2, y2, z2, w2 = q2
    q = (w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2, w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
         w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2, w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2)
    return (-q[0], -q[2], -q[1], q[3])


@u.AutomationScheduler.add_latent_command
def test():
    layout = u.load_class(None, LAYOUT)
    if not layout:
        raise RuntimeError("Build the furniture layout receiver before testing")
    isolated_saves = save_isolation.isolate()
    deadline = time.monotonic() + 560
    RESULTS.mkdir(parents=True, exist_ok=True)
    measured = json.loads(MEASUREMENTS.read_text(encoding="utf-8"))
    result = {"engine": u.SystemLibrary.get_engine_version(), "exportCommit": measured.get("sourceCommit"), "checks": []}
    state = {}

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Timed out in the furniture rearrangement test")
        yield

    def wait_frames(seconds):
        game = state["game"]
        reached = u.GameplayStatics.get_time_seconds(game) + seconds
        while u.GameplayStatics.get_time_seconds(game) < reached:
            yield from wait()

    def until(condition, what, seconds=8.0):
        game = state["game"]
        limit = u.GameplayStatics.get_time_seconds(game) + seconds
        while not condition():
            if u.GameplayStatics.get_time_seconds(game) > limit:
                raise RuntimeError("Timed out waiting for " + what)
            yield from wait()

    def check(name, ok, **details):
        result["checks"].append({"check": name, "pass": bool(ok), **details})
        if not ok:
            (RESULTS / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
            raise RuntimeError(f"{name}: {details}")

    def shot(name):
        path = RESULTS / (name + ".png")
        path.unlink(missing_ok=True)
        expected = viewport_capture.request(state["game"], path, state["controller"])
        while not path.is_file() or path.stat().st_size < 32:
            yield from wait()
        viewport_capture.verify(path, expected)
        camera = state["camera"]
        eye, ahead = camera.get_camera_location(), u.MathLibrary.get_forward_vector(camera.get_camera_rotation())
        result.setdefault("images", {})[path.name] = {"eye": [eye.x, eye.y, eye.z], "forward": [ahead.x, ahead.y, ahead.z],
                                                       "fov": camera.get_fov_angle()}

    def start(folder):
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            found = u.GameplayStatics.get_all_actors_of_class(game, layout) if pawn else []
            if len(found) > 1:
                break
            yield from wait()
        state.update(game=game, pawn=pawn, controller=pawn.get_controller())
        state["receivers"] = {r.get_editor_property("FurnitureId"): r for r in found}
        state["hub"], = [r for r in found if r.get_editor_property("IsHub")]
        network = next(c for c in pawn.get_components_by_class(u.ActorComponent)
                       if c.get_class().get_name() == "BPC_LundenNetwork_C")
        session = folder.as_posix().replace("%", "%25").replace(" ", "%20").replace(",", "%2C").replace(")", "%29")
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + session,))
        if network.get_editor_property("SessionPath") != folder.as_posix():
            raise RuntimeError("The normal launcher argument did not open the isolated bridge")
        state["room"], = [c for c in pawn.get_components_by_class(u.ActorComponent)
                          if c.get_class().get_name() == "BPC_LundenSharedRoom_C"]
        state["camera"] = state["controller"].player_camera_manager

    def chat(text):
        state["room"].call_method("SendChat", (text,))

    def unlock(folder):
        seen = {fields[1] for fields in requests(folder)}
        chat("/möblera native-rearrange-fixture")
        fresh = []
        yield from until(lambda: fresh.extend(f for f in requests(folder) if f[1] not in seen and f[2] == "unlock")
                         or fresh, "the unlock request")
        write_table(folder, "furniture-edit.csv", fresh[0][1] + r"\tunlocked")
        yield from until(lambda: state["hub"].get_editor_property("Editing"), "the unlocked state")

    def stand(x, y, z=0.0):
        pawn = state["pawn"]
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(x, y, z + half + 4), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from wait_frames(0.6)

    def look(point):
        camera = state["camera"]
        state["controller"].set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), point))
        yield from wait_frames(0.3)

    def press_e():
        game, controller = state["game"], state["controller"]
        u.SystemLibrary.execute_console_command(game, "Input.+key E 1", controller)
        yield from wait_frames(0.12)
        u.SystemLibrary.execute_console_command(game, "Input.-key E", controller)
        yield from wait_frames(0.3)

    def aimed(piece):
        """What the camera ray hits, for a failure message: complex and simple visibility, and whether it is the piece."""
        camera, game = state["camera"], state["game"]
        eye = camera.get_camera_location()
        end = eye + camera.get_camera_rotation().get_forward_vector() * 600
        parts = list(piece.get_editor_property("FurnitureParts"))
        found = {}
        for name, complex_surface in (("complex", True), ("simple", False)):
            hit = u.SystemLibrary.line_trace_single(game, eye, end, u.TraceTypeQuery.ECC_VISIBILITY, complex_surface,
                                                   [state["pawn"]], u.DrawDebugTrace.NONE, True)
            if isinstance(hit, tuple):
                hit = hit[-1] if hit[0] else None
            fields = hit.to_tuple() if hit else None
            actor = fields[9] if fields and fields[0] else None
            found[name] = (actor.get_actor_label() if actor else None, actor in parts,
                           [round(v, 1) for v in fields[5].to_tuple()] if actor else None,
                           [round(v, 2) for v in fields[7].to_tuple()] if actor else None)
        found["parts"] = [(a.get_actor_label(), str(a.get_component_by_class(u.StaticMeshComponent).get_collision_enabled())
                           if a.get_component_by_class(u.StaticMeshComponent) else None) for a in parts]
        return found

    def new_move(folder, seen, seconds=4.0):
        fresh = []
        yield from until(lambda: fresh.extend(f for f in requests(folder) if f[1] not in seen and f[2] == "move")
                         or fresh, "the move request", seconds)
        seen.add(fresh[0][1])
        return fresh[0]

    def rows_of(fields):
        values = fields[3:]
        return {values[i]: (int(values[i + 1]), [float(v) for v in values[i + 2:i + 9]]) for i in range(0, len(values), 9)}

    def model(piece):
        return state["receivers"][piece].get_editor_property("FurnitureActor")

    def centre(piece):
        """The visible parts' centre (an imported piece's root actor is an empty scene node)."""
        parts = list(state["receivers"][piece].get_editor_property("FurnitureParts"))
        return u.GameplayStatics.get_actor_array_bounds(parts, False)[0]

    def probe(receiver, points):
        """Aim at each candidate until the receiver's own preview accepts one (src/rearrange.js update)."""
        for point in points:
            yield from look(point)
            if receiver.get_editor_property("ValidSpot"):
                return point
        raise RuntimeError(f"No candidate was accepted for {receiver.get_editor_property('FurnitureId')}")

    try:
        with tempfile.TemporaryDirectory(prefix="furniture-2647-", dir=PROJECT / "Saved") as directory:
            folder = Path(directory)
            seen_moves = set()
            yield from start(folder)
            receivers, hub = state["receivers"], state["hub"]
            painting, bench, tv = receivers[PAINTING], receivers[BENCH], receivers[TV]
            check("anchors follow the web's rules", (painting.get_editor_property("Anchor"), bench.get_editor_property("Anchor"),
                  tv.get_editor_property("Anchor")) == (1, 0, 2), bound=sorted(receivers))
            homes = {piece: pose(model(piece)) for piece in receivers}
            authored = {row["webId"]: row["unreal"] for row in measured["furnishing"]["items"] if row["webId"] in homes}
            check("bound pieces start at the exported pose", all(
                math.dist(homes[p][:3], authored[p]["location"]) < 0.1 for p in homes), pieces=len(homes))
            # An empty snapshot at revision 1 starts the exchange like an untouched shared layout.
            snapshot(folder, 1, {})
            yield from until(lambda: hub.get_editor_property("LastPacket").startswith("1"), "the first snapshot")
            yield from unlock(folder)

            # --- the painting: a wall piece -------------------------------------------------------------------------
            art = centre(PAINTING)
            yield from stand(art.x - 160, art.y - 170)
            yield from look(art)
            yield from shot("painting-before")
            yield from press_e()
            check("E selects the painting", painting.get_editor_property("Previewing"),
                  status=hub.get_editor_property("StatusText"), aim=aimed(painting))
            yield from look(u.Vector(art.x - 120, art.y - 60, 0))
            check("the painting is rejected on the floor", not painting.get_editor_property("ValidSpot"))
            yield from press_e()
            check("E on the floor sends nothing", not any(f[2] == "move" for f in requests(folder)))
            sofa = model(SOFA) if SOFA in receivers else None
            sofa = sofa or next(a for a in u.GameplayStatics.get_all_actors_with_tag(state["game"], "webId:" + SOFA))
            sofa_parts = [sofa, *sofa.get_attached_actors(recursively_include_attached_actors=True)]
            yield from look(u.GameplayStatics.get_actor_array_bounds(sofa_parts, False)[0])
            check("the painting is rejected on other furniture", not painting.get_editor_property("ValidSpot"))
            wall_points = [u.Vector(art.x + 25, art.y + dy, art.z + dz) for dy in (-130, -100, -160, 60, -70)
                           for dz in (0, 20, -20)]
            spot = yield from probe(painting, wall_points)
            preview = painting.get_editor_property("PreviewRoot")
            facing = preview.get_actor_right_vector()
            check("the preview faces out of the wall", abs(facing.z) < 0.01 and facing.x < -0.9, facing=[facing.x, facing.y, facing.z])
            check("the original stays while previewing", same(pose(model(PAINTING)), homes[PAINTING]))
            chat("/möblera vrid")
            yield from look(spot)
            q = preview.get_actor_rotation().quaternion()
            want = web_wall_quat(facing, 1)
            check("vrid turns the painting like the web", abs(q.x * want[0] + q.y * want[1] + q.z * want[2] + q.w * want[3]) > 0.9999,
                  unreal=[q.x, q.y, q.z, q.w], web=list(want))
            yield from shot("painting-preview")
            chat("/möblera avbryt")
            yield from wait_frames(0.3)
            check("avbryt ends the preview", not painting.get_editor_property("Previewing")
                  and not model(PAINTING).is_hidden_ed() and not model(PAINTING).get_editor_property("hidden"))
            check("avbryt leaves the painting and sends nothing", same(pose(model(PAINTING)), homes[PAINTING])
                  and not any(f[2] == "move" for f in requests(folder)))
            yield from look(art)
            yield from press_e()
            check("E selects the painting again", painting.get_editor_property("Previewing"))
            spot = yield from probe(painting, wall_points)
            placed = pose(preview)
            yield from press_e()
            sent = yield from new_move(folder, seen_moves)
            rows = rows_of(sent)
            check("the painting is saved alone from base revision 0", list(rows) == [PAINTING] and rows[PAINTING][0] == 0
                  and same(rows[PAINTING][1], placed, 0.01), rows=rows)
            saved = {PAINTING: (2, rows[PAINTING][1])}
            snapshot(folder, 2, saved)
            write_table(folder, "furniture-edit.csv", sent[1] + r"\tapplied")
            yield from until(lambda: painting.get_editor_property("PieceRevision") == 2, "the painting's revision")
            yield from until(lambda: not painting.get_editor_property("Previewing"), "the painting preview to end")
            check("the accepted painting hangs where the preview was", same(pose(model(PAINTING)), placed))
            yield from wait_frames(0.6)
            yield from look(centre(PAINTING))
            yield from shot("painting-after")
            # The same camera as painting-before, so the move reads at a glance.
            yield from stand(art.x - 160, art.y - 170)
            yield from look(art)
            yield from shot("painting-after-same")
            result["painting"] = {"home": homes[PAINTING], "placed": placed, "wallAim": [spot.x, spot.y, spot.z]}

            # --- the TV bench carrying the TV ------------------------------------------------------------------------
            unit = centre(BENCH)
            yield from stand(unit.x + 20, unit.y + 300)
            yield from look(unit + u.Vector(0, 0, 20))
            yield from shot("bench-before")
            yield from look(centre(TV))
            yield from press_e()
            check("the TV is carried, not selected on its own", not tv.get_editor_property("Previewing")
                  and "följer med" in hub.get_editor_property("StatusText"), status=hub.get_editor_property("StatusText"))
            moves_before = len([f for f in requests(folder) if f[2] == "move"])
            yield from look(u.Vector(unit.x - 40, unit.y + 22, 18))
            yield from press_e()
            # One press selects only: E reaches the furniture in several successive frames (USE_REPEAT).
            check("one E selects without placing", len([f for f in requests(folder) if f[2] == "move"]) == moves_before)
            check("E selects the TV bench", bench.get_editor_property("Previewing"), status=hub.get_editor_property("StatusText"))
            members = list(bench.get_editor_property("Members"))
            check("the TV on the bench joins its group", members == [tv], members=[m.get_actor_label() for m in members])
            yield from look(u.Vector(unit.x, unit.y - 60, 150))
            check("the bench is rejected on a wall", not bench.get_editor_property("ValidSpot"), aim=aimed(bench),
                  preview=pose(bench.get_editor_property("PreviewRoot")), home=homes[BENCH],
                  blueprint_aim=str(bench.call_method("Aim", (True,))), floor_spot=str(bench.call_method("FloorSpot")),
                  state={k: str(bench.get_editor_property(k)) for k in ("Previewing", "EditToken", "Restoring", "ValidSpot")},
                  hub=hub.get_editor_property("FurnitureId"), sent=[f[1:3] for f in requests(folder)],
                  tokens={r: receivers[r].get_editor_property("EditToken") for r in receivers})
            chat("/möblera vrid")
            floor_points = [u.Vector(unit.x + dx, unit.y + dy, 0) for dy in (120, 140, 100, 160) for dx in (-120, -90, -60, 60)]
            yield from probe(bench, floor_points)
            bench_preview, tv_preview = bench.get_editor_property("PreviewRoot"), tv.get_editor_property("PreviewRoot")
            relative = u.MathLibrary.make_relative_transform(model(TV).get_actor_transform(), model(BENCH).get_actor_transform())
            expected_tv = u.MathLibrary.compose_transforms(relative, bench_preview.get_actor_transform())
            check("the TV preview keeps its place on the bench preview",
                  (tv_preview.get_actor_location() - expected_tv.translation).length() < 0.1)
            check("the bench preview is turned 45 degrees", abs(abs(u.MathLibrary.normalize_axis(
                bench_preview.get_actor_rotation().yaw - model(BENCH).get_actor_rotation().yaw)) - 45) < 0.01)
            yield from look(bench_preview.get_actor_location() + u.Vector(0, 0, 40))
            yield from shot("bench-preview")
            bench_placed, tv_placed = pose(bench_preview), pose(tv_preview)
            yield from press_e()
            sent = yield from new_move(folder, seen_moves)
            rows = rows_of(sent)
            check("bench and TV are saved in one operation", sorted(rows) == sorted([BENCH, TV])
                  and rows[BENCH][0] == 0 and rows[TV][0] == 0 and same(rows[BENCH][1], bench_placed, 0.01)
                  and same(rows[TV][1], tv_placed, 0.01), rows=rows)
            saved.update({BENCH: (3, rows[BENCH][1]), TV: (3, rows[TV][1])})
            snapshot(folder, 3, saved)
            write_table(folder, "furniture-edit.csv", sent[1] + r"\tapplied")
            yield from until(lambda: tv.get_editor_property("PieceRevision") == 3 and bench.get_editor_property("PieceRevision") == 3,
                             "the group's revision")
            check("the accepted bench and TV stand where the previews were",
                  same(pose(model(BENCH)), bench_placed) and same(pose(model(TV)), tv_placed))
            yield from wait_frames(0.6)
            yield from look(centre(BENCH) + u.Vector(0, 0, 20))
            yield from shot("bench-after")
            yield from stand(unit.x + 20, unit.y + 300)
            yield from look(unit + u.Vector(0, 0, 20))
            yield from shot("bench-after-same")
            result["group"] = {"home": {BENCH: homes[BENCH], TV: homes[TV]}, "placed": {BENCH: bench_placed, TV: tv_placed}}

            # An older layout (revision 1 holding the authored poses) never replaces the newer one.
            snapshot(folder, 1, {BENCH: (1, homes[BENCH]), TV: (1, homes[TV]), PAINTING: (1, homes[PAINTING])})
            yield from until(lambda: hub.get_editor_property("LastPacket").startswith("1\n"), "the stale snapshot")
            yield from wait_frames(0.5)
            check("a stale layout leaves every newer pose", same(pose(model(BENCH)), bench_placed)
                  and same(pose(model(TV)), tv_placed) and same(pose(model(PAINTING)), placed))
            snapshot(folder, 3, saved)

            # --- a second game start replays the saved layout -----------------------------------------------------------
            levels.editor_request_end_play()
            yield from save_isolation.restore_after_play(isolated_saves, editor)
            isolated_saves = save_isolation.isolate()
            yield from start(folder)
            receivers, hub = state["receivers"], state["hub"]
            painting, bench, tv = receivers[PAINTING], receivers[BENCH], receivers[TV]
            yield from until(lambda: all(r.get_editor_property("PieceRevision") >= 2 for r in (painting, bench, tv)),
                             "the replay after the restart", 12.0)
            check("the saved poses return after a restart", same(pose(model(PAINTING)), placed)
                  and same(pose(model(BENCH)), bench_placed) and same(pose(model(TV)), tv_placed))
            yield from unlock(folder)

            # --- a conflicting write loads the newer layout instead ---------------------------------------------------
            art = centre(PAINTING)
            yield from stand(art.x - 160, art.y - 170)
            yield from look(art)
            yield from press_e()
            check("E selects the moved painting", painting.get_editor_property("Previewing"))
            yield from probe(painting, [u.Vector(art.x + 25, art.y + dy, art.z) for dy in (90, 60, 120, 150)])
            yield from press_e()
            sent = yield from new_move(folder, seen_moves)
            check("the conflicting write starts from revision 2", rows_of(sent)[PAINTING][0] == 2)
            saved[PAINTING] = (4, homes[PAINTING])  # someone else put it back first
            snapshot(folder, 4, saved)
            write_table(folder, "furniture-edit.csv", sent[1] + r"\tconflict")
            yield from until(lambda: painting.get_editor_property("PieceRevision") == 4, "the conflict's newer layout")
            check("a conflict shows the newer layout and ends the preview", not painting.get_editor_property("Previewing")
                  and same(pose(model(PAINTING)), homes[PAINTING]) and "Någon annan" in hub.get_editor_property("StatusText"))

            # --- återställ: the bench returns to its exported pose and carries the TV ------------------------------------
            unit = centre(BENCH)
            yield from stand(unit.x + 20, unit.y + 260)
            yield from look(model(BENCH).get_actor_location() + u.Vector(0, 0, 18))
            yield from press_e()
            if not bench.get_editor_property("Previewing"):
                yield from look(unit)
                yield from press_e()
            check("E selects the moved bench", bench.get_editor_property("Previewing"), status=hub.get_editor_property("StatusText"))
            check("the TV is still on the moved bench", list(bench.get_editor_property("Members")) == [tv])
            chat("/möblera återställ")
            sent = yield from new_move(folder, seen_moves)
            rows = rows_of(sent)
            check("återställ sends the bench's exported pose with the TV", same(rows[BENCH][1], homes[BENCH], 0.05)
                  and same(rows[TV][1], homes[TV], 0.05) and rows[BENCH][0] == 3, rows=rows)
            saved.update({BENCH: (5, rows[BENCH][1]), TV: (5, rows[TV][1])})
            snapshot(folder, 5, saved)
            write_table(folder, "furniture-edit.csv", sent[1] + r"\tapplied")
            yield from until(lambda: bench.get_editor_property("PieceRevision") == 5, "the reset revision")
            check("the bench and TV are back at the export", same(pose(model(BENCH)), homes[BENCH], 0.05)
                  and same(pose(model(TV)), homes[TV], 0.05))
            result["ok"] = True
            (RESULTS / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
            u.log("LUNDEN_FURNITURE_REARRANGE_OK " + str(len(result["checks"])) + " checks")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated_saves, editor)
