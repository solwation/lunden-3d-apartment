"""#2916: make and eat a sandwich with the normal E and click, in PIE on L_Lunden.

1. A profile with a coffee value; today's set includes makeSandwich.
2. The bread bag taken with E from the open pantry; a click at the cutting board lays a slice of bread on it.
3. The butter knife (E, the utensil drawer): a click at the butter in the fridge door takes a dab (the knife dirty), a
   click at the slice spreads it (makeSandwich.prep).
4. The cheese slicer at the cheese and the kitchen knife at the cucumber (twice): slices onto the bread, the tools dirty.
4b. #3156: the knife put down (E on the worktop); the hob's egg in the hand: raw, a click at the sandwich is refused
   ("Stek ägget först"); fried, it goes onto the bread and leaves the hand (the hob's egg eaten up, parked).
5. The empty hand: a click on the sandwich takes it, four clicks eat it: crumbs at the feet, makeSandwich.eat.
6. Restart: what is left of the bread, butter, cheese and cucumber, the dirty tools and both goals kept; no sandwich.
Writes Saved/Sandwich2916/result.json (+ PNGs with a GPU); logs LUNDEN_SANDWICH_TEST_OK.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
sys.path.insert(0, str(TOOLS / "python"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

MEASURE = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]
CONTRACT = json.loads((TOOLS / "sandwich-contract.json").read_text(encoding="utf-8"))
ITEMS = MEASURE["carry"]["items"]
UWS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "Sandwich2916"
MAP = "/Game/Lunden/Maps/L_Lunden"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
TASKS = "/Game/Lunden/Tasks/BPC_LundenTasks.BPC_LundenTasks_C"
SAVE_LIBRARY = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
COFFEE_WATER = "l1007.coffee.Water"
PICK = ["makeSandwich", "washDish", "makeBed"]
FLOOR = 1.4  # cm: L1007's ground floor (test_coffee.py)
KEY = "l1007.sandwich."


def stat_counters(world):
    """#2876: the local player's statistics counters (BPC_LundenStats on the controller, its slot's Counters)."""
    pc = u.GameplayStatics.get_player_controller(world, 0)
    stats = next((x for x in pc.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenStats_C"), None)
    return {str(k): int(v) for k, v in stats.call_method("LoadStats").get_editor_property("Counters").items()} if stats else {}


def by_type(kind):
    if kind == "board":
        return next(i for i in ITEMS if i["id"].startswith("furn_life_boardRack_"))
    return next(i for i in ITEMS if (i.get("store") or {}).get("type") == kind)


IDS = {role: by_type(kind)["id"] for role, kind in CONTRACT["types"].items()}
FRONTS = {role: (by_type(kind).get("store") or {}).get("front") for role, kind in CONTRACT["types"].items()}


def worktop(role):
    """The two counters immediately north and south of the hob, in FindSpot's export order."""
    hx, hy, hz = MEASURE["hob"]["pan"]["onHob"]["location"]
    for index, surface in enumerate(MEASURE["carry"]["surfaces"]):
        x0, y0, z = surface["min"]["unreal"]
        x1, y1, _ = surface["max"]["unreal"]
        if not (x0 < hx < x1 and abs(z - hz) < 2):
            continue
        if role == "board" and y1 < hy:
            # Free space between sink and hob (LIFE.dev). Leave 40 cm to the hob end.
            return index, u.Vector((x0 + x1) / 2, y1 - 40, z)
        if role != "board" and y0 > hy:
            # Separate the three tools along and across the counter, clear of the board.
            fx, fy = {"butterKnife": (.7, .25), "slicer": (.3, .5), "knife": (.7, .75)}[role]
            return index, u.Vector(x0 + fx * (x1 - x0), y0 + fy * (y1 - y0), z)
    raise RuntimeError(f"No exported kitchen worktop for {role}")


def one(world, tag):
    found = u.GameplayStatics.get_all_actors_with_tag(world, tag)
    if len(found) != 1:
        raise RuntimeError(f"Expected a single {tag}: {len(found)}")
    return found[0]


def need(condition, label):
    if not condition:
        raise RuntimeError(label)


def until(get, deadline, label):
    while time.monotonic() < deadline:
        outcome = get()
        if outcome:
            return outcome
        yield
    raise RuntimeError(label)


def seconds(world, duration):
    end = u.GameplayStatics.get_time_seconds(world) + duration
    yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= end, time.monotonic() + 60, "PIE clock stalled")


u.AutomationScheduler.set_latent_command_timeout(600)


@u.AutomationScheduler.add_latent_command
def run():
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    need(source_world, "Compose L_Lunden first")
    hand_cls, tasks_cls = u.load_class(None, HAND), u.load_class(None, TASKS)
    need(hand_cls and tasks_cls, "Build the hand and the tasks first")
    library = u.get_default_object(u.load_class(None, SAVE_LIBRARY))
    OUT.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    checked = []
    report = {"engine": u.SystemLibrary.get_engine_version(), "ids": IDS, "checks": checked}
    st = {}

    def check(label, condition, **more):
        need(condition, f"{label} {more}")
        checked.append(label)

    def play():
        LEVELS.editor_request_begin_play()
        deadline = time.monotonic() + 90
        world = yield from until(UWS.get_game_world, deadline, "No PIE world")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), deadline, "No production pawn")
        hand = pawn.get_component_by_class(hand_cls)
        need(hand, "The production character is missing the hand")
        sw = yield from until(lambda: (u.GameplayStatics.get_all_actors_with_tag(world, "lunden:sandwich") or [None])[0],
                              deadline, "No sandwich actor (compose L_Lunden with Level_l1007_sandwich)")
        yield from until(lambda: hand.get_editor_property("HomeReady") and sw.get_editor_property("Loaded"),
                         deadline, "The hand or the sandwich did not initialize")
        pc = pawn.get_controller()
        if RHI:
            u.SystemLibrary.execute_console_command(world, "viewmode lit", pc)
            skies = u.GameplayStatics.get_all_actors_with_tag(world, "lunden:sky")
            if skies:
                skies[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 21, "Hour": 14,
                                                "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
                skies[0].call_method("UpdateSky")
        st.update(world=world, pawn=pawn, hand=hand, pc=pc, sw=sw, tasks=pc.get_component_by_class(tasks_cls))
        yield from seconds(world, .3)

    def sw(name):
        return st["sw"].get_editor_property(name)

    def profile_call(method, *args):
        return library.call_method(method, (*args, UWS.get_game_world() or source_world))

    def saved_values():
        saved = u.GameplayStatics.load_game_from_slot(profile_call("SlotName"), 0)
        need(saved, "The profile slot was not written")
        return dict(saved.get_editor_property("KitchenValues"))

    def goals():
        return [str(x) for x in st["tasks"].call_method("LoadTasks").get_editor_property("Goals")]

    def press(key="E"):
        world, pc = st["world"], st["pc"]
        u.SystemLibrary.execute_console_command(world, f"Input.+key {key} 1", pc)
        yield
        u.SystemLibrary.execute_console_command(world, f"Input.-key {key}", pc)
        yield from seconds(world, .35)

    def look(pos, point):
        world, pawn, pc = st["world"], st["pawn"], st["pc"]
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(pos[0], pos[1], FLOOR + half + 2), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(world, .3)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), point))
        yield from seconds(world, .25)

    def aim(target, accepts, label):
        hand = st["hand"]
        for out in (70, 55, 90, 110):
            for front in (u.Vector(0, -1, 0), u.Vector(-1, 0, 0), u.Vector(1, 0, 0), u.Vector(0, 1, 0),
                          u.Vector(-.7, -.7, 0), u.Vector(.7, -.7, 0), u.Vector(-.7, .7, 0), u.Vector(.7, .7, 0)):
                spot = target + front * out
                yield from look((spot.x, spot.y), target)
                hand.call_method("Look")
                if accepts(hand.get_editor_property("HitActor")):
                    st["last"] = ((spot.x, spot.y), target)
                    return
        hit = hand.get_editor_property("HitActor")
        raise RuntimeError(f"Could not aim at {label} {target} (last hit {hit.get_actor_label() if hit else None})")

    def held():
        hand = st["hand"]
        return hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None

    def grab(role):
        return one(st["world"], "carry:" + IDS[role])

    def is_(hit, role):
        return bool(hit) and (hit.actor_has_tag(IDS[role]) or (hit.get_attach_parent_actor() is not None
                                                               and hit.get_attach_parent_actor().actor_has_tag(IDS[role])))

    def open_front(role):
        front = FRONTS[role]
        if not front:
            return
        door = one(st["world"], "interact:" + front)
        if door.get_editor_property("TargetOpen"):
            return
        use = one(st["world"], "storage-use:" + front)
        yield from aim(use.get_actor_location(), lambda h: h == use or (h and h.get_attach_parent_actor() == door) or h == door,
                       "the front of " + role)
        yield from press()
        yield from seconds(st["world"], .9)
        check(f"E opens the front of {role}", door.get_editor_property("TargetOpen"))

    def take(role):
        yield from open_front(role)
        box = grab(role)
        yield from aim(box.get_actor_location(), lambda h: h == box, role)
        yield from press()
        check(f"normal E takes {role}", held() == box.get_attach_parent_actor(), held=str(held()))

    def put_down(role):
        """Use E from the aisle and verify the actual placement, including the height (#3153).
        #3167: E puts a held thing back home when the view ray passes its home (BPC_LundenHand.AimsHome: within the grab
        radius + 6 cm across the ray and at most that far beyond the hit). The board's rack stands against the splashback
        right behind the counter target, so a target whose ray passes the home is skipped for one further along the counter."""
        item = grab(role).get_attach_parent_actor()
        check(f"holding {role} before putting it down", held() == item)
        top, base = worktop(role)
        surface = MEASURE["carry"]["surfaces"][top]
        y0, y1 = surface["min"]["unreal"][1] + 15, surface["max"]["unreal"][1] - 15
        hand = st["hand"]
        target = base
        for shift in (0, -45, -90, 45):
            target = u.Vector(base.x, min(y1, max(y0, base.y + shift)), base.z)
            # A drawer under the counter can take the first E (#3134). Once open, its box moves
            # out of the way. Aim again from further back without disabling collision.
            for back in (95, 120):
                yield from look((target.x - back, target.y), target)
                hand.call_method("Look")
                hand.call_method("PlaceSpot")
                hit = hand.get_editor_property("HitActor")
                home = hand.call_method("AimsHome")
                report.setdefault("placements", []).append({"role": role, "target": list(target.to_tuple()),
                    "top": hand.get_editor_property("SpotTop"), "hit": hit.get_actor_label() if hit else None, "home": home})
                if home or hand.get_editor_property("SpotTop") != top or not hand.get_editor_property("PlaceValid"):
                    continue
                yield from press()
                if held() != item:
                    break
                yield from seconds(st["world"], .6)
            if held() != item:
                break
        at = item.get_actor_location()
        report["placements"][-1]["at"] = list(at.to_tuple())
        check(f"E puts {role} on the worktop", held() is None and abs(at.z - target.z) < 1
              and (at - target).length() <= MEASURE["carry"]["grid"], placement=report["placements"][-1])

    def click_at(role, label):
        target = grab(role) if role else st["sw"].get_editor_property("Pick")
        if role:
            yield from open_front(role)
        yield from aim(target.get_actor_location(), lambda h: h == target or (role and is_(h, role)), label)
        if not role:
            st["pickView"] = st["last"]  # (the view that hit the sandwich: reused for the picture)
        st["sw"].set_editor_property("LastRefusal", "")
        yield from press("LeftMouseButton")
        report.setdefault("clicks", []).append({label: sw("LastRefusal")})

    def dirt(role):
        return saved_values().get("l1007.dishes." + IDS[role], 0)

    def picture(name):
        if not RHI:
            return
        target = OUT / (name + ".png")
        target.unlink(missing_ok=True)
        size = viewport_capture.request(st["world"], target, st["pc"])
        yield from until(target.is_file, time.monotonic() + 30, "No picture " + name)
        report.setdefault("pictures", {})[target.name] = viewport_capture.verify(target, size)

    try:
        prior = profile_call("LoadSave")
        prior.set_editor_property("KitchenValues", {COFFEE_WATER: .25})
        need(profile_call("WriteSave", prior), "Could not seed the profile")
        yield from play()
        need(st["tasks"].call_method("Choose", (PICK,)), "Choose refused today's set")
        c = CONTRACT
        check("a fresh profile: everything full, no sandwich", not sw("Exists") and sw("BagLeft") == c["bag"]["slices"]
              and sw("ButterG") == c["butter"]["g"] and sw("CheeseG") == c["cheese"]["g"] and sw("CucumberG") == c["cucumber"]["g"])
        # the board stands in its rack against the splashback: laid flat on the worktop first (src/cooking.js stationReason)
        yield from take("board")
        yield from put_down("board")
        up = grab("board").get_attach_parent_actor().get_actor_up_vector()
        check("the board lies flat on the worktop", up.z > .9, up=[up.x, up.y, up.z])
        # 2. a slice of bread onto the board
        yield from take("bag")
        yield from click_at("board", "the board with the bag")
        check("a click at the board with the bag lays a slice of bread on it", sw("Exists") and sw("BagLeft") == c["bag"]["slices"] - 1
              and held() is not None, refusal=sw("LastRefusal"))
        check("#2341: the bread on the board leaves it used", dirt("board") == 1, level=dirt("board"))
        yield from click_at(None, "the slice with the bag")
        check("a second slice is refused", sw("LastRefusal") == c["texts"]["one"] and sw("BagLeft") == c["bag"]["slices"] - 1)
        # 3. butter
        yield from take("butterKnife")
        yield from click_at(None, "the slice with the empty butter knife")
        check("spreading without butter is refused", sw("LastRefusal") == c["texts"]["unloaded"] and not sw("HasButter"))
        yield from click_at("butter", "the butter")
        check("a click at the butter takes a dab, the knife dirty", sw("Load") == c["butter"]["dab"]
              and sw("ButterG") == c["butter"]["g"] - c["butter"]["dab"] and dirt("butterKnife") == 2, refusal=sw("LastRefusal"))
        yield from click_at(None, "the slice with butter")
        check("a click at the slice spreads the butter (makeSandwich.prep)", sw("HasButter") and sw("Load") == 0
              and "makeSandwich.prep" in goals(), refusal=sw("LastRefusal"))
        # 4. cheese and cucumber
        yield from put_down("butterKnife")
        yield from take("slicer")
        yield from click_at("cheese", "the cheese")
        check("the slicer at the cheese lays a slice on the bread, the slicer dirty", sw("CheeseN") == 1
              and sw("CheeseG") == c["cheese"]["g"] - c["cheese"]["slice"] and dirt("slicer") == 2, refusal=sw("LastRefusal"))
        check("#2341: slicing over the board leaves it dirty", dirt("board") == 2, level=dirt("board"))
        yield from put_down("slicer")
        yield from take("knife")
        yield from click_at("cucumber", "the cucumber")
        yield from click_at("cucumber", "the cucumber again")
        check("#2876: the statistics count two cucumber slices", stat_counters(st["world"]).get("cucumberSlices") == 2,
              counters=stat_counters(st["world"]))
        check("the knife at the cucumber lays two slices on the bread, the knife dirty", sw("CucN") == 2
              and sw("CucumberG") == c["cucumber"]["g"] - 2 * c["cucumber"]["cut"] and dirt("knife") == 2, refusal=sw("LastRefusal"))
        bread = sw("Bread").get_actor_location()
        flat = grab("board").get_attach_parent_actor().get_actor_location()
        check("the sandwich lies on the board's face", abs(bread.z - flat.z) < 6 and abs(bread.x - flat.x) < 12
              and abs(bread.y - flat.y) < 12, bread=[bread.x, bread.y, bread.z], board=[flat.x, flat.y, flat.z])
        # 4b. #3156: a fried egg onto the bread (src/cooking.js addTopping); the egg is put into the hand by script
        yield from put_down("knife")
        hob = one(st["world"], "lunden:hob")
        egg, egg_box = hob.get_editor_property("Egg"), hob.get_editor_property("EggBox")
        egg_id = next(str(t)[len("carry:"):] for t in egg_box.tags if str(t).startswith("carry:"))
        index = [str(t) for t in st["hand"].get_editor_property("ItemTags")].index(egg_id)
        hob.set_editor_property("EggState", 2)
        hob.set_editor_property("Cook", 0.0)
        st["hand"].call_method("Take", (index, egg, egg_box))
        check("the hob's egg is in the hand (#3156)", held() == egg, held=str(held()))
        yield from click_at(None, "the slice with the raw egg")
        check("a raw egg is refused: 'Stek ägget först' (#3156)", sw("LastRefusal") == c["texts"]["eggRaw"] and sw("EggN") == 0
              and held() == egg, refusal=sw("LastRefusal"))
        hob.set_editor_property("Cook", hob.get_editor_property("EggSeconds") + 1.0)
        yield from click_at(None, "the slice with the fried egg")
        yield from seconds(st["world"], .3)
        check("the fried egg goes onto the bread and leaves the hand (#3156)", sw("EggN") == 1 and held() is None
              and hob.get_editor_property("EggState") == 0 and not sw("EggWhite").get_editor_property("hidden") and not sw("EggYolk").get_editor_property("hidden")
              and sw("Toppings") == 4 and sw("EggYolk").get_actor_location().z > sw("Bread").get_actor_location().z + 1,
              refusal=sw("LastRefusal"), egg=hob.get_editor_property("EggState"), held=str(held()), toppings=sw("Toppings"))
        check("the egg is saved with the sandwich (#3156)", saved_values().get("l1007.sandwich.e") == 1,
              saved=saved_values().get("l1007.sandwich.e"))
        # (#3167: from the aisle west of the board, over the counter's edge; the last pick view could stand in the glasses)
        yield from look((bread.x - 55, bread.y - 10), bread)
        yield from picture("sandwich-on-board")
        eye = st["pc"].player_camera_manager.get_camera_location()
        report["view"] = {"eye": [eye.x, eye.y, eye.z]}
        report["sandwichAt"] = [bread.x, bread.y, bread.z]
        # 5. eat it: the empty hand takes the sandwich and bites
        yield from click_at(None, "the sandwich with the empty hand")
        check("a click with the empty hand takes the sandwich", sw("InHand"), refusal=sw("LastRefusal"))
        rot = st["pc"].get_control_rotation()
        st["pc"].set_control_rotation(u.Rotator(roll=0, pitch=-20, yaw=rot.yaw))
        yield from seconds(st["world"], .3)
        yield from picture("sandwich-in-hand")
        crumbs0 = sw("Crumbs")
        for k in range(c["bites"]):
            yield from press("LeftMouseButton")
        report["goals"] = goals()
        bitten = st["hand"].get_editor_property("BiteCount")
        check("#2341: each bite takes the sandwich to the mouth", bitten == c["bites"], bitten=bitten)
        check("four clicks eat it up: crumbs and makeSandwich.eat", not sw("Exists") and sw("Eaten") == 1
              and sw("BitesTaken") == c["bites"] and sw("Crumbs") >= crumbs0 + c["bites"] and "makeSandwich.eat" in goals()
              and "makeSandwich" in [str(x) for x in st["tasks"].call_method("LoadTasks").get_editor_property("Done")],
              crumbs=sw("Crumbs"), bites=sw("BitesTaken"))
        check("#2876: the statistics count one sandwich", stat_counters(st["world"]).get("sandwiches") == 1,
              counters=stat_counters(st["world"]))
        LEVELS.editor_request_end_play()
        yield from until(lambda: not UWS.get_game_world(), time.monotonic() + 35, "PIE did not exit")
        yield from play()
        yield from seconds(st["world"], .5)
        check("after a restart: no sandwich, the portions left kept", not sw("Exists") and sw("BagLeft") == c["bag"]["slices"] - 1
              and sw("ButterG") == c["butter"]["g"] - c["butter"]["dab"] and sw("CheeseG") == c["cheese"]["g"] - c["cheese"]["slice"]
              and sw("CucumberG") == c["cucumber"]["g"] - 2 * c["cucumber"]["cut"])
        check("after a restart: the tools still dirty and both goals kept",
              dirt("butterKnife") == 2 and dirt("slicer") == 2 and dirt("knife") == 2
              and {"makeSandwich.prep", "makeSandwich.eat"} <= set(goals()))
        check("the coffee value survives", abs(saved_values().get(COFFEE_WATER, 0) - .25) < .001)
        (OUT / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_SANDWICH_TEST " + json.dumps(report))
        u.log("LUNDEN_SANDWICH_TEST_OK")
    finally:
        (OUT / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, UWS)
