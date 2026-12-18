"""Run L1007's laundry chain with ordinary E presses and restarts (#2891): basket → washer → dryer → fold → wardrobe.

Copy to Content/Python and run run-tests.ps1 [-WithRhi] with filter Editor.Python.Lunden.test_laundry on the composed map.
The test owns a temporary save profile and puts the previous local save files back even on failure.

1. A garment from the basket into the washer (its door opened with E); the panel refuses with the door open and in a
   power cut, then starts; an open door pauses it, a garment into the open running washer is refused, shut it goes on;
   a power cut stops the clock and it goes on with the time left. At 0 only the garment that was inside is clean and wet.
2. Into the dryer; restart PIE while it runs: the programme, its time left and the garments' state are back.
3. Dried; at the wardrobe shelf a dirty garment is refused, the dry one is folded first and then put in; restart: still there.
4. BFL_LundenSave.ResetHome and a new session: every garment dirty in the basket again, both machines idle.
"""

import json
from pathlib import Path
import sys
import time

import unreal as u

project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(project.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

measurements = json.loads((project / "Import/measurements.json").read_text(encoding="utf-8"))
spec = measurements["interaction"]["laundry"]
carry = measurements["interaction"]["carry"]
STORES = {s["id"]: s for s in carry["stores"]}
FLOORS = sorted(p["unreal"][2] if isinstance(p, dict) else p[2] for p in carry["floors"])
WASHER, DRYER = spec["machines"]
SHELF = STORES[spec["wardrobes"][0]]
REST_CM = 5.0  # a released garment rests on the drum's floor or the shelf a few cm above the slot point (measured 3.5 and 4.1 cm)
G = spec["garments"]
T = spec["texts"]
weather = u.EditorAssetLibrary.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
LIBRARY = u.get_default_object(u.load_class(None, "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"))
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("Compose L_Lunden with the laundry before testing it")
capture_enabled = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(420)
CLEAN, WET, FOLDED = 1, 2, 4


def spot(store, k):
    return u.Vector(*STORES[store]["slots"][k]["location"]["unreal"])


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "engine": u.SystemLibrary.get_engine_version(), "checks": []}
    out = project / "Saved" / "Laundry2891"
    out.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    deadline = time.monotonic() + 400
    state = {}

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Laundry test timed out")
        yield

    def seconds(duration):
        game = state["game"]
        end = u.GameplayStatics.get_time_seconds(game) + duration
        while u.GameplayStatics.get_time_seconds(game) < end:
            yield from wait()

    def check(label, ok, **details):
        result["checks"].append({"check": label, "ok": bool(ok), **details})
        if not ok:
            raise RuntimeError(f"{label}: {details}")

    def actor(tag):
        actors = u.GameplayStatics.get_all_actors_with_tag(state["game"], tag)
        if len(actors) != 1:
            raise RuntimeError(f"Expected one actor tagged {tag}, found {len(actors)}")
        return actors[0]

    def lv(name):
        return state["lv"].get_editor_property(name)

    def garment(i):
        return actor("carry:" + G[i]).get_attach_parent_actor()

    def snapshot():
        return {"state": list(lv("State")), "phase": list(lv("Phase")), "left": [round(x, 2) for x in lv("Left")],
                "ids": list(lv("Ids")), "shown": list(lv("Shown")), "refusal": lv("LastRefusal")}

    def power(on):
        u.MaterialLibrary.set_scalar_parameter_value(state["game"], weather, "PowerAvailable", 1 if on else 0)

    def play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hands = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C"]
                found = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:laundry")
                if hands and found and hands[0].get_editor_property("HomeReady") and found[0].get_editor_property("Ready"):
                    break
            yield from wait()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pawn.get_controller(), lv=found[0])
        if capture_enabled:
            u.SystemLibrary.execute_console_command(game, "viewmode lit", state["pc"])
            skies = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
            if skies:
                skies[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 21, "Hour": 14,
                                                "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
                skies[0].call_method("UpdateSky")
        power(True)
        yield from seconds(0.4)

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()

    def stand(target, back=70.0):
        """In front of the target on the +X side (the machines, the basket and the shelf face the room), looking at it."""
        pawn, pc = state["pawn"], state["pc"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        floor = max([f for f in FLOORS if f <= target.z + 1] or [FLOORS[0]])
        offset = state.get("facing", u.Vector(1, 0, 0)) * back
        pawn.set_actor_location(u.Vector(target.x + offset.x, target.y + offset.y, floor + height + 2), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(0.35)
        eye = pc.player_camera_manager.get_camera_location()
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, target))
        yield from seconds(0.25)

    def press(key="E"):
        pc, game = state["pc"], state["game"]
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", pc)
        yield
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", pc)
        yield from seconds(0.35)

    def side(at):
        """Tvätt: the machines face +X, the basket stands against the room's east wall (so it is used from the west)."""
        return u.Vector(-1, 0, 0) if at.x > 130 and at.z < 300 else u.Vector(1, 0, 0)

    def use(at, back=70.0, facing=None):
        state["lv"].set_editor_property("LastRefusal", "", u.PropertyAccessChangeNotifyMode.NEVER)
        state["facing"] = facing or side(at)
        yield from stand(at, back)
        yield from press()
        hit = state["hand"].get_editor_property("HitActor")
        result["lastAim"] = {"target": [at.x, at.y, at.z], "handHit": hit.get_actor_label() if hit else None}

    def held():
        hand = state["hand"]
        return hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None

    def picture(file, at, back=110.0, facing=None, lift=0.0):
        """A view of `at` from `back` cm; `lift` cm raises the eye (gravity off for the shot) to see onto the hat shelf."""
        if not capture_enabled:
            return
        state["facing"] = facing or side(at)
        yield from stand(at, back)
        pawn, pc, move = state["pawn"], state["pc"], state["pawn"].character_movement
        if lift:
            move.set_editor_property("gravity_scale", 0.0, u.PropertyAccessChangeNotifyMode.NEVER)  # (no PostEditChange: it reruns the pawn's construction and trashes the hand's ghost meshes)
            pawn.set_actor_location(pawn.get_actor_location() + u.Vector(0, 0, lift), False, True)
            move.stop_movement_immediately()
            yield from seconds(0.2)
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), at))
            yield from seconds(0.3)
        target = out / (file + ".png")
        target.unlink(missing_ok=True)
        size = viewport_capture.request(state["game"], target, state["pc"])
        while not target.is_file():
            yield from wait()
        result.setdefault("pictures", {})[target.name] = viewport_capture.verify(target, size)
        if lift:
            move.set_editor_property("gravity_scale", 1.0, u.PropertyAccessChangeNotifyMode.NEVER)

    def door(machine):
        return actor("interact:" + machine["door"])

    def toggle(machine):
        yield from use(actor("storage-use:" + machine["door"]).get_actor_location())
        yield from seconds(0.8)

    def panel(machine):
        return u.Vector(*machine["panel"]["pick"]["centre"])

    def near(thing, where, cm=2.0):
        return (thing.get_actor_location() - where).length() < cm

    def into(store, k=0, facing=None):
        yield from use(spot(store, k) + u.Vector(0, 0, 3), 60, facing)

    def facing_of(store):
        """The shelf faces the room: its slot's local +z on the web (the wardrobe's front), Unreal's axes["y"]."""
        return u.Vector(*STORES[store]["slots"][0]["axes"]["y"])

    def uncover(store):
        """E on the sliding wardrobe door that stands in front of the shelf (its partner then stays aside)."""
        at, face = spot(store, 0), facing_of(store)
        for row in measurements["doors"]:
            c = row.get("closedCentre")
            if row.get("kind") == "wardrobe" and c and abs(c["unreal"][0] - at.x) < 40 and abs(c["unreal"][1] - at.y) < 60 \
                    and abs(c["unreal"][2] - at.z) < 150:
                yield from use(u.Vector(*c["unreal"]), 60, face)
                yield from seconds(1.2)
                result["uncovered"] = row["id"]
                return

    try:
        yield from play()
        check("a fresh laundry: three dirty dry garments, both machines idle",
              list(lv("State")) == [0, 0, 0] and list(lv("Phase")) == [0, 0], **snapshot())
        check("every garment lies in the basket", all(near(garment(i), spot("laundryBasket", i), 1.0) for i in range(3)))
        yield from picture("laundry-basket", spot("laundryBasket", 0), 120)
        # 1. into the washer
        yield from use(actor("carry:" + G[0]).get_actor_location())
        g0 = held()
        # The garments lie stacked in the basket; E takes the one the view hits first (the top one), as on the web.
        a = next((i for i in range(3) if garment(i) == g0), -1)
        check("E takes a garment from the basket", a >= 0, hit=result["lastAim"],
              heldActor=(g0.get_actor_label() if g0 else None))
        yield from toggle(WASHER)
        check("E opens the washer's door", door(WASHER).get_editor_property("TargetOpen"), hit=result["lastAim"])
        yield from into(WASHER["store"])
        check("E puts the garment into the open washer", held() is None and near(g0, spot(WASHER["store"], 0), REST_CM), hit=result["lastAim"],
              at=str(g0.get_actor_location()))
        yield from use(panel(WASHER))
        check("start with the door open is refused", lv("Phase")[0] == 0 and lv("LastRefusal") == T["shut"], **snapshot())
        yield from toggle(WASHER)
        check("E shuts the washer", not door(WASHER).get_editor_property("TargetOpen"))
        power(False)
        yield from use(panel(WASHER))
        check("start in a power cut is refused", lv("Phase")[0] == 0 and lv("LastRefusal") == T["power"], **snapshot())
        power(True)
        yield from use(panel(WASHER))
        check("E on the panel starts the wash", lv("Phase")[0] == 1 and abs(lv("Left")[0] - WASHER["seconds"]) < 0.6
              and lv("Ids")[0] == 1 << a, **snapshot())
        yield from seconds(1.2)
        check("it counts down", lv("Left")[0] < WASHER["seconds"] - 0.8 and lv("Shown")[0].startswith(T["run"]["washer"]), **snapshot())
        yield from picture("laundry-washing", panel(WASHER), 90)
        yield from toggle(WASHER)
        paused = lv("Left")[0]
        yield from seconds(0.8)
        check("an open door pauses it", lv("Phase")[0] == 2 and abs(lv("Left")[0] - paused) < 0.05
              and lv("Shown")[0].startswith(T["pause"]), **snapshot())
        yield from use(actor("carry:" + G[1]).get_actor_location())
        g1 = held()
        b = next((i for i in range(3) if garment(i) == g1), -1)
        check("a second garment is taken", b >= 0 and b != a, hit=result["lastAim"])
        yield from into(WASHER["store"], 1)
        check("a garment into the open running washer is refused", held() == g1 and lv("LastRefusal") == T["busy"]["washer"], **snapshot())
        yield from into("laundryBasket", 1)
        check("it goes back into the basket", held() is None and any(near(g1, spot("laundryBasket", k), 2.5) for k in range(3)), at=str(g1.get_actor_location()))
        yield from toggle(WASHER)
        yield from seconds(0.4)
        check("shut, the wash goes on", lv("Phase")[0] == 1 and lv("Left")[0] < paused, **snapshot())
        power(False)
        cut = lv("Left")[0]
        yield from seconds(1.0)
        check("a power cut stops the clock", lv("Phase")[0] == 1 and abs(lv("Left")[0] - cut) < 0.05, **snapshot())
        power(True)
        yield from seconds(0.6)
        check("the power back, it goes on with the time left", lv("Left")[0] < cut - 0.3, **snapshot())
        state["lv"].set_editor_property("Left", [1.0, 0.0], u.PropertyAccessChangeNotifyMode.NEVER)  # (the rest of the 35 s: the countdown is shown above)
        yield from seconds(1.4)
        check("at 0 only the garment inside from the start is clean and wet", lv("Phase")[0] == 3 and lv("State")[a] == CLEAN | WET
              and all(lv("State")[i] == 0 for i in range(3) if i != a) and lv("Shown")[0] == T["done"]["washer"], **snapshot())
        yield from picture("laundry-washed", panel(WASHER), 90)
        # 2. the dryer, and a restart while it runs
        yield from toggle(WASHER)
        yield from use(g0.get_actor_location())
        check("the wet garment is taken out", held() == g0, hit=result["lastAim"])
        yield from use(panel(DRYER))
        check("the empty dryer refuses", lv("LastRefusal") == T["empty"]["dryer"], **snapshot())
        yield from toggle(DRYER)
        yield from into(DRYER["store"])
        check("into the dryer", held() is None and near(g0, spot(DRYER["store"], 0), REST_CM), at=str(g0.get_actor_location()))
        yield from toggle(DRYER)
        yield from use(panel(DRYER))
        check("the dryer starts", lv("Phase")[1] == 1 and lv("Ids")[1] == 1 << a, **snapshot())
        yield from seconds(3.6)  # (past one SAVE_EVERY write)
        before = lv("Left")[1]
        yield from stop()
        yield from play()
        g0 = garment(a)
        check("after a restart the dryer runs on with its time left and the garment is wet in it",
              lv("Phase")[1] == 1 and abs(lv("Left")[1] - before) < 4.0 and lv("State")[a] == CLEAN | WET
              and lv("Phase")[0] == 3 and near(g0, spot(DRYER["store"], 0), REST_CM), before=before, **snapshot())
        state["lv"].set_editor_property("Left", [0.0, 1.0], u.PropertyAccessChangeNotifyMode.NEVER)
        yield from seconds(1.4)
        check("dried", lv("Phase")[1] == 3 and lv("State")[a] == CLEAN and lv("Shown")[1] == T["done"]["dryer"], **snapshot())
        # 3. fold and the wardrobe shelf
        yield from toggle(DRYER)
        yield from use(g0.get_actor_location())
        check("the dry garment is taken out", held() == g0, hit=result["lastAim"])
        face = facing_of(SHELF["id"])
        yield from uncover(SHELF["id"])
        yield from into(SHELF["id"], 0, face)
        check("at the shelf E folds it first", held() == g0 and lv("State")[a] == CLEAN | FOLDED, hit=result["lastAim"], **snapshot())
        yield from into(SHELF["id"], 0, face)
        check("then E puts it on the shelf", held() is None and near(g0, spot(SHELF["id"], 0), REST_CM), hit=result["lastAim"],
              at=str(g0.get_actor_location()))
        yield from picture("laundry-shelf", spot(SHELF["id"], 0), 80, face, 65.0)
        # #3152: the basket is a stack. Aim at the highest remaining grab box, not a garment's root
        # under the pile. Refresh the trace after moving downstairs, before sending E (#3141).
        dirty = [i for i in range(len(G)) if i != a and lv("State")[i] == 0]
        check("both other garments are dirty", len(dirty) == 2, **snapshot())
        boxes = [actor("carry:" + G[i]) for i in dirty]
        target = max((box.get_actor_location() for box in boxes), key=lambda point: point.z)
        state["facing"] = side(target)
        yield from stand(target)
        hand = state["hand"]
        hand.call_method("Look")
        hit = hand.get_editor_property("HitActor")
        result["dirtyTake"] = {"aim": {"target": list(target.to_tuple()), "handHit": hit.get_actor_label() if hit else None},
                               "pawn": str(state["pawn"].get_actor_location()),
                               "eye": str(state["pc"].player_camera_manager.get_camera_location())}
        check("the view is on a dirty garment in the basket", hit in boxes, **result["dirtyTake"])
        b = dirty[boxes.index(hit)]
        g1 = garment(b)
        yield from press()
        taken = held()
        result["dirtyTake"]["held"] = taken.get_actor_label() if taken else None
        check("E takes the targeted dirty garment downstairs", taken == g1, **result["dirtyTake"])
        yield from into(SHELF["id"], 1, face)
        check("a dirty garment is refused at the shelf", lv("LastRefusal") == T["washGarment"] and held() == g1
              and lv("State")[b] == 0, hit=result["lastAim"], **snapshot())
        yield from stop()
        yield from play()
        check("after a restart the folded garment is on the shelf, the other still dirty",
              lv("State")[a] == CLEAN | FOLDED and near(garment(a), spot(SHELF["id"], 0), REST_CM) and lv("State")[b] == 0, **snapshot())
        yield from stop()
        # 4. Återställ hemmet
        result["resetOk"] = LIBRARY.call_method("ResetHome", (editor.get_editor_world(),))
        yield from play()
        check("after Återställ hemmet everything starts over", list(lv("State")) == [0, 0, 0] and list(lv("Phase")) == [0, 0]
              and all(near(garment(i), spot("laundryBasket", i), 1.0) for i in range(3)), **snapshot())
        u.log("LUNDEN_LAUNDRY_PIE_OK")
    finally:
        try:
            if editor.get_game_world():
                yield from stop()
        finally:
            original.restore()
            (out / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
