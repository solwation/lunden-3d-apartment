"""#2341: kaffekask and a cup that runs over, with the ordinary inputs, in PIE on L_Lunden (src/cups.js, #169, #288).

1. Two cups out of the cupboard onto the worktop; the first gets coffee (a shortcut: CupAmounts 0.6, as test_coffee_milk).
2. A whisky bottle in the hand aimed at the coffee: the hint offers the whisky; E pours DRINKS.pour.cup.whisky.add, the
   bottle tips, and the coffee takes the whisky's colour (Contents.color); then the hint names "koppen med kaffekask".
3. A full cup (shortcut: CupAmounts 1) with the bottle: "Koppen är full", and it runs over (Cup.overflow): a whisky
   splash beside it, penalties.spill; the cup keeps what it had.
4. The jug with coffee in it on the full cup runs it over too: the jug loses 0.05, a coffee splash; nothing goes in.
   The milk carton on the full cup runs it over (test_coffee_milk checks its refusal and splash).
5. Restart: the whisky in the cup comes back from the profile, with its colour.
6. A sip from the kaffekask counts as `kask` (main.js onSip), only its coffee share as coffee (Kaffeturbo).
Copy to Content/Python and run with filter Editor.Python.Lunden.test_coffee_kask (-WithRhi for the pictures).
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
    raise RuntimeError("Compose L_Lunden with the kitchen before testing whisky in coffee")
capture_enabled = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(300)


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "engine": u.SystemLibrary.get_engine_version(), "checks": []}
    out = project / "Saved" / "CoffeeKask2341"
    out.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    deadline = time.monotonic() + 270
    state = {}

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Coffee kask test timed out")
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
        eye = state["pc"].player_camera_manager.get_camera_location()
        result.setdefault("views", {})[file] = {"eye": [eye.x, eye.y, eye.z], "target": [mid.x, mid.y, mid.z], "fov": 40,
                                                "cups": [[v.x, v.y, v.z] for v in (a, b)]}
        yield from picture(file, 40)

    def cup_box(i):
        return actor("carry:" + spec["cups"][i]["id"])

    def cup_actor(i):
        return cup_box(i).get_attach_parent_actor()

    def door(front):
        return actor("interact:" + front)

    bottle = next(b for b in drinks_spec["bottles"] if b["kind"] == "whisky")

    def tagged_item(ident):
        return [str(t) for t in state["hand"].get_editor_property("ItemTags")].index(ident)

    def take(ident):  # (the hand's own Take, as test_wine: bottles and the jug are not the subject here)
        box = actor("carry:" + ident)
        state["hand"].call_method("Take", (tagged_item(ident), box.get_attach_parent_actor(), box))
        yield from seconds(0.4)

    def home():
        hand = state["hand"]
        i = hand.get_editor_property("Held")
        hand.call_method("Release", (list(hand.get_editor_property("HomeLocation"))[i],
                                     list(hand.get_editor_property("HomeRotation"))[i], True))
        yield from seconds(0.6)

    def whisky(i):
        return list(kitchen("CupWhisky"))[i]

    def kask_colour(i, coffee, milk, whisky_part):
        want, have = coffee_milk.mix(coffee, milk, MILK, whisky=whisky_part), colour(i)
        return all(abs(a - b) < 0.004 for a, b in zip(want, have)), {"want": want, "have": have}

    def counters():
        stats = next((x for x in state["pc"].get_components_by_class(u.ActorComponent)
                      if x.get_class().get_name() == "BPC_LundenStats_C"), None)
        return dict(stats.call_method("LoadStats").get_editor_property("Counters")) if stats else {}

    def aim(i):
        target = cup_box(i).get_actor_location()
        yield from stand(target, (430, target.y))

    try:
        yield from play()
        check("a fresh profile: no whisky in the cups", all(v == 0 for v in kitchen("CupWhisky")))
        # (#2341: a Level_l1007_coffee generated before the whisky has an empty CupWhisky: the tick sizes it again)
        state["kitchen"].set_editor_property("CupWhisky", [])
        yield from seconds(0.3)
        check("an empty CupWhisky (a level from before the whisky) is sized to the cups again",
              len(kitchen("CupWhisky")) == len(kitchen("CupAmounts")) > 0, whisky=len(kitchen("CupWhisky")))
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
        # 2. a splash of whisky in the coffee
        yield from take(bottle["id"])
        check("the whisky bottle is in the hand", held() is not None and held() != cup_actor(0))
        yield from aim(0)
        yield from seconds(0.2)
        hint = drinks("HintWords")
        result["hint"] = hint
        check("the hint offers whisky in the cup", hint == "Tryck E för att hälla whisky i koppen", hint=hint)
        yield from press()
        add = MILK["whiskyAdd"]
        check("E pours a splash of whisky into the coffee", near(cup(0)["fill"], 0.6 + add) and near(whisky(0), add)
              and kitchen("WhiskyPours") == 1, whisky=whisky(0), **cup(0))
        check("the bottle tips as it pours", drinks("PourThing") == held(), thing=str(drinks("PourThing")))
        ok, seen = kask_colour(0, 0.6, 0, add)
        check("the coffee takes the whisky's colour (Contents.color)", ok, **seen)
        yield from seconds(0.2)
        hint = drinks("HintWords")
        result["kask hint"] = hint
        check("the hint names the cup with whisky in the coffee (cups.js target.name)",
              hint == "Tryck E för att hälla whisky i koppen med kaffekask", hint=hint)
        yield from seconds(1.0)
        yield from look_at_cups("kask")
        # 3. the bottle on a full cup: refused, and it runs over
        state["kitchen"].set_editor_property("CupAmounts", [1.0, 0.0, 0.0])  # (shortcut: a cup to the brim)
        yield from seconds(0.3)
        spills = drinks("Spills")
        yield from aim(0)
        state["drinks"].set_editor_property("LastRefusal", "")
        yield from press()
        splash = drinks("Splash")
        check("the bottle on a full cup is refused and runs it over (Cup.overflow, #288)",
              drinks("LastRefusal") == MILK["fullText"] and drinks("Spills") == spills + 1
              and not splash.get_editor_property("hidden") and near(cup(0)["fill"], 1.0) and near(whisky(0), add),
              refusal=drinks("LastRefusal"), spills=drinks("Spills"), whisky=whisky(0), **cup(0))
        beside = splash.get_actor_location() - cup_actor(0).get_actor_location()
        result["splash beside the cup, cm"] = round((beside.x ** 2 + beside.y ** 2) ** 0.5, 2)
        check("the splash lies beside the cup", result["splash beside the cup, cm"] > 3)
        yield from seconds(1.2)
        yield from look_at_cups("cup-run-over")
        yield from home()
        check("the bottle is put back", held() is None)
        # 4. the jug with coffee on the full cup runs it over; nothing goes in
        yield from take(spec["jug"]["id"])
        check("the jug is in the hand", held() == kitchen("Jug"))
        state["kitchen"].set_editor_property("JugCoffee", 0.5)  # (shortcut: a brewed pot)
        spills = drinks("Spills")
        yield from aim(0)
        yield from press()
        check("the jug on a full cup runs it over: the jug loses 0.05", near(kitchen("JugCoffee"), 0.45)
              and kitchen("JugOverflows") == 1 and drinks("Spills") == spills + 1 and near(cup(0)["fill"], 1.0),
              jug=kitchen("JugCoffee"), spills=drinks("Spills"), **cup(0))
        state["kitchen"].set_editor_property("JugCoffee", 0.03)
        spills = drinks("Spills")
        yield from aim(0)
        yield from press()
        check("an all but empty jug does not run it over", near(kitchen("JugCoffee"), 0.03) and drinks("Spills") == spills,
              jug=kitchen("JugCoffee"), spills=drinks("Spills"))
        yield from use(u.Vector(*spec["jug"]["position"]))
        if held() is not None:
            yield from home()
        check("the jug is put back", held() is None)
        state["kitchen"].set_editor_property("CupAmounts", [0.6 + add, 0.0, 0.0])  # (back to the kaffekask)
        yield from seconds(0.3)
        state["kitchen"].call_method("SaveCoffee")
        kept = {"fill": cup(0)["fill"], "whisky": whisky(0)}
        yield from stop()
        saved = dict(u.GameplayStatics.load_game_from_slot(save_isolation.SLOT, 0).get_editor_property("KitchenValues"))
        check("the cup's whisky is in the profile", near(saved.get("l1007.coffee.whisky.0", -1), kept["whisky"]),
              saved={k: v for k, v in saved.items() if "coffee." in k})
        # 5. restart
        yield from play()
        yield from seconds(0.3)
        check("after a restart the whisky is back in the cup", near(cup(0)["fill"], kept["fill"]) and near(whisky(0), kept["whisky"]),
              whisky=whisky(0), **cup(0))
        ok, seen = kask_colour(0, kept["fill"] - kept["whisky"], 0, kept["whisky"])
        check("the restored kaffekask keeps its colour", ok, **seen)
        # 6. a sip of kaffekask
        for _ in range(2):
            if held() is not None:
                yield from home()
        before = counters()
        yield from use(cup_box(0).get_actor_location())
        check("the kaffekask is taken", held() == cup_actor(0))
        drunk = kitchen("CoffeeDrunkTotal")
        yield from press("LeftMouseButton")
        f, w = kept["fill"], kept["whisky"]
        sip = min(0.2, f)
        after = counters()
        result["counters"] = {k: (before.get(k, 0), after.get(k, 0)) for k in ("kask", "coffee", "whisky")}
        check("a sip of kaffekask counts as kask, and only its coffee as coffee",
              near(cup(0)["fill"], f - sip) and near(whisky(0), w * (f - sip) / f)
              and near(kitchen("CoffeeDrunkTotal") - drunk, sip * (f - w) / f)
              and after.get("kask", 0) == before.get("kask", 0) + 1, counters=result["counters"], whisky=whisky(0), **cup(0))
        u.log("LUNDEN_COFFEE_KASK_PIE_OK")
    finally:
        try:
            if editor.get_game_world():
                yield from stop()
        finally:
            original.restore()
            (out / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
