"""#2615: take things out of and put them back into three kinds of kitchen storage with real E presses, and restart.

The pantry (bread bag), the plates' wall cabinet (the top plate) and the glass cabinet (a drinking glass) hold what the
web's src/stores.js stocks there (interaction.carry items with a `store`). For each store: open its front with E, take
the thing with E, shut the front and check that E at the slot opens the front and keeps the thing in the hand (as on the
web, where a shut store's slot is no target), then put it back with E on its slot. Then a plate goes out onto the worktop or floor, the world restarts, and the bread bag and the
glass are still in their stores and the plate still out; the plate goes back in and stays after another restart. #2619:
each thing taken out is held by the arm and hand.
Run: copy this file to unreal/Lunden/Content/Python/ (untracked) and
    run-tests.ps1 -Filter Editor.Python.Lunden.test_storage
Writes Saved/Storage2615/result.json (and pictures with a GPU); logs LUNDEN_STORAGE_TEST_OK.
"""
import json
import math
from pathlib import Path
import shutil
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import save_isolation  # noqa: E402

OUT = PROJECT / "Saved/Storage2615"
OUT.mkdir(parents=True, exist_ok=True)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
carry = M["interaction"]["carry"]
picks = {row["id"]: row["pick"]["centre"]["unreal"] for row in M["interaction"]["storage"]}
STORES = {"pantry": "furn_life_pantry_0", "plates": "furn_life_plates_2", "glasses": "furn_life_glasses_1"}
rows = {i["id"]: (n, i) for n, i in enumerate(carry["items"]) if i.get("store")}
u.AutomationScheduler.set_latent_command_timeout(540)


@u.AutomationScheduler.add_latent_command
def run():
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": []}
    problems = []
    slots = save_isolation.isolate()
    deadline = time.monotonic() + 460
    state = {}

    def check(label, assertion, **details):
        result["checks"].append({"check": label, "ok": bool(assertion), **details})
        if not assertion:
            problems.append(f"{label}: {details}")

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Storage test timed out")
        yield

    def settle(seconds):
        start = u.GameplayStatics.get_time_seconds(state["game"])
        while u.GameplayStatics.get_time_seconds(state["game"]) - start < seconds:
            yield from wait()

    def play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hand = next((c for c in pawn.get_components_by_class(u.ActorComponent)
                             if c.get_class().get_name() == "BPC_LundenHand_C"), None)
                if hand and hand.get_editor_property("HomeReady"):
                    break
            yield from wait()
        pc = pawn.get_controller()
        state.update(game=game, pawn=pawn, hand=hand, pc=pc, camera=pc.player_camera_manager)
        if RHI:
            u.SystemLibrary.execute_console_command(game, "viewmode lit", pc)
            sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
            sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 13,
                                       "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
            sky.call_method("UpdateSky")
        yield from settle(1.0)

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()

    def actor(tag):
        found = u.GameplayStatics.get_all_actors_with_tag(state["game"], tag)
        if len(found) != 1:
            raise RuntimeError(f"{len(found)} actors tagged {tag}")
        return found[0]

    def loc(a):
        v = a.get_actor_location()
        return [round(v.x, 1), round(v.y, 1), round(v.z, 1)]

    def held():
        return state["hand"].get_editor_property("Held")

    def front_of(item):
        return actor("interact:" + rows[item][1]["store"]["front"])

    def is_open(item):
        return bool(front_of(item).get_editor_property("TargetOpen"))

    def stand_before(item, target):
        """Stand 85 cm out from the store's front, on the kitchen floor, and look at `target`."""
        pick = picks[rows[item][1]["store"]["front"]]
        home = state["homes"].get(item) or loc(actor(item))  # (a held thing rides with the camera: use its slot)
        dx, dy = pick[0] - home[0], pick[1] - home[1]
        d = math.hypot(dx, dy) or 1.0
        pawn, pc = state["pawn"], state["pc"]
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(pick[0] + 85 * dx / d, pick[1] + 85 * dy / d, 1.4 + half + 4), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from settle(0.4)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(state["camera"].get_camera_location(), target))
        yield from settle(0.3)

    def press():
        game, pc = state["game"], state["pc"]
        u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
        yield
        u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
        yield from settle(0.6)

    def shot(name):
        if not RHI:
            return
        screenshots = Path(u.Paths.convert_relative_path_to_full(u.Paths.screen_shot_dir()))
        before = set(screenshots.rglob("*.png"))
        u.SystemLibrary.execute_console_command(state["game"], "shot showui", state["pc"])
        while not (added := set(screenshots.rglob("*.png")) - before):
            yield from wait()
        captured = max(added, key=lambda p: p.stat().st_mtime)
        yield from settle(0.2)
        shutil.copyfile(captured, OUT / (name + ".png"))

    def hit():
        a = state["hand"].get_editor_property("HitActor")
        return a.get_actor_label() if a else None

    try:
        check("three stores exported", all(item in rows for item in STORES.values()),
              stored=sorted(rows), stores=sorted({i["store"]["id"] for _, i in rows.values()}))
        yield from play()
        homes = state["homes"] = {i: loc(actor(i)) for i in rows}
        result["homes"] = homes
        for store, item in STORES.items():
            n = rows[item][0]
            thing = actor(item)
            pick = picks[rows[item][1]["store"]["front"]]
            yield from stand_before(item, u.Vector(*pick))
            if is_open(item):
                front_of(item).call_method("CloseDoor")
                yield from settle(0.6)
            yield from stand_before(item, thing.get_actor_location())
            yield from press()  # shut: E reaches the front, not the thing behind it
            check(store + ": E opens the front", is_open(item) and held() == -1, hit=hit())
            yield from settle(0.4)
            if store == "pantry":
                yield from shot("pantry-open")
            yield from press()
            # the thing under the view is taken: in the plate stack that can be any of the three (the web's too)
            taken = held()
            mine = taken >= 0 and carry["items"][taken].get("store", {}).get("id") == store
            if mine and carry["items"][taken]["id"] != item:
                item, n = carry["items"][taken]["id"], taken
                thing = actor(item)
                homes[item] = homes.get(item) or loc(thing)
            check(store + ": taken out", mine and held() == n, hit=hit(), item=item, at=loc(thing))
            if not mine:
                continue
            # #2619: the arm and hand hold it (hand_arm.py, the export's carry item `hand`)
            yield from settle(0.2)
            parts = list(state["hand"].get_editor_property("HandParts"))
            meshes = state["hand"].get_editor_property("HandPartMeshes")
            check(store + ": held by the hand", len(parts) == 3 and all(p.is_visible() for p in parts)
                  and bool(carry["items"][n].get("hand")) and all(parts[k].static_mesh == meshes[3 * n + k] for k in range(3)),
                  meshes=[p.static_mesh.get_name() if p.static_mesh else None for p in parts], curl=(carry["items"][n].get("hand") or {}).get("curl"))
            yield from shot(store + "-taken")
            front_of(item).call_method("CloseDoor")
            yield from settle(0.6)
            yield from stand_before(item, u.Vector(*homes[item]))
            yield from press()
            check(store + ": at a shut front E opens it and the thing stays in the hand", held() == n and is_open(item), hit=hit(),
                  held=held(), open=is_open(item), at=loc(thing))
            front_of(item).call_method("OpenDoor")
            yield from settle(0.6)
            yield from stand_before(item, u.Vector(*homes[item]))
            yield from press()
            check(store + ": put back in", held() == -1 and math.dist(loc(thing), homes[item]) < 0.3,
                  at=loc(thing), home=homes[item], hit=hit())
            if store != "pantry":
                yield from shot(store + "-back")
        # a plate out onto the worktop or the floor, then a restart
        plate = STORES["plates"]
        yield from stand_before(plate, actor(plate).get_actor_location())
        yield from press()
        taken = held()
        if taken >= 0 and carry["items"][taken]["id"] in rows:
            plate = carry["items"][taken]["id"]
        check("plate taken again", taken == rows[plate][0], hit=hit(), plate=plate)
        pawn = state["pawn"]
        foot = pawn.get_actor_location()
        state["pc"].set_control_rotation(u.Rotator(roll=0, pitch=-75, yaw=state["pc"].get_control_rotation().yaw + 180))
        yield from settle(0.3)
        yield from press()
        floor_at = loc(actor(plate))
        check("plate out of the cabinet", held() == -1 and math.dist(floor_at, homes[plate]) > 30
              and math.dist(floor_at[:2], [foot.x, foot.y]) < 150, at=floor_at)
        yield from stop()
        yield from play()
        after = {i: loc(actor(i)) for i in rows}
        check("after restart: bread bag and glass still in their stores",
              all(math.dist(after[i], homes[i]) < 0.3 for i in rows if i != plate), after=after)
        check("after restart: plate still out", math.dist(after[plate], floor_at) < 0.3, at=after[plate], want=floor_at)
        yield from stand_before(STORES["pantry"], u.Vector(*picks[rows[STORES["pantry"]][1]["store"]["front"]]))
        if not is_open(STORES["pantry"]):
            yield from press()
        yield from settle(0.4)
        yield from shot("pantry-after-restart")
        yield from stand_before(plate, u.Vector(*picks[rows[plate][1]["store"]["front"]]))
        if not is_open(plate):
            yield from press()
        state["pc"].set_control_rotation(u.MathLibrary.find_look_at_rotation(state["camera"].get_camera_location(),
                                                                          u.Vector(*floor_at)))
        yield from settle(0.3)
        yield from press()
        check("after restart: plate taken again", held() == rows[plate][0], hit=hit())
        yield from stand_before(plate, u.Vector(*homes[plate]))
        yield from press()
        check("after restart: plate back in its cabinet", held() == -1 and math.dist(loc(actor(plate)), homes[plate]) < 0.3,
              at=loc(actor(plate)))
        yield from stop()
        yield from play()
        check("second restart: plate in its cabinet", math.dist(loc(actor(plate)), homes[plate]) < 0.3, at=loc(actor(plate)))
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_STORAGE_TEST " + json.dumps(result, ensure_ascii=False))
        if problems:
            raise RuntimeError("LUNDEN_STORAGE_TEST failed: " + "; ".join(problems))
        u.log("LUNDEN_STORAGE_TEST_OK")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(slots, editor)
