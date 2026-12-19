"""#2898: the bins under the sink, the tied bag and the drop-off with the normal E, in PIE on L_Lunden.

1. A profile with a coffee value: every bin starts empty with its bag; the bags hidden.
2. The fridge's cheese taken with E stands in for waste: it gets the hook's tag waste:package (#2912's milk carton will
   carry the same). E at Matavfall is refused ("Det där → Förpackningar", strictSorting) and it stays in the hand; with the
   name tag name:osten on its root component the refusal names it ("Osten → Förpackningar"); E at Förpackningar throws it
   in (amount +2, one package part, the hand sends it home).
3. E with a free hand at Förpackningar ties the bag: the bag of that sort is in the hand with the amount and parts, the
   bin empty and without a bag. E with the bag at Matavfall: "Det där ska inte slängas". The bag is put down; E at the
   bin without a bag puts a new one in.
4. Restart: the bins and the bag as they were (the bag out with its amount), the coffee value kept.
5. The bag taken again and put in a pocket (another place of the hand): hidden, not in the hand. A cloth wipe now (the
   mess's WipeCount) does not complete the rubbish goal: the kitchen has rubbish.
6. Restart: the pocketed bag stays hidden in its place; selected again it is in the hand and shows.
7. Carried to the portik: E at the food container refuses ("Förpackningspåsen → Förpackningar"), E at the package
   container empties it (RubbishOut 1, the bag hidden, the hand free); its lid lifts and drops shut with one thud
   (Shuts). A wipe now, with no rubbish left, counts as the quiet rubbish goal (Quiet 1, src/tasks.js hasRubbish).
Writes Saved/Waste2898/result.json (+ PNGs with a GPU); logs LUNDEN_WASTE_TEST_OK.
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
from png_export import export_png
import save_isolation

MEASURE = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]
SPEC = MEASURE["waste"]
UWS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "Waste2898"
MAP = "/Game/Lunden/Maps/L_Lunden"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
SAVE_LIBRARY = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
CHEESE = "furn_life_fridge_0"
COFFEE_WATER = "l1007.coffee.Water"
FOOD, PACKAGE = 0, 1
MESS = "/Game/Lunden/Kitchen/BP_LundenMess.BP_LundenMess_C"


def stat_counters(world):
    """#2876: the local player's statistics counters (BPC_LundenStats on the controller, its slot's Counters)."""
    pc = u.GameplayStatics.get_player_controller(world, 0)
    stats = next((x for x in pc.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenStats_C"), None)
    return {str(k): int(v) for k, v in stats.call_method("LoadStats").get_editor_property("Counters").items()} if stats else {}


def task_goals(world):
    """#2898: the local player's completed task goals (BPC_LundenTasks.LoadTasks Goals, "task.goal")."""
    pc = u.GameplayStatics.get_player_controller(world, 0)
    tasks = next((x for x in pc.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenTasks_C"), None)
    return [str(x) for x in tasks.call_method("LoadTasks").get_editor_property("Goals")] if tasks else []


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
    yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= end, time.monotonic() + 30, "PIE clock stalled")


def press(world, pc, key="E"):
    u.SystemLibrary.execute_console_command(world, f"Input.+key {key} 1", pc)
    yield
    u.SystemLibrary.execute_console_command(world, f"Input.-key {key}", pc)
    yield from seconds(world, .3)


def photo(world, where, target, name):
    view = one(world, "test:2898-camera")
    view.set_actor_location_and_rotation(where, u.MathLibrary.find_look_at_rotation(where, target), False, True)
    comp = view.capture_component2d
    rt = u.RenderingLibrary.create_render_target2d(world, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
    rt.set_editor_property("target_gamma", 2.2)
    pawn = u.GameplayStatics.get_player_character(world, 0)
    comp.set_editor_properties({"texture_target": rt, "always_persist_rendering_state": True,
                                "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                "hidden_actors": [view, pawn, *pawn.get_attached_actors()], "fov_angle": 60.0})
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(24):
        comp.capture_scene()
    (OUT / (name + ".png")).unlink(missing_ok=True)
    export_png(u.RenderingLibrary.export_render_target, world, rt, OUT, name, 960, 600)


def hidden(actor):
    """AActor::bHidden (SetActorHiddenInGame)."""
    for name in ("hidden", "bHidden"):
        try:
            return bool(actor.get_editor_property(name))
        except Exception:
            continue
    return bool(actor.is_hidden_ed())


def vec(values):
    return u.Vector(*values)


u.AutomationScheduler.set_latent_command_timeout(400)


@u.AutomationScheduler.add_latent_command
def run():
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    need(source_world, "Compose L_Lunden first")
    hand_cls = u.load_class(None, HAND)
    need(hand_cls, "Build the hand first")
    library = u.get_default_object(u.load_class(None, SAVE_LIBRARY))
    OUT.mkdir(parents=True, exist_ok=True)
    sky = one(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Hour": 13, "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        capture = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        capture.tags = [u.Name("test:2898-camera")]
        capture.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    isolation = save_isolation.isolate()
    checked = []
    report = {"engine": u.SystemLibrary.get_engine_version(), "checks": checked}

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
        waste = yield from until(lambda: (u.GameplayStatics.get_all_actors_with_tag(world, "lunden:waste") or [None])[0],
                                 deadline, "No waste actor (compose L_Lunden with Level_l1007_waste)")
        yield from until(lambda: hand.get_editor_property("HomeReady") and waste.get_editor_property("Loaded"),
                         deadline, "The hand or the waste did not initialize")
        pc = pawn.get_controller()
        if RHI:
            one(world, "lunden:sky").call_method("UpdateSky")
        return world, pawn, pc, hand, waste

    def profile_call(method, *args):
        return library.call_method(method, (*args, UWS.get_game_world() or source_world))

    def saved_values():
        saved = u.GameplayStatics.load_game_from_slot(profile_call("SlotName"), 0)
        need(saved, "The profile slot was not written")
        return dict(saved.get_editor_property("KitchenValues"))

    def state(waste):
        return {name: list(waste.get_editor_property(name)) for name in ("Amount", "NoBag", "Parts", "BagAmount", "BagParts")}

    def look(world, pawn, pc, pos, floor, point):
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(pos[0], pos[1], floor + half + 4), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(world, .4)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), point))
        yield from seconds(world, .3)

    def aim(world, pawn, pc, hand, target, front, floor, accepts):
        """Stand in front of `target` (front: a horizontal unit vector out of it) and look at it until the hand's ray
        meets what `accepts` takes."""
        side = u.Vector(-front.y, front.x, 0)
        for out, across in ((75, 0), (60, 0), (90, 0), (70, -25), (70, 25), (55, -15), (55, 15), (100, 0)):
            spot = target + front * out + side * across
            yield from look(world, pawn, pc, (spot.x, spot.y), floor, target)
            hand.call_method("Look")
            if accepts(hand.get_editor_property("HitActor")):
                return
        raise RuntimeError(f"Could not aim a normal hand ray at {target} (last hit {hand.get_editor_property('HitActor')})")

    bins = SPEC["bins"]
    front_of = lambda row: u.Vector(row["axes"]["y"][0], row["axes"]["y"][1], 0).normal()  # noqa: E731
    floor = bins[0]["base"][2] - 12  # (the bins stand on the cabinet's bottom over the plinth)

    def at_bin(world, pawn, pc, hand, waste, k):
        row, box = bins[k], list(waste.get_editor_property("BinBoxes"))[k]
        target = box.get_actor_location()
        for front in (front_of(row), front_of(row) * -1):
            try:
                yield from aim(world, pawn, pc, hand, target, front, floor, lambda hit: hit == box)
                return
            except RuntimeError:
                continue
        raise RuntimeError(f"Could not aim at the {row['sort']} bin")

    def open_sink(world):
        """The doors in front of the bins (their pivots within reach of the bins' row) open."""
        centre = vec(bins[1]["base"])
        opened = 0
        for actor in u.GameplayStatics.get_all_actors_of_class(world, u.Actor):
            if any(str(t).startswith("interact:") for t in actor.tags) and actor.get_actor_location().distance(centre) < 70:
                try:
                    actor.call_method("OpenDoor")
                    opened += 1
                except Exception:  # (not a door)
                    pass
        return opened

    try:
        prior = profile_call("LoadSave")
        prior.set_editor_property("KitchenValues", {COFFEE_WATER: .25})
        need(profile_call("WriteSave", prior), "Could not seed the profile")
        world, pawn, pc, hand, waste = yield from play()
        s = state(waste)
        check("every bin starts empty with its bag, no bag out", s["Amount"] == [0, 0, 0] and s["NoBag"] == [False] * 3
              and s["BagAmount"] == [0, 0, 0])
        check("the bags are hidden until tied", all(hidden(b) for b in waste.get_editor_property("Bags")))
        report["doors"] = open_sink(world)
        check("the sink cabinet's doors open", report["doors"] >= 1)
        yield from seconds(world, 1.2)
        # the cheese from the fridge stands in for waste: the hook's tag
        cheese_item = next(i for i in MEASURE["carry"]["items"] if i["id"] == CHEESE)
        fridge = one(world, "interact:" + cheese_item["store"]["front"])
        fridge.call_method("OpenDoor")
        yield from seconds(world, 1.2)
        cheese, grab = one(world, CHEESE), one(world, "carry:" + CHEESE)
        spot = grab.get_actor_location()
        for front in (u.Vector(-1, 0, 0), u.Vector(1, 0, 0), u.Vector(0, -1, 0), u.Vector(0, 1, 0)):
            try:
                yield from aim(world, pawn, pc, hand, spot, front, floor, lambda hit: hit == grab)
                break
            except RuntimeError:
                continue
        yield from press(world, pc)
        check("normal E takes the cheese", hand.get_editor_property("HeldActor") == cheese)
        cheese.tags = [*cheese.tags, u.Name("waste:package")]
        if RHI:
            base = vec(bins[1]["base"])
            photo(world, base + front_of(bins[1]) * 70 + u.Vector(0, 0, 75), base, "bins-open")
        yield from at_bin(world, pawn, pc, hand, waste, FOOD)
        yield from press(world, pc)
        check("strict sorting refuses a package at Matavfall, it stays in the hand",
              hand.get_editor_property("HeldActor") == cheese and state(waste)["Amount"] == [0, 0, 0]
              and waste.get_editor_property("LastRefusal") == "Det där → Förpackningar",
              refusal=waste.get_editor_property("LastRefusal"))
        # #2898: a thing with a name tag on its root component is named in the refusal (cooking.js "Gurkänden → Matavfall")
        root = cheese.root_component
        root.component_tags = [*root.component_tags, u.Name("name:osten")]
        yield from press(world, pc)
        check("#2898: the refusal names the thing", hand.get_editor_property("HeldActor") == cheese
              and waste.get_editor_property("LastRefusal") == "Osten → Förpackningar",
              refusal=waste.get_editor_property("LastRefusal"))
        root.component_tags = [t for t in root.component_tags if str(t) != "name:osten"]
        yield from at_bin(world, pawn, pc, hand, waste, PACKAGE)
        yield from press(world, pc)
        s = state(waste)
        check("E at Förpackningar throws it in: amount +2, one package part, the hand free",
              s["Amount"] == [0, 2, 0] and s["Parts"][PACKAGE * 3 + PACKAGE] == 1 and hand.get_editor_property("Held") < 0, state=s)
        cheese.tags = [t for t in cheese.tags if str(t) != "waste:package"]
        check("the throw is saved at once", saved_values().get("l1007.waste.package.amount") == 2)
        if RHI:
            base = vec(bins[1]["base"])
            photo(world, base + front_of(bins[1]) * 70 + u.Vector(0, 0, 75), base, "bin-filled")
        yield from press(world, pc)  # (free hand, still aimed at Förpackningar)
        s, bag = state(waste), list(waste.get_editor_property("Bags"))[PACKAGE]
        check("E with a free hand ties the bag: in the hand with the amount and parts, the bin empty without a bag",
              hand.get_editor_property("HeldActor") == bag and s["BagAmount"][PACKAGE] == 2
              and s["BagParts"][PACKAGE * 3 + PACKAGE] == 1 and s["Amount"][PACKAGE] == 0
              and s["Parts"][PACKAGE * 3 + PACKAGE] == 0 and s["NoBag"][PACKAGE], state=s)
        check("the tied bag shows", not hidden(bag))
        if RHI:
            eye = pc.player_camera_manager.get_camera_location()
            photo(world, eye + u.Vector(0, 0, 5) - front_of(bins[1]) * 25, bag.get_actor_location(), "bag-in-hand")
        yield from at_bin(world, pawn, pc, hand, waste, FOOD)
        yield from press(world, pc)
        check("the bag is no waste for a bin", hand.get_editor_property("HeldActor") == bag
              and waste.get_editor_property("LastRefusal") == SPEC["texts"]["notWaste"])
        # put the bag down on the kitchen floor in front of the sink (a few spots: the first the hand accepts)
        f = front_of(bins[1])
        tries = []
        for out, across in ((80, 45), (80, -45), (100, 0), (70, 70), (70, -70), (120, 30)):
            down = vec(bins[1]["base"]) + f * out + u.Vector(-f.y, f.x, 0) * across
            down.z = floor
            yield from look(world, pawn, pc, (down.x + f.x * 80, down.y + f.y * 80), floor, down)
            hand.call_method("Look")
            hit = hand.get_editor_property("HitActor")
            yield from press(world, pc)
            tries.append((hit.get_actor_label() if hit else None, hand.get_editor_property("Held")))
            if hand.get_editor_property("Held") < 0:
                break
        report["putDown"] = tries
        check("the bag is put down", hand.get_editor_property("Held") < 0 and not hidden(bag), tries=tries,
              refusal=waste.get_editor_property("LastRefusal"))
        placed = bag.get_actor_location()
        yield from at_bin(world, pawn, pc, hand, waste, PACKAGE)
        yield from press(world, pc)
        check("E at the bin without a bag puts a new one in", not state(waste)["NoBag"][PACKAGE]
              and waste.get_editor_property("NewBags") == 1)
        check("#2898: tying the bag and the new one rustle (sfx.rustle twice)", waste.get_editor_property("Rustles") == 2
              and waste.get_editor_property("RustleSound").get_name() == "SW_LundenWasteRustle",
              rustles=waste.get_editor_property("Rustles"))
        LEVELS.editor_request_end_play()
        yield from until(lambda: not UWS.get_game_world(), time.monotonic() + 35, "PIE did not exit")
        world, pawn, pc, hand, waste = yield from play()
        yield from seconds(world, .5)
        s, bag = state(waste), list(waste.get_editor_property("Bags"))[PACKAGE]
        check("after a restart the bins and the bag are as they were",
              s["Amount"] == [0, 0, 0] and s["NoBag"] == [False] * 3 and s["BagAmount"] == [0, 2, 0]
              and s["BagParts"][PACKAGE * 3 + PACKAGE] == 1, state=s)
        check("the bag is out where it was put down", not hidden(bag) and bag.get_actor_location().distance(placed) < 5,
              at=str(bag.get_actor_location()), placed=str(placed))
        check("the coffee value survives the waste's writes", abs(saved_values().get(COFFEE_WATER, 0) - .25) < .001)
        bag_grab = one(world, "carry:waste-bag-package")
        yield from aim(world, pawn, pc, hand, bag_grab.get_actor_location(), front_of(bins[1]), floor, lambda hit: hit == bag_grab)
        yield from press(world, pc)
        check("E takes the bag again", hand.get_editor_property("HeldActor") == bag)
        # #2898: the bag goes into a pocket (the hand's next place), hidden there
        place = hand.get_editor_property("ActiveSlot")
        held = hand.get_editor_property("Held")
        pocketable = bool(list(hand.get_editor_property("Pocketable"))[held]) if held >= 0 else None
        selected = hand.call_method("SelectSlot", ((place + 1) % 5,))
        pocket = {"pocketable": pocketable, "selected": selected, "place": place, "held": str(hand.get_editor_property("HeldActor")), "hidden": hidden(bag),
                  "inPocket": waste.call_method("InPocket", (bag,))}
        check("#2898: the bag goes into a pocket", selected and hand.get_editor_property("Held") < 0 and hidden(bag)
              and pocket["inPocket"], **pocket)
        mess = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, MESS))
        check("the kitchen's mess is there (its cloth wipes count)", len(mess) == 1)
        yield from seconds(world, .7)
        mess[0].set_editor_property("WipeCount", mess[0].get_editor_property("WipeCount") + 1)
        yield from seconds(world, .8)
        check("#2898: a wipe while the kitchen has rubbish does not complete the rubbish goal",
              waste.get_editor_property("Quiet") == 0, quiet=waste.get_editor_property("Quiet"))
        LEVELS.editor_request_end_play()
        yield from until(lambda: not UWS.get_game_world(), time.monotonic() + 35, "PIE did not exit")
        world, pawn, pc, hand, waste = yield from play()
        yield from seconds(world, .8)
        bag = list(waste.get_editor_property("Bags"))[PACKAGE]
        check("#2898: after a restart the pocketed bag stays hidden in its place", hidden(bag)
              and state(waste)["BagAmount"] == [0, 2, 0] and waste.call_method("InPocket", (bag,)))
        slot = list(hand.get_editor_property("SlotActors")).index(bag)
        hand.call_method("SelectSlot", (slot,))
        yield from seconds(world, .2)
        check("#2898: selected again the bag is in the hand and shows", hand.get_editor_property("HeldActor") == bag
              and not hidden(bag))
        # (#2898: today's set holds resetKitchen, so its rubbish goal can be completed at the drop-off)
        tasks = next(x for x in pc.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenTasks_C")
        check("today's set can hold resetKitchen", tasks.call_method("Choose", (["resetKitchen", "washDish", "makeBed"],)))
        drops, containers = list(waste.get_editor_property("DropBoxes")), SPEC["containers"]
        ground = containers[0]["base"][2]

        def at_container(k):
            box = drops[k]
            for front in (front_of(containers[k]), front_of(containers[k]) * -1):
                try:
                    yield from aim(world, pawn, pc, hand, box.get_actor_location(), front, ground, lambda hit: hit == box)
                    return
                except RuntimeError:
                    continue
            raise RuntimeError(f"Could not aim at the {containers[k]['sort']} container")

        yield from at_container(FOOD)
        yield from press(world, pc)
        check("the food container refuses the package bag", hand.get_editor_property("HeldActor") == bag
              and waste.get_editor_property("LastRefusal") == "Förpackningspåsen → Förpackningar",
              refusal=waste.get_editor_property("LastRefusal"))
        if RHI:
            base = vec(containers[1]["base"])
            photo(world, base + front_of(containers[1]) * 260 + u.Vector(0, 0, 150), base + u.Vector(0, 0, 60), "dropoff")
        yield from at_container(PACKAGE)
        hinge = list(waste.get_editor_property("Hinges"))[PACKAGE]
        lid = hinge.get_attached_actors()[0]
        closed = lid.get_actor_location().z
        yield from press(world, pc)  # (press waits 0.3 s: the lid is about a third of the way through its swing)
        swing = {"risenCm": lid.get_actor_location().z - closed, "roll": hinge.get_actor_rotation().roll}
        report["lidSwing"] = swing
        if RHI:
            base = vec(containers[1]["base"])
            along = u.Vector(*containers[1]["axes"]["x"])  # (from the side: the player stands in front of it)
            photo(world, base + front_of(containers[1]) * 160 + along * 190 + u.Vector(0, 0, 150), base + u.Vector(0, 0, 90), "lid-up")
        check("#2898: the container's lid lifts", swing["risenCm"] > 8, **swing)
        s = state(waste)
        check("the package container takes it: emptied once, the hand free, the bag hidden",
              s["BagAmount"] == [0, 0, 0] and waste.get_editor_property("RubbishOut") == 1
              and hand.get_editor_property("Held") < 0 and hidden(bag), state=s)
        check("the emptied bag is saved", saved_values().get("l1007.waste.package.bag") == 0)
        check("#2876: the statistics count one bag out", stat_counters(world).get("rubbishOut") == 1, counters=stat_counters(world))
        check("#2898: the container's lid sounds once and the bag with something in it completes resetKitchen.rubbish",
              waste.get_editor_property("Lids") == 1 and waste.get_editor_property("LidSound").get_name() == "SW_LundenWasteLid"
              and "resetKitchen.rubbish" in task_goals(world), lids=waste.get_editor_property("Lids"), goals=task_goals(world))
        yield from seconds(world, 1.0)
        check("#2898: the lid drops shut with one thud", waste.get_editor_property("Shuts") == 1
              and abs(lid.get_actor_location().z - closed) < 0.5 and list(waste.get_editor_property("LidT"))[PACKAGE] == 0
              and waste.get_editor_property("ShutSound").get_name() == "SW_LundenWasteShut",
              shuts=waste.get_editor_property("Shuts"), z=lid.get_actor_location().z - closed)
        mess = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, MESS))[0]
        mess.set_editor_property("WipeCount", mess.get_editor_property("WipeCount") + 1)
        yield from seconds(world, .8)
        check("#2898: a wipe with no rubbish left counts as the quiet rubbish goal (hasRubbish)",
              waste.get_editor_property("Quiet") == 1, quiet=waste.get_editor_property("Quiet"))
        (OUT / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_WASTE_TEST " + json.dumps(report))
        u.log("LUNDEN_WASTE_TEST_OK")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, UWS)
