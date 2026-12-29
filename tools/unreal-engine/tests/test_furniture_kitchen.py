"""#3409. Editor.Python.Lunden.test_furniture_kitchen -WithRhi.

Use real storage doors, placement slots and appliance graphs in L_Lunden.
Seed interrupted jobs in a private profile, toggle through WBP_LundenMenu
and restart PIE with furniture off before checking the return to play.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

OUT = PROJECT / "Saved/FurnitureKitchen3409"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
G = u.GameplayStatics
NEVER = u.PropertyAccessChangeNotifyMode.NEVER
u.AutomationScheduler.set_latent_command_timeout(600)


def component(owner, kind):
    return next(c for c in owner.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == kind + "_C")


def get(obj, key):
    return obj.get_editor_property(key)


def seed(obj, **fields):
    for name, value in fields.items():
        obj.set_editor_property(name, value, NEVER)


def first(obj, name, value):
    values = list(get(obj, name))
    values[0] = value
    seed(obj, **{name: values})


@u.AutomationScheduler.add_latent_command
def run():
    assert u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "result.json").unlink(missing_ok=True)
    deadline = time.monotonic() + 555
    result = {"engine": u.SystemLibrary.get_engine_version(), "shots": {}, "checks": []}
    saved = save_isolation.isolate()

    def frame():
        if time.monotonic() > deadline:
            raise RuntimeError("Furniture kitchen timeout " + str(result))
        yield

    def wait(seconds):
        until = G.get_time_seconds(game) + seconds
        while G.get_time_seconds(game) < until:
            yield from frame()

    def check(label, passed, **data):
        result["checks"].append({"check": label, **data})
        u.log("LUNDEN_KITCHEN_STEP " + json.dumps(result["checks"][-1]))
        assert passed, (label, data)

    def shot(name):
        if "-nullrhi" in u.SystemLibrary.get_command_line().lower():
            return
        path = OUT / (name + ".png")
        path.unlink(missing_ok=True)
        size = viewport_capture.request(game, path, pc)
        while not path.exists() or path.stat().st_size < 24:
            yield from frame()
        result["shots"][name] = viewport_capture.verify(path, size)
        u.log("LUNDEN_FURNITURE_KITCHEN_SHOT " + name)

    def actor(tag):
        item, = G.get_all_actors_with_tag(game, tag)
        return item

    def toggle(off):
        menu.call_method("Open", (False,))
        menu.call_method("ShowSettings")
        menu.call_method("ToggleFurniture")
        check("menu off=" + str(off), get(menu, "FurnitureOff") == off)
        menu.call_method("Close")
        assert not G.is_game_paused(game)

    def kitchen_view():
        target = get(coffee, "MachineBox").get_actor_location()
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(430, target.y, 1.4 + height + 3), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from wait(.4)
        eye = pc.player_camera_manager.get_camera_location()
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, target))
        yield from wait(.45)

    def check_patio(phase, off):
        states = {(get(a, "hidden"), a.get_actor_enable_collision()) for a in patio}
        check(phase + " summer patio beers follow furniture", states == {(off, not off)}, states=sorted(states))

    def shown(a):
        return not get(a, "hidden") and not get(a.root_component, "hidden_in_game")

    def check_fridge_parts(phase, off):
        eggs = list(get(hob, "CartonEggParts"))
        owners = get(hob, "CartonEggOf")
        plates = list(get(oven, "Plates"))
        left = get(hob, "EggCount") - get(hob, "EggsTaken")
        check(phase + " fridge contents follow state despite appliance ticks",
              len(eggs) >= 6 and len(plates) == 1
              and all(shown(egg) == (not off and owners[i] < left) for i, egg in enumerate(eggs))
              and shown(plates[0]) != off,
              eggs=sorted({owners[i] for i, egg in enumerate(eggs) if shown(egg)}), plate=any(map(shown, plates)))

    def check_state(phase, off):
        quantities = [get(drinks, "MilkMl"), get(drinks, "BeerMl")[0], get(oven, "ChickenCook"),
                      get(coffee, "JugCoffee"), get(hob, "EggsTaken")]
        check(phase + " saved milk, beer, chicken, brewed coffee and eggs",
              all(abs(a - b) < .01 for a, b in zip(quantities, [127., 83., 2.5, .375, 2])), values=quantities)
        check(phase + " fish finger pack", not get(hob, "FishOut") and get(hob, "FishTaken") == 0
              and not get(hob, "FishBox").get_actor_enable_collision() and not get(oven, "FishOnTray"))
        check(phase + " empty basket, tray and servings", not any(get(oven, "FriesServings"))
              and not any(get(oven, "FriesServingCooks")) and not any(get(oven, key) for key in
              ("FriesPoursUsed", "FriesCount", "FriesCook", "TrayFriesCount", "TrayFriesCook"))
              and not any(b.get_actor_enable_collision() for b in get(oven, "FriesBunchBoxes")))
        check(phase + " stove, hood, alarms and air fryer quiet", not any(get(hob, "FridgeRinging"))
              and not get(hob, "HobOn") and not get(hob, "HumOn")
              and not any(get(oven, key) for key in ("HoodOn", "AlarmRinging", "FryerFanOn", "FryerTravel",
                                                       "FryerOpen", "FryerDone", "FryerRunning", "FryerSmoky", "SmokeT")))
        check(phase + " microwave off", not any(get(micro, key) for key in ("Running", "Done", "Left", "Live", "Humming")))
        check(phase + " brewing stopped and cups emptied",
              not any(get(coffee, key) for key in ("ScoopFull", "Brewing", "BrewOn", "Spent", "Water", "Grounds", "JugWater"))
              and not any(any(get(coffee, key)) for key in ("CupAmounts", "CupWhisky", "CupMilk")))
        picks = [get(coffee, "MachineBox"), get(coffee, "ScoopBox"), get(coffee, "CupBoxes")[0],
                 get(oven, "FryerHandle"), get(oven, "FryerPanel")]
        enabled = [pick.get_actor_enable_collision() for pick in picks]
        check(phase + " loose picks", all(v != off for v in enabled), enabled=enabled)
        switch = [shown(get(coffee, key)) for key in ("SwitchOff", "SwitchOn", "JugCoffeeMesh")]
        check(phase + " no floating switch or coffee", switch == [not off, False, not off], visible=switch)
        check(phase + " empty cup stays empty", get(get(coffee, "CupLiquids")[0], "hidden"))
        check_patio(phase, off)
        check_fridge_parts(phase, off)
        check(phase + " fridge beer remains on shelf", not get(beer, "hidden") and not get(drinks, "BeerAway")[0])

    try:
        for replay in (False, True):
            u.log("LUNDEN_FURNITURE_KITCHEN_START replay=" + str(replay))
            LEVELS.editor_request_begin_play()
            while True:
                game = EDITOR.get_game_world()
                pawn = G.get_player_character(game, 0) if game else None
                if pawn and G.get_all_actors_with_tag(game, "lunden:drinks"):
                    break
                yield from frame()
            pc = pawn.get_controller()
            hand = component(pawn, "BPC_LundenHand")
            for _ in range(20):
                yield from frame()
            menu = component(pc, "BPC_LundenUI").get_editor_property("Menu")
            if get(menu, "IsOpen"):
                menu.call_method("Close")
            drinks = actor("lunden:drinks")
            u.log("LUNDEN_FURNITURE_KITCHEN_WAIT for menu, hand and drinks")
            while not (get(menu, "FurnitureReady") and get(hand, "HomeReady") and get(drinks, "Loaded")):
                yield from frame()
            yield from wait(.5)
            hob, oven = actor("lunden:hob"), actor("lunden:oven")
            coffee, micro = actor("lunden:coffee"), actor("lunden:microwave")
            beer = actor("carry:furn_fridge_beer_0").get_attach_parent_actor()
            sky = actor("lunden:sky")
            sky.set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Year": 2026, "Month": 6,
                                       "Day": 21, "Hour": 14., "Wet": 0., "Rain": 0., "Snow": 0.})
            sky.call_method("UpdateSky")
            check("startup off=" + str(replay), get(menu, "FurnitureOff") == replay)
            yield from kitchen_view()
            # #2406 patio pints follow the season and clock. The web's
            # separately served lounge beer (#117) has no actor in this port.
            patio = G.get_all_actors_with_tag(game, "season:patioBeers")
            check("seasonal patio beer present", bool(patio), parts=len(patio))
            seasons = component(pc, "BPC_LundenSeasons")
            seasons.call_method("ApplyClock")
            check_patio("startup", replay)
            check_fridge_parts("startup", replay)
            if replay:
                check_state("restart", True)
                yield from shot("kitchen-restart")
                # Even a clock change while hidden must not show the pints.
                # ApplyClock must then refresh the same hour on restoration.
                for hour in (11., 14.):
                    seed(sky, Hour=hour)
                    seasons.call_method("ApplyClock")
                    check_patio("hidden at " + str(hour), True)
                toggle(False)
                yield from wait(.6)
                check_state("restored", False)
                yield from shot("kitchen-on")
                # As in test_fish_share, inject one hold through the room
                # table. F must not refill the finger while a peer holds it.
                room = component(pawn, "BPC_LundenSharedThings")
                u.SystemLibrary.clear_timer(room, "Sync")
                header = "1\tme0000\t-1\t-1\t1\t\nthings\t1"
                room.call_method("Step", (header,))
                room.call_method("Step", (header + "\nth\tx0\t1\theld\t0\t0",))
                for phase in ("before", "off", "on"):
                    if phase != "before":
                        toggle(phase == "off")
                    check(phase + " peer holds one fish finger", get(room, "Live")
                          and get(oven, "FishRoomOut")[0] and get(hob, "FishTaken") == 1)
                room.call_method("Step", (header + "\nth\tx0\t2\thome\t0\t0",))
                check("only the peer refills the carton", get(hob, "FishTaken") == 0)
                break

            fridge = [i for i, balloon in enumerate(get(drinks, "BeerBalloon")) if not balloon]
            check("four saved fridge beers separated from balloon beers", fridge == [0, 1, 2, 3]
                  and len(get(drinks, "BeerBalloon")) == len(get(drinks, "BeerMl")), fridge=fridge)
            yield from shot("kitchen-before")
            doors = list(get(hob, "FridgeDoors"))
            drawers = [d for door in doors for d in get(door, "Blockers")]
            assert len(doors) >= 2 and drawers
            for door in doors:
                door.call_method("OpenDoor")
            yield from wait(1)
            for drawer in drawers:
                drawer.call_method("OpenDoor")
            yield from wait(.65)
            check("cold drawers block their doors", all(get(d, "TargetOpen") for d in doors + drawers),
                  doors=len(doors), drawers=len(drawers))

            # No tick between these fixtures and the menu. Timed cooking and
            # drinking cannot commit during the transition.
            tags = [str(tag) for tag in get(hand, "ItemTags")]
            pan = get(hob, "Pan")
            pan_at = get(hob, "PanOnHobLocation")
            hand.call_method("Take", (tags.index("kitchen-pan"), pan, get(hob, "PanBox")))
            hand.call_method("Release", (pan_at, get(hob, "PanOnHobRotation"), False))
            chicken = get(oven, "Chicken")
            home = chicken.get_actor_location()
            hand.call_method("Take", (tags.index("furn_fridge_chicken"), chicken, get(oven, "ChickenBox")))
            hand.call_method("Release", (pan_at + u.Vector(0, 75, 0), u.Rotator(), False))
            assert (chicken.get_actor_location() - home).length() > 5
            seed(drinks, MilkMl=127.)
            first(drinks, "BeerMl", 83.)
            drinks.call_method("SaveDrinks")
            seed(hob, HobOn=True, EggsTaken=2, Dirty=True, FishTaken=3, FishOut=True,
                 FridgeRinging=[True] * len(doors), FridgeOpenFor=[60.] * len(doors))
            hob.call_method("TickSound", (.1,))
            hob.call_method("UpdateHob")
            seed(oven, ChickenCook=2.5, ChickenOnTray=True, SmokeT=4., HoodOn=True, AlarmRinging=True,
                 FishOnTray=True, FishCook=2., FriesPoursUsed=1, FriesCount=3, FriesCook=5.,
                 TrayFriesCount=4, TrayFriesCook=6., FryerOpen=True, FryerTravel=1., FryerSmoky=True,
                 FryerRunning=True, FryerLeft=10., SmokyFor=60.)
            first(oven, "FriesServings", 2)
            first(oven, "FriesServingCooks", 3.)
            get(oven, "FriesBunchBoxes")[0].set_actor_enable_collision(True)
            oven.call_method("FryerFan", (True,))
            seed(micro, Left=10., Running=True, Live=True)
            micro.call_method("Sounds")
            # Use the brewer's own transfer and fill curves. Its tank and
            # process state are read-only on instances (coffee_brew.py).
            coffee.call_method("FillJug", (True,))
            coffee.call_method("PourWater")
            coffee.call_method("FillScoop")
            coffee.call_method("AddGrounds")
            coffee.call_method("FillScoop")
            coffee.call_method("ToggleBrew", (True, True))
            elapsed = 2.5 + .375 * (get(coffee, "BrewSeconds") - 3.)
            coffee.call_method("TickBrew", (elapsed, True, True))
            check("partly brewed, loaded scoop and grounds",
                  get(coffee, "Brewing") and get(coffee, "ScoopFull") and get(coffee, "Grounds") == 1
                  and get(coffee, "Water") > 0 and abs(get(coffee, "JugCoffee") - .375) < .001)
            first(coffee, "CupAmounts", .5)
            first(coffee, "CupMilk", .2)
            first(coffee, "CupWhisky", .1)
            coffee.call_method("ShowCup", (0,))
            coffee.call_method("SoundBrew", (True,))
            check("active devices", get(hob, "HumOn") and get(coffee, "BrewOn") and get(micro, "Humming")
                  and get(oven, "FryerFanOn"))
            toggle(True)
            check("all drawers before doors", not any(get(d, "TargetOpen") for d in doors + drawers))
            check("chicken home without renewal", (chicken.get_actor_location() - home).length() < .5
                  and not get(oven, "ChickenOnTray"))
            check("dirty pan left in place", get(hob, "Dirty") and (pan.get_actor_location() - pan_at).length() < .5)
            check_state("interrupt", True)
            yield from wait(1.2)
            check_state("settled", True)
            yield from shot("kitchen-off")
            LEVELS.editor_request_end_play()
            while EDITOR.get_game_world():
                yield from frame()
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, EDITOR)
    (OUT / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    u.log("LUNDEN_FURNITURE_KITCHEN_OK " + json.dumps(result["shots"]))
