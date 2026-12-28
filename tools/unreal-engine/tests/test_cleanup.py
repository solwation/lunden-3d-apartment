"""#2837: the chat's two cleaning codes in PIE on L_Lunden, through BPC_LundenSharedRoom.RunLine as the chat field runs them.

1. Mess made in every system that has a CleanUp: a crumb spot and a used dishcloth (BP_LundenMess), a dirty dish
   (BPC_LundenDishes), the dirty pan (BP_LundenHob), rubbish in a bin and a tied bag (BP_LundenWaste), a half and a full
   glass and an empty carton (BP_LundenDrinks), dirty laundry in a running washer (BP_LundenLaundry), a rumpled bed
   (BPC_LundenBedCare).
2. The smaller code: everything but the laundry and the beds is clean, the full glass keeps its milk; the answer is the
   web's; the profile holds the cleaned values; the washed dish and the emptied glass, left on the floor, are back in
   their slots, the full glass stays (#3354).
3. The larger code: the laundry clean, dry and folded with the machines idle, clothes go on available
   wardrobe shelves in order and stay there in the save, every bed made.
Logs LUNDEN_CLEANUP_TEST_OK.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
import save_isolation
import viewport_capture

UWS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
MAP = "/Game/Lunden/Maps/L_Lunden"
SAVE_LIBRARY = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
# shared_commands.py CLEAN and CLEANERS (not imported: it needs the build modules)
CODES = {"clean": "Hemmet och uteplatsen städade.", "städa": "Allt städat: disk, tvätt, sängar, hallen och golven."}
SMALL, LARGE = list(CODES)
CLEANERS = (("/Game/Lunden/Kitchen/BP_LundenMess", False), ("/Game/Lunden/Kitchen/BP_LundenHob", False),
            ("/Game/Lunden/Kitchen/BP_LundenWaste", False), ("/Game/Lunden/Kitchen/BP_LundenDrinks", False),
            ("/Game/Lunden/Laundry/BP_LundenLaundry", False), ("/Game/Lunden/Dishes/BPC_LundenDishes", True),
            ("/Game/Lunden/BedCare/BPC_LundenBedCare", True))
CLEAN, FOLDED = 1, 4  # build_laundry.py State bits


def cls(path):
    return u.load_class(None, path + "." + path.rsplit("/", 1)[1] + "_C")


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


u.AutomationScheduler.set_latent_command_timeout(300)


@u.AutomationScheduler.add_latent_command
def run():
    need(u.EditorLoadingAndSavingUtils.load_map(MAP), "Compose L_Lunden first")
    library = u.get_default_object(u.load_class(None, SAVE_LIBRARY))
    systems = {path.rsplit("/", 1)[1]: (cls(path), on_pawn) for path, on_pawn in CLEANERS}
    ready = {"BP_LundenMess": "Loaded", "BP_LundenHob": "HobLoaded", "BP_LundenWaste": "Loaded", "BP_LundenDrinks": "Loaded",
             "BP_LundenLaundry": "Ready", "BPC_LundenDishes": "Ready", "BPC_LundenBedCare": "Ready"}
    need(set(ready) == set(systems), f"CLEANERS changed: {sorted(systems)}")
    room_class = cls("/Game/Lunden/Network/Shared/BPC_LundenSharedRoom")
    isolation = save_isolation.isolate()
    checked = []
    try:
        LEVELS.editor_request_begin_play()
        deadline = time.monotonic() + 120
        world = yield from until(UWS.get_game_world, deadline, "No PIE world")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), deadline, "No production pawn")
        room = pawn.get_component_by_class(room_class)
        need(room, "The production pawn has no BPC_LundenSharedRoom")

        def find(name):
            klass, on_pawn = systems[name]
            return pawn.get_component_by_class(klass) if on_pawn else u.GameplayStatics.get_actor_of_class(world, klass)
        found = yield from until(lambda: (lambda f: f if all(f.values()) else None)({n: find(n) for n in systems}),
                                 deadline, "A cleaning system is missing from L_Lunden or the pawn")
        yield from until(lambda: all(found[n].get_editor_property(flag) for n, flag in ready.items()), deadline,
                         "A cleaning system did not load: " + str({n: found[n].get_editor_property(f) for n, f in ready.items()}))
        mess, hob, waste, drinks = (found[n] for n in ("BP_LundenMess", "BP_LundenHob", "BP_LundenWaste", "BP_LundenDrinks"))
        laundry, dishes, beds = (found[n] for n in ("BP_LundenLaundry", "BPC_LundenDishes", "BPC_LundenBedCare"))

        hand = pawn.get_component_by_class(cls("/Game/Lunden/Player/BPC_LundenHand"))
        yield from until(lambda: hand and hand.get_editor_property("HallReady"), deadline, "Hall did not load")
        hall_items = list(hand.get_editor_property("HallItems"))

        def hall_places():
            return [hand.get_editor_property("ItemPlaces")[i] for i in hall_items]

        hall_floor = [hand.get_editor_property("ItemHomeSlots")[i] for i in hall_items]
        need(hall_places() == hall_floor, "Fresh hall items should start on the floor")

        items = list(hand.get_editor_property("LaundryItems"))
        shelves = list(hand.get_editor_property("LaundryShelves"))
        tags = [str(hand.get_editor_property("ItemTags")[i]) for i in items]
        world_slots = hand.get_editor_property("StoreWorld")
        slot_rotations = hand.get_editor_property("StoreWorldRot")
        need(len(items) == 3 and len(shelves) >= 3, "The fixture needs three garments and at least three shelves")

        def actor(tag):
            matches = u.GameplayStatics.get_all_actors_with_tag(world, tag)
            need(len(matches) == 1, f"Expected exactly one actor tagged {tag}, found {len(matches)}")
            return matches[0]

        boxes = [actor("carry:" + tag) for tag in tags]
        garments = [box.get_attach_parent_actor() for box in boxes]
        measurements = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
        carry = measurements["interaction"]["carry"]

        def pause(seconds):
            settled = time.monotonic() + seconds
            yield from until(lambda: time.monotonic() >= settled, deadline, "Camera did not settle")

        def garment_places():
            return [hand.get_editor_property("ItemPlaces")[i] for i in items]

        # Leave one already on the second shelf. Take the other two, so one is held and one is in a pocket.
        kept_shelf = shelves[1]
        hand.call_method("Unsettle", (items[0],))
        garments[0].set_actor_location_and_rotation(world_slots[kept_shelf], slot_rotations[kept_shelf], False, True)
        hand.call_method("Settle", (items[0], garments[0], kept_shelf))
        hand.call_method("RememberSlot", (items[0], kept_shelf))
        pc = pawn.get_controller()
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        for box in reversed(boxes[1:]):
            target = box.get_actor_location()
            floor = max(row["unreal"][2] for row in carry["floors"] if row["unreal"][2] <= target.z + 1)
            back = -70 if target.x > 130 and target.z < 300 else 70
            pawn.set_actor_location(u.Vector(target.x + back, target.y, floor + height + 2), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from pause(0.35)
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), target))
            yield from pause(0.25)
            hand.call_method("Look")
            need(hand.get_editor_property("HitActor") == box and hand.call_method("TryTake"), "Could not take a garment")
        starting_inventory = list(hand.get_editor_property("SlotItems"))
        need(set(items[1:]).issubset(starting_inventory) and hand.get_editor_property("Held") == items[1],
             "The fixture needs a garment held and another pocketed")

        tasks = next(c for c in pawn.get_controller().get_components_by_class(u.ActorComponent)
                     if c.get_class().get_name() == "BPC_LundenTasks_C")
        tasks.call_method("Read")
        need(tasks.call_method("Choose", (["tidyHall", "makeBed", "washDish"],)), "Could not choose the hall task")
        yield from until(lambda: hand.get_editor_property("HallArmed"), deadline, "Hall items not shown")

        capture = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()

        def picture(name, with_ui=False):
            target = PROJECT / "Saved" / "Cleanup2837" / (name + ".png")
            target.parent.mkdir(exist_ok=True)
            target.unlink(missing_ok=True)
            if with_ui:
                u.SystemLibrary.execute_console_command(world, f'shot showui filename="{target.as_posix()}" -nosuffix', pawn.get_controller())
                size = None
            else:
                size = viewport_capture.request(world, target, pawn.get_controller())
            yield from until(target.is_file, deadline, "No picture for " + name)
            viewport_capture.verify(target, size)

        def hall_picture(name):
            if not capture:
                return
            # Same view as test_hallcare and the web comparison in #2899.
            pc = pawn.get_controller()
            pawn.set_actor_location(u.Vector(140, 50, pawn.capsule_component.get_scaled_capsule_half_height() + 2), False, True)
            pawn.character_movement.stop_movement_immediately()
            pc.set_control_rotation(u.Rotator(pitch=-25, yaw=118, roll=0))
            yield from pause(0.8)
            yield from picture(name)

        def check(label, condition, **more):
            need(condition, f"{label} {more}")
            checked.append(label)

        def profile():
            saved = u.GameplayStatics.load_game_from_slot(library.call_method("SlotName", (world,)), 0)
            need(saved, "The profile slot was not written")
            return saved

        def values():
            return dict(profile().get_editor_property("KitchenValues"))

        def wardrobe_picture():
            if not capture:
                return
            name = measurements["interaction"]["laundry"]["wardrobes"][0]
            store = next(row for row in carry["stores"] if row["id"] == name)
            facing = u.Vector(*store["slots"][0]["axes"]["y"])
            at = world_slots[shelves[0]]
            door = next(row for row in measurements["doors"] if row.get("kind") == "wardrobe"
                        and (u.Vector(*row["closedCentre"]["unreal"]) - at).length() < 90)
            actor("interact:" + door["id"]).call_method("OpenDoor")
            actor("interact:light_fixture_l1_x162_z500").call_method("OpenDoor")
            pc = pawn.get_controller()
            move = pawn.character_movement
            move.set_editor_property("gravity_scale", 0.0, u.PropertyAccessChangeNotifyMode.NEVER)
            floor = max(row["unreal"][2] for row in carry["floors"] if row["unreal"][2] < at.z)
            height = pawn.capsule_component.get_scaled_capsule_half_height()
            pawn.set_actor_location(u.Vector(at.x, at.y, floor + height + 67) + facing * 80, False, True)
            move.stop_movement_immediately()
            yield from pause(0.8)
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), at))
            yield
            yield from picture("wardrobe-after")
            move.set_editor_property("gravity_scale", 1.0, u.PropertyAccessChangeNotifyMode.NEVER)

        def make_mess():
            mess.call_method("AddMess", (0, pawn.get_actor_location(), 1.0, 0, 0))
            mess.set_editor_property("Wipes", 3)
            mess.set_editor_property("DustBin", mess.get_editor_property("DustCapacity"))
            mess.set_editor_property("FullSaid", True)
            mess.call_method("MeterTick")
            need(mess.get_editor_property("MeterPercent") == 1, "The fixture needs a full meter")
            dish = str(list(dishes.get_editor_property("ItemTags"))[0])
            need(dishes.call_method("Soil", (dish, 2)), "Soil did not make the dish dirty")
            hob.set_editor_property("Dirty", True)
            waste.set_editor_property("Amount", [2.0, 1.0, 0.0])
            bags = [0.0] * len(waste.get_editor_property("BagAmount"))
            bags[1] = 3.0
            bags[4] = 2.0
            waste.set_editor_property("BagAmount", bags)
            waste.set_editor_property("NoBag", [False, True, False])
            cap = drinks.get_editor_property("GlassCap")
            ml = [0.0] * len(drinks.get_editor_property("GlassMl"))
            ml[0], ml[1] = cap / 2, cap
            drinks.set_editor_property("GlassMl", ml)
            drinks.set_editor_property("MilkMl", 0.0)
            drinks.set_editor_property("Away", False)
            n = len(laundry.get_editor_property("State"))
            laundry.set_editor_property("State", [2] * n)  # dirty and wet
            laundry.set_editor_property("Phase", [1] + list(laundry.get_editor_property("Phase"))[1:])
            laundry.set_editor_property("Left", [999.0] + list(laundry.get_editor_property("Left"))[1:])
            beds.call_method("Rumple", (0,))
            # #3354: the dirty dish and both glasses lie away from their slots (on the floor by the player)
            names = [str(t) for t in hand.get_editor_property("ItemTags")]
            for n, ident in enumerate((dish, *[str(g) for g in list(drinks.get_editor_property("GlassIds"))[:2]])):
                i = names.index(ident)
                thing = actor("carry:" + ident).get_attach_parent_actor()
                hand.call_method("Unsettle", (i,))
                thing.detach_from_actor(u.DetachmentRule.KEEP_WORLD, u.DetachmentRule.KEEP_WORLD, u.DetachmentRule.KEEP_WORLD)
                spot = pawn.get_actor_location() + u.Vector(60, -30 + 30 * n, -pawn.capsule_component.get_scaled_capsule_half_height())
                thing.set_actor_location(spot, False, True)
            return dish, cap

        dish, cap = make_mess()
        need(len(mess.get_editor_property("Locs")) >= 1 and beds.get_editor_property("Rumpled"), "The mess was not made")
        discards = drinks.get_editor_property("Discards")
        check("the smaller code runs at home", room.call_method("RunLine", (SMALL,)))
        check("its answer is the web's", room.get_editor_property("ChatNotice") == CODES[SMALL],
              notice=room.get_editor_property("ChatNotice"))
        check("crumbs and dust gone, the cloth rinsed", not mess.get_editor_property("Locs") and mess.get_editor_property("Wipes") == 0)
        check("vacuum emptied and full notice rearmed", mess.get_editor_property("DustBin") == 0
              and not mess.get_editor_property("FullSaid") and mess.get_editor_property("MeterPercent") == 0)
        check("the dishes clean", set(dishes.get_editor_property("Levels")) == {0}, levels=list(dishes.get_editor_property("Levels")))
        names = [str(t) for t in hand.get_editor_property("ItemTags")]
        places, homes = hand.get_editor_property("ItemPlaces"), hand.get_editor_property("ItemHomeSlots")
        home = [places[names.index(t)] == homes[names.index(t)] for t in (dish, *[str(g) for g in list(drinks.get_editor_property("GlassIds"))[:2]])]
        check("the washed dish and the emptied glass back in their slots, the full glass left", home == [True, True, False], home=home)
        check("the pan clean", not hob.get_editor_property("Dirty"))
        check("the bins empty with bags, no tied bag", list(waste.get_editor_property("Amount")) == [0, 0, 0]
              and not any(waste.get_editor_property("BagAmount")) and not any(waste.get_editor_property("NoBag")))
        ml = list(drinks.get_editor_property("GlassMl"))
        check("the half glass emptied, the full one kept", ml[0] == 0 and abs(ml[1] - cap) < .01, ml=ml[:2])
        check("the empty carton thrown away", drinks.get_editor_property("Away")
              and drinks.get_editor_property("Discards") == discards + 1
              and drinks.get_editor_property("MilkMl") == drinks.get_editor_property("MilkFull"))
        check("the laundry and the beds are left", set(laundry.get_editor_property("State")) == {2}
              and laundry.get_editor_property("Phase")[0] == 1 and len(beds.get_editor_property("Rumpled")) >= 1)
        check("smaller cleanup leaves the hall floor alone", hall_places() == hall_floor)
        check("smaller cleanup leaves laundry where it is", garment_places() == [kept_shelf, -1, -1]
              and list(hand.get_editor_property("SlotItems")) == starting_inventory)
        kept = values()
        check("the profile holds the clean home", kept.get("l1007.mess.n") == 0 and kept.get("l1007.cloth.wipes") == 0
              and kept.get("l1007.dishes." + dish) == 0 and kept.get("l1007.waste.food.amount") == 0, values={
                  k: v for k, v in kept.items() if k.startswith(("l1007.mess.n", "l1007.cloth", "l1007.dishes.", "l1007.waste.food"))})

        yield from hall_picture("hall-before")
        make_mess()
        check("the larger code runs at home", room.call_method("RunLine", (" /" + LARGE.upper() + " ",)))
        check("its answer", room.get_editor_property("ChatNotice") == CODES[LARGE])
        check("it also does the smaller code's part", not mess.get_editor_property("Locs") and not hob.get_editor_property("Dirty")
              and set(dishes.get_editor_property("Levels")) == {0})
        check("vacuum emptied and full notice rearmed", mess.get_editor_property("DustBin") == 0
              and not mess.get_editor_property("FullSaid") and mess.get_editor_property("MeterPercent") == 0)
        check("the laundry clean, dry and folded", set(laundry.get_editor_property("State")) == {CLEAN | FOLDED},
              state=list(laundry.get_editor_property("State")))
        check("the machines idle", set(laundry.get_editor_property("Phase")) == {0})
        expected = [kept_shelf, shelves[0], shelves[2]]
        check("shelved garment stays and the others take the first suitable free shelves",
              garment_places() == expected, places=garment_places(), expected=expected)
        check("the garments are visible at the shelf poses and no longer carried",
              all((thing.get_actor_location() - world_slots[slot]).length() < 1 and not thing.get_editor_property("hidden")
                  for thing, slot in zip(garments, expected))
              and all(box.get_actor_enable_collision() for box in boxes)
              and hand.get_editor_property("Held") == -1 and not any(i in hand.get_editor_property("SlotItems") for i in items))
        check("only the folded meshes are visible",
              all(not actor.get_editor_property("hidden") for actor in laundry.get_editor_property("Folds"))
              and all(actor.get_editor_property("hidden") for parts in ("Bodies", "Dirts") for actor in laundry.get_editor_property(parts)))
        saved = profile()
        poses = dict(saved.get_editor_property("HomeTransforms"))
        check("the new shelf poses and emptied inventory are saved together",
              all((poses["L_Lunden:" + tag].translation - world_slots[slot]).length() < 1 for tag, slot in zip(tags, expected))
              and not saved.get_editor_property("InventorySlots") and not saved.get_editor_property("HandItems"))
        away = hall_places()
        check("hall items put into separate tidy slots", len(set(away)) == 2 and
              all(slot in hand.get_editor_property("HallTidySlots") for slot in away), places=away)
        yield from until(lambda: hand.get_editor_property("HallHung"), deadline, "The tidied jacket did not hang")
        yield from hall_picture("hall-after")
        record = tasks.call_method("LoadTasks")
        check("shortcut awards no hall goals", not any(str(g).startswith("tidyHall.")
              for g in record.get_editor_property("Goals")))
        check("every bed made", not beds.get_editor_property("Rumpled"), rumpled=list(beds.get_editor_property("Rumpled")))
        kept = values()
        check("the profile holds them", not [k for k, v in kept.items() if k.startswith("l1007.bed.rumpled.") and v > .5])
        yield from wardrobe_picture()
        vacuum_tag = measurements["interaction"]["mess"]["vacuum"]["id"]
        vacuum_index = [str(t) for t in hand.get_editor_property("ItemTags")].index(vacuum_tag)
        vacuum_box = actor("carry:" + vacuum_tag)
        hand.call_method("Take", (vacuum_index, vacuum_box.get_attach_parent_actor(), vacuum_box))
        mess.set_editor_property("DustBin", mess.get_editor_property("DustCapacity"))
        mess.call_method("MeterTick")
        check("full meter visible in hand", mess.get_editor_property("MeterShown")
              and mess.get_editor_property("MeterPercent") == 1)
        if capture:
            yield from pause(0.35)
            yield from picture("meter-before", with_ui=True)
        room.call_method("RunLine", (SMALL,))
        check("empty meter stays visible in hand", mess.get_editor_property("MeterShown")
              and mess.get_editor_property("MeterPercent") == 0 and hand.get_editor_property("Held") == vacuum_index)
        if capture:
            yield from pause(0.35)
            yield from picture("meter-after", with_ui=True)
        u.log("LUNDEN_CLEANUP_TEST checks=" + str(len(checked)) + " " + "; ".join(checked))
        u.log("LUNDEN_CLEANUP_TEST_OK")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, UWS)
