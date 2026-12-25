"""Fries in L1007 through ordinary first-person E, including partial-cycle and inventory restore."""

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
manifest = json.loads((project / "Import/export-manifest.json").read_text(encoding="utf-8"))
spec = measurements["interaction"]["airFryer"]
fries = spec["fries"]
hob_spec = measurements["interaction"]["hob"]
freezer_tag = next(s["front"] for s in measurements["interaction"]["carry"]["stores"] if s["id"] == "freezer")
weather = u.EditorAssetLibrary.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
    raise RuntimeError("Compose L_Lunden with the kitchen before testing it")
capture_enabled = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(300)


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "exportHash": manifest["sourceHash"],
              "engine": u.SystemLibrary.get_engine_version(), "checks": []}
    out = project / "Saved/FryerFries2341"
    out.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    deadline = time.monotonic() + 270
    state = {}
    fryer_stand = (422, 435)

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("The air fryer PIE test timed out")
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

    def hb(name):
        return state["hob"].get_editor_property(name)

    def power(on):
        u.MaterialLibrary.set_scalar_parameter_value(state["game"], weather, "PowerAvailable", float(on))

    def play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hands = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C"]
                ovens = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:oven")
                hobs = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:hob")
                if hands and ovens and hobs and hands[0].get_editor_property("HomeReady") and ovens[0].get_editor_property("FryerBasket"):
                    break
            yield from wait()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pawn.get_controller(), oven=ovens[0], hob=hobs[0])
        if capture_enabled:
            skies = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
            if skies:
                skies[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 21, "Hour": 14,
                                                "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
                skies[0].call_method("UpdateSky")
        power(True)
        yield from seconds(0.45)

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()

    def look(target, where=fryer_stand):
        pawn, pc = state["pawn"], state["pc"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(where[0], where[1], height + 3.4), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(0.35)
        eye = pc.player_camera_manager.get_camera_location()
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, target))
        yield from seconds(0.25)

    def use(target, where=fryer_stand):
        yield from look(target, where)
        hit = state["hand"].get_editor_property("HitActor")
        result["lastAim"] = {"target": [target.x, target.y, target.z],
                             "handHit": hit.get_actor_label() if hit else None, "where": where}
        pc, game = state["pc"], state["game"]
        u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
        yield
        u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
        yield from seconds(0.45)

    def fryer_use(target):
        yield from use(actor("airfryer:" + target).get_actor_location(), fryer_stand)

    def held():
        hand = state["hand"]
        return hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None

    def picture(name, target, where):
        if not capture_enabled:
            return
        yield from look(target, where)
        path = out / (name + ".png")
        path.unlink(missing_ok=True)
        with viewport_capture.scripted_look(state["pc"]):
            size = viewport_capture.request(state["game"], path, state["pc"])
            while not path.is_file():
                yield from wait()
        result.setdefault("pictures", {})[path.name] = viewport_capture.verify(path, size)

    def saved_values():
        return dict(u.GameplayStatics.load_game_from_slot(save_isolation.SLOT, 0).get_editor_property("KitchenValues"))

    try:
        # A profile produced by the fish-only fryer retains the appliance and oven fields, with a full bag by default.
        save_cls = u.load_class(None, "/Game/Lunden/Save/SG_LundenSave.SG_LundenSave_C")
        legacy = u.GameplayStatics.create_save_game_object(save_cls)
        legacy.set_editor_property("KitchenValues", {"l1007.oven.ChickenCook": 2.5, "l1007.airfryer.FryerOpen": 0.0})
        check("fish-only profile written", u.GameplayStatics.save_game_to_slot(legacy, save_isolation.SLOT, 0)
              and not any("Fries" in key for key in saved_values()))
        yield from play()
        check("older profile has an empty fryer, a full bag and its existing oven state",
              ov("FriesPoursUsed") == 0 and ov("FriesCount") == 0 and ov("FriesCook") == 0 and ov("ChickenCook") == 2.5)

        pack = u.Vector(*hob_spec["fish"]["packPick"]["centre"])
        front = (pack.x, pack.y - 110)
        freezer = actor("interact:" + freezer_tag)
        if not freezer.get_editor_property("TargetOpen"):
            yield from use(actor("storage-use:" + freezer_tag).get_actor_location(), front)
            yield from seconds(0.7)
        bag_box = actor("carry:" + fries["bag"])
        bag = bag_box.get_attach_parent_actor()
        bag_home = bag.get_actor_location()
        yield from use(bag_box.get_actor_location(), front)
        check("E takes the exported bag from the freezer", held() == bag)

        fryer_stand = (490, 440)
        yield from fryer_use("handle")
        yield from fryer_use("tray")
        check("E pours 18 frozen fries and leaves the bag in the hand",
              ov("FriesCount") == fries["pour"] and ov("FriesPoursUsed") == 1 and held() == bag and ov("FriesCook") == 0,
              count=ov("FriesCount"), pours=ov("FriesPoursUsed"), cook=ov("FriesCook"))
        thickness = bag.get_actor_scale3d().y
        check("pouring shrinks the thickness of the same bag",
              abs(thickness - (1 - 0.55 / fries["portions"])) < 0.001, thickness=thickness)
        yield from use(bag_home, front)
        check("E returns the bag to the open freezer", held() is None)
        yield from fryer_use("tray")
        check("E refuses to serve the frozen fries", held() is None and ov("LastRefusal") == fries["texts"]["frozen"])

        yield from use(pack, front)
        check("E still takes the existing fish finger", held() == hb("Fish"))
        yield from fryer_use("tray")
        check("fries in the basket refuse a fish without moving or changing it",
              held() == hb("Fish") and not ov("FishInFryer") and ov("FishCook") == 0 and ov("LastRefusal") == fries["texts"]["busy"])
        yield from use(pack, front)
        check("the fish returns to its pack", held() is None and not hb("FishOut"))

        yield from fryer_use("handle")
        yield from fryer_use("panel")
        yield from seconds(2.0)
        check("the closed fryer runs at the recipe rate and leaves the oven and fish alone",
              2.0 * fries["rate"] < ov("FriesCook") < fries["golden"] and ov("FryerRunning")
              and ov("ChickenCook") == 2.5 and ov("FishCook") == 0)
        yield from fryer_use("handle")
        paused = (ov("FryerLeft"), ov("FriesCook"))
        yield from fryer_use("tray")
        check("opening pauses both clocks and E refuses half-cooked fries",
              ov("FryerOpen") and ov("FryerRunning") and paused == (ov("FryerLeft"), ov("FriesCook"))
              and ov("LastRefusal") == fries["texts"]["warming"] and held() is None,
              left=paused[0], cook=paused[1], refusal=ov("LastRefusal"))
        yield from stop()
        values = saved_values()
        prefix = "l1007.airfryer."
        check("the save records the depleted bag, paused load and appliance clocks",
              values[prefix + "FriesPoursUsed"] == 1 and values[prefix + "FriesCount"] == fries["pour"]
              and values[prefix + "FriesCook"] == paused[1] and values[prefix + "FryerLeft"] == paused[0])
        yield from play()
        check("restarting restores the paused basket, its fries and the partly empty bag",
              ov("FryerOpen") and ov("FryerRunning") and paused == (ov("FryerLeft"), ov("FriesCook"))
              and ov("FriesCount") == fries["pour"] and ov("FriesPoursUsed") == 1
              and abs(ov("FriesBag").get_actor_scale3d().y - (1 - 0.55 / fries["portions"])) < 0.001)
        yield from fryer_use("handle")
        check("closing the basket resumes heating", ov("FriesCook") > paused[1] and ov("FryerLeft") < paused[0])
        power(False)
        yield from seconds(0.1)
        paused = (ov("FryerLeft"), ov("FriesCook"))
        yield from seconds(0.65)
        check("mains loss dims the screen and pauses both clocks",
              ov("FryerShown") == "" and paused == (ov("FryerLeft"), ov("FriesCook")))
        power(True)
        while ov("FryerRunning"):
            yield from wait()
        check("the cycle ends and the load is golden", ov("FryerDone") and ov("FryerShown") == spec["texts"]["done"]
              and fries["golden"] <= ov("FriesCook") < fries["burnAt"] and ov("FishCook") == 0,
              cook=ov("FriesCook"), panel=ov("FryerShown"))
        yield from fryer_use("handle")
        tray = actor("airfryer:tray").get_actor_location()
        yield from picture("golden-fries-in-air-fryer", tray + u.Vector(4, 4, 0), (487, 451))
        yield from fryer_use("tray")
        left = fries["pour"] - fries["serving"]
        check("E takes four fries and leaves the rest in the basket",
              held() == ov("FriesBunches")[0] and ov("FriesServings")[0] == fries["serving"] and ov("FriesCount") == left,
              serving=ov("FriesServings")[0], basket=ov("FriesCount"))
        yield from picture("served-fries-from-air-fryer", tray + u.Vector(10, 5, 2), (488, 449))
        yield from stop()
        yield from play()
        check("normal inventory restore returns the same serving and leaves the basket count alone",
              held() == ov("FriesBunches")[0] and ov("FriesServings")[0] == fries["serving"] and ov("FriesCount") == left,
              serving=ov("FriesServings")[0], basket=ov("FriesCount"))
        for expected in range(fries["serving"] - 1, -1, -1):
            yield from use(u.Vector(490, 440, 320), fryer_stand)
            check(f"E eats one fry, {expected} left in the serving", ov("FriesServings")[0] == expected and ov("FriesCount") == left)
        check("after the last bite, the hand is empty and the serving box is disabled",
              held() is None and not ov("FriesBunchBoxes")[0].get_actor_enable_collision())
        u.log("LUNDEN_FRYER_FRIES_PIE_OK")
    finally:
        try:
            if editor.get_game_world():
                yield from stop()
        finally:
            isolation.restore()
            (out / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
