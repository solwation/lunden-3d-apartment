"""A caught fish on the oven tray and in the air fryer's basket with ordinary E presses, a restart while they cook, and
the one-kind-of-food refusals (#2341, #2355; src/fishing.js intoOven / intoFryer, river_fishing_keep.py UseCatchOven).

Copy to Content/Python and run run-tests.ps1 -WithRhi with filter Editor.Python.Lunden.test_fish_appliances on the
composed map. The test owns a temporary save profile and puts the previous local save files back even on failure. The
catches are landed with the station's LandCatch (as a struck bite does; the river is not visited). It sets
the sausage pack down on the kitchen floor by moving it; every other step is an E press with the view on its target.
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
I = measurements["interaction"]
OVEN, FRYER, SPEC, HOB = I["oven"], I["airFryer"], I["sausages"], I["hob"]
FREEZER = next(s["front"] for s in I["carry"]["stores"] if s["id"] == "freezer")
FRIDGE = I["drinks"]["fridgeDoor"]
SLOT_KEYS = ("F1", "F2", "F3", "F4", "F6")  # (test_river_catch.py)
CONTRACT = json.loads((project.parents[1] / "tools/unreal-engine/fishing-contract.json").read_text(encoding="utf-8"))
FLOOR = 1.4
PACK_SPOT = u.Vector(440, 300, FLOOR)
weather = u.EditorAssetLibrary.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
    raise RuntimeError("Compose L_Lunden with the kitchen before testing it")
capture_enabled = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(480)


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "engine": u.SystemLibrary.get_engine_version(), "checks": []}
    out = project / "Saved/FishAppliances2341"
    out.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    deadline = time.monotonic() + 450
    state = {}

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("The fish appliance PIE test timed out")
        yield

    def seconds(duration):
        game = state["game"]
        end = u.GameplayStatics.get_time_seconds(game) + duration
        while u.GameplayStatics.get_time_seconds(game) < end:
            yield from wait()

    def check(label, ok, **details):
        result["checks"].append({"check": label, "ok": bool(ok), **details})
        if not ok:
            raise RuntimeError(f"{label}: {details}, aim: {result.get('lastAim')}")

    def actor(tag):
        actors = u.GameplayStatics.get_all_actors_with_tag(state["game"], tag)
        if len(actors) != 1:
            raise RuntimeError(f"Expected one actor tagged {tag}, found {len(actors)}")
        return actors[0]

    def ov(name):
        return state["oven"].get_editor_property(name)

    def sv(name):
        return state["s"].get_editor_property(name)

    def hb(name):
        return state["hob"].get_editor_property(name)

    def setv(name, index, value):
        values = list(sv(name))
        values[index] = value
        state["s"].set_editor_property(name, values)

    def play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hands = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C"]
                ovens = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:oven")
                hobs = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:hob")
                found = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sausages")
                station = u.GameplayStatics.get_all_actors_with_tag(game, "river-fishing:station")
                if station and station[0].get_editor_property("KeepLoaded") and hands and ovens and hobs and found and hands[0].get_editor_property("HomeReady") \
                        and ovens[0].get_editor_property("FryerBasket") and found[0].get_editor_property("Pack"):
                    break
            yield from wait()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pawn.get_controller(), oven=ovens[0], hob=hobs[0], s=found[0], station=station[0])
        if capture_enabled:
            u.SystemLibrary.execute_console_command(game, "viewmode lit", state["pc"])
            skies = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
            if skies:
                skies[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 21, "Hour": 14,
                                                "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
                skies[0].call_method("UpdateSky")
        u.MaterialLibrary.set_scalar_parameter_value(game, weather, "PowerAvailable", 1.0)
        yield from seconds(0.5)

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()

    def look(target, where):
        pawn, pc = state["pawn"], state["pc"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(where[0], where[1], FLOOR + height + 2), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(0.35)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), target))
        yield from seconds(0.25)

    def press():
        pc, game = state["pc"], state["game"]
        u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
        yield
        u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
        yield from seconds(0.45)

    def use(target, where):
        state["s"].set_editor_property("LastRefusal", "")
        state["oven"].set_editor_property("LastRefusal", "")
        yield from look(target, where)
        yield from press()
        hit = state["hand"].get_editor_property("HitActor")
        result["lastAim"] = {"target": [target.x, target.y, target.z], "handHit": hit.get_actor_label() if hit else None}

    def held():
        hand = state["hand"]
        return hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None

    def picture(name, target, where):
        if not capture_enabled:
            return
        yield from look(target, where)
        yield from seconds(0.6)
        path = out / (name + ".png")
        path.unlink(missing_ok=True)
        size = viewport_capture.request(state["game"], path, state["pc"])
        while not path.is_file():
            yield from wait()
        result.setdefault("pictures", {})[path.name] = viewport_capture.verify(path, size)

    def cook(i):
        return list(sv("SCook"))[i]

    def on_spot(i, parent, rel):
        spot = u.MathLibrary.transform_location(parent.get_actor_transform(), u.Vector(*rel))
        return (sv("Sausages")[i].get_actor_location() - spot).length()

    def door():
        return actor("interact:" + OVEN["door"])

    def set_door(open_):
        target = actor("storage-use:" + OVEN["door"]).get_actor_location()
        for _ in range(2):
            if door().get_editor_property("TargetOpen") != open_:
                yield from use(target, (400, target.y))
                yield from seconds(ov("DoorSeconds") + 0.3)
        check(f"the oven door is {'open' if open_ else 'shut'}", door().get_editor_property("TargetOpen") == open_)

    def st(name):
        return state["station"].get_editor_property(name)

    def set_st(name, index, value):
        values = list(st(name))
        values[index] = value
        state["station"].set_editor_property(name, values)

    def stat(key):
        stats = next(c for c in state["pc"].get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenStats_C")
        saved = stats.call_method("LoadStats")
        return int(dict((str(k), v) for k, v in saved.get_editor_property("Counters").items()).get(key, 0))

    def land(species):
        """A struck bite (the station's LandCatch): a fish into the hand; returns (actor, index)."""
        fish_id = next(f["id"] for f in CONTRACT["fish"] if f["species"] == species)
        state["station"].set_editor_property("Hooked", fish_id)
        state["station"].call_method("LandCatch")
        yield from seconds(1.0)
        catch = held()
        kept = list(st("Kept"))
        check(f"a landed {species} is in the hand", catch in kept, held=str(catch))
        return catch, kept.index(catch)

    def take_from_pack():
        box = sv("PackBox").get_actor_location()
        if not sv("PackOpen"):  # (#2341, a43af67a0: the first E opens the pack; as test_sausage_appliances.py)
            yield from use(box, (370, box.y))
        yield from use(box, (370, box.y))

    def put_down(y=330):
        yield from use(u.Vector(470, y, FLOOR), (430, y))

    def slot_key(key):
        """A place key held down until the controller sees it (as test_fish_quest.py)."""
        pc, game = state["pc"], state["game"]
        bound = u.Key()
        bound.import_text(key)
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", pc)
        while not pc.is_input_key_down(bound):
            yield from wait()
        yield
        yield
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", pc)
        while pc.is_input_key_down(bound):
            yield from wait()
        yield from seconds(0.8)

    def on_seat(catch, parent, seat):
        spot = u.MathLibrary.transform_location(parent.get_actor_transform(), st(seat))
        return (catch.get_actor_location() - spot).length()

    try:
        yield from play()
        tray = ov("Tray")
        sv("Pack").set_actor_location(PACK_SPOT, False, True)
        yield from seconds(0.3)
        stand_tray = lambda: (370, tray.get_actor_location().y)
        stand_fryer = (490, 440)  # (from the east, as test_airfryer)
        seat = lambda: u.MathLibrary.transform_location(tray.get_actor_transform(), st("TraySeat"))
        # 1. a catch into the open oven: onto the tray
        yield from set_door(True)
        first, a = yield from land("mört")
        yield from use(u.Vector(*OVEN["cavity"]["centre"]), stand_tray())
        check("E into the open oven lays the catch on the tray", held() is None and st("KeptOven")[a] == 1
              and first.get_attach_parent_actor() == tray and on_seat(first, tray, "TraySeat") < 1 and ov("CatchOnTray") is not None,
              oven=list(st("KeptOven")), notice=st("Notice"), off=on_seat(first, tray, "TraySeat"), told=str(ov("CatchOnTray")))
        check("the web's words for the open oven", st("Notice") == "Stäng ugnsluckan så bakas fisken", notice=st("Notice"))
        yield from picture("fish-raw-on-tray", first.get_actor_location(), (390, tray.get_actor_location().y))
        # 2. other food is refused there; the sausage goes into the basket instead
        yield from take_from_pack()
        sausage = held()
        yield from use(seat() + u.Vector(-4, 12, 1), stand_tray())
        check("the tray with a catch refuses the sausage", held() == sausage
              and sv("LastRefusal") == "Det ligger redan en fisk på ugnsplåten", refusal=sv("LastRefusal"), oven=ov("LastRefusal"))
        handle = actor("airfryer:handle").get_actor_location()
        yield from use(handle, (422, 435))
        check("E on the handle pulls the basket out", ov("FryerOpen"))
        yield from use(actor("airfryer:tray").get_actor_location(), stand_fryer)
        check("the sausage goes into the basket", held() is None and list(sv("SState"))[0] == 7, state=list(sv("SState")))
        # 3. a second catch: refused by the basket with the sausage, then laid in the emptied basket
        second, b = yield from land("abborre")
        yield from use(actor("airfryer:tray").get_actor_location() + u.Vector(0, 0, 2), stand_fryer)
        check("the basket with a sausage refuses the catch", held() == second and st("Notice") == "Korgen har korven",
              notice=st("Notice"), refusal=ov("LastRefusal"))
        hand = state["hand"]
        slots, own = list(hand.get_editor_property("SlotItems")), hand.get_editor_property("ActiveSlot")
        free = next(k for k, v in enumerate(slots) if v < 0 and k != own)
        yield from slot_key(SLOT_KEYS[free])
        check("the second catch is put in a place", held() is None, held=str(held()))
        yield from use(sausage.get_actor_location() + u.Vector(0, 0, 0.8), stand_fryer)
        check("the sausage is taken out again", held() == sausage, held=str(held()))
        yield from put_down()
        check("and put down", held() is None, held=str(held()))
        slot = next(k for k, x in enumerate(hand.get_editor_property("SlotActors")) if x == second
                    and hand.get_editor_property("SlotItems")[k] >= 0)
        yield from slot_key(SLOT_KEYS[slot])
        check("the second catch is in the hand again", held() == second)
        yield from use(actor("airfryer:tray").get_actor_location(), stand_fryer)
        anchor = ov("FryerAnchor")
        check("E on the basket lays the catch on its plate", held() is None and st("KeptOven")[b] == 2
              and second.get_attach_parent_actor() == anchor and on_seat(second, anchor, "BasketSeat") < 1
              and ov("CatchInFryer") is not None and st("Notice") == "Skjut in korgen och starta airfryern",
              oven=list(st("KeptOven")), notice=st("Notice"), off=on_seat(second, anchor, "BasketSeat"))
        yield from picture("fish-raw-in-basket", second.get_actor_location(), stand_fryer)
        cook = lambda i: list(st("KeptCook"))[i]
        check("lying still, nothing cooks", cook(a) == 0 and cook(b) == 0, cook=[cook(a), cook(b)])
        # 4. both appliances cook at once, at the web's rates
        yield from use(actor("airfryer:handle").get_actor_location(), stand_fryer)
        yield from use(actor("airfryer:panel").get_actor_location(), stand_fryer)
        check("the fryer runs with the catch", ov("FryerRunning") and not ov("FryerOpen"), refusal=ov("LastRefusal"))
        yield from set_door(False)
        start = [cook(a), cook(b)]
        yield from seconds(2.0)
        oven_done, fryer_done = cook(a) - start[0], cook(b) - start[1]
        check("the shut oven cooks at 0.8 and the fryer at 1 cooking second a second",
              st("OvenRate") == 0.8 and st("FryerRate") == 1.0 and 1.2 < oven_done < 2.1 and 1.6 < fryer_done < 2.6,
              oven=oven_done, fryer=fryer_done)
        # 5. a restart mid-process
        left, before = ov("FryerLeft"), [cook(a), cook(b)]
        yield from stop()
        values = u.GameplayStatics.load_game_from_slot(save_isolation.SLOT, 0).get_editor_property("KitchenValues")
        saved = [(values.get(f"fishing.kept.{i}.oven"), values.get(f"fishing.kept.{i}.cook")) for i in (a, b)]
        check("both catches' places and cooking were written to the profile",
              [s for s, _ in saved] == [1, 2] and all(abs(c - d) < 1.2 for (_, c), d in zip(saved, before)),
              saved=saved, before=before)
        yield from play()
        first, second = st("Kept")[a], st("Kept")[b]
        tray, anchor = ov("Tray"), ov("FryerAnchor")
        yield from seconds(1.0)
        tray, anchor = ov("Tray"), ov("FryerAnchor")
        check("after a restart they lie on the tray and in the basket and go on cooking",
              [st("KeptOven")[a], st("KeptOven")[b]] == [1, 2] and on_seat(first, tray, "TraySeat") < 1
              and on_seat(second, anchor, "BasketSeat") < 1 and cook(a) > before[0] - 1.2 and cook(b) > before[1] - 1.2
              and ov("FryerRunning") and ov("FryerLeft") < left + 0.1,
              oven=list(st("KeptOven")), cook=[cook(a), cook(b)], before=before)
        cooked = stat("fishCooked")
        for i in (a, b):
            set_st("KeptCook", i, max(cook(i), st("CookDone") - 0.5))
        yield from seconds(1.5)
        check("they cook through and count as cooked", cook(a) >= st("CookDone") and cook(b) >= st("CookDone")
              and stat("fishCooked") == cooked + 2, cook=[cook(a), cook(b)], counted=stat("fishCooked") - cooked)
        # 6. served: out of the basket and off the tray with an empty hand
        yield from use(actor("airfryer:handle").get_actor_location(), stand_fryer)
        check("the basket is pulled out", ov("FryerOpen"), refusal=ov("LastRefusal"))
        yield from picture("fish-cooked-in-basket", second.get_actor_location(), stand_fryer)
        yield from use(second.get_actor_location() + u.Vector(0, 0, 0.8), stand_fryer)
        check("E with an empty hand takes the catch, not the basket", held() == second and st("KeptOven")[b] == 0
              and ov("FryerOpen") and ov("CatchInFryer") is None, held=str(held()), oven=list(st("KeptOven")))
        yield from put_down(385)
        check("the cooked catch is put down", held() is None, held=str(held()))
        yield from set_door(True)
        yield from picture("fish-cooked-on-tray", first.get_actor_location(), (390, tray.get_actor_location().y))
        yield from use(first.get_actor_location() + u.Vector(0, 0, 0.8), stand_tray())
        check("E with an empty hand takes the catch off the tray, the tray stays", held() == first and st("KeptOven")[a] == 0
              and tray.get_attach_parent_actor() != state["pc"].player_camera_manager, held=str(held()), oven=list(st("KeptOven")))
        u.log("LUNDEN_FISH_APPLIANCES_PIE_OK")
    finally:
        try:
            if editor.get_game_world():
                yield from stop()
        finally:
            isolation.restore()
            result["ok"] = all(c["ok"] for c in result["checks"])
            (out / "result.json").write_text(json.dumps(result, indent=1, default=str) + "\n", encoding="utf-8")
