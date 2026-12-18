"""Use ordinary E presses to fry an egg on L1007's hob, restart PIE, then eat it and wash the pan (#2642).

#2874: the hob's sounds (click, hum, sizzle, chew), the glow's fade and the crack's and the bite's timings.

Copy to Content/Python and run run-tests.ps1 [-WithRhi] with filter Editor.Python.Lunden.test_hob on the composed map.
The test owns a temporary save profile and puts the previous local save files back even on failure.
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
spec = measurements["interaction"]["hob"]
weather = u.EditorAssetLibrary.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("Compose L_Lunden with the hob before testing it")
capture_enabled = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(300)
FLOOR = 1.4  # cm: L1007's ground floor (test_coffee.py)


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "engine": u.SystemLibrary.get_engine_version(), "checks": []}
    out = project / "Saved" / "Hob2642"
    out.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    deadline = time.monotonic() + 260
    state = {}

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Hob test timed out")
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

    def actor(tag):
        actors = u.GameplayStatics.get_all_actors_with_tag(state["game"], tag)
        if len(actors) != 1:
            raise RuntimeError(f"Expected one actor tagged {tag}, found {len(actors)}")
        return actors[0]

    def hob(name):
        return state["hob"].get_editor_property(name)

    def play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hands = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C"]
                hobs = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:hob")
                if hands and hobs and hands[0].get_editor_property("HomeReady"):
                    break
            yield from wait()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pawn.get_controller(), hob=hobs[0])
        if capture_enabled:  # the web pair's summer afternoon (views.json "day": 21 June 14:00, clear), as test_storage does
            u.SystemLibrary.execute_console_command(game, "viewmode lit", state["pc"])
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

    def stand(target, x=430, y=None):
        pawn, pc = state["pawn"], state["pc"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        where = u.Vector(target.x, y, 0) if y is not None else u.Vector(x, target.y, 0)
        pawn.set_actor_location(u.Vector(where.x, where.y, FLOOR + height + 2), False, True)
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

    def use(at, x=430, y=None):
        state["hob"].set_editor_property("LastRefusal", "")
        yield from stand(at, x, y)
        yield from press()
        hit = state["hand"].get_editor_property("HitActor")
        result["lastAim"] = {"target": [at.x, at.y, at.z], "handHit": hit.get_actor_label() if hit else None}

    def at(tag):
        return actor(tag).get_actor_location()

    def held():
        hand = state["hand"]
        return hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None

    def picture(file):
        if not capture_enabled:
            return
        target = out / (file + ".png")
        target.unlink(missing_ok=True)
        size = viewport_capture.request(state["game"], target, state["pc"])
        while not target.is_file():
            yield from wait()
        result.setdefault("pictures", {})[target.name] = viewport_capture.verify(target, size)

    def look_at_hob():
        # a fixed view for the web pair: from x 4.0 m on the hob's line, facing east (web yaw -90), 38 degrees down
        zone = hob("PanOnHobLocation")
        pawn, pc = state["pawn"], state["pc"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(400, zone.y, FLOOR + height + 2), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(0.35)
        pc.set_control_rotation(u.Rotator(0, -38, 0))
        yield from seconds(0.4)
        eye = pc.player_camera_manager.get_camera_location()
        result["view"] = {"eye": [eye.x, eye.y, eye.z], "pitch": -38, "yaw": 0, "webAt": [4.0, zone.y / 100, -90, -38, 0]}

    try:
        yield from play()
        result["powerAtStart"] = u.MaterialLibrary.get_scalar_parameter_value(state["game"], weather, "PowerAvailable")
        u.MaterialLibrary.set_scalar_parameter_value(state["game"], weather, "PowerAvailable", 1)
        check("fresh hob is off with no egg", not hob("HobOn") and hob("EggState") == 0 and not hob("Dirty"))
        drawer = actor("interact:" + spec["pan"]["drawer"])
        front = "storage-use:" + spec["pan"]["drawer"]
        shut_at = drawer.get_actor_location()
        pan = hob("Pan")

        def glass():  # the hob's glass beside the pan (aimed at the pan, E takes the pan, as on the web)
            return hob("HobBox").get_actor_location() + u.Vector(18, 14, 0)

        def slot():  # the pan's home slot, riding with the drawer
            return u.Vector(*spec["pan"]["location"]) + (drawer.get_actor_location() - shut_at) + u.Vector(0, 0, 3)
        # the pan's drawer is shut: open it with E
        yield from use(at(front), 400)
        check("E opens the pan's drawer under the hob", drawer.get_editor_property("TargetOpen"))
        yield from seconds(0.8)
        yield from use(pan.get_actor_location() + u.Vector(0, 0, 2), 400)
        check("the pan is taken out of the open drawer", held() == pan)
        yield from use(glass())
        check("E on the hob with the pan stands it on the front zone",
              held() is None and (pan.get_actor_location() - hob("PanOnHobLocation")).length() < 1)
        yield from use(glass())
        check("E on the glass beside the pan switches the hob on", hob("HobOn"), refusal=hob("LastRefusal"))
        # #2874: the glow fades in over about a second (src/hob.js update), the switch clicks and the hum starts
        fading = hob("GlowK")
        check("the glow fades in rather than switching on at once", 0.05 < fading < 0.95 and not hob("Glow").get_editor_property("hidden"),
              glow=fading)
        names = {k: (hob(k).get_name() if hob(k) else None) for k in ("ClickSound", "HumSound", "SizzleSound", "ChewSound")}
        check("the hob carries the web's click, hum, sizzle and chew", names == {
            "ClickSound": "SW_LundenHobClick", "HumSound": "SW_LundenHobHum", "SizzleSound": "SW_LundenHobSizzle",
            "ChewSound": "SW_LundenHobChew"} and hob("HumSound").get_editor_property("looping"), names=names)
        hum = hob("Hum")
        check("switching on clicks and starts the hum", hob("Clicks") == 1 and hob("HumOn")
              and (hum is None or hum.is_playing()), clicks=hob("Clicks"), hum=str(hum))
        result["humVoice"] = hum is not None
        yield from picture("glow-fading-in")
        result["glowAfterFadeInPicture"] = hob("GlowK")
        yield from seconds(0.8)
        check("the glow is fully on after a second", hob("GlowK") > 0.999, glow=hob("GlowK"))
        # the egg: out of the fridge in its carton, put down on the worktop, one egg out of it
        carton_box = actor("carry:" + spec["carton"])
        fridge_id = next(row["store"]["front"] for row in measurements["interaction"]["carry"]["items"]
                         if row["id"] == spec["carton"])
        fridge_door = actor("interact:" + fridge_id)
        if not fridge_door.get_editor_property("TargetOpen"):
            front = actor("storage-use:" + fridge_id)
            target = front.get_actor_location()
            hand = state["hand"]
            # On a cold start HitActor can still be the hob. Refresh the trace before sending a single E.
            for _ in range(3):
                yield from stand(target, y=405)
                hand.call_method("Look")
                hit = hand.get_editor_property("HitActor")
                result["lastAim"] = {"target": [target.x, target.y, target.z], "handHit": hit.get_actor_label() if hit else None}
                if hit == front or hit == fridge_door or (hit and hit.get_attach_parent_actor() == fridge_door):
                    break
            else:
                check("the hand aims at the fridge", False, **result["lastAim"])
            yield from press()
            for _ in range(10):
                if fridge_door.get_editor_property("TargetOpen"):
                    break
                yield from seconds(0.1)
        check("the fridge is open", fridge_door.get_editor_property("TargetOpen"), aim=result.get("lastAim"))
        yield from seconds(0.8)
        yield from use(carton_box.get_actor_location(), y=405)
        carton = carton_box.get_attach_parent_actor()
        check("the egg carton is taken (in the fridge E takes the carton, as on the web)", held() == carton and hob("EggsTaken") == 0)
        worktop = hob("PanOnHobLocation") + u.Vector(0, 75, 0)
        # (2026-12-16: the E boxes of the two drawers under this spot take the view ray through the worktop, also on main; a
        # separate bug for the conductor. Its collision is off for this test, so the carton and eggs land on the worktop.)
        for tag in ("storage-use:int_ladan_l0_x521_z446", "storage-use:int_ladan_l0_x521_z446_2"):
            for box in u.GameplayStatics.get_all_actors_with_tag(state["game"], tag):
                box.set_actor_enable_collision(False)
                result.setdefault("drawerBoxesOff", []).append(box.get_actor_label())
        yield from use(worktop, 430)
        check("the carton is put down on the worktop", held() is None and not hob("RawOut"))

        def eggs_shown():  # #2874: the carton's eggs whose parts all show
            parts, of = hob("CartonEggParts"), hob("CartonEggOf")
            return len({of[i] for i in range(len(parts))} - {of[i] for i, p in enumerate(parts) if p.get_editor_property("hidden")})

        def lid_top():
            return max(p.get_actor_bounds(False)[0].z for p in hob("CartonLid").get_attached_actors())

        shut_top = lid_top()
        check("the carton stands shut with its six eggs (#2874)", not hob("CartonOpen") and eggs_shown() == 6
              and len(hob("CartonEggParts")) >= 6, shown=eggs_shown(), parts=len(hob("CartonEggParts")))
        yield from use(carton_box.get_actor_location(), 430)
        check("E on the shut carton opens its lid with a click (#2874)", hob("CartonOpen") and held() is None
              and not hob("RawOut") and hob("Clicks") == 2 and lid_top() > shut_top + 3, top=lid_top(), shut=shut_top)
        yield from use(carton_box.get_actor_location(), 430)
        check("E on the open carton gives one raw egg", held() == hob("RawEgg") and hob("RawOut") and hob("EggsTaken") == 1)
        check("the carton shows one egg fewer (#2874)", eggs_shown() == 5, shown=eggs_shown())
        yield from picture("carton-open")
        # wrong choice: crack with the pan off the hob is refused (the pan is on the hob now, so check busy/dirty later)
        yield from use(hob("PanBox").get_actor_location())
        # #2874: the crack takes EGG.crack s (0.65) with the egg still in the hand, then a click at the pan
        check("the crack takes its time with the egg in the hand", held() == hob("RawEgg") and hob("EggState") == 0
              and hob("Action") == 1, t=hob("ActionT"))
        yield from seconds(spec["eggs"]["crackSeconds"] - 0.25)
        check("the crack clicks at the pan", hob("Clicks") == 3, clicks=hob("Clicks"))
        check("the raw egg is cracked into the pan on the hob", held() is None and hob("EggState") == 1 and not hob("RawOut")
              and hob("Dirty") and hob("Cook") < 1)
        yield from look_at_hob()
        while hob("Cook") < spec["eggs"]["seconds"] * 0.5 + 0.6:
            yield from wait()
        cooking = hob("Cook")
        check("the egg cooks on the lit hob", 0 < cooking < spec["eggs"]["seconds"], cook=cooking)
        check("it sizzles every 0.8 s while it fries", hob("Sizzles") >= int(cooking / 0.8), sizzles=hob("Sizzles"), cook=cooking)
        yield from picture("egg-frying-before-restart")
        game = state["game"]
        u.MaterialLibrary.set_scalar_parameter_value(game, weather, "PowerAvailable", 0)
        yield from seconds(0.5)
        paused = hob("Cook")
        check("a power cut switches the hob off and the egg stops cooking", not hob("HobOn"), cook=paused)
        check("the glow fades out and the hum stops", hob("GlowK") < 0.6 and not hob("HumOn") and hob("Hum") is None,
              glow=hob("GlowK"))
        yield from picture("glow-fading-out")
        result["glowAfterFadeOutPicture"] = hob("GlowK")
        yield from seconds(0.6)
        check("the egg does not cook without power", abs(hob("Cook") - paused) < 0.01)
        yield from use(glass())
        check("the hob cannot be switched on in a power cut", not hob("HobOn") and hob("LastRefusal") == "Strömmen är borta")
        said = [list(c.get_editor_property("Said")) for c in state["pc"].get_components_by_class(u.ActorComponent)
                if c.get_class().get_name() == "BPC_LundenTasks_C"]
        check("the refusal shows on the badge line (#2874)", bool(said) and "Strömmen är borta" in said[0], said=said[0][-3:] if said else None)
        u.MaterialLibrary.set_scalar_parameter_value(game, weather, "PowerAvailable", 1)
        yield from use(glass())
        check("the hob is switched on again", hob("HobOn"))
        yield from use(carton_box.get_actor_location(), 430)
        yield from use(hob("PanBox").get_actor_location())
        check("a second egg into the busy pan is refused", hob("LastRefusal") == "Stekpannan är upptagen" and held() == hob("RawEgg"))
        yield from use(worktop + u.Vector(0, 15, 0), 430)
        check("the second raw egg is put down", held() is None and hob("RawOut"))
        before = {"cook": hob("Cook"), "pan": pan.get_actor_location()}
        yield from stop()
        save = u.GameplayStatics.load_game_from_slot(save_isolation.SLOT, 0)
        values = save.get_editor_property("KitchenValues")
        saved = {k: values.get("l1007.hob." + k) for k in ("HobOn", "EggState", "Cook", "Dirty", "EggsTaken", "RawOut", "CartonOpen")}
        check("the hob, the egg and the carton were written to the profile",
              saved["HobOn"] == 1 and saved["EggState"] == 1 and saved["Dirty"] == 1 and saved["EggsTaken"] == 2
              and saved["RawOut"] == 1 and saved["CartonOpen"] == 1 and abs(saved["Cook"] - before["cook"]) < 0.5, saved=saved)
        yield from play()
        u.MaterialLibrary.set_scalar_parameter_value(state["game"], weather, "PowerAvailable", 1)
        pan = hob("Pan")
        check("after a restart the pan is on the hob, the hob on and the egg in the pan",
              hob("HobOn") and hob("EggState") == 1 and (pan.get_actor_location() - before["pan"]).length() < 1
              and hob("Egg").get_attach_parent_actor() == pan and hob("Dirty"), cook=hob("Cook"))
        check("after a restart the carton is open with four eggs (#2874)", hob("CartonOpen") and eggs_shown() == 4,
              shown=eggs_shown())
        yield from seconds(spec["eggs"]["seconds"] - hob("Cook") + 0.6)
        check("the egg is fried", hob("Cook") >= spec["eggs"]["seconds"])
        yield from look_at_hob()
        yield from picture("egg-fried")
        yield from use(glass())
        check("E switches the hob off", not hob("HobOn"))
        # serving: E on the pan takes the fried egg; E at the air takes a bite; leftovers survive a restart
        yield from use(hob("PanBox").get_actor_location())
        egg = hob("Egg")
        check("E on the pan takes the fried egg", held() == egg and hob("EggState") == 2)
        # #2874: served on a plate (set-up by script: a plate from the cabinet stands on the worktop beside the carton)
        plate_id = list(hob("PlateIds"))[0]
        plate = actor(plate_id)
        plate.detach_from_actor(u.DetachmentRule.KEEP_WORLD, u.DetachmentRule.KEEP_WORLD, u.DetachmentRule.KEEP_WORLD)
        plate_at = u.Vector(worktop.x, worktop.y + 40, actor(spec["carton"]).get_actor_location().z)
        plate.set_actor_location_and_rotation(plate_at, u.Rotator(0, 0, 0), False, True)
        dishes = next(c for c in state["pawn"].get_components_by_class(u.ActorComponent)
                      if c.get_class().get_name() == "BPC_LundenDishes_C")

        def plate_level():
            return list(dishes.get_editor_property("Levels"))[[str(t) for t in dishes.get_editor_property("ItemTags")].index(plate_id)]

        yield from seconds(0.3)
        yield from use(actor("carry:" + plate_id).get_actor_location(), 430)
        check("E with the fried egg on a plate lays it on the plate's middle (#2874)", held() is None and hob("EggPlate") == 1
              and egg.get_attach_parent_actor() == plate and plate_level() == 1,
              plate=hob("EggPlate"), level=plate_level(), hit=result.get("lastAim"),
              parent=str(egg.get_attach_parent_actor().get_actor_label() if egg.get_attach_parent_actor() else None))
        yield from picture("egg-on-plate")
        yield from use(egg.get_actor_location(), 430)
        check("E on the egg on the plate takes it (#2874)", held() == egg and hob("EggPlate") == 0 and hob("EggFromPlate") == 1)
        pc = state["pc"]
        pc.set_control_rotation(u.Rotator(0, 80, 0))
        yield from seconds(0.3)
        yield from press()
        # #2874: the bite takes LIFE.eat.seconds (0.5) and comes off half-way with the chew
        check("the bite is under way and has come off half-way with a chew", hob("Action") == 2 and hob("Bitten") == 1
              and hob("Chews") == 1, t=hob("ActionT"))
        yield from seconds(0.25)
        check("E with no place in view takes a bite", hob("Bitten") == 1 and held() == egg and hob("Action") == 0)
        check("a bite off the plate's egg leaves the plate dirty with crumbs (#2874)", plate_level() == 2, level=plate_level())
        yield from use(worktop + u.Vector(0, -15, 0), 430)
        check("the half-eaten egg is put down", held() is None and hob("EggState") == 2)
        yield from look_at_hob()
        yield from picture("egg-leftover")
        left = egg.get_actor_location()
        yield from stop()
        yield from play()
        u.MaterialLibrary.set_scalar_parameter_value(state["game"], weather, "PowerAvailable", 1)
        egg = hob("Egg")
        check("the leftover egg lies where it was after a restart", hob("EggState") == 2 and hob("Bitten") == 1
              and (egg.get_actor_location() - left).length() < 1 and not hob("EggCooked")[0].get_editor_property("hidden"),
              state=hob("EggState"), bitten=hob("Bitten"), moved=(egg.get_actor_location() - left).length(),
              at=str(egg.get_actor_location()), left=str(left), hidden=egg.get_editor_property("hidden"),
              parent=str(egg.get_attach_parent_actor().get_actor_label() if egg.get_attach_parent_actor() else None))
        yield from use(egg.get_actor_location(), 430)
        state["pc"].set_control_rotation(u.Rotator(0, 80, 0))
        yield from seconds(0.3)
        for _ in range(3):
            yield from press()
            yield from seconds(0.25)
        check("the last bite eats it up", hob("EggState") == 0 and held() is None
              and all(part.get_editor_property("hidden") for look in ("EggRaw", "EggHalf", "EggCooked", "EggBurnt") for part in hob(look)))
        # the dirty pan: not back into its drawer, washed at the running tap, then back
        pan = hob("Pan")
        yield from use(pan.get_actor_location())
        check("the dirty pan is taken from the hob", held() == pan)
        drawer = actor("interact:" + spec["pan"]["drawer"])  # (this play session's actor)
        if not drawer.get_editor_property("TargetOpen"):
            yield from use(at(front), 400)
            yield from seconds(0.8)
        yield from use(slot(), 400)
        check("the dirty pan is refused by its drawer", held() == pan and hob("LastRefusal") == "Diska stekpannan först")
        tap = "tap-use:" + spec["tap"]
        tap_actor = actor(tap).get_attach_parent_actor()
        was = tap_actor.get_editor_property("TargetOpen")
        yield from use(at(tap))
        # #2917: one E reaches the hand once: the first press only turns the tap on, the second washes under it
        opened_dirty = tap_actor.get_editor_property("TargetOpen") and hob("Dirty")
        check("one E at the shut tap with the dirty pan only turns the tap on", not was and opened_dirty and held() == pan)
        yield from use(at(tap))
        check("the next E washes the pan under the running tap",
              tap_actor.get_editor_property("TargetOpen") and not hob("Dirty") and held() == pan)
        yield from use(at(tap))
        check("with the clean pan, E turns the tap off", not tap_actor.get_editor_property("TargetOpen") and held() == pan)
        yield from use(slot(), 400)
        check("the clean pan goes back into its drawer", held() is None)
        yield from use(at(front), 400)
        yield from seconds(0.8)
        check("the pan rides in with the drawer", not drawer.get_editor_property("TargetOpen")
              and pan.get_attach_parent_actor() == drawer, parent=str(pan.get_attach_parent_actor()))
        u.log("LUNDEN_HOB_PIE_OK")
    finally:
        try:
            if editor.get_game_world():
                yield from stop()
        finally:
            original.restore()
            (out / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
