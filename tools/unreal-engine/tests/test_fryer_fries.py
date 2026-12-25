"""Fries in L1007 through ordinary first-person E, including partial-cycle and inventory restore, and (#2341) the bag 'g0'
and the servings 'y<i>' in the shared room (BPC_LundenSharedThings fed the launcher's rows by this script)."""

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
HEADER = "1\t\t-1\t-1\t7\t"  # a Shared table's first row, as the launcher writes it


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

        # #2341: the shared room, rows as the launcher writes them and what the game tells it
        share = next(c for c in state["pawn"].get_components_by_class(u.ActorComponent)
                     if c.get_class().get_name() == "BPC_LundenSharedThings_C")
        u.SystemLibrary.clear_timer(share, "Sync")  # this script is the launcher's table now
        rows = []

        def step(*more):
            rows.extend(more)
            share.call_method("Step", ("\n".join([HEADER, "things\t1", *rows]),))
            yield from seconds(0.3)

        def sent():
            return [str(x) for x in share.get_editor_property("Sent")]

        def row(wire, rev, mode, at=None, data=None):
            where = [f"{v:.3f}" for v in (at.x, at.y, at.z)] + ["0", "0", "0"] if at else []
            return "\t".join(["th", wire, str(rev), mode, "0", "0", *where, *([data] if data else [])])

        wires = [str(w) for w in share.get_editor_property("WireIds")]
        result["sharedThings"] = len(wires)
        check("the bag and the nine servings are shared things", "g0" in wires and all(f"y{i}" in wires for i in range(9))
              and "y9" not in wires, count=len(wires))
        yield from step()  # the welcome: our bag at home with a portion poured is told with what is left in it
        check("the bag with a portion poured is told with five portions left",
              any(c.startswith("shared\tth\tg0\tput\t") and c.endswith("\t{%22l%22:5}") for c in sent()), sent=sent()[-6:])
        check("an empty serving tells nothing", not any("\ty0\t" in c and "%22n%22" in c for c in sent()))
        # another player's serving lying by the fryer: three fries, cooked 1.125 times golden
        worktop = 93.6  # cm: the worktop in front of the fryer (its basket anchor stands at 94.8), for the pictures only
        spot = u.Vector(530, 495, worktop)
        yield from step(row("y1", 1, "world", spot, "{%22n%22:3,%22c%22:1.125}"))
        bunch = ov("FriesBunches")[1]
        check("the room's serving lies there with its fries and cooking, and can be taken",
              ov("FriesServings")[1] == 3 and abs(ov("FriesServingCooks")[1] - 1.125 * fries["golden"]) < 0.01
              and (bunch.get_actor_location() - spot).length() < 1 and ov("FriesBunchBoxes")[1].get_actor_enable_collision(),
              servings=list(ov("FriesServings")), cook=ov("FriesServingCooks")[1])
        yield from picture("shared-serving-from-the-room", spot, (512, 462))
        # the room's bag put down by another player with two portions left
        bag_spot = u.Vector(556, 503, worktop)
        yield from step(row("g0", 2, "world", bag_spot, "{%22l%22:2}"))
        _, extent = ov("FriesBag").get_actor_bounds(False)
        low = ov("FriesBag").get_actor_bounds(False)[0].z - extent.z
        bag_spot = bag_spot + u.Vector(0, 0, worktop - 1.5 - low)  # stood on the worktop (rev 3 below: the same put)
        yield from step(row("g0", 3, "world", bag_spot, "{%22l%22:2}"))
        check("the room's bag has two portions left here too", ov("FriesPoursUsed") == fries["portions"] - 2
              and abs(ov("FriesBag").get_actor_scale3d().y - (1 - 0.55 * (fries["portions"] - 2) / fries["portions"])) < 0.001,
              pours=ov("FriesPoursUsed"))
        yield from picture("shared-bag-and-serving-from-the-room", u.Vector(542, 500, worktop + 8), (505, 450))
        yield from step(row("y1", 3, "held"))
        check("a serving another player holds is out of ours", ov("FriesServings")[1] == 0
              and not ov("FriesBunchBoxes")[1].get_actor_enable_collision())
        yield from step(row("y2", 1, "world", spot, "{%22n%22:4,%22c%22:2.0}"), row("y1", 4, "home"))
        check("a second serving lies there", ov("FriesServings")[2] == 4 and ov("FriesServings")[1] == 0)
        yield from step(row("y2", 2, "home"))
        check("a serving the room has at home is eaten", ov("FriesServings")[2] == 0
              and not ov("FriesBunchBoxes")[2].get_actor_enable_collision())
        yield from step(row("g0", 4, "home"))
        check("the bag sent home by the room is full again", ov("FriesPoursUsed") == 0
              and abs(ov("FriesBag").get_actor_scale3d().y - 1) < 0.001, pours=ov("FriesPoursUsed"))
        # a serving of ours tells its fries and cooking as the web writes them (eighths of golden)
        yield from fryer_use("tray")
        check("E serves four more fries", held() == ov("FriesBunches")[0] and ov("FriesServings")[0] == fries["serving"])
        told = str(state["oven"].call_method("ShareData", (ov("FriesBunches")[0],)))
        eighths = round(ov("FriesServingCooks")[0] / fries["golden"] * 8) / 8
        result["toldServing"] = told
        check("our serving is told as {n, c}", told == f"\t{{%22n%22:{fries['serving']},%22c%22:{eighths}}}"
              or told == f"\t{{%22n%22:{fries['serving']},%22c%22:{eighths:g}}}", told=told, eighths=eighths)
        u.log("LUNDEN_FRYER_FRIES_PIE_OK")
    finally:
        try:
            if editor.get_game_world():
                yield from stop()
        finally:
            isolation.restore()
            (out / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
