"""#2615, #2814: take things out of and put them into the kitchen's storage with real E presses, and restart.

The pantry (bread bag), the plates' wall cabinet (the top plate) and the glass cabinet (a drinking glass) hold what the
web's src/stores.js stocks there (interaction.carry items with a `store`). For each store: open its front with E, take
the thing with E, shut the front and check that E at the slot opens the front and keeps the thing in the hand (as on the
web, where a shut store's slot is no target), then put it back with E on its slot. Then a plate goes out onto the worktop or floor, the world restarts, and the bread bag and the
glass are still in their stores and the plate still out; the plate goes back in and stays after another restart. #2619:
each thing taken out is held by the arm and hand.
#2814: E opens the fridge, the cheese goes to another free slot on the top shelf; E opens the crisper drawer and the
cucumber goes into it (another store), the drawer is shut with E and the cucumber rides with it. E opens the freezer, the
peas come out, E at the shut freezer opens it again and keeps them in the hand, and they go to another free slot in the top
basket. E opens the utensil drawer and the butter knife rides out with it; the kitchen knife goes into the pantry (another
cupboard). After a restart all of them are where they were put (the cucumber in the shut drawer); the crisper drawer
opened again still carries the cucumber, which goes back to its own fridge slot and stays there after a second restart.
#2849: E on the open fridge door while the crisper drawer is out leaves it open and the use prompt says the web's "Skjut in
lådorna först"; with the drawer shut, E shuts the door. The same for the freezer door and its top drawer.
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
ROWS = {row["id"]: row for row in M["interaction"]["storage"]}
BLOCKED = "Skjut in lådorna först"  # src/fridge.js Fridge.blockedText (#2849)
STORES = {"pantry": "furn_life_pantry_0", "plates": "furn_life_plates_2", "glasses": "furn_life_glasses_1"}
rows = {i["id"]: (n, i) for n, i in enumerate(carry["items"]) if i.get("store")}
SLOTS = {}  # (store id, slot) -> flat index of the hand's Store* arrays (hand_stores.slots_of)
FRONT = {}
for _store in carry.get("stores", []):
    FRONT[_store["id"]] = _store["front"]
    for _k, _slot in enumerate(_store["slots"]):
        SLOTS[(_store["id"], _k)] = (len(SLOTS), _slot)
u.AutomationScheduler.set_latent_command_timeout(900)


@u.AutomationScheduler.add_latent_command
def run():
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": []}
    problems = []
    slots = save_isolation.isolate()
    deadline = time.monotonic() + 820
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
        cam = state["camera"]
        at, turn = cam.get_camera_location(), cam.get_camera_rotation()
        result.setdefault("shots", {})[name] = {"location": [round(at.x, 1), round(at.y, 1), round(at.z, 1)],
                                                "pitch": round(turn.pitch, 2), "yaw": round(turn.yaw, 2)}  # (web comparison views)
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
        # #2814: the fridge, its crisper drawer, the freezer and the utensil drawer
        hand = state["hand"]

        def slot_now(store, k):
            """Where slot k of the store is now: a riding slot follows its front (the hand's own frame)."""
            flat, row = SLOTS[(store, k)]
            if not row["rides"]:
                return u.Vector(*row["location"]["unreal"])
            front = actor("interact:" + FRONT[store])
            return u.MathLibrary.transform_location(front.get_actor_transform(), hand.get_editor_property("StoreLocal")[flat])

        def slot_start(store, k):
            return list(SLOTS[(store, k)][1]["location"]["unreal"])

        def near(a, b, tolerance=0.5):
            return math.dist(a, b) < tolerance

        def stand_at(front_id, inside, target, out=85, square=False):
            """Stand `out` cm in front of a front (a drawer: the way it slides out; else from a point inside it outwards)
            and look at `target`. `square`: a door stands straight in front of `inside` along the front's thin axis, as a
            player would (seen at a slant the opened door can be in the way)."""
            pick, row = picks[front_id], ROWS[front_id]
            base = pick
            if row["mode"] == "drawer":
                dx, dy = (row["open"]["unreal"][k] - row["closed"]["unreal"][k] for k in (0, 1))
            else:
                dx, dy = pick[0] - inside[0], pick[1] - inside[1]
                box = row["pick"]
                if square and list(box["rotation"]) == [0, 0, 0, 1]:
                    thin = 0 if box["halfCm"][0] < box["halfCm"][1] else 1
                    depth = (dx, dy)[thin]
                    dx, dy = (math.copysign(1.0, depth), 0.0) if thin == 0 else (0.0, math.copysign(1.0, depth))
                    base = [inside[0] + dx * abs(depth), inside[1] + dy * abs(depth)]
            d = math.hypot(dx, dy) or 1.0
            pawn, pc = state["pawn"], state["pc"]
            half = pawn.capsule_component.get_scaled_capsule_half_height()
            pawn.set_actor_location(u.Vector(base[0] + out * dx / d, base[1] + out * dy / d, 1.4 + half + 4), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from settle(0.4)
            look(target)
            yield from settle(0.3)

        def look(target):
            state["pc"].set_control_rotation(u.MathLibrary.find_look_at_rotation(state["camera"].get_camera_location(), target))

        def prompt():
            ui = next((x for x in state["pc"].get_components_by_class(u.ActorComponent)
                       if x.get_class().get_name() == "BPC_LundenUI_C"), None)
            hud = ui.get_editor_property("Hud") if ui else None
            return str(hud.get_editor_property("UsePromptLabel").get_content().get_text()) if hud else None

        def press_door(front_id, inside):
            """E on an open door's use box (it swings with the door); returns the use prompt seen before the press."""
            yield from stand_at(front_id, inside, actor("storage-use:" + front_id).get_actor_location())
            yield from settle(0.3)
            seen = prompt()
            yield from press()
            yield from settle(0.4)
            return seen

        def front_open(front_id):
            return bool(actor("interact:" + front_id).get_editor_property("TargetOpen"))

        def use_front(front_id, want_open, inside):
            """E at the front's use box (it moves with the front) until it is in the wanted state."""
            if front_open(front_id) == want_open:
                return
            yield from stand_at(front_id, inside, actor("storage-use:" + front_id).get_actor_location())
            yield from press()
            yield from settle(0.4)

        def take(item, out=85):
            thing = actor(item)
            front = rows[item][1]["store"]["front"]
            yield from stand_at(front, homes[item], thing.get_actor_location(), out)
            yield from press()
            return held() == rows[item][0]

        def put(store, k, out=85):
            target = slot_now(store, k)
            yield from stand_at(FRONT[store], [target.x, target.y, target.z], target, out, square=True)
            yield from press()
            return held() == -1

        fridge, crisper, freezer, cutlery, pantry = (FRONT[s] for s in ("fridge", "fridgeDrawer", "freezer", "utensils", "pantry"))
        cheese, cucumber, peas = "furn_life_fridge_0", "furn_life_fridge_1", "furn_life_freezer_3"
        knife, butter_knife = "furn_life_utensils_0", "furn_life_utensils_1"
        check("fridge, freezer, cold drawers and utensil drawer exported",
              all(i in rows for i in (cheese, cucumber, peas, knife, butter_knife)) and all(f in picks for f in (fridge, crisper, freezer, cutlery)),
              stores=sorted(FRONT))
        check("fridge and freezer doors name their drawers and the web's refusal (#2849)",
              crisper in ROWS[fridge].get("blockedBy", []) and FRONT["freezerDrawer1"] in ROWS[freezer].get("blockedBy", [])
              and ROWS[fridge].get("blockedText") == BLOCKED == ROWS[freezer].get("blockedText"),
              fridge=ROWS[fridge].get("blockedBy"), freezer=ROWS[freezer].get("blockedBy"))
        moved = {}
        # the fridge: E opens it, the cheese goes to another free slot (the top shelf's middle)
        inside = slot_start("fridge", 0)
        yield from stand_at(fridge, inside, u.Vector(*picks[fridge]))
        yield from press()
        check("fridge: E opens the door", front_open(fridge), hit=hit())
        yield from settle(0.4)
        yield from shot("fridge-open")
        check("fridge: cheese taken out", (yield from take(cheese)), hit=hit(), held=held())
        check("fridge: cheese into another free slot", (yield from put("fridge", 4)) and near(loc(actor(cheese)), slot_start("fridge", 4)),
              at=loc(actor(cheese)), want=slot_start("fridge", 4), hit=hit())
        moved[cheese] = slot_start("fridge", 4)
        yield from shot("fridge-cheese-moved")
        # the crisper drawer (another store): E opens it, the cucumber goes in, E shuts it and the cucumber rides along
        check("crisper: cucumber taken out", (yield from take(cucumber)), hit=hit(), held=held())
        yield from use_front(crisper, True, slot_start("fridgeDrawer", 0))
        check("crisper: E opens the drawer", front_open(crisper), hit=hit())
        yield from settle(0.4)
        check("crisper: cucumber into the drawer", (yield from put("fridgeDrawer", 0, 70)) and near(loc(actor(cucumber)), [round(v, 1) for v in (lambda p: (p.x, p.y, p.z))(slot_now("fridgeDrawer", 0))]),
              at=loc(actor(cucumber)), hit=hit())
        out_at = loc(actor(cucumber))
        yield from shot("crisper-cucumber")
        # #2849: the fridge door does not shut over the drawer that is out (src/fridge.js Fridge.blocked)
        seen = yield from press_door(fridge, slot_start("fridge", 0))
        check("fridge: E does not shut the door while the crisper drawer is out, the prompt says why",
              front_open(fridge) and front_open(crisper) and seen == BLOCKED, prompt=seen, hit=hit())
        yield from shot("fridge-refused")
        yield from use_front(crisper, False, slot_start("fridgeDrawer", 0))
        yield from settle(0.4)
        check("crisper: E shuts the drawer and the cucumber rides in with it",
              not front_open(crisper) and near(loc(actor(cucumber)), slot_start("fridgeDrawer", 0)) and math.dist(out_at, slot_start("fridgeDrawer", 0)) > 20,
              at=loc(actor(cucumber)), open_at=out_at, hit=hit())
        moved[cucumber] = slot_start("fridgeDrawer", 0)
        seen = yield from press_door(fridge, slot_start("fridge", 0))
        check("fridge: with the drawer in, E shuts the door", not front_open(fridge) and seen != BLOCKED, prompt=seen, hit=hit())
        actor("interact:" + fridge).call_method("CloseDoor")
        # the freezer: E opens it, the peas come out, E at the shut freezer opens it and keeps them, another free slot
        yield from stand_at(freezer, slot_start("freezer", 3), u.Vector(*picks[freezer]))
        yield from press()
        check("freezer: E opens the door", front_open(freezer), hit=hit())
        yield from settle(0.4)
        yield from shot("freezer-open")
        check("freezer: peas taken out", (yield from take(peas)), hit=hit(), held=held())
        actor("interact:" + freezer).call_method("CloseDoor")
        yield from settle(0.8)
        yield from stand_at(freezer, slot_start("freezer", 0), u.Vector(*slot_start("freezer", 0)))
        yield from press()
        check("freezer: at the shut door E opens it and the peas stay in the hand", front_open(freezer) and held() == rows[peas][0],
              hit=hit(), held=held())
        yield from settle(0.8)
        check("freezer: peas into another free slot", (yield from put("freezer", 0)) and near(loc(actor(peas)), slot_start("freezer", 0)),
              at=loc(actor(peas)), want=slot_start("freezer", 0), hit=hit())
        moved[peas] = slot_start("freezer", 0)
        yield from shot("freezer-peas-moved")
        # #2849: the same for the freezer door and its top drawer
        ice = FRONT["freezerDrawer1"]
        yield from use_front(ice, True, slot_start("freezerDrawer1", 0))
        check("freezer drawer: E pulls it out", front_open(ice), hit=hit())
        seen = yield from press_door(freezer, slot_start("freezer", 3))
        check("freezer: E does not shut the door while a drawer is out, the prompt says why",
              front_open(freezer) and front_open(ice) and seen == BLOCKED, prompt=seen, hit=hit())
        yield from shot("freezer-refused")
        yield from use_front(ice, False, slot_start("freezerDrawer1", 0))
        seen = yield from press_door(freezer, slot_start("freezer", 3))
        check("freezer: with the drawer in, E shuts the door", not front_open(ice) and not front_open(freezer) and seen != BLOCKED,
              prompt=seen, hit=hit())
        actor("interact:" + freezer).call_method("CloseDoor")
        # the utensil drawer: E opens it and the butter knife rides out; the kitchen knife goes into the pantry
        before = loc(actor(butter_knife))
        yield from use_front(cutlery, True, slot_start("utensils", 1))
        check("utensil drawer: E opens it and the butter knife rides out", front_open(cutlery) and math.dist(loc(actor(butter_knife)), before) > 10,
              at=loc(actor(butter_knife)), before=before, hit=hit())
        yield from shot("utensils-open")
        check("utensil drawer: kitchen knife taken out", (yield from take(knife, 70)), hit=hit(), held=held())
        yield from use_front(pantry, True, slot_start("pantry", 2))
        check("pantry: kitchen knife into the pantry (another cupboard)",
              (yield from put("pantry", 2)) and near(loc(actor(knife)), slot_start("pantry", 2)), at=loc(actor(knife)), hit=hit())
        moved[knife] = slot_start("pantry", 2)
        yield from shot("pantry-knife")
        yield from use_front(cutlery, False, slot_start("utensils", 1))
        check("utensil drawer: shut, the butter knife is home again", not front_open(cutlery) and near(loc(actor(butter_knife)), before),
              at=loc(actor(butter_knife)), hit=hit())
        result["moved"] = moved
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
        check("after restart: the other stored things still in their stores",
              all(math.dist(after[i], homes.get(i) or loc(actor(i))) < 0.3 for i in rows if i != plate and i not in moved), after=after)
        check("after restart: cheese, cucumber, peas and knife where they were put",
              all(near(after[i], moved[i]) for i in moved), after={i: after[i] for i in moved}, want=moved)
        hand = state["hand"]
        actor("interact:" + fridge).call_method("OpenDoor")
        yield from settle(0.9)
        yield from use_front(crisper, True, slot_start("fridgeDrawer", 0))
        yield from settle(0.4)
        check("after restart: the opened crisper drawer carries the cucumber",
              front_open(crisper) and math.dist(loc(actor(cucumber)), moved[cucumber]) > 20, at=loc(actor(cucumber)), hit=hit())
        yield from shot("crisper-after-restart")
        check("after restart: cucumber taken from the drawer", (yield from take(cucumber, 70)), hit=hit(), held=held())
        check("after restart: cucumber back on its own fridge slot", (yield from put("fridge", 1)) and near(loc(actor(cucumber)), homes[cucumber]),
              at=loc(actor(cucumber)), want=homes[cucumber], hit=hit())
        yield from use_front(crisper, False, slot_start("fridgeDrawer", 0))
        actor("interact:" + fridge).call_method("CloseDoor")
        yield from settle(0.9)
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
        check("second restart: cucumber on its own fridge slot", near(loc(actor(cucumber)), homes[cucumber]), at=loc(actor(cucumber)))
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_STORAGE_TEST " + json.dumps(result, ensure_ascii=False))
        if problems:
            raise RuntimeError("LUNDEN_STORAGE_TEST failed: " + "; ".join(problems))
        u.log("LUNDEN_STORAGE_TEST_OK")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(slots, editor)
