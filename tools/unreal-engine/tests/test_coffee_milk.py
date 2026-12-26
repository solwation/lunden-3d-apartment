"""#2913: milk from the carton into coffee cups with the ordinary inputs, in PIE on L_Lunden (as src/cups.js pourFrom).

1. Two cups out of the cupboard onto the worktop; the first gets coffee (a shortcut: CupAmounts 0.6, as from the jug,
   which test_coffee covers); the carton out of the open fridge.
2. E on the coffee: a splash of DRINKS.pour.cup.milk.add; café au lait (Contents.color); the coffee cooler by
   CUP_STEAM.milk x the milk's share and its steam weaker; the carton DRINKS.ml.cup x the splash poorer.
3. E on the empty cup: DRINKS.pour.cup.milk.empty, a cup of milk (its own colour, no steam); splashes up to full, then
   "Koppen är full", and the carton runs it over (#2341, Cup.overflow: a milk splash, the carton keeps its milk).
   The carton's last 10 ml pour what is left, then "Mjölken är slut".
4. Restart: both cups' milk and fill and the carton come back from the profile, with their colours and the steam.
5. A sip from the café au lait: every part in proportion, only the coffee share counts as coffee (Kaffeturbo).
Copy to Content/Python and run with filter Editor.Python.Lunden.test_coffee_milk (-WithRhi for the pictures).
The test owns a temporary save profile and puts the previous local save files back even on failure.
"""

import json
from pathlib import Path
import sys
import time

import unreal as u

project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(project.parents[1] / "tools/unreal-engine/tests"))
sys.path.insert(0, str(project.parents[1] / "tools/unreal-engine/python"))
import coffee_milk  # noqa: E402
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

measurements = json.loads((project / "Import/measurements.json").read_text(encoding="utf-8"))
spec = measurements["interaction"]["coffee"]
drinks_spec = measurements["interaction"]["drinks"]
MILK = coffee_milk.config()
# test_drinks' worktop beside the hob (a drinking glass is put down there), and a hand's width further along it
COUNTER = u.Vector(*measurements["interaction"]["hob"]["pan"]["onHob"]["location"]) + u.Vector(0, 75, 0)
SECOND = COUNTER + u.Vector(0, -22, 0)
FLOOR = 1.4  # cm: L1007's ground floor (test_coffee.py)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("Compose L_Lunden with the kitchen before testing milk in coffee")
capture_enabled = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(300)


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "engine": u.SystemLibrary.get_engine_version(), "checks": []}
    out = project / "Saved" / "CoffeeMilk2913"
    out.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    deadline = time.monotonic() + 270
    state = {}

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Coffee milk test timed out")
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

    def near(a, b, tol=1e-3):
        return abs(a - b) <= tol

    def actor(tag):
        actors = u.GameplayStatics.get_all_actors_with_tag(state["game"], tag)
        if len(actors) != 1:
            raise RuntimeError(f"Expected one actor tagged {tag}, found {len(actors)}")
        return actors[0]

    def kitchen(name):
        return state["kitchen"].get_editor_property(name)

    def drinks(name):
        return state["drinks"].get_editor_property(name)

    def cup(i):
        return {"fill": list(kitchen("CupAmounts"))[i], "milk": list(kitchen("CupMilk"))[i],
                "heat": list(kitchen("CupHeat"))[i], "steam": list(kitchen("CupSteamLevel"))[i]}

    def colour(i):
        look = list(kitchen("CupLooks"))[i]
        get = getattr(look, "k2_get_vector_parameter_value", None) or look.get_vector_parameter_value
        c = get("BaseColorFactor")
        return [c.r, c.g, c.b]

    def colour_ok(i, coffee, milk):
        want, have = coffee_milk.mix(coffee, milk, MILK), colour(i)
        return all(abs(a - b) < 0.004 for a, b in zip(want, have)), {"want": want, "have": have}

    def play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hands = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C"]
                kitchens = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:coffee")
                found = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:drinks")
                if hands and kitchens and found and hands[0].get_editor_property("HomeReady") \
                        and found[0].get_editor_property("Loaded"):
                    break
            yield from wait()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pawn.get_controller(), kitchen=kitchens[0], drinks=found[0])
        if capture_enabled:  # a summer afternoon, as test_drinks
            skies = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
            if skies:
                skies[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 21, "Hour": 14,
                                                "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
                skies[0].call_method("UpdateSky")
        yield from seconds(0.3)

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()

    def stand(target, where):
        pawn, pc = state["pawn"], state["pc"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(where[0], where[1], FLOOR + height + 2), False, True)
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

    def use(target, where=None, key="E"):
        state["drinks"].set_editor_property("LastRefusal", "")
        yield from stand(target, where or (430, target.y))
        yield from press(key)
        hit = state["hand"].get_editor_property("HitActor")
        at = state["pawn"].get_actor_location()
        result.setdefault("aims", []).append({"target": [target.x, target.y, target.z], "handHit": hit.get_actor_label() if hit else None,
                                              "pawn": [at.x, at.y, at.z], "held": state["hand"].get_editor_property("Held")})

    def held():
        hand = state["hand"]
        return hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None

    def picture(file, fov=None):
        if not capture_enabled:
            return
        pc, game = state["pc"], state["game"]
        if fov:
            u.SystemLibrary.execute_console_command(game, f"fov {fov}", pc)
            yield from seconds(0.2)
        target = out / (file + ".png")
        target.unlink(missing_ok=True)
        size = viewport_capture.request(game, target, pc)
        while not target.is_file():
            yield from wait()
        result.setdefault("pictures", {})[target.name] = viewport_capture.verify(target, size)
        if fov:
            u.SystemLibrary.execute_console_command(game, "fov 0", pc)
            yield from seconds(0.2)

    def look_at_cups(file):
        a, b = cup_actor(0).get_actor_location(), cup_actor(1).get_actor_location()
        mid = (a + b) * 0.5
        yield from stand(mid, (mid.x - 75, mid.y - 10))
        yield from seconds(0.3)
        yield from picture(file, 40)

    def cup_box(i):
        return actor("carry:" + spec["cups"][i]["id"])

    def cup_actor(i):
        return cup_box(i).get_attach_parent_actor()

    def door(front):
        return actor("interact:" + front)

    carton_home = u.Vector(*drinks_spec["carton"]["location"])
    by_fridge = (carton_home.x, carton_home.y - 110)

    def take_carton():
        fridge = door(drinks_spec["fridgeDoor"])
        if not fridge.get_editor_property("TargetOpen"):
            yield from use(actor("storage-use:" + drinks_spec["fridgeDoor"]).get_actor_location(), by_fridge)
            yield from seconds(0.9)
        yield from use(actor("carry:" + drinks_spec["carton"]["id"]).get_actor_location(), by_fridge)
        check("the carton is taken from the open fridge", held() == drinks("Carton"))

    def pour(i):
        yield from use(cup_box(i).get_actor_location())
        result.setdefault("pours", []).append({"cup": i, **cup(i), "carton": drinks("MilkMl"), "refusal": drinks("LastRefusal")})

    try:
        yield from play()
        check("a fresh profile: no milk in the cups and a full carton",
              all(v == 0 for v in kitchen("CupMilk")) and drinks("MilkMl") == drinks_spec["milk"]["ml"])
        # 1. two cups out; coffee in the first
        yield from use(actor("coffee:cabinet").get_actor_location())
        check("the cup cupboard opens", kitchen("CabinetOpen"))
        for i, spot in ((0, COUNTER), (1, SECOND)):
            yield from use(cup_box(i).get_actor_location())
            check(f"cup {i + 1} is taken from the cupboard", held() == cup_actor(i))
            yield from use(spot)
            check(f"cup {i + 1} is put down on the worktop", held() is None)
        state["kitchen"].set_editor_property("CupAmounts", [0.6, 0.0, 0.0])  # (shortcut: coffee from the jug)
        yield from seconds(0.3)
        hot = cup(0)
        check("the coffee is hot", hot["heat"] > 0.99 and hot["steam"] > 0.7, **hot)
        yield from take_carton()
        # 2. a splash in the coffee
        yield from stand(cup_box(0).get_actor_location(), (430, cup_box(0).get_actor_location().y))
        pre = cup(0)
        yield from pour(0)
        splash = cup(0)
        poured = MILK["add"] * MILK["cupMl"]
        check("E on the coffee pours a splash of milk", near(splash["fill"], 0.6 + MILK["add"]) and near(splash["milk"], MILK["add"])
              and near(drinks("MilkMl"), drinks_spec["milk"]["ml"] - poured) and held() == drinks("Carton"),
              carton=drinks("MilkMl"), **splash)
        ok, seen = colour_ok(0, 0.6, MILK["add"])
        check("the coffee turns café au lait (Contents.color)", ok, **seen)
        cooled = pre["heat"] - 2.5 * MILK["add"] / (0.6 + MILK["add"])
        level = splash["heat"] * min(1, 0.6 / 0.75 * 1.15) * (0.45 + 0.55 * 0.75)
        check("the milk cools the coffee and weakens its steam", near(splash["heat"], cooled, 0.012) and near(splash["steam"], level, 0.003)
              and splash["steam"] < hot["steam"], want=cooled, level=level, **splash)
        # 3. a cup of milk, then splashes to the brim, then full
        yield from pour(1)
        white = cup(1)
        check("E on the empty cup pours a cup of milk", near(white["fill"], MILK["empty"]) and near(white["milk"], MILK["empty"])
              and near(drinks("MilkMl"), drinks_spec["milk"]["ml"] - poured - MILK["empty"] * MILK["cupMl"]), carton=drinks("MilkMl"), **white)
        ok, seen = colour_ok(1, 0, MILK["empty"])
        check("a cup of milk is milk white and does not steam", ok and white["steam"] == 0, **seen)
        yield from look_at_cups("milk-in-cups")
        yield from pour(1)
        yield from pour(1)
        check("splashes fill the cup of milk to the brim only", near(cup(1)["fill"], 1) and near(cup(1)["milk"], 1), **cup(1))
        before, spills = drinks("MilkMl"), drinks("Spills")
        yield from pour(1)
        splash = drinks("Splash")
        # #2341: the carton on a full cup runs it over (cups.js Cup.overflow, #288): a milk splash beside it, the
        # deduction, the carton keeps its milk (milk.js pour drains nothing) and the cup what it had
        check("a full cup is refused and the carton runs it over", drinks("LastRefusal") == MILK["fullText"]
              and drinks("MilkMl") == before and drinks("Spills") == spills + 1 and not splash.get_editor_property("hidden")
              and near(cup(1)["fill"], 1) and near(cup(1)["milk"], 1),
              refusal=drinks("LastRefusal"), spills=drinks("Spills"), carton=drinks("MilkMl"), **cup(1))
        beside = splash.get_actor_location() - cup_actor(1).get_actor_location()
        result["milk splash beside the cup, cm"] = round((beside.x ** 2 + beside.y ** 2) ** 0.5, 2)
        check("the milk splash lies beside the cup", result["milk splash beside the cup, cm"] > 3)
        yield from seconds(1.2)
        yield from look_at_cups("milk-run-over")
        state["drinks"].set_editor_property("MilkMl", 10.0)  # (shortcut: the last 10 ml in the carton)
        yield from pour(0)
        check("the last of the carton pours what is left", near(cup(0)["fill"], 0.75 + 10 / MILK["cupMl"])
              and near(cup(0)["milk"], MILK["add"] + 10 / MILK["cupMl"]) and drinks("MilkMl") == 0, **cup(0))
        yield from pour(0)
        check("an empty carton is refused", drinks("LastRefusal") == drinks_spec["texts"]["empty"])
        kept = {i: cup(i) for i in (0, 1)}
        yield from stop()
        saved = dict(u.GameplayStatics.load_game_from_slot(save_isolation.SLOT, 0).get_editor_property("KitchenValues"))
        check("the cups' fill and milk and the carton are in the profile",
              all(near(saved.get(f"l1007.coffee.cup.{i}", -1), kept[i]["fill"]) and near(saved.get(f"l1007.coffee.milk.{i}", -1), kept[i]["milk"])
                  for i in (0, 1)) and saved.get("l1007.drinks.milk") == 0,
              saved={k: v for k, v in saved.items() if "coffee.cup" in k or "coffee.milk" in k or "drinks.milk" in k})
        # 4. restart
        yield from play()
        yield from seconds(0.3)
        back = {i: cup(i) for i in (0, 1)}
        check("after a restart the milk is back in both cups", all(near(back[i]["fill"], kept[i]["fill"]) and near(back[i]["milk"], kept[i]["milk"])
              for i in (0, 1)) and drinks("MilkMl") == 0, back=back)
        a, b = colour_ok(0, kept[0]["fill"] - kept[0]["milk"], kept[0]["milk"]), colour_ok(1, 0, 1)
        check("the restored cups keep their colours", a[0] and b[0], coffee=a[1], milk=b[1])
        check("the restored café au lait steams, cooled by its milk; the milk does not",
              0.2 < back[0]["heat"] < 0.6 and back[0]["steam"] > 0 and back[1]["steam"] == 0, back=back)
        yield from look_at_cups("milk-after-restart")
        # 5. a sip
        for _ in range(2):  # the carton came back in the hand with the save: onto its shelf (a shut fridge opens first)
            if held() is not None:
                yield from use(carton_home, by_fridge)
                yield from seconds(0.9)
        check("the carton is put back", held() is None)
        yield from use(cup_box(0).get_actor_location())
        check("the café au lait is taken", held() == cup_actor(0))
        drunk = kitchen("CoffeeDrunkTotal")
        yield from press("LeftMouseButton")
        after = cup(0)
        f, m = back[0]["fill"], back[0]["milk"]
        sip = min(0.2, f)
        check("a sip drinks milk and coffee in proportion, and counts only the coffee",
              near(after["fill"], f - sip) and near(after["milk"], m * (f - sip) / f)
              and near(kitchen("CoffeeDrunkTotal") - drunk, sip * (f - m) / f), drunk=kitchen("CoffeeDrunkTotal") - drunk, **after)
        u.log("LUNDEN_COFFEE_MILK_PIE_OK")
    finally:
        try:
            if editor.get_game_world():
                yield from stop()
        finally:
            original.restore()
            (out / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
