"""The hall's jacket and shoes with ordinary E presses and a restart (#2899, src/hallcare.js).

Copy to Content/Python and run run-tests.ps1 [-WithRhi] with filter Editor.Python.Lunden.test_hallcare on the composed map.
The test owns a temporary save profile and puts the previous local save files back even on failure.

1. A fresh profile: the jacket and the shoes are hidden on the hall floor and take no trace (the task is not known yet).
2. Reading the task list (BPC_LundenTasks.Read, the note or Meny → Vardagsuppdrag) makes tidyHall known: both show.
   Today's set is fixed to include it (Choose, as test_bedcare).
3. E takes the jacket and E puts it on the hat shelf's hook: it hangs upright and tidyHall.hallJacket is registered.
4. E takes the shoes and E puts them on the shoe rack: tidyHall.hallShoes, the task is done, the record says the hall is tidy.
5. Restart: both are where they were put, the jacket still hangs, the task is still done.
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
spec = measurements["interaction"]["hallCare"]
carry = measurements["interaction"]["carry"]
STORES = {s["id"]: s for s in carry["stores"]}
FLOORS = sorted(p["unreal"][2] if isinstance(p, dict) else p[2] for p in carry["floors"])
PICK = ["tidyHall", "makeBed", "washDish"]
REST_CM = 6.0
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("Compose L_Lunden before testing the hall")
capture_enabled = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(300)


def spot(store, k=0):
    return u.Vector(*STORES[store]["slots"][k]["location"]["unreal"])


def component(actor, name):
    return next((x for x in actor.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == name), None)


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "engine": u.SystemLibrary.get_engine_version(), "checks": []}
    out = project / "Saved" / "HallCare2899"
    out.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    deadline = time.monotonic() + 280
    state = {}

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Hall test timed out")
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

    def box(item):
        actors = u.GameplayStatics.get_all_actors_with_tag(state["game"], "carry:" + item)
        if len(actors) != 1:
            raise RuntimeError(f"Expected one grab box for {item}, found {len(actors)}")
        return actors[0]

    def thing(item):
        return box(item).get_attach_parent_actor()

    def hv(name):
        return state["hand"].get_editor_property(name)

    def record():
        saved = state["tasks"].call_method("LoadTasks")
        return {"goals": [str(x) for x in saved.get_editor_property("Goals")], "done": [str(x) for x in saved.get_editor_property("Done")],
                "shown": [str(x) for x in saved.get_editor_property("Shown")], "selected": [str(x) for x in saved.get_editor_property("Selected")],
                "hallTidy": saved.get_editor_property("HallTidy")}

    def play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hand = component(pawn, "BPC_LundenHand_C")
                if hand and hand.get_editor_property("HomeReady") and hand.get_editor_property("HallReady"):
                    break
            yield from wait()
        pc = pawn.get_controller()
        state.update(game=game, pawn=pawn, hand=hand, pc=pc, tasks=component(pc, "BPC_LundenTasks_C"))
        if capture_enabled:
            u.SystemLibrary.execute_console_command(game, "viewmode lit", pc)
            skies = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
            if skies:
                skies[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 21, "Hour": 14,
                                                "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
                skies[0].call_method("UpdateSky")
        yield from seconds(0.6)

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()

    def stand(target, facing, back):
        pawn, pc = state["pawn"], state["pc"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        floor = max([f for f in FLOORS if f <= target.z + 1] or [FLOORS[0]])
        pawn.set_actor_location(u.Vector(target.x + facing.x * back, target.y + facing.y * back, floor + height + 2), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(0.35)
        eye = pc.player_camera_manager.get_camera_location()
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, target))
        yield from seconds(0.25)

    def press():
        pc, game = state["pc"], state["game"]
        u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
        yield
        u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
        yield from seconds(0.35)

    def held():
        return hv("HeldActor") if hv("Held") >= 0 else None

    FACINGS = [u.Vector(1, 0, 0), u.Vector(-1, 0, 0), u.Vector(0, 1, 0), u.Vector(0, -1, 0),
               u.Vector(0.7, 0.7, 0), u.Vector(-0.7, 0.7, 0), u.Vector(0.7, -0.7, 0), u.Vector(-0.7, -0.7, 0)]

    def take(item, back=75.0):
        """E at the thing from the first side where the view reaches it (the hall is narrow)."""
        for facing in FACINGS:
            yield from stand(thing(item).get_actor_location(), facing, back)
            yield from press()
            if held() == thing(item):
                result.setdefault("took", {})[item] = [facing.x, facing.y]
                return
        check(f"E takes {item}", False)

    def put(store, back=65.0, lift=3.0):
        for facing in FACINGS:
            yield from stand(spot(store) + u.Vector(0, 0, lift), facing, back)
            yield from press()
            if held() is None:
                result.setdefault("put", {})[store] = [facing.x, facing.y]
                return
        check(f"E puts the held thing into {store}", False)

    def picture(file, at, facing, back=150.0, lift=0.0):
        if not capture_enabled:
            return
        yield from stand(at, facing, back)
        pawn, pc, move = state["pawn"], state["pc"], state["pawn"].character_movement
        if lift:
            move.set_editor_property("gravity_scale", 0.0, u.PropertyAccessChangeNotifyMode.NEVER)
            pawn.set_actor_location(pawn.get_actor_location() + u.Vector(0, 0, lift), False, True)
            move.stop_movement_immediately()
            yield from seconds(0.2)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), at))
        yield from seconds(0.4)
        target = out / (file + ".png")
        target.unlink(missing_ok=True)
        size = viewport_capture.request(state["game"], target, state["pc"])
        while not target.is_file():
            yield from wait()
        result.setdefault("pictures", {})[target.name] = viewport_capture.verify(target, size)
        if lift:
            move.set_editor_property("gravity_scale", 1.0, u.PropertyAccessChangeNotifyMode.NEVER)

    jacket, shoes = spec["jacket"], spec["shoes"]
    try:
        yield from play()
        # 1. hidden until the task is known
        floor_j, floor_s = thing(jacket).get_actor_location(), thing(shoes).get_actor_location()
        check("before the task is known the jacket and the shoes are hidden and take no trace",
              thing(jacket).get_editor_property("hidden")
              and thing(shoes).get_editor_property("hidden") and not box(jacket).get_actor_enable_collision()
              and not box(shoes).get_actor_enable_collision() and not hv("HallArmed"), rec=record())
        check("they lie on the hall floor slots", (floor_j - spot("hallFloorjacket")).length() < REST_CM
              and (floor_s - spot("hallFloorshoes")).length() < REST_CM, jacket=str(floor_j), shoes=str(floor_s))
        # 2. reading the list
        added = state["tasks"].call_method("Read")
        check("today's set fixed with the hall task", state["tasks"].call_method("Choose", (PICK,)), added=added, rec=record())
        yield from seconds(0.6)
        check("reading the list lays them out", hv("HallArmed") and not thing(jacket).get_editor_property("hidden")
              and not thing(shoes).get_editor_property("hidden") and box(jacket).get_actor_enable_collision(), rec=record())
        yield from picture("hall-floor", (floor_j + floor_s) * 0.5, u.Vector(0, -1, 0), 170.0, 40.0)
        # 3. the jacket onto the hook
        yield from take(jacket)
        yield from put("hallCoatRack", 60.0, 0.0)
        rec = record()
        check("E hangs the jacket on the hat shelf's hook, upright", held() is None
              and (thing(jacket).get_actor_location() - spot("hallCoatRack")).length() < REST_CM and hv("HallHung")
              and "tidyHall.hallJacket" in rec["goals"], at=str(thing(jacket).get_actor_location()), rec=rec)
        # 4. the shoes onto the rack
        yield from take(shoes)
        yield from put("hallShoeRack")
        yield from seconds(0.5)
        rec = record()
        check("E puts the shoes on the shoe rack; the hall task is done and the hall is tidy", held() is None
              and (thing(shoes).get_actor_location() - spot("hallShoeRack")).length() < REST_CM
              and "tidyHall.hallShoes" in rec["goals"] and "tidyHall" in rec["done"] and rec["hallTidy"],
              at=str(thing(shoes).get_actor_location()), rec=rec)
        yield from picture("hall-tidy", spot("hallCoatRack") * 0.5 + spot("hallShoeRack") * 0.5,
                           u.Vector(*STORES["hallShoeRack"]["slots"][0]["axes"]["y"]), 170.0, 30.0)
        # 5. restart
        yield from stop()
        yield from play()
        yield from seconds(0.6)
        rec = record()
        check("after a restart both are where they were put, the jacket hangs and the task stays done",
              (thing(jacket).get_actor_location() - spot("hallCoatRack")).length() < REST_CM
              and (thing(shoes).get_actor_location() - spot("hallShoeRack")).length() < REST_CM and hv("HallHung")
              and not thing(jacket).get_editor_property("hidden") and "tidyHall" in rec["done"] and rec["hallTidy"],
              jacket=str(thing(jacket).get_actor_location()), rec=rec)
        u.log("LUNDEN_HALLCARE_PIE_OK")
    finally:
        try:
            if editor.get_game_world():
                yield from stop()
        finally:
            original.restore()
            (out / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
