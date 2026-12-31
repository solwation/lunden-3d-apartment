"""#3485: Förrådet in the composed world (furniture_store.py), with the test as the launcher (an isolated bridge folder).

1. `/möblera förråd` aimed at the TV bench sends one `store` write with the bench and the TV at the poses they have.
2. The accepted rows (tenth field "1") park both under the ground: nothing of them is left where they stood, the bench's
   tops and places to sit go too, and a loose thing on the coffee table lands on the rug or the floor when that is stored.
3. A second game start replays it. `/möblera ta` lists what is there; `/möblera ta tv-bänken` takes the bench with the TV,
   `/möblera avbryt` leaves them in Förrådet, and a plain `move` row puts them back where the row says.
Run:  copy tools\\unreal-engine\\tests\\test_furniture_store.py unreal\\Lunden\\Content\\Python\\
      run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_furniture_store
Writes Saved/Furniture3485 (result.json, before.png, stored.png, view.png); logs LUNDEN_FURNITURE_STORE_OK."""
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
import viewport_capture  # noqa: E402

BENCH, TV, TABLE = "f-byas-0-4.25-8.01-0-0", "f-tv-0-4.25-8-0-0", "f-coffeetable-0-3.64-10.559999999999999-0-0"
LAYOUT = "/Game/Lunden/Furniture/BP_LundenFurnitureLayout.BP_LundenFurnitureLayout_C"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
PARK = 100000.0  # furniture_store.PARK
OUT = PROJECT / "Saved/Furniture3485"
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(420)
result = {"checks": {}}


def check(name, ok, detail=""):
    result["checks"][name] = {"ok": bool(ok), "detail": str(detail)}
    u.log(f"LUNDEN_FURNITURE_STORE {name}: {'ok' if ok else 'FAILED'} {detail}")
    if not ok:
        raise RuntimeError(f"{name}: {detail}")


def write_table(folder, filename, packet):
    temporary = folder / (filename + ".tmp")
    with temporary.open("w", encoding="utf-8-sig", newline="") as output:
        csv.writer(output).writerows((("Key", "SourceString"), ("Packet", packet)))
    temporary.replace(folder / filename)


def snapshot(folder, revision, rows, heap=()):
    """furniture.csv as FurniturePose.AppendUnrealRow writes it: {piece: (revision, pose, stored)}."""
    lines = ["\\t".join([piece, str(rev), *(repr(float(v)) for v in pose), *(["1"] if stored else [])])
             for piece, (rev, pose, stored) in sorted(rows.items())]
    write_table(folder, "furniture.csv", "\\n".join([str(revision), *lines, *heap]))


def heap_row(piece, at, scale=1.0, rolled=(0.0, 0.0)):
    """A row of StoragePile.cs AppendUnrealRows: the model's origin in the basement cage, unturned."""
    return "\\t".join(["heap", piece, *(str(v) for v in (*at, 0, 0, 0, 1, scale, *rolled))])


def edits(folder):
    found = []
    for path in folder.glob("game-*.csv"):
        try:
            raw = path.read_bytes()
            rows = csv.DictReader(raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig").splitlines())
            packet = next((r["SourceString"] for r in rows if r.get("Key") == "Packet"), "")
        except (OSError, UnicodeError, csv.Error):
            continue
        fields = packet.replace("\\t", "\t").split("\t")
        if fields[0] == "furniture-edit":
            found.append(fields)
    return found


def rows_of(fields):
    v = fields[3:]
    return {v[i]: (int(v[i + 1]), [float(x) for x in v[i + 2:i + 9]]) for i in range(0, len(v), 9)}


def xyz(v):
    return [round(v.x, 1), round(v.y, 1), round(v.z, 1)]


def pose_of(component):
    at = component.get_world_location()
    return at.x, at.y, at.z


def pose(actor):
    at, q = actor.get_actor_location(), actor.get_actor_rotation().quaternion()
    return [at.x, at.y, at.z, q.x, q.y, q.z, q.w]


@u.AutomationScheduler.add_latent_command
def run():
    if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
        raise RuntimeError("Could not load L_Lunden")
    saved = save_isolation.isolate()
    OUT.mkdir(parents=True, exist_ok=True)
    s = {}

    def until(predicate, reason, timeout=30):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            value = predicate()
            if value:
                return value
            yield
        raise RuntimeError("Timed out: " + reason)

    def frames(n=20):
        for _ in range(n):
            yield

    def start(folder):
        levels.editor_request_begin_play()
        game = yield from until(editor.get_game_world, "the game world", 60)
        layout = u.load_class(None, LAYOUT)
        found = yield from until(lambda: u.GameplayStatics.get_all_actors_of_class(game, layout), "the receivers", 60)
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(game, 0), "the pawn", 60)
        part = lambda name: next(c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == name)  # noqa: E731
        s.update(game=game, pawn=pawn, pc=pawn.get_controller(), by={r.get_editor_property("FurnitureId"): r for r in found},
                 hub=next(r for r in found if r.get_editor_property("IsHub")), room=part("BPC_LundenSharedRoom_C"),
                 hand=pawn.get_component_by_class(u.load_class(None, HAND)))
        session = folder.as_posix().replace("%", "%25").replace(" ", "%20").replace(",", "%2C").replace(")", "%29")
        part("BPC_LundenNetwork_C").call_method("ConfigureBridge", ("-LundenPlayersBridge=" + session,))

    def model(piece):
        return s["by"][piece].get_editor_property("FurnitureActor")

    def stored(piece):
        return s["by"][piece].get_editor_property("Stored")

    def chat(text):
        s["room"].call_method("SendChat", (text,))

    def request(folder, verb, seen):
        fresh = yield from until(lambda: [f for f in edits(folder) if f[1] not in seen and f[2] == verb], "the request " + verb)
        seen.add(fresh[0][1])
        return fresh[0]

    def unlock(folder, seen):
        chat("/möblera native-store-fixture")
        sent = yield from request(folder, "unlock", seen)
        write_table(folder, "furniture-edit.csv", sent[1] + r"\tunlocked")
        yield from until(lambda: s["hub"].get_editor_property("Editing"), "the unlocked state")

    def shot(name):
        path = OUT / (name + ".png")
        path.unlink(missing_ok=True)
        expected = viewport_capture.request(s["game"], path, s["pc"])
        yield from until(lambda: path.is_file() and path.stat().st_size > 32, "the picture " + name)
        viewport_capture.verify(path, expected)

    try:
        with tempfile.TemporaryDirectory(prefix="furniture-3485-", dir=PROJECT / "Saved") as directory:
            folder, seen = Path(directory), set()
            yield from start(folder)
            home = {p: pose(model(p)) for p in (BENCH, TV, TABLE)}
            snapshot(folder, 1, {})
            yield from until(lambda: s["hub"].get_editor_property("LastPacket").startswith("1"), "the first snapshot")
            yield from unlock(folder, seen)

            # 1. aimed at the bench, below the TV
            parts = list(s["by"][BENCH].get_editor_property("FurnitureParts"))
            centre, _ = u.GameplayStatics.get_actor_array_bounds(parts, False)
            half = s["pawn"].capsule_component.get_scaled_capsule_half_height()
            s["pawn"].set_actor_location(u.Vector(centre.x + 20, centre.y + 260, half + 4), False, True)
            yield from frames(60)
            eye = s["pc"].player_camera_manager.get_camera_location()
            s["pc"].set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, u.Vector(centre.x - 40, centre.y + 22, 18)))
            yield from frames()
            yield from shot("before")
            chat("/möblera förråd")
            sent = yield from request(folder, "store", seen)
            rows = rows_of(sent)
            check("store_sends_the_group", sorted(rows) == sorted((BENCH, TV)) and all(
                math.dist(rows[p][1][:3], home[p][:3]) < 0.1 and rows[p][0] == 0 for p in rows), rows)

            # 2. accepted, with the coffee table in the same snapshot
            hand, tops = s["hand"], list(s["by"][BENCH].get_editor_property("TopIndex"))
            table_tops = [(hand.get_editor_property("TopMin")[i], hand.get_editor_property("TopMax")[i])
                          for i in s["by"][TABLE].get_editor_property("TopIndex")]

            def loose():
                found = {}
                for tag in hand.get_editor_property("ItemTags"):
                    boxes = u.GameplayStatics.get_all_actors_with_tag(s["game"], "carry:" + str(tag))
                    thing = boxes[0].get_attach_parent_actor() if boxes else None
                    if thing:
                        found[str(tag)] = thing.get_actor_location()
                return found
            on_table = {t: at for t, at in loose().items() if any(
                lo.x <= at.x <= hi.x and lo.y <= at.y <= hi.y and -2 <= at.z - hi.z <= 30 for lo, hi in table_tops)}
            layout = {BENCH: (2, rows[BENCH][1], True), TV: (2, rows[TV][1], True), TABLE: (2, home[TABLE], True)}
            snapshot(folder, 2, layout, [heap_row(TABLE, (-390, 660, -300), 0.5)])
            write_table(folder, "furniture-edit.csv", sent[1] + r"\tapplied")
            yield from until(lambda: all(stored(p) for p in layout), "the pieces in Förrådet")
            yield from frames()
            check("parked", all(abs(model(p).get_actor_location().z - (home[p][2] - PARK)) < 0.1 for p in layout),
                  {p: pose(model(p))[:3] for p in layout})
            check("tops_follow", all(hand.get_editor_property("TopMax")[i].z < -PARK / 2 for i in tops), tops)
            check("status", "ligger nu i Förrådet" in s["hub"].get_editor_property("StatusText"), s["hub"].get_editor_property("StatusText"))
            after = loose()
            check("loose_things_fall", bool(on_table) and all(-2 < after[t].z < on_table[t].z - 10 for t in on_table),
                  {t: (round(on_table[t].z, 1), round(after[t].z, 1)) for t in on_table} | {"tops_there": [
                      (i, xyz(hand.get_editor_property("TopMin")[i]), xyz(hi)) for t, at in on_table.items() if after[t].z > at.z - 10
                      for i, hi in enumerate(hand.get_editor_property("TopMax"))
                      if hand.get_editor_property("TopMin")[i].x - 5 <= at.x <= hi.x + 5 and hand.get_editor_property("TopMin")[i].y - 5 <= at.y <= hi.y + 5],
                      "table": [[xyz(v) for v in s["by"][TABLE].get_editor_property(n)] for n in ("TopAt", "TopSpan")],
                      "home_items": list(s["by"][TABLE].get_editor_property("HomeItems"))})
            # the heap: copies of the table's own parts in the cage, half as large, that nothing can touch
            copies = list(s["by"][TABLE].get_editor_property("HeapParts"))
            parts = [p for p in s["by"][TABLE].get_editor_property("FurnitureParts") if not p.get_editor_property("hidden")]
            wall = s["hub"].get_editor_property("HeapWall")
            check("heap_shows_the_table", 0 < len(copies) <= 4 * len(parts) and all(
                c.static_mesh and math.dist(pose_of(c), (-390, 660, -300)) < 150 and c.get_collision_enabled() == u.CollisionEnabled.NO_COLLISION
                for c in copies), [pose_of(c) for c in copies])
            check("heap_is_in_the_way", wall.get_collision_enabled() != u.CollisionEnabled.NO_COLLISION
                  and not s["by"][BENCH].get_editor_property("HeapParts"))
            yield from shot("stored")

            # 3. a new start, the list, a cancelled and an accepted return
            levels.editor_request_end_play()
            yield from save_isolation.restore_after_play(saved, editor)
            saved = save_isolation.isolate()
            yield from start(folder)
            yield from until(lambda: all(stored(p) for p in layout), "the replay after a new start")
            yield from unlock(folder, seen)
            chat("/möblera ta")
            yield from frames()
            check("list", "I Förrådet: " in s["hub"].get_editor_property("StatusText"), s["hub"].get_editor_property("StatusText"))
            name = s["by"][BENCH].get_editor_property("PieceName")
            chat("/möblera ta " + name)
            yield from until(lambda: s["by"][BENCH].get_editor_property("Previewing"), "the bench in hand")
            check("the_tv_comes_along", list(s["by"][BENCH].get_editor_property("Members")) == [s["by"][TV]])
            chat("/möblera avbryt")
            yield from frames()
            check("cancelled_stays", stored(BENCH) and stored(TV) and not s["by"][BENCH].get_editor_property("Previewing"))
            # Förrådet's view: every stored piece, the last one first, with its picture; the pressed one is in hand
            s["hub"].call_method("ShowStore")
            view = yield from until(lambda: s["hub"].get_editor_property("StoreView"), "the view")
            yield from until(lambda: s["hub"].get_editor_property("StoreShot") == 3, "the pictures")
            listed = [p.get_editor_property("FurnitureId") for p in s["hub"].get_editor_property("StorePieces")]
            items = list(s["hub"].get_editor_property("StoreItems"))
            check("view_lists_them", view.get_editor_property("Open") and sorted(listed) == sorted(layout) and len(items) == 3, listed)
            pixels = {p: u.RenderingLibrary.read_render_target_raw_pixel(s["game"], i.get_editor_property("Target"), 128, 128)
                      for p, i in zip(listed, items)}
            check("pictures_show_something", any(max(c.r, c.g, c.b) > 0 for c in pixels.values()), pixels)
            yield from frames(40)
            yield from shot("view")
            items[listed.index(BENCH)].call_method("Pick")
            yield from until(lambda: s["by"][BENCH].get_editor_property("Previewing"), "the pressed bench in hand")
            check("view_closes", not view.get_editor_property("Open") and not s["pc"].get_editor_property("show_mouse_cursor"))
            chat("/möblera avbryt")
            yield from frames()
            layout[BENCH], layout[TV] = (3, home[BENCH], False), (3, home[TV], False)
            snapshot(folder, 3, layout)
            yield from until(lambda: not stored(BENCH) and not stored(TV), "the pieces taken out")
            yield from frames()
            check("back_in_the_room", all(math.dist(pose(model(p))[:3], home[p][:3]) < 0.1 for p in (BENCH, TV)) and stored(TABLE)
                  and all(s["hand"].get_editor_property("TopMax")[i].z > -10 for i in tops))
            check("heap_goes_with_its_rows", not s["by"][TABLE].get_editor_property("HeapParts") and s["hub"].get_editor_property(
                "HeapWall").get_collision_enabled() == u.CollisionEnabled.NO_COLLISION)
            u.log("LUNDEN_FURNITURE_STORE_OK " + str(len(result["checks"])) + " checks")
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
