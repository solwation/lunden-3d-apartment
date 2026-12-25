"""PIE test of #2341: the living room's glasses and bottles (BP_LundenDrinks, drinks_wine.py): pour wine with E, spill on
a full glass, drink with a click, pour a beer into a glass, keep it over a restart, wash it at the tap and empty it at
its place in BESTÅ; and (#2341) the glasses and bottles in the shared room (`t<i>`, BPC_LundenSharedThings fed the
launcher's rows by this script).

Run with -WithRhi -FixedFps 20 (#2341: in real time a key press was lost on a loaded machine). LUNDEN_WINE_CAPTURE=<folder> writes viewport pictures.
"""
import json
import os
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
FLOOR = 1.4
TABLE = (398.0, 1052.0, FLOOR + 47.0)  # on the coffee table's top (src/config.js coffeetable), east of the book and the fruit bowl
DISHES = "/Game/Lunden/Dishes/BPC_LundenDishes.BPC_LundenDishes_C"
HEADER = "1\t\t-1\t-1\t7\t"  # a Shared table's first row, as the launcher writes it
u.AutomationScheduler.set_latent_command_timeout(600)


@u.AutomationScheduler.add_latent_command
def run():
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("Compose L_Lunden first")
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["drinks"]
    capture = os.environ.get("LUNDEN_WINE_CAPTURE")
    isolated = save_isolation.isolate()
    state, out = {}, {}
    deadline = time.monotonic() + 500
    living = len(spec["glasses"])
    wine_glass = living + next(i for i, g in enumerate(spec["living"]) if g["name"] == "vinglaset")
    other_glass = living + next(i for i, g in enumerate(spec["living"]) if g["name"] == "champagneglaset")
    wine = next(b for b in spec["bottles"] if b["kind"] == "wine")

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError(f"Wine test timed out: {out}")
        yield

    def settle(seconds):
        # (#2341: and at least 10 frames: after a hitch one frame alone can span the whole wait)
        start, frames = u.GameplayStatics.get_time_seconds(state["game"]), 0
        while u.GameplayStatics.get_time_seconds(state["game"]) - start < seconds or frames < 10:
            frames += 1
            yield from wait()

    def value(name):
        return state["drinks"].get_editor_property(name)

    def at(name, i):
        return list(value(name))[i]

    def check(label, ok):
        if not ok:
            d = state["drinks"]
            out.update(ml=list(value("GlassMl")), kind=list(value("GlassDrink")), refusal=value("LastRefusal"),
                       held=state["hand"].get_editor_property("Held"), pours=d.get_editor_property("WinePours"),
                       aim=str(state["hand"].get_editor_property("HitActor")))
            raise RuntimeError(f"{label}: {out}")
        u.log("LUNDEN_WINE_CHECK " + label)

    def play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hand = next((c for c in pawn.get_components_by_class(u.ActorComponent)
                             if c.get_class().get_name() == "BPC_LundenHand_C"), None)
                drinks = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:drinks")
                if hand and hand.get_editor_property("HomeReady") and drinks and drinks[0].get_editor_property("Loaded"):
                    break
                if drinks and u.GameplayStatics.get_time_seconds(game) > 20:
                    raise RuntimeError(f"The drinks never loaded: {len(drinks[0].get_editor_property('Bottles'))} bottles, "
                                       f"{len(drinks[0].get_editor_property('Glasses'))} glasses")
            yield from wait()
        state.update(game=game, pawn=pawn, hand=hand, pc=pawn.get_controller(), drinks=drinks[0])
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 21, "Hour": 14,
                                   "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
        sky.call_method("UpdateSky")
        yield from settle(1.0)

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()

    def press(key="E", after=0.4):
        game, pc = state["game"], state["pc"]
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", pc)
        yield
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", pc)
        yield
        yield from settle(after)

    def stand(target, where):
        pawn, pc = state["pawn"], state["pc"]
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(where[0], where[1], FLOOR + half + 2), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from settle(0.4)
        eye = pc.player_camera_manager.get_camera_location()
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, u.Vector(*target)))
        yield from settle(0.4)

    def picture(name, zoom=40.0):
        if not capture:
            return
        if zoom:  # (closer, so the glass's drink shows)
            u.SystemLibrary.execute_console_command(state["game"], f"fov {zoom}", state["pc"])
        yield from settle(0.3)
        Path(capture).mkdir(parents=True, exist_ok=True)
        target = Path(capture) / (name + ".png")
        target.unlink(missing_ok=True)
        size = viewport_capture.request(state["game"], target, state["pc"])
        while not target.is_file():
            yield from wait()
        viewport_capture.verify(target, size)
        if zoom:
            u.SystemLibrary.execute_console_command(state["game"], "fov 0", state["pc"])

    def item(ident):
        return [str(t) for t in state["hand"].get_editor_property("ItemTags")].index(ident)

    def carry(ident):
        tag = "carry:" + ident
        box = u.GameplayStatics.get_all_actors_with_tag(state["game"], tag)[0]
        return item(ident), box.get_attach_parent_actor(), box

    def take(ident):
        state["hand"].call_method("Take", carry(ident))
        yield from settle(0.4)

    def put(where):
        hand = state["hand"]
        i = hand.get_editor_property("Held")
        hand.call_method("Release", (u.Vector(*where), list(hand.get_editor_property("HomeRotation"))[i], False))
        yield from settle(0.4)

    def home():
        hand = state["hand"]
        i = hand.get_editor_property("Held")
        hand.call_method("Release", (list(hand.get_editor_property("HomeLocation"))[i],
                                     list(hand.get_editor_property("HomeRotation"))[i], True))
        yield from settle(0.6)

    def poured():
        while value("PourIndex") >= 0:
            yield from wait()
        yield from settle(0.4)

    try:
        yield from play()
        check("the living glasses and the bottles", len(value("Glasses")) == living + len(spec["living"])
              and len(value("Bottles")) == len(spec["bottles"]) >= 8)
        glass_id = at("GlassIds", wine_glass)
        yield from take(glass_id)
        yield from put(TABLE)
        check("the glass stands on the coffee table, empty", at("GlassMl", wine_glass) == 0)
        yield from take(wine["id"])
        aim = (TABLE[0], TABLE[1], TABLE[2] + 14)
        yield from stand(aim, (TABLE[0] + 75, TABLE[1] - 30))
        out.update(hint=str(value("HintWords")))
        check("the hint offers the wine", value("HintWords") == "Tryck E för att hälla vin i vinglaset")
        yield from press("E", 0.35)
        yield from picture("pouring", 0)
        yield from poured()
        full = 250 * 0.45
        check("E pours to the wine's level", abs(at("GlassMl", wine_glass) - full) < 0.1 and at("GlassDrink", wine_glass) == 1
              and value("WinePours") == 1)
        yield from press("E", 0.3)
        splash = value("Splash")
        beside = splash.get_actor_location() - carry(glass_id)[2].get_attach_parent_actor().get_actor_location()
        out["splash beside the glass, cm"] = round((beside.x ** 2 + beside.y ** 2) ** 0.5, 2)
        check("the splash lies beside the glass (#3311)", out["splash beside the glass, cm"] > 3)
        check("E on a full glass runs it over", value("Spills") == 1 and not splash.get_editor_property("hidden")
              and abs(at("GlassMl", wine_glass) - full) < 0.1)
        yield from settle(1.2)
        yield from stand(aim, (TABLE[0] + 75, TABLE[1] - 30))
        yield from picture("filled-and-spilled")

        yield from home()  # the bottle back in the rack
        yield from take(glass_id)
        yield from press("LeftMouseButton", 0.3)
        yield from picture("sip", 0)
        yield from settle(1.0)
        check("a click drinks a sip", abs(at("GlassMl", wine_glass) - (full - 37.5)) < 0.1)
        yield from put(TABLE)

        # a beer into another glass: the beer loses what it pours
        flute = at("GlassIds", other_glass)
        yield from take(flute)
        yield from put((TABLE[0], TABLE[1] - 20, TABLE[2]))
        beer_ml = at("BeerMl", 0)
        yield from take("furn_fridge_beer_0")
        used = state["drinks"].call_method("UseDrinks", (carry(flute)[2], value("Beers")[0], True))
        out["beer use"] = str(used)
        yield from poured()
        got = at("GlassMl", other_glass)
        check("beer pours into a glass", abs(got - 250 * 0.85) < 0.1 and at("GlassDrink", other_glass) == 4
              and abs(at("BeerMl", 0) - (beer_ml - got)) < 0.1)
        yield from stand((TABLE[0], TABLE[1] - 10, TABLE[2] + 12), (TABLE[0] + 75, TABLE[1] - 30))
        yield from picture("beer-in-glass")
        yield from home()

        kept = at("GlassMl", wine_glass)
        yield from stop()
        yield from play()
        check("kept over a restart", abs(at("GlassMl", wine_glass) - kept) < 0.1 and at("GlassDrink", wine_glass) == 1
              and at("GlassDrink", other_glass) == 4)

        # washed by hand: the drink poured out at the tap first, then the scrub
        dishes = state["pawn"].get_component_by_class(u.load_class(None, DISHES))
        dirty = [str(t) for t in dishes.get_editor_property("ItemTags")].index(glass_id)
        check("the drunk glass is dirty", list(dishes.get_editor_property("Levels"))[dirty] == 2)
        yield from take(glass_id)
        kitchen = [str(t) for t in dishes.get_editor_property("TapIds")]
        tap = next(a for a in u.GameplayStatics.get_all_actors_of_class(state["game"], u.Actor)
                   if a.get_class().get_name() == "BP_LundenSwingDoor_C" and str(a.get_editor_property("Id")) in kitchen)
        hit = tap.get_attached_actors(True, True)[0]
        held = state["hand"].get_editor_property("HeldActor")
        state["drinks"].call_method("UseDrinks", (hit, held, True))
        yield from settle(0.3)
        check("poured out at the tap", at("GlassMl", wine_glass) == 0 and at("GlassDrink", wine_glass) == 0)
        for _ in range(2):  # the tap on, then the scrub
            dishes.call_method("TryUse", (held, hit))
            yield from settle(1.0)
        yield from settle(8.0)
        check("washed", list(dishes.get_editor_property("Levels"))[dirty] == 0)

        # the toast (#1222): the right button with a glass in the hand, a clink, a line and the glass raised
        yield from home()
        newyear, = [a for a in u.GameplayStatics.get_all_actors_of_class(state["game"], u.Actor)
                    if a.get_class().get_name() == "BP_LundenNewYear_C"]
        yield from take(glass_id)
        yield from stand((TABLE[0], TABLE[1], TABLE[2]), (TABLE[0] + 75, TABLE[1] - 30))
        check("the hint offers the toast", "skåla" in value("HintWords").lower())
        toasts = newyear.get_editor_property("Toasts")
        for _ in range(3):  # (held two frames, as test_new_year_glasses: the actor polls the key in its tick)
            u.SystemLibrary.execute_console_command(state["game"], "Input.+key RightMouseButton 1", state["pc"])
            yield
            yield
            u.SystemLibrary.execute_console_command(state["game"], "Input.-key RightMouseButton", state["pc"])
            yield from settle(0.25)
            if newyear.get_editor_property("Toasts") > toasts:
                break
        yield from picture("toast", 0)
        out["toast"] = str(newyear.get_editor_property("LastToast"))
        check("the right button toasts and raises the glass", newyear.get_editor_property("Toasts") == toasts + 1
              and value("Raises") == 1 and value("Raising") and out["toast"].startswith("Skål"))
        yield from settle(1.2)
        check("the glass is down again", not value("Raising"))

        # the dishwasher's upper rack (the web's parkCup): a full glass is refused, an empty one is washed
        washer, = [a for a in u.GameplayStatics.get_all_actors_of_class(state["game"], u.Actor)
                   if a.get_class().get_name() == "BP_LundenDishwasher_C"]
        hand = state["hand"]
        fronts = [str(t) for t in hand.get_editor_property("StoreFronts")]
        accepts = [str(t) for t in hand.get_editor_property("StoreAccepts")]
        rides = list(hand.get_editor_property("StoreRides"))
        rack = next(k for k in range(len(fronts)) if accepts[k] == "glass" and rides[k])
        index = item(glass_id)
        check("the rack's slot takes the glass", hand.call_method("Fits", (index, rack)))
        check("the glass cabinet does not", not any(hand.call_method("Fits", (index, k)) for k in range(len(fronts))
                                                    if accepts[k] == "glass" and not rides[k]))
        state["drinks"].set_editor_property("GlassMl", [50.0 if i == wine_glass else v
                                                        for i, v in enumerate(value("GlassMl"))])
        thing = hand.get_editor_property("HeldActor")
        used = washer.call_method("UseDishwasher", (hit, thing, True, rack))
        out["full in the washer"] = str(washer.get_editor_property("LastRefusal"))
        check("a glass with drink in it is refused", used and out["full in the washer"] == "Häll ut det som är i koppen först")
        state["drinks"].set_editor_property("GlassMl", [0.0 if i == wine_glass else v
                                                        for i, v in enumerate(value("GlassMl"))])
        dishes = state["pawn"].get_component_by_class(u.load_class(None, DISHES))
        dishes.call_method("Soil", (glass_id, 2))
        tags = [str(t) for t in washer.get_editor_property("RackTags")]
        doors = {str(a.get_editor_property("Id")): a for a in u.GameplayStatics.get_all_actors_of_class(state["game"], u.Actor)
                 if a.get_class().get_name() == "BP_LundenSwingDoor_C"}
        door = doors[str(washer.get_editor_property("DoorTag")).split(":", 1)[1]]
        upper = doors[fronts[rack].split(":", 1)[1]]
        out["racks"] = tags
        door.call_method("OpenDoor")
        yield from settle(1.5)
        upper.call_method("OpenDoor")
        yield from settle(1.5)
        check("put in the upper rack", hand.call_method("PutInSlot", (rack,)))
        yield from settle(0.6)
        check("the glass rides the rack", thing.get_attach_parent_actor() == upper and hand.get_editor_property("Held") < 0)
        u.SystemLibrary.execute_console_command(state["game"], "fov 0", state["pc"])
        where = thing.get_actor_location()
        yield from stand((where.x, where.y, where.z), (where.x - 70, where.y + 45))
        yield from picture("upper-rack", 55.0)
        upper.call_method("CloseDoor")
        yield from settle(1.5)
        door.call_method("CloseDoor")
        yield from settle(1.5)
        washer.set_editor_property("Seconds", 2.0)
        washer.call_method("Start")
        yield from settle(5.0)
        check("the dishwasher washes it",
              list(dishes.get_editor_property("Levels"))[dirty] == 0 and washer.get_editor_property("Phase") == 3)

        # back at its place in BESTÅ a glass is empty and clean
        yield from take(flute)
        yield from home()
        check("put back in BESTÅ it is empty", at("GlassMl", other_glass) == 0 and at("GlassDrink", other_glass) == 0)

        # the shared room (#2341): rows as the launcher writes them, and what the game tells it
        share = next(c for c in state["pawn"].get_components_by_class(u.ActorComponent)
                     if c.get_class().get_name() == "BPC_LundenSharedThings_C")
        u.SystemLibrary.clear_timer(share, "Sync")  # this script is the launcher's table now
        rows = []

        def step(*more):
            rows.extend(more)
            share.call_method("Step", ("\n".join([HEADER, "things\t1", *rows]),))
            yield from settle(0.3)

        def sent():
            return [str(x) for x in share.get_editor_property("Sent")]

        wire = {str(i): str(w) for i, w in zip(share.get_editor_property("ItemIds"), share.get_editor_property("WireIds"))}
        rows_of = {g["id"]: f"t{g['thing']}" for g in spec["living"] + spec["bottles"]}
        out["wire"] = {k: wire.get(k) for k in (flute, glass_id, wine["id"])}
        check("the glasses and bottles are the web's t<i>", all(wire.get(k) == v for k, v in rows_of.items()))
        yield from step()  # the welcome
        # our champagne glass on the table with half a glass of beer: told with its drink as the web's drinkData
        yield from take(flute)
        yield from put((TABLE[0], TABLE[1] - 20, TABLE[2]))
        state["drinks"].set_editor_property("GlassMl", [125.0 if i == other_glass else v for i, v in enumerate(value("GlassMl"))])
        state["drinks"].set_editor_property("GlassDrink", [4 if i == other_glass else v for i, v in enumerate(value("GlassDrink"))])
        yield from step()
        mine = [c for c in sent() if c.startswith(f"shared\tth\t{wire[flute]}\tput\t")]
        out["told"] = mine[-1] if mine else None
        check("a glass we fill is told with its drink",
              mine and mine[-1].split("\t")[-1] == "{%22a%22:{%22beer%22:0.5}}" and mine[-1].count("\t") == 10)
        # another player's whisky glass, drunk from, with a splash of coffee (dropped here), on the table
        tumbler = living + next(i for i, g in enumerate(spec["living"]) if g["name"] == "whiskyglaset")
        tumbler_id = at("GlassIds", tumbler)
        there = (TABLE[0], TABLE[1] + 20, TABLE[2])
        drink = "{%22a%22:{%22whisky%22:0.2,%22coffee%22:0.1},%22u%22:1}"
        yield from step(f"th\t{wire[tumbler_id]}\t1\tworld\t0\t0\t{there[0]}\t{there[1]}\t{there[2]}\t0\t0\t0\t{drink}")
        glass_actor = carry(tumbler_id)[1]
        dishes = state["pawn"].get_component_by_class(u.load_class(None, DISHES))
        level = lambda ident: list(dishes.get_editor_property("Levels"))[[str(t) for t in dishes.get_editor_property("ItemTags")].index(ident)]  # noqa: E731
        out["fromRoom"] = {"ml": at("GlassMl", tumbler), "kind": at("GlassDrink", tumbler), "dish": level(tumbler_id)}
        check("the room's glass stands there with its whisky, drunk from",
              (glass_actor.get_actor_location() - u.Vector(*there)).length() < 1 and not glass_actor.get_editor_property("hidden")
              and abs(at("GlassMl", tumbler) - 50) < 0.1 and at("GlassDrink", tumbler) == 3 and level(tumbler_id) == 1)
        # and the web's wine bottle put down beside it: only where it stands
        bottle_actor = carry(wine["id"])[1]
        beside = (TABLE[0] - 20, TABLE[1], TABLE[2])
        yield from step(f"th\t{wire[wine['id']]}\t2\tworld\t0\t0\t{beside[0]}\t{beside[1]}\t{beside[2]}\t0\t0\t0")
        check("the room's bottle stands there", (bottle_actor.get_actor_location() - u.Vector(*beside)).length() < 1)
        count = len(sent())
        yield from step()
        check("what the room gave is not told back", len(sent()) == count)
        yield from stand((TABLE[0], TABLE[1], TABLE[2] + 12), (TABLE[0] + 80, TABLE[1] - 30))
        yield from picture("shared-from-the-room", 50.0)
        # another player takes the glass: hidden here; the room sends it home: empty and clean at its place
        yield from step(f"th\t{wire[tumbler_id]}\t3\theld\t0\t0")
        check("a glass another player holds is hidden here", glass_actor.get_editor_property("hidden"))
        yield from step(f"th\t{wire[tumbler_id]}\t4\thome\t0\t0")
        yield from settle(0.5)
        check("sent home by the room it is empty and clean", not glass_actor.get_editor_property("hidden")
              and at("GlassMl", tumbler) == 0 and at("GlassDrink", tumbler) == 0 and level(tumbler_id) == 0)
        u.log("LUNDEN_WINE_OK " + json.dumps(out, ensure_ascii=False))
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated, editor)
