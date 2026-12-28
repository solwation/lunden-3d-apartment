"""The secretary's little drawer behind the shelf (#2837, src/secret.js SecretDrawer; secretary_hand.py).

Copy to Content/Python and run run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_secretary_finds.

PIE on L_Lunden, real input (E aimed with the view):
1. At the start only the first find lies in the shut drawer; every other find is hidden and out of reach.
2. E folds the flap down; E on the little drawer opens it: a new find, drawn by weight, shows (never the one before), it is
   counted (`secrets`, `things.secretKinds`, a rare one `things.secretRare` and its pling) and the badge line names it.
3. Shut and opened again six times: each opening shows another find than the last and counts it; exactly one find shows.
4. E takes the find and puts it down on the floor; shut and opened again, another shows; the first, taken from the floor
   and put back into the open drawer, goes out of sight (it is not the current find); the statistics row "Hemligheter
   hittade" shows the count and the kinds.
5. (#3354) keep + 1 finds put down one after another: the first goes back to its slot, out of sight; the rest stay.
Results (no pictures) under Saved/SecretaryFinds.
"""

import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/SecretaryFinds"
M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
ROW = M["interaction"]["secretary"]["drawer"]
FINDS = ROW["finds"]
CARRY = {i["id"]: i for i in M["interaction"]["carry"]["items"]}
DRAWER = CARRY[FINDS[0]["id"]]["store"]["front"]
STORAGE = {r["id"]: r for r in M["interaction"]["storage"]}
FLAP = next(k for k, r in STORAGE.items() if r["name"] == "sekretären" and k.startswith("furn_secretary_"))
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
STATS = "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(500)


def vec(p):
    return u.Vector(*p["unreal"])


@u.AutomationScheduler.add_latent_command
def secretary_finds():
    world = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    if not world:
        raise RuntimeError("The composed map is required")
    saved = save_isolation.isolate()
    deadline = time.monotonic() + 480
    result = {"engine": u.SystemLibrary.get_engine_version(), "play": []}
    RESULTS.mkdir(parents=True, exist_ok=True)

    def wait(reason):
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out while {reason}: {json.dumps(result, default=str)[:3000]}")
        yield

    def elapsed():
        return u.GameplayStatics.get_time_seconds(game)

    def frames(seconds):
        end = elapsed() + seconds
        while elapsed() < end:
            yield from wait("waiting for game frames")

    def key(name, settle=.25):
        u.SystemLibrary.execute_console_command(game, f"Input.+key {name} 1", player)
        yield
        u.SystemLibrary.execute_console_command(game, f"Input.-key {name}", player)
        yield from frames(settle)

    def look_at(point):
        player.set_control_rotation(u.MathLibrary.find_look_at_rotation(player.player_camera_manager.get_camera_location(), point))

    def tagged(tag):
        return u.GameplayStatics.get_all_actors_with_tag(game, tag)

    def require(ok, message):
        if not ok:
            raise RuntimeError(f"{message}: {json.dumps(result['play'][-1:], default=str)}")

    def counters():
        return {str(k): int(v) for k, v in stats.call_method("LoadStats").get_editor_property("Counters").items()}

    def shown():
        return [j for j, f in enumerate(FINDS) if not things[f["id"]].get_editor_property("hidden")]

    def use(row_id, want_open):
        # (a little below the middle of the front: the find in the open drawer lies just behind its top edge)
        look_at(tagged("storage-use:" + row_id)[0].get_actor_location() - u.Vector(0, 0, 1))
        yield from frames(.3)
        yield from key("E", 1.0)
        now = pivots[row_id].get_editor_property("TargetOpen")
        if now != want_open:
            a = hand.get_editor_property("HitActor")
            raise RuntimeError(f"E must {'open' if want_open else 'shut'} {row_id}: {now}, hit {a and [a.get_actor_label(), [str(t) for t in a.tags]]}, "
                               f"held {hand.get_editor_property('Held')}, {json.dumps(result['play'][-2:], default=str, ensure_ascii=False)}")

    try:
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and tagged("interact:" + DRAWER):
                break
            yield from wait("starting normal PIE")
        player = pawn.get_controller()
        hand = pawn.get_component_by_class(u.load_class(None, HAND))
        stats = player.get_component_by_class(u.load_class(None, STATS))
        while not hand.get_editor_property("DrawerReady"):
            yield from wait("the hand's drawer watch")
        yield from frames(.5)
        tags = [str(t) for t in hand.get_editor_property("ItemTags")]
        pivots = {k: tagged("interact:" + k)[0] for k in (FLAP, DRAWER)}
        things = {f["id"]: tagged("carry:" + f["id"])[0].get_attach_parent_actor() for f in FINDS}
        before = counters()

        # 1. only the first find at home shows
        start = {"step": "start", "shown": shown(), "current": hand.get_editor_property("DrawerCurrent"), "first": ROW["first"]}
        result["play"].append(start)
        require(start["shown"] == [ROW["first"]] and start["current"] == ROW["first"], "Only the first find may show at the start")

        # 2. stand in front, fold the flap down, open the little drawer
        closed, opened = (vec(STORAGE[DRAWER][k]) for k in ("closed", "open"))
        outward = (opened - closed).normal()
        spot = closed + outward * 75
        pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_WALKING)
        pawn.set_actor_location(u.Vector(spot.x, spot.y, pawn.capsule_component.get_scaled_capsule_half_height() + 5), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(1.0)
        yield from use(FLAP, True)
        last = ROW["first"]
        for n in range(1, 8):
            yield from use(DRAWER, True)
            now = hand.get_editor_property("DrawerCurrent")
            step = {"step": f"opening {n}", "current": now, "key": FINDS[now]["key"], "shown": shown(),
                    "finds": hand.get_editor_property("DrawerFinds"), "said": hand.get_editor_property("DrawerLastSaid"),
                    "plings": hand.get_editor_property("DrawerPlings")}
            result["play"].append(step)
            require(now != last and step["shown"] == [now] and step["finds"] == n and FINDS[now]["name"] in step["said"],
                    "Each opening must show one new find, count it and name it on the badge line")
            last = now
            yield from use(DRAWER, False)
        after = counters()
        kinds = len({s["key"] for s in result["play"][1:]})
        rare = len({s["key"] for s in result["play"][1:] if FINDS[s["current"]].get("rare")})
        count = {"step": "counted", "secrets": after.get("secrets", 0) - before.get("secrets", 0),
                 "kinds": after.get("things.secretKinds", 0) - before.get("things.secretKinds", 0), "wantKinds": kinds,
                 "rare": after.get("things.secretRare", 0) - before.get("things.secretRare", 0), "wantRare": rare,
                 "plings": hand.get_editor_property("DrawerPlings"),
                 "rareOpenings": sum(1 for s in result["play"][1:] if FINDS[s["current"]].get("rare"))}
        result["play"].append(count)
        require(count["secrets"] == 7 and count["kinds"] == kinds and count["rare"] == rare and count["plings"] == count["rareOpenings"],
                "Every find must be counted, each kind and rare kind once, and a rare one must pling")

        # 4. take the find and put it down on the floor; the next opening shows another; the first, taken from the floor and
        # put back into the open drawer, goes out of sight (it is not the current find)
        yield from use(DRAWER, True)
        taken = hand.get_editor_property("DrawerCurrent")
        thing = things[FINDS[taken]["id"]]
        grab = CARRY[FINDS[taken]["id"]]["grab"]["centre"]
        home = u.MathLibrary.transform_location(thing.get_actor_transform(), u.Vector(*grab))
        look_at(home)
        yield from frames(.3)
        yield from key("E", .5)
        require(hand.get_editor_property("Held") == tags.index(FINDS[taken]["id"]), "E must take the find from the open drawer")
        floor = pawn.get_actor_location() + outward * 80  # (on the floor behind the player, clear of the secretary)
        look_at(u.Vector(floor.x, floor.y, 2))
        yield from frames(.3)
        yield from key("E", .6)
        down = thing.get_actor_location()
        result["play"].append({"step": "put down", "held": hand.get_editor_property("Held"), "at": [round(down.x, 1), round(down.y, 1), round(down.z, 1)]})
        require(hand.get_editor_property("Held") == -1 and down.z < 20, "E must put the find down on the floor")
        yield from use(DRAWER, False)
        yield from use(DRAWER, True)
        other = hand.get_editor_property("DrawerCurrent")
        look_at(down + u.Vector(0, 0, 1))
        yield from frames(.3)
        yield from key("E", .5)
        look_at(home)
        yield from frames(.3)
        yield from key("E", .5)
        back = {"step": "taken and put back", "taken": taken, "next": other, "held": hand.get_editor_property("Held"),
                "hidden": thing.get_editor_property("hidden"), "shown": shown()}
        result["play"].append(back)
        require(other != taken and back["held"] == -1 and back["hidden"] and back["shown"] == [other],
                "The next opening must show another find, and the one put back must go out of sight")

        # 5. (#3354) put down keep + 1 finds one after another: the first one put down goes back to its slot, out of sight
        side = outward.cross(u.Vector(0, 0, 1)).normal()
        left = []
        for n in range(ROW["keep"] + 1):
            now = hand.get_editor_property("DrawerCurrent")
            t = things[FINDS[now]["id"]]
            look_at(u.MathLibrary.transform_location(t.get_actor_transform(), u.Vector(*CARRY[FINDS[now]["id"]]["grab"]["centre"])))
            yield from frames(.3)
            yield from key("E", .5)
            require(hand.get_editor_property("Held") == tags.index(FINDS[now]["id"]), "E must take the new find")
            spot = pawn.get_actor_location() + outward * 80 + side * (20 * n - 30)
            look_at(u.Vector(spot.x, spot.y, 2))
            yield from frames(.3)
            yield from key("E", .6)
            require(hand.get_editor_property("Held") == -1 and t.get_actor_location().z < 20, "E must put the new find down")
            left.append(now)
            yield from frames(.5)
            yield from use(DRAWER, False)
            yield from use(DRAWER, True)
        places, homes = hand.get_editor_property("ItemPlaces"), hand.get_editor_property("ItemHomeSlots")

        def at_home(j):
            i = tags.index(FINDS[j]["id"])
            return places[i] == homes[i]
        first = things[FINDS[left[0]]["id"]]
        kept = {"step": "kept out", "left": left, "keep": ROW["keep"], "firstHome": at_home(left[0]),
                "firstHidden": first.get_editor_property("hidden"), "othersOut": [not at_home(j) for j in left[1:]],
                "out": list(hand.get_editor_property("DrawerOut"))}
        result["play"].append(kept)
        require(kept["firstHome"] and kept["firstHidden"] and all(kept["othersOut"]) and len(kept["out"]) == ROW["keep"],
                "Only keep finds may lie elsewhere: the oldest goes back to its slot, out of sight")
        yield from use(DRAWER, False)
        yield from use(FLAP, False)
        described = stats.call_method("Describe")
        rows = str(described[0] if isinstance(described, tuple) else described)
        line = next((r for r in rows.splitlines() if "Hemligheter hittade" in r), "")
        result["row"] = line
        require(f"av {len(FINDS)} olika" in line, "The statistics must show the row with the kinds")
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_SECRETARY_FINDS_OK " + json.dumps(result, ensure_ascii=False))
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
