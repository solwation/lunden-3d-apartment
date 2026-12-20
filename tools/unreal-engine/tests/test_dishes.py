"""#2651: wash a dirty plate up by hand at the running kitchen tap with the normal E, in PIE on L_Lunden.

1. A profile saved with a dirty drinking glass (l1007.dishes.<id> = 2) and a coffee value: the glass restores dirty and
   tinted, every other washable thing clean; the coffee value survives every dishes write.
2. The plates' cabinet opened; the top plate (slot 2) soiled (Soil, the hook of the eating flow still to come), shown tinted; E takes it.
3. At the kitchen tap, closed: E turns it on (the plate stays in the hand). E starts the scrub: nothing before
   LIFE.wash.seconds, then clean, saved as 0, Washed 1, and today's washDish.wash and resetKitchen.dishes registered.
4. E with the clean plate turns the tap off; E at the cabinet puts the plate back (untinted).
5. Restart: the plate clean, the glass still dirty and tinted.
#2910: "tinted" is now the web's dirt (the plate's smear, the glass's film: overlay meshes shown at their level). E with
the dirty plate at its open cabinet is refused ("Diska den först") and the plate stays in the hand; the scrub moves the
plate in the hand and plays the scrub sound (Heard), and puts it back after. After the restart a second, soiled glass is
refused at the running tap while the save gives it milk ("Häll ut mjölken först"), then washed clean, its film gone.
#2910: a sip soils a coffee cup, the cupboard refuses it, and its dirty state survives a reload. Pour it out at the
sink before washing and returning it. The paired cup close-ups show the ring before and after the wash.
Writes Saved/Dishes2651/result.json (+ PNGs with a GPU); logs LUNDEN_DISHES_TEST_OK.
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
CONTRACT = json.loads((TOOLS / "dishes-contract.json").read_text(encoding="utf-8"))
UWS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "Dishes2651"
MAP = "/Game/Lunden/Maps/L_Lunden"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
DISHES = "/Game/Lunden/Dishes/BPC_LundenDishes.BPC_LundenDishes_C"
TASKS = "/Game/Lunden/Tasks/BPC_LundenTasks.BPC_LundenTasks_C"
SAVE_LIBRARY = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
PLATE, GLASS, GLASS2 = "furn_life_plates_2", "furn_life_glasses_1", "furn_life_glasses_2"
KEY = "l1007.dishes."
MILK = "l1007.drinks."
COFFEE_WATER = "l1007.coffee.Water"
CUP = MEASURE["coffee"]["cups"][0]["id"]
PICK = ["washDish", "resetKitchen", "makeBed"]


def stat_counters(world):
    """#2876: the local player's statistics counters (BPC_LundenStats on the controller, its slot's Counters)."""
    pc = u.GameplayStatics.get_player_controller(world, 0)
    stats = next((x for x in pc.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenStats_C"), None)
    return {str(k): int(v) for k, v in stats.call_method("LoadStats").get_editor_property("Counters").items()} if stats else {}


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


def photo(world, where, target, name, hide_avatar=False):
    view = one(world, "test:2651-camera")
    view.set_actor_location_and_rotation(where, u.MathLibrary.find_look_at_rotation(where, target), False, True)
    comp = view.capture_component2d
    rt = u.RenderingLibrary.create_render_target2d(world, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
    rt.set_editor_property("target_gamma", 2.2)
    pawn = u.GameplayStatics.get_player_character(world, 0)
    hidden = [view, pawn]
    if hide_avatar:
        avatar = u.load_class(None, "/Game/Lunden/Avatar/Rig/BP_LundenAvatar.BP_LundenAvatar_C")
        if avatar:
            hidden.extend(u.GameplayStatics.get_all_actors_of_class(world, avatar))
    comp.set_editor_properties({"texture_target": rt, "always_persist_rendering_state": True,
                                "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                "hidden_actors": hidden, "fov_angle": 55.0})
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(24):
        comp.capture_scene()
    (OUT / (name + ".png")).unlink(missing_ok=True)
    export_png(u.RenderingLibrary.export_render_target, world, rt, OUT, name, 960, 600)


u.AutomationScheduler.set_latent_command_timeout(300)


@u.AutomationScheduler.add_latent_command
def run():
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    need(source_world, "Compose L_Lunden first")
    hand_cls, dishes_cls, tasks_cls = (u.load_class(None, p) for p in (HAND, DISHES, TASKS))
    need(hand_cls and dishes_cls and tasks_cls, "Build the hand, dishes and tasks components first")
    library = u.get_default_object(u.load_class(None, SAVE_LIBRARY))
    OUT.mkdir(parents=True, exist_ok=True)
    sky = one(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Hour": 13, "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        capture = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        capture.tags = [u.Name("test:2651-camera")]
        capture.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    isolation = save_isolation.isolate()
    checked = []
    report = {"engine": u.SystemLibrary.get_engine_version(), "checks": checked}

    def check(label, condition, **more):
        need(condition, f"{label} {more}")
        checked.append(label)

    def play():
        LEVELS.editor_request_begin_play()
        deadline = time.monotonic() + 60
        world = yield from until(UWS.get_game_world, deadline, "No PIE world")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), deadline, "No production pawn")
        hand, dishes = pawn.get_component_by_class(hand_cls), pawn.get_component_by_class(dishes_cls)
        need(hand and dishes, "The production character is missing the hand or the registered dishes component")
        try:
            yield from until(lambda: hand.get_editor_property("HomeReady") and dishes.get_editor_property("Ready"),
                             deadline, "The hand or the dishes did not initialize")
        except RuntimeError:
            raise RuntimeError(f"Not ready: hand {hand.get_editor_property('HomeReady')}, dishes {dishes.get_editor_property('Ready')}"
                               f" ({len(dishes.get_editor_property('Overlays'))} overlays)")
        pc = pawn.get_controller()
        if RHI:
            one(world, "lunden:sky").call_method("UpdateSky")
        return world, pawn, pc, hand, dishes, pc.get_component_by_class(tasks_cls)

    def profile_call(method, *args):
        return library.call_method(method, (*args, UWS.get_game_world() or source_world))

    def saved_values():
        saved = u.GameplayStatics.load_game_from_slot(profile_call("SlotName"), 0)
        need(saved, "The profile slot was not written")
        return dict(saved.get_editor_property("KitchenValues"))

    def level(dishes, ident):
        tags = [str(t) for t in dishes.get_editor_property("ItemTags")]
        return list(dishes.get_editor_property("Levels"))[tags.index(ident)]

    def ring_shown(world):
        ring = one(world, "dishRing:" + CUP)
        return not ring.get_editor_property("hidden") and ring.root_component.is_visible()

    def cup_photo(world, name):
        ring = one(world, "dishRing:" + CUP)
        centre, _ = ring.get_actor_bounds(False)
        cup = one(world, CUP)
        view = centre + cup.get_actor_up_vector() * 35 + cup.get_actor_right_vector() * 10
        photo(world, view, centre, name, hide_avatar=True)

    def tinted(dishes, ident):
        """#2910: whether the thing shows its dirt (lifemodels.js smear / film overlays shown at the dirty level)."""
        tags = [str(t) for t in dishes.get_editor_property("ItemTags")]
        of, items = list(dishes.get_editor_property("OverlayOf")), list(dishes.get_editor_property("OvItem"))
        show = list(dishes.get_editor_property("OvShow"))
        mine = [(c, show[of[k]]) for k, c in enumerate(dishes.get_editor_property("Overlays")) if items[of[k]] == tags.index(ident)]
        need(mine, f"No dirt overlay on {ident}")
        dirty = [c for c, at in mine if at == 2]
        need(dirty, f"No dirty overlay on {ident}")
        return all(c.is_visible() for c in dirty)

    def look(world, pawn, pc, pos, point):
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(pos[0], pos[1], 1.4 + half + 4), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(world, .4)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), point))
        yield from seconds(world, .3)

    def aim(world, pawn, pc, hand, target, accepts):
        for dx, dy in ((-90, 0), (-70, -40), (-70, 40), (-110, 0), (-60, 0)):
            yield from look(world, pawn, pc, (target.x + dx, target.y + dy), target)
            hand.call_method("Look")
            if accepts(hand.get_editor_property("HitActor")):
                return
        raise RuntimeError(f"Could not aim a normal hand ray at {target}")

    try:
        prior = profile_call("LoadSave")
        prior.set_editor_property("KitchenValues", {COFFEE_WATER: .25, KEY + GLASS: 2.0,
                                                    "l1007.coffee.cup.0": .6, "l1007.coffee.milk.0": .2})
        need(profile_call("WriteSave", prior), "Could not seed the profile")
        world, pawn, pc, hand, dishes, tasks = yield from play()
        washable = [str(t) for t in dishes.get_editor_property("ItemTags")]
        report["washable"] = washable
        check("every washable kitchen thing of the export is known", PLATE in washable and GLASS in washable and len(washable) >= 9)
        check("the saved dirty glass restores dirty, everything else clean",
              level(dishes, GLASS) == 2 and all(level(dishes, i) == 0 for i in washable if i != GLASS))
        check("the dirty glass shows tinted, a clean one does not", tinted(dishes, GLASS) and not tinted(dishes, "furn_life_glasses_0"))
        need(tasks.call_method("Choose", (PICK,)), "Choose refused today's set")
        plates = one(world, "interact:" + next(i["store"]["front"] for i in MEASURE["carry"]["items"] if i["id"] == PLATE))
        glasses = one(world, "interact:" + next(i["store"]["front"] for i in MEASURE["carry"]["items"] if i["id"] == GLASS))
        plates.call_method("OpenDoor")
        glasses.call_method("OpenDoor")
        yield from seconds(world, 1.0)
        check("Soil makes the plate dirty once", dishes.call_method("Soil", (PLATE, 2))
              and not dishes.call_method("Soil", (PLATE, 1)) and level(dishes, PLATE) == 2 and tinted(dishes, PLATE))
        check("the dirty plate is saved at once", saved_values().get(KEY + PLATE) == 2)
        tags = [str(t) for t in dishes.get_editor_property("ItemTags")]
        of, items = list(dishes.get_editor_property("OverlayOf")), list(dishes.get_editor_property("OvItem"))
        report["plateLooks"] = [[str(c.get_material(0).get_name()), str(c.get_material(0).get_vector_parameter_value("Colour")),
                                 c.get_material(0).get_scalar_parameter_value("Opacity")]
                                for k, c in enumerate(dishes.get_editor_property("Overlays")) if items[of[k]] == tags.index(PLATE) and c.is_visible()]
        report["plateOverlays"] = [[round(v, 2) for v in (c.get_world_location() - one(world, PLATE).get_actor_location()).to_tuple()]
                                   for k, c in enumerate(dishes.get_editor_property("Overlays")) if items[of[k]] == tags.index(PLATE) and c.is_visible()]
        plate, grab = one(world, PLATE), one(world, "carry:" + PLATE)
        shelf = grab.get_actor_location()
        if RHI:
            photo(world, shelf + u.Vector(-75, -35, 13), shelf, "plates-dirty")
            photo(world, shelf + u.Vector(-22, -8, 30), shelf, "plate-dirty-above")  # #2910: the smear on the well
            glass = one(world, GLASS).get_actor_location()
            photo(world, glass + u.Vector(-70, -25, 18), glass, "glasses-dirty")
        yield from aim(world, pawn, pc, hand, shelf, lambda hit: hit == grab)
        yield from press(world, pc)
        check("normal E takes the dirty plate", hand.get_editor_property("HeldActor") == plate)
        yield from aim(world, pawn, pc, hand, shelf, lambda hit: True)
        yield from press(world, pc)
        check("E with the dirty plate at its open cabinet is refused: Diska den först",
              hand.get_editor_property("HeldActor") == plate and dishes.get_editor_property("LastRefusal") == "Diska den först")
        tap_row = next(t for t in MEASURE["taps"] if t["id"] in dishes.get_editor_property("TapIds"))
        tap = one(world, "interact:" + tap_row["id"])
        tap.call_method("CloseDoor")
        yield from aim(world, pawn, pc, hand, u.Vector(*tap_row["pick"]["unreal"]),
                       lambda hit: hit and hit.get_attach_parent_actor() == tap)
        yield from press(world, pc)
        check("E with the plate turns the closed tap on, the plate stays in the hand",
              tap.get_editor_property("TargetOpen") and hand.get_editor_property("HeldActor") == plate)
        held_at = plate.get_actor_location()
        yield from press(world, pc)
        check("the scrub does not finish before its time", level(dishes, PLATE) == 2)
        check("the scrub plays the scrub sound", "handwash" in [str(x) for x in dishes.get_editor_property("Heard")])
        yield from seconds(world, .6)
        moved = (plate.get_actor_location() - held_at).length()
        report["scrubMoved"] = moved
        check("the scrub moves the plate in the hand", dishes.get_editor_property("Scrubbing") and moved > .5)
        yield from seconds(world, CONTRACT["washSeconds"] - .6 + .4)
        check("the scrub ends", not dishes.get_editor_property("Scrubbing"))
        check("after LIFE.wash.seconds the plate is clean and untinted", level(dishes, PLATE) == 0 and not tinted(dishes, PLATE))
        values = saved_values()
        check("clean is saved; the glass and the coffee value are kept",
              values.get(KEY + PLATE) == 0 and values.get(KEY + GLASS) == 2 and abs(values.get(COFFEE_WATER, 0) - .25) < .001)
        check("one wash counted", dishes.get_editor_property("Washed") == 1)
        check("#2876: the statistics count it as washed by hand", stat_counters(world).get("washed") == 1, counters=stat_counters(world))
        goals = [str(x) for x in tasks.call_method("LoadTasks").get_editor_property("Goals")]
        report["goals"] = goals
        check("the wash registers washDish.wash and resetKitchen.dishes", "washDish.wash" in goals and "resetKitchen.dishes" in goals)
        yield from press(world, pc)
        check("E with the clean plate turns the tap off", not tap.get_editor_property("TargetOpen")
              and hand.get_editor_property("HeldActor") == plate and dishes.get_editor_property("Washed") == 1)
        yield from aim(world, pawn, pc, hand, shelf, lambda hit: True)
        yield from press(world, pc)
        check("E at the open cabinet puts the clean plate back", hand.get_editor_property("Held") < 0)
        if RHI:
            photo(world, shelf + u.Vector(-75, -35, 13), shelf, "plates-washed")
        cupboard = one(world, "coffee:cabinet")
        cup = one(world, CUP)
        grab_cup = one(world, "carry:" + CUP)
        yield from aim(world, pawn, pc, hand, cupboard.get_actor_location(), lambda hit: hit == cupboard)
        yield from press(world, pc)
        yield from aim(world, pawn, pc, hand, grab_cup.get_actor_location(), lambda hit: hit == grab_cup)
        yield from press(world, pc)
        check("E takes a clean coffee cup from the cupboard", hand.get_editor_property("HeldActor") == cup
              and level(dishes, CUP) == 0 and not ring_shown(world))
        yield from press(world, pc, "LeftMouseButton")
        coffee = one(world, "lunden:coffee")
        check("a normal sip soils and saves the cup while the drink hides the ring",
              level(dishes, CUP) == 1 and saved_values().get(KEY + CUP) == 1
              and 0.01 < list(coffee.get_editor_property("CupAmounts"))[0] < .6 and not ring_shown(world))
        yield from aim(world, pawn, pc, hand, cupboard.get_actor_location(), lambda hit: hit == cupboard)
        yield from press(world, pc)
        check("the open coffee cupboard refuses the used cup", hand.get_editor_property("HeldActor") == cup
              and dishes.get_editor_property("LastRefusal") == "Diska den först" and coffee.get_editor_property("CabinetOpen"))
        counter = u.Vector(*MEASURE["hob"]["pan"]["onHob"]["location"]) + u.Vector(0, 75, 0)
        yield from look(world, pawn, pc, (430, counter.y), counter)
        yield from press(world, pc)
        check("the held cup can be put down", hand.get_editor_property("Held") < 0)
        LEVELS.editor_request_end_play()
        yield from until(lambda: not UWS.get_game_world(), time.monotonic() + 35, "PIE did not exit")
        world, pawn, pc, hand, dishes, tasks = yield from play()
        check("after a restart the plate is clean, the glass still dirty and tinted",
              level(dishes, PLATE) == 0 and level(dishes, GLASS) == 2 and tinted(dishes, GLASS) and not tinted(dishes, PLATE))
        cup = one(world, CUP)
        grab_cup = one(world, "carry:" + CUP)
        coffee = one(world, "lunden:coffee")
        check("the cup restores used, with its remaining drink and ring covered",
              level(dishes, CUP) == 1 and list(coffee.get_editor_property("CupAmounts"))[0] > .01 and not ring_shown(world))
        yield from aim(world, pawn, pc, hand, grab_cup.get_actor_location(), lambda hit: hit == grab_cup)
        yield from press(world, pc)
        check("E takes the used cup from the worktop", hand.get_editor_property("HeldActor") == cup)
        cup_tap, tap = one(world, "tap-use:" + tap_row["id"]), one(world, "interact:" + tap_row["id"])
        tap.call_method("CloseDoor")
        yield from aim(world, pawn, pc, hand, cup_tap.get_actor_location(), lambda hit: hit == cup_tap)
        yield from press(world, pc)
        check("E at the basin pours out both coffee and milk, revealing the ring without washing",
              list(coffee.get_editor_property("CupAmounts"))[0] == 0 and list(coffee.get_editor_property("CupMilk"))[0] == 0
              and level(dishes, CUP) == 1 and ring_shown(world) and not dishes.get_editor_property("Scrubbing"))
        if RHI:
            cup_photo(world, "coffee-cup-used")
        yield from press(world, pc)
        check("E with the empty used cup opens the tap", tap.get_editor_property("TargetOpen"))
        yield from press(world, pc)
        check("the existing wash starts its timed scrub for the cup", dishes.get_editor_property("Scrubbing") and ring_shown(world))
        yield from seconds(world, CONTRACT["washSeconds"] + .4)
        check("after scrubbing the cup is saved clean and the ring is gone", level(dishes, CUP) == 0
              and saved_values().get(KEY + CUP) == 0 and not ring_shown(world) and dishes.get_editor_property("Washed") == 1)
        if RHI:
            cup_photo(world, "coffee-cup-washed")
        cupboard = one(world, "coffee:cabinet")
        yield from aim(world, pawn, pc, hand, cupboard.get_actor_location(), lambda hit: hit == cupboard)
        if not coffee.get_editor_property("CabinetOpen"):
            yield from press(world, pc)
            yield from aim(world, pawn, pc, hand, cupboard.get_actor_location(), lambda hit: hit == cupboard)
        yield from press(world, pc)
        check("the clean cup returns to the open cupboard through normal E", hand.get_editor_property("Held") < 0
              and cup.get_actor_location().distance(u.Vector(*MEASURE["coffee"]["cups"][0]["position"])) < 2)
        glasses = one(world, "interact:" + next(i["store"]["front"] for i in MEASURE["carry"]["items"] if i["id"] == GLASS))
        glasses.call_method("OpenDoor")
        yield from seconds(world, 1.0)
        if RHI:
            glass = one(world, GLASS).get_actor_location()
            photo(world, glass + u.Vector(-70, -25, 18), glass, "glasses-after-restart")
        # #2910: a second glass, soiled, taken and washed at the tap; refused while the save says it holds milk
        check("Soil makes the second glass dirty, with its film", dishes.call_method("Soil", (GLASS2, 2)) and tinted(dishes, GLASS2))
        if RHI:
            glass = one(world, GLASS2).get_actor_location()
            photo(world, glass + u.Vector(-30, -10, 12), glass, "glass-film-close")
        other, other_grab = one(world, GLASS2), one(world, "carry:" + GLASS2)
        yield from aim(world, pawn, pc, hand, other_grab.get_actor_location(), lambda hit: hit == other_grab)
        yield from press(world, pc)
        check("normal E takes the dirty glass", hand.get_editor_property("HeldActor") == other)
        tap = one(world, "interact:" + tap_row["id"])
        tap.call_method("OpenDoor")
        yield from aim(world, pawn, pc, hand, u.Vector(*tap_row["pick"]["unreal"]),
                       lambda hit: hit and hit.get_attach_parent_actor() == tap)
        yield from seconds(world, 1.0)
        milky = profile_call("LoadSave")
        values = dict(milky.get_editor_property("KitchenValues"))
        milky.set_editor_property("KitchenValues", {**values, MILK + GLASS2: 120.0})
        need(profile_call("WriteSave", milky), "Could not give the glass milk")
        yield from press(world, pc)
        check("a glass with milk is refused at the tap: Häll ut mjölken först",
              level(dishes, GLASS2) == 2 and dishes.get_editor_property("LastRefusal") == "Häll ut mjölken först"
              and not dishes.get_editor_property("Scrubbing"))
        milky = profile_call("LoadSave")
        values = dict(milky.get_editor_property("KitchenValues"))
        values.pop(MILK + GLASS2, None)
        milky.set_editor_property("KitchenValues", values)
        need(profile_call("WriteSave", milky), "Could not empty the glass")
        yield from press(world, pc)
        yield from seconds(world, CONTRACT["washSeconds"] + .4)
        check("the empty glass is washed clean, its film gone", level(dishes, GLASS2) == 0 and not tinted(dishes, GLASS2)
              and dishes.get_editor_property("Washed") == 2)
        (OUT / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_DISHES_TEST " + json.dumps(report))
        u.log("LUNDEN_DISHES_TEST_OK")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, UWS)
