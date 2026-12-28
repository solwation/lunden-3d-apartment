"""#2916 / #2341: make and eat a sandwich with the normal E and click, in PIE on L_Lunden (src/cooking.js, src/life.js).

1. A profile with a coffee value; today's set includes makeSandwich. The board laid flat on the worktop.
2. #2341: the kitchen knife at the cucumber in the fridge is refused ("Lägg gurkan på skärbrädan först"); the cucumber
   put on the board with E (spot 0), two E with the knife cut two slices onto the board's result spots (the knife and the
   board dirty, cucumberSlices 2). The cheese onto the board's next free spot, the slicer's E a cheese slice beside it.
3. The bread bag put down on the worktop: E gives a slice of bread into the empty hand (dispense), E at the board lays it
   on the next free spot; a second slice the same way (the first kept as a spare). With a slice in the hand a carry thing
   is not taken ("Lägg ifrån dig brödskivan först").
3b. #3380: between the two, the right button at the bag with the empty hand takes the bag itself, its slices kept (refused
   with a slice in the hand); E puts it back in the pantry and takes it there again; on the worktop E gives a slice.
4. The butter knife: E at the slice refused without butter; E at the butter in the fridge door a dab; E at the slice spreads.
5. The empty hand: E takes the cheese slice off the board, E at the bread puts it on (addTopping); the same with a cucumber
   slice; the second cucumber slice put down loose on the worktop and taken again onto the bread.
5b. #3156: the hob's egg in the hand: raw refused ("Stek ägget först"); fried it goes onto the bread and leaves the hand.
6. A plate onto the worktop; the board in the hand at the plate pushes both slices over (pushSlices).
7. E takes the sandwich off the plate; four clicks eat it: crumbs, makeSandwich.eat, the plate dirty.
8. E takes the plain spare off the plate; E at the worktop lays it loose there.
9. Restart: the loose slice where it lay, what is left of the bread, butter, cheese and cucumber, the dirty tools and both
   goals kept.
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


def shown(shape):
    """#2341: a sandwich shape is shown by its mesh component's visibility (build_sandwich.py hide)."""
    return shape.static_mesh_component.is_visible() and not shape.get_editor_property("hidden")


def by_type(kind):
    if kind == "board":
        return next(i for i in ITEMS if i["id"].startswith("furn_life_boardRack_"))
    return next(i for i in ITEMS if (i.get("store") or {}).get("type") == kind)


ROLES = {**CONTRACT["types"], "plate": "plate"}  # (#2341: the first plate of the cupboard)
IDS = {role: by_type(kind)["id"] for role, kind in ROLES.items()}
PLATES = list(MEASURE["microwave"]["plates"])  # (#2341: BP_LundenSandwich's PlateIds rows)
FRONTS = {role: (by_type(kind).get("store") or {}).get("front") for role, kind in ROLES.items()}


def worktop(role):
    """The two counters immediately north and south of the hob, in FindSpot's export order."""
    hx, hy, hz = MEASURE["hob"]["pan"]["onHob"]["location"]
    for index, surface in enumerate(MEASURE["carry"]["surfaces"]):
        x0, y0, z = surface["min"]["unreal"]
        x1, y1, _ = surface["max"]["unreal"]
        if not (x0 < hx < x1 and abs(z - hz) < 2):
            continue
        if role in ("board", "plate", "bag") and y1 < hy:
            # Free space between sink and hob (LIFE.dev). Leave 40 cm to the hob end; the plate 60 cm further (#2341); the
            # bread bag further still (#2341)
            return index, u.Vector((x0 + x1) / 2, y1 - {"board": 40, "plate": 100, "bag": 180}[role], z)
        if role != "board" and y0 > hy:
            # Separate the three tools along and across the counter, clear of the board.
            # (#2341: and the free corner where a slice is laid loose)
            fx, fy = {"butterKnife": (.7, .25), "slicer": (.3, .5), "knife": (.7, .75), "loose": (.25, .12)}[role]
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

    def aim(target, accepts, label, outs=(70, 55, 90, 110)):
        hand, tried = st["hand"], set()
        for out in outs:
            for front in (u.Vector(0, -1, 0), u.Vector(-1, 0, 0), u.Vector(1, 0, 0), u.Vector(0, 1, 0),
                          u.Vector(-.7, -.7, 0), u.Vector(.7, -.7, 0), u.Vector(-.7, .7, 0), u.Vector(.7, .7, 0)):
                spot = target + front * out
                yield from look((spot.x, spot.y), target)
                hand.call_method("Look")
                if accepts(hand.get_editor_property("HitActor")):
                    st["last"] = ((spot.x, spot.y), target)
                    return
                seen = hand.get_editor_property("HitActor")
                tried.add(seen.get_actor_label() if seen else None)
        hit = hand.get_editor_property("HitActor")
        raise RuntimeError(f"Could not aim at {label} {target} (last hit {hit.get_actor_label() if hit else None}; hits {sorted(map(str, tried))})")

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
        # (#2341: the plates stand in a wall cupboard: from the aisle about a metre away, as test_microwave_food)
        # (the plates are stacked: the top one of the stack is taken, and is the test's plate from then on)
        yield from aim(box.get_actor_location() + u.Vector(0, 0, 1 if role == "plate" else 0),
                       lambda h: h == box or (role == "plate" and h is not None and any(str(t).startswith("carry:furn_life_plates_")
                                                                                       for t in h.tags)), role,
                       (100, 95, 105, 110) if role == "plate" else (70, 55, 90, 110))
        if role == "plate":
            box = st["hand"].get_editor_property("HitActor")
            IDS["plate"] = next(str(t)[len("carry:"):] for t in box.tags if str(t).startswith("carry:"))
            st["plateRow"] = PLATES.index(IDS["plate"])
            st["plateRole"] = ("plate",)
        yield from press()
        check(f"normal E takes {role}", held() == box.get_attach_parent_actor(), held=str(held()))

    def put_down(role, shifts=(0, -45, -90, 45)):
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
        for shift in shifts:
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

    def use_at(target, accepts, label, outs=(70, 55, 90, 110)):
        """Aim at `target` (an actor) until the hand's aim is accepted, then press E; the refusal is noted."""
        yield from aim(target.get_actor_location(), accepts, label, outs)
        st["sw"].set_editor_property("LastRefusal", "")
        yield from press()
        report.setdefault("uses", []).append({label: sw("LastRefusal")})

    def role_hit(role):
        return lambda h: is_(h, role)

    def slice_hit():
        """The worked slice's pick, or the plate's grab box under it (BP_LundenSandwich.Retarget)"""
        pick = st["sw"].get_editor_property("Pick")
        plated = sw("Where") == 1 and not sw("InHand") and "plate" in st.get("plateRole", ())
        return pick, (lambda h: h == pick or (plated and h == grab("plate")))

    def bare(h):
        """The view meets the worktop itself: no carry thing, slice or pick in the way"""
        return not h or not any(str(t).startswith(("carry:", "lunden:sandwich")) for t in list(h.tags) + list(
            (h.get_attach_parent_actor().tags if h.get_attach_parent_actor() else [])))

    def piece(i):
        return list(sw("QPick"))[i]

    def kinds():
        return list(sw("QKind"))

    def saved_values_homes():
        saved = u.GameplayStatics.load_game_from_slot(profile_call("SlotName"), 0)
        need(saved, "The profile slot was not written")
        return list(dict(saved.get_editor_property("HomeTransforms")).values())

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
              and sw("ButterG") == c["butter"]["g"] and sw("CheeseG") == c["cheese"]["g"] and sw("CucumberG") == c["cucumber"]["g"]
              and all(k == 0 for k in kinds()) and sw("HeldPiece") == -1)
        texts = {**c["texts"], "cucumberWhere": "Lägg gurkan på skärbrädan först"}
        # 1. the board stands in its rack against the splashback: laid flat on the worktop first (src/cooking.js stationReason)
        yield from take("board")
        yield from put_down("board")
        board = grab("board").get_attach_parent_actor()
        up = board.get_actor_up_vector()
        check("the board lies flat on the worktop", up.z > .9, up=[up.x, up.y, up.z])
        board_hit = lambda h: h == grab("board")  # noqa: E731
        # 2. the cucumber: not in the fridge (cooking.js cut: on the board first), then on the board and cut twice
        yield from take("knife")
        yield from open_front("cucumber")
        yield from use_at(grab("cucumber"), role_hit("cucumber"), "the cucumber in the fridge with the knife")
        check("#2341: the knife at the cucumber in the fridge is refused: on the board first",
              sw("LastRefusal") == texts["cucumberWhere"] and sw("Cuts") == 0 and held() == grab("knife").get_attach_parent_actor(),
              refusal=sw("LastRefusal"), held=str(held()), cuts=sw("Cuts"), hit=str(st["hand"].get_editor_property("HitActor")))
        yield from put_down("knife")
        yield from take("cucumber")
        yield from use_at(grab("board"), board_hit, "the board with the cucumber")
        cucumber = grab("cucumber").get_attach_parent_actor()
        rel = board.get_actor_transform().inverse_transform_location(cucumber.get_actor_location())
        spot0 = c["board"]["spots"][0]
        check("#2341: E at the board puts the cucumber on its spot 0", held() is None
              and abs(rel.x - spot0[0]) < 1.5 and abs(rel.y - spot0[1]) < 1.5, rel=[rel.x, rel.y, rel.z], held=str(held()))
        yield from take("knife")
        for k in range(2):
            yield from use_at(cucumber, role_hit("cucumber"), f"the cucumber on the board with the knife {k + 1}")
        check("#2341: two E with the knife cut two cucumber slices onto the board's result spots, the knife and the board dirty",
              kinds()[:2] == [2, 2] and list(sw("QWhere"))[:2] == [0, 0] and list(sw("QSpot"))[:2] == [1, 2]
              and sw("CucumberG") == c["cucumber"]["g"] - 2 * c["cucumber"]["cut"] and dirt("knife") == 2 and dirt("board") == 2
              and list(sw("QRoot"))[0].get_attach_parent_actor() == board and shown(list(sw("QCucL"))[0])
              and not shown(list(sw("QCheeseL"))[0]), refusal=sw("LastRefusal"), kinds=kinds(), spots=list(sw("QSpot")))
        check("#2876: the statistics count two cucumber slices", stat_counters(st["world"]).get("cucumberSlices") == 2,
              counters=stat_counters(st["world"]))
        yield from put_down("knife")
        # the cheese onto the board, a slice off it with the slicer
        yield from take("cheese")
        yield from use_at(grab("board"), board_hit, "the board with the cheese")
        cheese = grab("cheese").get_attach_parent_actor()
        rel = board.get_actor_transform().inverse_transform_location(cheese.get_actor_location())
        spot3 = c["board"]["spots"][3]
        check("#2341: the cheese lies on the board's first free spot (3)", held() is None
              and abs(rel.x - spot3[0]) < 1.5 and abs(rel.y - spot3[1]) < 1.5, rel=[rel.x, rel.y, rel.z])
        yield from take("slicer")
        yield from use_at(cheese, role_hit("cheese"), "the cheese on the board with the slicer")
        check("#2341: the slicer at the cheese lays a cheese slice on the next free spot, the slicer dirty",
              kinds()[2] == 1 and list(sw("QSpot"))[2] == 4 and sw("CheeseG") == c["cheese"]["g"] - c["cheese"]["slice"]
              and dirt("slicer") == 2 and shown(list(sw("QCheeseL"))[2]), refusal=sw("LastRefusal"), kinds=kinds())
        yield from put_down("slicer")
        # (the picture: the blocks and their slices on the board, from the aisle west of it; sandwich-web.cjs draws the web's)
        flat = board.get_actor_location()
        yield from look((flat.x - 60, flat.y - 15), flat)
        yield from picture("pieces-on-board")
        eye = st["pc"].player_camera_manager.get_camera_location()
        report["piecesView"] = {"eye": [eye.x, eye.y, eye.z], "board": [flat.x, flat.y, flat.z], "yaw": board.get_actor_rotation().yaw}
        # 3. the bread bag on the worktop: a slice into the hand, laid on the board; twice
        yield from take("bag")
        # its home: its own store slot in the export (the bag is already in the hand here)
        row = next(i["store"] for i in MEASURE["carry"]["items"] if i["id"] == IDS["bag"])
        slot = next(s_ for s_ in MEASURE["carry"]["stores"] if s_["id"] == row["id"])["slots"][row["slot"]]
        bag_home, bag_from = u.Vector(*slot["location"]["unreal"]), st["last"]
        yield from put_down("bag")
        bag = grab("bag")
        spots = []
        for k in range(2):
            if k == 1:
                # 3b. #3380: the right button takes the bag with slices left (the web's menu row "ta brödpåsen")
                yield from aim(bag.get_actor_location(), lambda h: h == bag, "the bag for the right button")
                left, given = sw("BagLeft"), sw("Dispensed")
                yield from press("RightMouseButton")
                check("#3380: the right button at the bag takes it, its slices kept",
                      held() == bag.get_attach_parent_actor() and sw("BagLeft") == left and sw("Dispensed") == given
                      and not sw("InHand"), held=str(held()), left=sw("BagLeft"))
                yield from look(*bag_from)
                yield from press()
                at = bag.get_attach_parent_actor().get_actor_location()
                check("#3380: E puts the bag back in the pantry", held() is None and (at - bag_home).length() < 1,
                      off=(at - bag_home).length(), at=list(at.to_tuple()), home=list(bag_home.to_tuple()), held=str(held()))
                yield from take("bag")  # (at home E takes the bag itself)
                yield from put_down("bag")
                bag = grab("bag")
            yield from use_at(bag, lambda h: h == bag, f"the bag with the empty hand {k + 1}")
            check(f"#2341: E at the bag on the worktop gives slice {k + 1} into the hand (dispense)", sw("InHand") and sw("Exists")
                  and sw("BagLeft") == c["bag"]["slices"] - 1 - k and sw("Dispensed") == k + 1 and held() is None,
                  refusal=sw("LastRefusal"))
            if k == 0:
                yield from look((flat.x - 60, flat.y - 15), flat)
                yield from picture("slice-in-hand")
                # the hand's lock: with the slice in the hand a carry thing is not taken
                knife_box = grab("knife")
                yield from use_at(knife_box, lambda h: h == knife_box, "the knife with the slice in the hand")
                check("#2341: with a slice in the hand the knife is not taken", held() is None and sw("InHand")
                      and sw("LastRefusal") == "Lägg ifrån dig brödskivan först", refusal=sw("LastRefusal"))
                yield from aim(bag.get_actor_location(), lambda h: h == bag, "the bag with the slice in the hand")
                yield from press("RightMouseButton")
                check("#3380: with a slice in the hand the right button does not take the bag", held() is None
                      and sw("InHand") and sw("BagTakes") == 1, held=str(held()), takes=sw("BagTakes"))
            yield from use_at(grab("board"), board_hit, f"the board with slice {k + 1}")
            check(f"#2341: E at the board lays slice {k + 1} on the next free spot", not sw("InHand") and sw("Where") == 0
                  and sw("Spot") == 5 + k and st["sw"].get_attach_parent_actor() == board, refusal=sw("LastRefusal"), spot=sw("Spot"))
            spots.append(sw("Spot"))
        check("#2341: the first slice is kept as a spare on its spot", list(sw("XWhere"))[0] == 0 and list(sw("XSpot"))[0] == spots[0]
              and shown(list(sw("XBread"))[0]), spares=list(sw("XWhere")))
        # 4. butter
        yield from take("butterKnife")
        pick, hits = slice_hit()
        yield from use_at(pick, hits, "the slice with the empty butter knife")
        check("spreading without butter is refused", sw("LastRefusal") == c["texts"]["unloaded"] and not sw("HasButter"))
        yield from open_front("butter")
        yield from use_at(grab("butter"), role_hit("butter"), "the butter")
        check("E at the butter takes a dab, the knife dirty", sw("Load") == c["butter"]["dab"]
              and sw("ButterG") == c["butter"]["g"] - c["butter"]["dab"] and dirt("butterKnife") == 2, refusal=sw("LastRefusal"))
        pick, hits = slice_hit()
        yield from use_at(pick, hits, "the slice with butter")
        check("E at the slice spreads the butter (makeSandwich.prep)", sw("HasButter") and sw("Load") == 0
              and "makeSandwich.prep" in goals(), refusal=sw("LastRefusal"))
        yield from put_down("butterKnife")
        # 5. the cheese and cucumber slices onto the bread with the empty hand (addTopping)
        for i, label, var in ((2, "the cheese slice", "CheeseN"), (0, "a cucumber slice", "CucN")):
            q = piece(i)
            yield from use_at(q, lambda h, q=q: h == q, label + " with the empty hand")
            check(f"#2341: E takes {label} into the hand", sw("HeldPiece") == i and list(sw("QWhere"))[i] == 3, refusal=sw("LastRefusal"))
            if i == 2:
                yield from look((flat.x - 60, flat.y - 15), flat)
                yield from picture("cheese-slice-in-hand")
            pick, hits = slice_hit()
            yield from use_at(pick, hits, "the bread with " + label)
            check(f"#2341: E at the bread puts {label} on it", sw(var) == 1 and kinds()[i] == 0 and sw("HeldPiece") == -1,
                  refusal=sw("LastRefusal"), kinds=kinds())
        q = piece(1)
        yield from use_at(q, lambda h: h == q, "the second cucumber slice")
        loose_spot = worktop("loose")[1]
        yield from aim(loose_spot, bare, "the worktop")
        st["sw"].call_method("SurfaceAim")  # (what E will find: the worktop under the view, BP_LundenSandwich.SurfaceAim)
        report["looseAim"] = {"ok": sw("AimOk"), "at": list(sw("AimAt").to_tuple()), "target": list(loose_spot.to_tuple())}
        yield from press()
        check("#2341: E at the worktop puts the cucumber slice down loose there", list(sw("QWhere"))[1] == 2
              and sw("HeldPiece") == -1 and abs(list(sw("QLooseZ"))[1] - loose_spot.z) < 2, refusal=sw("LastRefusal"),
              where=list(sw("QWhere")), z=list(sw("QLooseZ"))[1])
        yield from use_at(q, lambda h: h == q, "the loose cucumber slice")
        pick, hits = slice_hit()
        yield from use_at(pick, hits, "the bread with the second cucumber slice")
        check("#2341: the loose cucumber slice goes onto the bread too", sw("CucN") == 2 and sw("CheeseN") == 1
              and all(k == 0 for k in kinds()), kinds=kinds())
        # 5b. #3156: a fried egg onto the bread (src/cooking.js addTopping); the egg is put into the hand by script
        hob = one(st["world"], "lunden:hob")
        egg, egg_box = hob.get_editor_property("Egg"), hob.get_editor_property("EggBox")
        egg_id = next(str(t)[len("carry:"):] for t in egg_box.tags if str(t).startswith("carry:"))
        index = [str(t) for t in st["hand"].get_editor_property("ItemTags")].index(egg_id)
        hob.set_editor_property("EggState", 2)
        hob.set_editor_property("Cook", 0.0)
        st["hand"].call_method("Take", (index, egg, egg_box))
        check("the hob's egg is in the hand (#3156)", held() == egg, held=str(held()))
        pick, hits = slice_hit()
        yield from use_at(pick, hits, "the slice with the raw egg")
        check("a raw egg is refused: 'Stek ägget först' (#3156)", sw("LastRefusal") == c["texts"]["eggRaw"] and sw("EggN") == 0
              and held() == egg, refusal=sw("LastRefusal"))
        hob.set_editor_property("Cook", hob.get_editor_property("EggSeconds") + 1.0)
        yield from use_at(pick, hits, "the slice with the fried egg")
        yield from seconds(st["world"], .3)
        check("the fried egg goes onto the bread and leaves the hand (#3156)", sw("EggN") == 1 and held() is None
              and hob.get_editor_property("EggState") == 0 and shown(sw("EggWhite")) and shown(sw("EggYolk"))
              and sw("Toppings") == 4, refusal=sw("LastRefusal"), egg=hob.get_editor_property("EggState"), toppings=sw("Toppings"))
        check("the sandwich and the egg are saved", saved_values().get("l1007.sandwich.e") == 1
              and saved_values().get("l1007.sandwich.c") == 1 and saved_values().get("l1007.sandwich.u") == 2)
        bread = sw("Bread").get_actor_location()
        yield from look((bread.x - 55, bread.y - 10), bread)
        yield from picture("sandwich-on-board")
        eye = st["pc"].player_camera_manager.get_camera_location()
        report["view"] = {"eye": [eye.x, eye.y, eye.z]}
        report["sandwichAt"] = [bread.x, bread.y, bread.z]
        # 6. #2341: the board's slices pushed onto a plate (src/cooking.js pushSlices); #3156: a cheese slice on the board
        # goes along, and the blocks ride the board
        yield from take("slicer")
        yield from use_at(cheese, role_hit("cheese"), "the cheese on the board with the slicer again")
        check("#3156: a second cheese slice lies on the board's free result spot 1", kinds()[0] == 1 and list(sw("QWhere"))[0] == 0
              and list(sw("QSpot"))[0] == 1, refusal=sw("LastRefusal"), kinds=kinds(), spots=list(sw("QSpot")))
        yield from put_down("slicer")
        check("#3156: the cheese and the cucumber lying on the board ride it (FollowBoard)",
              cheese.get_attach_parent_actor() == board and cucumber.get_attach_parent_actor() == board and sw("BlockRides") >= 2,
              rides=sw("BlockRides"))
        yield from take("plate")
        yield from put_down("plate")
        plate = grab("plate").get_attach_parent_actor()
        yield from take("board")
        yield from seconds(st["world"], .3)
        check("#2341: the slices ride the board in the hand", st["sw"].get_attach_parent_actor() == board
              and list(sw("XRoot"))[0].get_attach_parent_actor() == board)
        check("#3156: the blocks ride the board in the hand, their grab boxes off", cheese.get_attach_parent_actor() == board
              and cucumber.get_attach_parent_actor() == board and not grab("cheese").get_actor_enable_collision()
              and not grab("cucumber").get_actor_enable_collision())
        plate_box = grab("plate")
        yield from use_at(plate_box, lambda h: h == plate_box, "the plate with the board")
        check("#2341: the board at the plate pushes both slices onto the plate", sw("Pushed") == 1 and sw("Where") == 1
              and sw("PlateI") == st["plateRow"] and st["sw"].get_attach_parent_actor() == plate and list(sw("XWhere"))[0] == 1,
              refusal=sw("LastRefusal"), where=sw("Where"), spares=list(sw("XWhere")))
        check("#3156: the cheese slice is pushed onto the plate too", list(sw("QWhere"))[0] == 1
              and list(sw("QPlate"))[0] == st["plateRow"] and list(sw("QRoot"))[0].get_attach_parent_actor() == plate
              and sw("PiecesPushed") == 1, where=list(sw("QWhere")), plates=list(sw("QPlate")))
        check("#2341: the plate is used", dirt("plate") == 1, level=dirt("plate"))
        # #3156: the board put down again: the blocks come along and are saved where they now lie
        saves0, was = sw("BlockSaves"), cheese.get_actor_location()
        yield from put_down("board", (45, 90, -135))  # (somewhere else than before: the blocks really move)
        yield from seconds(st["world"], .4)
        poses = [t.translation for t in saved_values_homes()]
        check("#3156: the blocks put down with the board ride it and are saved where they lie",
              cheese.get_attach_parent_actor() == board and cucumber.get_attach_parent_actor() == board
              and (cheese.get_actor_location() - was).length() > 5
              and sw("BlockSaves") >= saves0 + 2 and grab("cheese").get_actor_enable_collision()
              and all(any((p - b.get_actor_location()).length() < 1 for p in poses) for b in (cheese, cucumber)),
              saves=sw("BlockSaves"), moved=(cheese.get_actor_location() - was).length(),
              boardParent=str(board.get_attach_parent_actor()), boardBox=sw("BoardBox").get_actor_enable_collision(),
              boardBoxIs=str(sw("BoardBox")), handBox=str(st["hand"].get_editor_property("HeldBox")),
              last=[list(v.to_tuple()) for v in sw("BlockLast")], blocks=[str(b) for b in sw("Blocks")],
              cheeseParent=str(cheese.get_attach_parent_actor()))
        st["cheeseAt"] = cheese.get_actor_location()
        # #3156: the cheese slice off the plate with the empty hand (the plate's box stands for it) and onto the board
        q = piece(0)
        yield from use_at(q, lambda h: h == q or h == plate_box, "the cheese slice on the plate", (55, 70, 90, 110))
        check("#3156: E takes the cheese slice off the plate", sw("HeldPiece") == 0 and list(sw("QWhere"))[0] == 3,
              refusal=sw("LastRefusal"))
        yield from use_at(grab("board"), board_hit, "the board with the cheese slice")
        check("#3156: E at the board lays the cheese slice on it", sw("HeldPiece") == -1 and list(sw("QWhere"))[0] == 0,
              refusal=sw("LastRefusal"))
        on_plate = sw("Bread").get_actor_location()
        yield from look((on_plate.x - 55, on_plate.y + 25), on_plate)
        yield from picture("sandwich-on-plate")
        eye = st["pc"].player_camera_manager.get_camera_location()
        pl = plate.get_actor_location()
        report["plateView"] = {"eye": [eye.x, eye.y, eye.z], "at": [on_plate.x, on_plate.y, on_plate.z], "plate": [pl.x, pl.y, pl.z]}
        # 7. eat it: E takes the sandwich, clicks bite
        pick, hits = slice_hit()
        yield from use_at(pick, hits, "the sandwich with the empty hand")
        check("E with the empty hand takes the sandwich (off the plate, remembered)", sw("InHand") and sw("From") == st["plateRow"],
              refusal=sw("LastRefusal"), came=sw("From"))
        rot = st["pc"].get_control_rotation()
        st["pc"].set_control_rotation(u.Rotator(roll=0, pitch=-70, yaw=rot.yaw + 180))
        yield from seconds(st["world"], .3)
        yield from picture("sandwich-in-hand")
        crumbs0 = sw("Crumbs")
        mess = u.GameplayStatics.get_all_actors_with_tag(st["world"], "lunden:mess")[0]
        held_at = st["sw"].get_actor_location()
        spots0 = len(mess.get_editor_property("Locs"))
        for k in range(c["bites"]):
            yield from press("LeftMouseButton")
        tops = [(t["min"]["unreal"], t["max"]["unreal"]) for t in MEASURE["carry"]["surfaces"]]
        new = [(s_, v) for s_, v in zip(list(mess.get_editor_property("Surfs"))[spots0:], list(mess.get_editor_property("Locs"))[spots0:])]
        report["biteCrumbs"] = {"held": [held_at.x, held_at.y, held_at.z], "spots": [[s_, v.x, v.y, v.z] for s_, v in new]}
        check("#2900: the bites' crumbs lie on a top under the sandwich or on the floor", new and all(
            (s_ == 0 and abs(v.z - FLOOR) < 3) or (s_ in (2, 3) and any(lo[0] <= v.x <= hi[0] and lo[1] <= v.y <= hi[1]
                                                                         and abs(v.z - lo[2]) < .2 for lo, hi in tops))
            for s_, v in new), crumbs=report["biteCrumbs"])
        report["goals"] = goals()
        bitten = st["hand"].get_editor_property("BiteCount")
        check("#2341: each bite takes the sandwich to the mouth", bitten == c["bites"], bitten=bitten)
        check("four clicks eat it up: crumbs and makeSandwich.eat", not sw("Exists") and sw("Eaten") == 1
              and sw("BitesTaken") == c["bites"] and sw("Crumbs") >= crumbs0 + c["bites"] and "makeSandwich.eat" in goals()
              and "makeSandwich" in [str(x) for x in st["tasks"].call_method("LoadTasks").get_editor_property("Done")],
              crumbs=sw("Crumbs"), bites=sw("BitesTaken"))
        check("#2876: the statistics count one sandwich", stat_counters(st["world"]).get("sandwiches") == 1,
              counters=stat_counters(st["world"]))
        check("#2341: a bite off a plate leaves the plate dirty", dirt("plate") == 2, level=dirt("plate"))
        # 8. the plain spare off the plate, laid loose on the worktop
        spare = list(sw("XPick"))[0]
        yield from use_at(spare, lambda h: h == spare or h == plate_box, "the spare slice on the plate", (55, 70, 90, 110))
        check("#2341: E with the empty hand takes the spare (swapped in, plain)", sw("InHand") and sw("Exists")
              and sw("Swaps") == 1 and not sw("HasButter") and sw("CucN") == 0, swaps=sw("Swaps"), spares=list(sw("XWhere")))
        yield from aim(loose_spot, bare, "the worktop for the slice")
        yield from press()
        check("#2341: E at the worktop lays the slice loose there", sw("Where") == 2 and not sw("InHand") and sw("LaidLoose") == 1
              and abs(sw("LooseZ") - loose_spot.z) < 2, refusal=sw("LastRefusal"), where=sw("Where"))
        loose = sw("Bread").get_actor_location()
        yield from look((loose.x - 55, loose.y - 10), loose)
        yield from picture("slice-laid-loose")
        # 8b. #3156: the cheese slice from the board onto the empty plate (life.js putOn)
        q = piece(0)
        yield from use_at(q, lambda h: h == q, "the cheese slice on the board")
        check("#3156: E takes the cheese slice off the board", sw("HeldPiece") == 0, refusal=sw("LastRefusal"))
        yield from use_at(plate_box, lambda h: h == plate_box, "the plate with the cheese slice")
        check("#3156: E at the plate lays the cheese slice on it", sw("HeldPiece") == -1 and list(sw("QWhere"))[0] == 1
              and list(sw("QPlate"))[0] == st["plateRow"] and sw("PiecesPlated") == 1
              and list(sw("QRoot"))[0].get_attach_parent_actor() == plate, refusal=sw("LastRefusal"), where=list(sw("QWhere")))
        pl = plate.get_actor_location()
        yield from look((pl.x - 50, pl.y - 10), pl)
        yield from picture("cheese-slice-on-plate")
        eye = st["pc"].player_camera_manager.get_camera_location()
        root = list(sw("QRoot"))[0]
        report["cheesePlateView"] = {"eye": [eye.x, eye.y, eye.z], "plate": [pl.x, pl.y, pl.z],
                                     "root": [list(root.get_actor_location().to_tuple()), str(root.get_actor_rotation()),
                                              list(root.get_actor_scale3d().to_tuple())],
                                     "shape": [str(list(sw("QCheeseL"))[0].get_actor_rotation()),
                                               list(list(sw("QCheeseL"))[0].get_actor_scale3d().to_tuple())],
                                     "plateRot": str(plate.get_actor_rotation())}
        LEVELS.editor_request_end_play()
        yield from until(lambda: not UWS.get_game_world(), time.monotonic() + 35, "PIE did not exit")
        yield from play()
        yield from seconds(st["world"], .5)
        check("after a restart: the plain slice lies loose where it was, the portions left kept", sw("Exists") and sw("Where") == 2
              and not sw("InHand") and abs(sw("LooseZ") - loose_spot.z) < 2
              and all(w < 0 for w in sw("XWhere")) and sw("BagLeft") == c["bag"]["slices"] - 2
              and sw("ButterG") == c["butter"]["g"] - c["butter"]["dab"] and sw("CheeseG") == c["cheese"]["g"] - 2 * c["cheese"]["slice"]
              and sw("CucumberG") == c["cucumber"]["g"] - 2 * c["cucumber"]["cut"] and kinds()[0] == 1
              and all(k == 0 for k in kinds()[1:]), kinds=kinds())
        check("#3156: after a restart the cheese slice is on the plate and the cheese rides the board where it was saved",
              list(sw("QWhere"))[0] == 1 and list(sw("QPlate"))[0] == st["plateRow"]
              and grab("cheese").get_attach_parent_actor().get_attach_parent_actor() == grab("board").get_attach_parent_actor()
              and (grab("cheese").get_attach_parent_actor().get_actor_location() - st["cheeseAt"]).length() < 1,
              where=list(sw("QWhere")), plates=list(sw("QPlate")), row=st["plateRow"],
              parent=str(grab("cheese").get_attach_parent_actor().get_attach_parent_actor()),
              at=list(grab("cheese").get_attach_parent_actor().get_actor_location().to_tuple()), was=list(st["cheeseAt"].to_tuple()),
              board=list(grab("board").get_attach_parent_actor().get_actor_location().to_tuple()), rides=sw("BlockRides"))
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
