"""Oven tray fries through ordinary first-person E, including tray movement and inventory restore."""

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
fryer = measurements["interaction"]["airFryer"]
spec = measurements["interaction"]["oven"]
fries = fryer["fries"]
recipe = spec["fries"]
hob_spec = measurements["interaction"]["hob"]
freezer_tag = next(s["front"] for s in measurements["interaction"]["carry"]["stores"] if s["id"] == "freezer")
weather = u.EditorAssetLibrary.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
    raise RuntimeError("Compose L_Lunden with the kitchen before testing it")
capture_enabled = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(420)


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "exportHash": manifest["sourceHash"],
              "engine": u.SystemLibrary.get_engine_version(), "checks": []}
    out = project / "Saved/OvenFries2341"
    out.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    deadline = time.monotonic() + 390
    state = {}
    home = u.Vector(*spec["home"])
    cavity = u.Vector(*spec["cavity"]["centre"])
    oven_stand = (400, home.y)
    fryer_stand = (490, 440)
    floor = u.Vector(440, 300, 1.4)

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("The oven fries PIE test timed out")
        yield

    def seconds(duration):
        game = state["game"]
        end = u.GameplayStatics.get_time_seconds(game) + duration
        while u.GameplayStatics.get_time_seconds(game) < end:
            yield from wait()

    def check(label, ok, **details):
        result["checks"].append({"check": label, "ok": bool(ok), **details})
        if not ok:
            current = held() if state else None
            result["failure"] = {"check": label, "held": current.get_actor_label() if current else None,
                                 "refusal": ov("LastRefusal") if state else None}
            raise RuntimeError(f"{label}: {details}, aim: {result.get('lastAim')}, failure: {result['failure']}")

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
                if (hands and ovens and hobs and hands[0].get_editor_property("HomeReady")
                    and ovens[0].get_editor_property("FryerBasket") and ovens[0].get_editor_property("Tray")):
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

    def look(target, where=oven_stand):
        pawn, pc = state["pawn"], state["pc"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(where[0], where[1], height + 3.4), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(0.35)
        eye = pc.player_camera_manager.get_camera_location()
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, target))
        yield from seconds(0.25)

    def use(target, where=None):
        state["oven"].set_editor_property("LastRefusal", "")
        where = where or (oven_stand[0], target.y)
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

    def set_door(open_):
        door = actor("interact:" + spec["door"])
        for _ in range(2):
            if door.get_editor_property("TargetOpen") != open_:
                yield from use(actor("storage-use:" + spec["door"]).get_actor_location())
                yield from seconds(ov("DoorSeconds") + 0.3)
        check(f"the oven door is {'open' if open_ else 'shut'}", door.get_editor_property("TargetOpen") == open_)

    def open_freezer(front):
        freezer = actor("interact:" + freezer_tag)
        if not freezer.get_editor_property("TargetOpen"):
            yield from use(actor("storage-use:" + freezer_tag).get_actor_location(), front)
            yield from seconds(0.7)

    def tray_corner(tray):
        return tray.get_actor_location() + u.Vector(-14, -17, 1.5)

    def tray_fries():
        return ov("TrayFriesBox").get_actor_location()

    try:
        # The previous port saves fryer data under a different prefix and has no tray fields.
        save_cls = u.load_class(None, "/Game/Lunden/Save/SG_LundenSave.SG_LundenSave_C")
        legacy = u.GameplayStatics.create_save_game_object(save_cls)
        legacy.set_editor_property("KitchenValues", {"l1007.oven.ChickenCook": 2.5,
                                                     "l1007.airfryer.FryerLeft": 9.0,
                                                     "l1007.airfryer.FriesPoursUsed": 1.0,
                                                     "l1007.airfryer.FriesServed": 0.0})
        check("old air-fryer profile has no tray fries fields", u.GameplayStatics.save_game_to_slot(legacy, save_isolation.SLOT, 0)
              and not any("TrayFries" in key for key in saved_values()))
        yield from play()
        tray = ov("Tray")
        check("old profile restores the fryer fields and starts the tray empty",
              ov("FriesPoursUsed") == 1 and ov("FryerLeft") == 9 and ov("TrayFriesCount") == 0
              and ov("TrayFriesCook") == 0 and ov("ChickenCook") == 2.5)

        yield from set_door(True)
        yield from use(tray.get_actor_location() + u.Vector(-8, 0, 1))
        check("E takes the existing tray out of its rack", held() == tray)
        yield from use(floor, (370, floor.y))
        check("E places the tray away from the oven", held() is None and (tray.get_actor_location() - home).length() > 30)
        tray_stand = (370, tray.get_actor_location().y)

        pack = u.Vector(*hob_spec["fish"]["packPick"]["centre"])
        front = (pack.x, pack.y - 110)
        yield from open_freezer(front)
        bag_box = actor("carry:" + fries["bag"])
        bag = bag_box.get_attach_parent_actor()
        bag_home = bag.get_actor_location()
        yield from use(bag_box.get_actor_location(), front)
        check("E takes the original fries bag out of the freezer", held() == bag)

        yield from use(cavity)
        check("the empty cavity rejects a pour before using any of the bag",
              held() == bag and ov("TrayFriesCount") == 0 and ov("FriesPoursUsed") == 1 and ov("LastRefusal") == spec["texts"]["tray"])
        yield from use(tray.get_actor_location() + u.Vector(0, 8, 1), tray_stand)
        check("E pours 18 frozen fries onto the placed tray",
              held() == bag and ov("TrayFriesCount") == fries["pour"] and ov("FriesPoursUsed") == 2 and ov("TrayFriesCook") == 0,
              count=ov("TrayFriesCount"), pours=ov("FriesPoursUsed"))

        yield from fryer_use("handle")
        yield from fryer_use("tray")
        check("the bag refuses a second vessel while the tray still has fries",
              held() == bag and ov("LastRefusal") == recipe["texts"]["onTray"] and ov("FriesCount") == 0
              and ov("FriesPoursUsed") == 2)
        yield from fryer_use("handle")
        yield from use(bag_home, front)
        check("E returns the bag to the freezer", held() is None)

        yield from use(pack, front)
        check("E takes the same fish finger", held() == hb("Fish"))
        yield from use(tray_fries(), tray_stand)
        check("a tray with fries refuses the fish without placing or cooking it", held() == hb("Fish")
              and not ov("FishOnTray") and ov("FishCook") == 0 and ov("LastRefusal") == recipe["texts"]["busy"])
        yield from use(pack, front)
        check("the fish returns to its pack", held() is None and not hb("FishOut"))

        yield from use(tray_fries(), tray_stand)
        check("E refuses a serving while the fries are frozen", held() is None and ov("LastRefusal") == recipe["texts"]["frozen"])
        corner = tray_corner(tray)
        yield from use(corner, (corner.x - 60, corner.y - 50))
        check("the tray can be carried with the fries attached", held() == tray and ov("TrayFriesAnchor").get_attach_parent_actor() == tray)
        yield from use(cavity)
        check("E slides the loaded tray back onto the rack", held() is None and (tray.get_actor_location() - home).length() < 1)

        yield from set_door(False)
        yield from seconds(2.0)
        check("normal oven heat cooks at its own rate and leaves the fryer data alone",
              2 * recipe["rate"] < ov("TrayFriesCook") < fries["golden"] and ov("FryerLeft") == 9 and ov("FriesCook") == 0,
              ovenCook=ov("TrayFriesCook"), fryerCook=ov("FriesCook"), fryerLeft=ov("FryerLeft"))
        power(False)
        yield from seconds(0.24)
        paused = ov("TrayFriesCook")
        yield from seconds(0.6)
        check("the load stops cooking when the mains goes off", not ov("IsCooking") and ov("TrayFriesCook") == paused)
        yield from set_door(True)
        yield from stop()
        values = saved_values()
        prefix = "l1007.oven."
        check("normal save records the tray fries without changing the fryer count",
              values[prefix + "TrayFriesCount"] == fries["pour"] and abs(values[prefix + "TrayFriesCook"] - paused) < 0.8
              and values["l1007.airfryer.FriesCount"] == 0 and values["l1007.airfryer.FriesPoursUsed"] == 2,
              paused=paused, saved=values[prefix + "TrayFriesCook"])
        yield from play()
        tray = ov("Tray")
        check("restart restores the load at the same tray and temperature",
              ov("TrayFriesCount") == fries["pour"] and abs(ov("TrayFriesCook") - paused) < 0.8
              and ov("TrayFriesAnchor").get_attach_parent_actor() == tray)

        yield from set_door(True)
        yield from open_freezer(front)
        bag_box = actor("carry:" + fries["bag"])
        bag = bag_box.get_attach_parent_actor()
        yield from use(bag_box.get_actor_location(), front)
        yield from use(tray_fries())
        check("a warmed tray refuses more frozen fries before touching the bag",
              held() == bag and ov("FriesPoursUsed") == 2 and ov("TrayFriesCount") == fries["pour"]
              and ov("LastRefusal") == fries["texts"]["heated"])
        yield from use(bag_home, front)
        check("the bag returns so the hand can serve", held() is None)
        yield from set_door(False)
        while ov("TrayFriesCook") < fries["golden"] + 0.25:
            yield from wait()
        yield from set_door(True)
        check("the oven fries are golden and the fryer is still unused",
              fries["golden"] <= ov("TrayFriesCook") < fries["burnAt"] and ov("FriesCount") == 0
              and ov("FriesCook") == 0 and not ov("FryerRunning"), cook=ov("TrayFriesCook"))
        yield from picture("golden-fries-on-oven-tray", tray_fries(), (390, home.y + 6))
        def bunch(slot):
            return ov("FriesBunches")[slot]

        def servings():
            return list(ov("FriesServings"))[:3]

        def bunch_box(slot):
            return ov("FriesBunchBoxes")[slot]

        def shown(slot):
            return sum(c.is_visible() for actor_ in bunch(slot).get_attached_actors()
                       for c in actor_.get_components_by_class(u.StaticMeshComponent) if "fry" in actor_.get_actor_label())

        portion = fries["serving"]
        spots = [u.Vector(floor.x, floor.y - 12, floor.z), u.Vector(floor.x, floor.y + 12, floor.z)]
        yield from use(tray_fries())
        left = fries["pour"] - portion
        check("E takes four fries and leaves the rest on the oven tray",
              held() == bunch(0) and servings() == [portion, 0, 0] and ov("TrayFriesCount") == left,
              serving=servings(), tray=ov("TrayFriesCount"))
        yield from picture("served-fries-from-oven-tray", tray_fries(), (402, home.y + 4))
        yield from use(spots[0], (370, floor.y))
        check("the first serving is put down with its four fries", held() is None and shown(0) == portion, shown=shown(0))
        first = bunch(0).get_actor_location()

        yield from use(tray_fries())
        left -= portion
        check("a second serving is taken while the first still lies out",
              held() == bunch(1) and servings() == [portion, portion, 0] and ov("TrayFriesCount") == left
              and (bunch(0).get_actor_location() - first).length() < 1, serving=servings(), tray=ov("TrayFriesCount"))
        yield from use(spots[1], (370, floor.y))
        second = bunch(1).get_actor_location()
        check("the second serving lies beside the first", held() is None and shown(0) == shown(1) == portion
              and (second - first).length() > 8, apart=(second - first).length())
        u.SystemLibrary.execute_console_command(state["game"], "fov 22", state["pc"])  # the fries are 7 cm: zoom the picture
        yield from picture("two-servings", (spots[0] + spots[1]) * 0.5, (405, floor.y))
        u.SystemLibrary.execute_console_command(state["game"], "fov 0", state["pc"])  # 0: the camera's own again

        yield from stop()
        yield from play()
        check("both servings and the tray count survive restart where they lay",
              servings() == [portion, portion, 0] and ov("TrayFriesCount") == left and shown(0) == shown(1) == portion
              and (bunch(0).get_actor_location() - first).length() < 2
              and (bunch(1).get_actor_location() - second).length() < 2
              and all(bunch_box(i).get_actor_enable_collision() for i in (0, 1))
              and not bunch_box(2).get_actor_enable_collision(), serving=servings())

        yield from use(bunch_box(1).get_actor_location(), (370, floor.y))
        check("E takes the second serving up again", held() == bunch(1))
        for expected in range(portion - 1, -1, -1):
            yield from use(u.Vector(490, 440, 320), fryer_stand)
            check(f"E eats one fry of the second serving, {expected} left",
                  servings() == [portion, expected, 0] and ov("TrayFriesCount") == left)
        check("the eaten serving releases the hand and leaves the first one lying",
              held() is None and shown(0) == portion and not bunch_box(1).get_actor_enable_collision()
              and ov("FriesCount") == 0)
        yield from use(bunch_box(0).get_actor_location(), (370, floor.y))
        check("the first serving can be taken and eaten from after that", held() == bunch(0))
        hand, pc, game = state["hand"], state["pc"], state["game"]
        yield from look(u.Vector(490, 440, 320), fryer_stand)
        item = bunch(0).root_component
        arm = list(hand.get_editor_property("HandParts"))[0]
        at = lambda part: u.Vector(*part.get_editor_property("relative_location").to_tuple())  # noqa: E731  a copy
        base, arm_base = at(item), at(arm)
        bites = hand.get_editor_property("BiteCount")
        u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
        yield
        u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
        moved, followed, shot = 0.0, u.Vector(), False
        for _ in range(12):  # (0.4 s of movement at 30 frames a second)
            yield from wait()
            step = at(item) - base
            if step.length() > moved:
                moved, followed = step.length(), at(arm) - arm_base - step
            if moved > 8 and not shot and capture_enabled:
                shot = True
                viewport_capture.request(game, out / "bite.png", pc)
        check("the bite takes the fries towards the mouth, the hand with them",
              moved > 5 and followed.length() < 1, moved=moved, apart=followed.length(),
              bites=hand.get_editor_property("BiteCount") - bites, left=servings())
        yield from seconds(0.6)
        check("and they come back to the hand", (at(item) - base).length() < 0.1 and (at(arm) - arm_base).length() < 0.1)
        check("one fry of the first serving is eaten", servings() == [portion - 1, 0, 0])
        yield from stop()
        yield from play()
        check("the serving in hand survives restart", held() == bunch(0) and servings() == [portion - 1, 0, 0])
        u.log("LUNDEN_TRAY_FRIES_PIE_OK")
    finally:
        try:
            if editor.get_game_world():
                yield from stop()
        finally:
            isolation.restore()
            (out / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
