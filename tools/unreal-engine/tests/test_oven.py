"""Use ordinary E presses to roast the chicken and bake a fish finger on L1007's oven tray, restart PIE and eat (#2872).

Copy to Content/Python and run run-tests.ps1 [-WithRhi] with filter Editor.Python.Lunden.test_oven on the composed map.
The test owns a temporary save profile and puts the previous local save files back even on failure.

1. The oven's and the microwave's doors have their own sounds (src/audio.js ovenDoor, microDoor), not the cupboard's.
   The tray starts on its rack; E opens the door, takes the tray out and puts it down (on the floor before the oven).
2. The chicken from the fridge: into the open oven without the tray is refused ("Lägg maten på ugnsplåten"); on the tray
   it lies there and rides along when the tray is carried and slid back into the open oven.
3. The shut oven roasts it (the lamp glows through), a power cut stops it, it turns golden; a restart keeps the tray, the
   bird on it and its cooking.
4. The chicken taken off; a fish finger from the freezer onto the tray; the chicken is then refused ("Det ligger redan
   fiskpinnar på ugnsplåten"); the fish finger bakes, cannot go back into its pack fried and is eaten in three bites.
5. #2874: with the pan on the lit hob (set by script), the chicken is too big for the pan; a fish finger goes into the pan,
   fries golden and sizzles, stops when the hob is off, keeps the pan busy for the hob and is taken out with E.
6. #2341: take an egg from its carton and try to put it in the open oven with its empty tray; the egg stays in the hand.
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
spec = measurements["interaction"]["oven"]
T = spec["texts"]
FRIDGE = measurements["interaction"]["drinks"]["fridgeDoor"]
FREEZER = next(s["front"] for s in measurements["interaction"]["carry"]["stores"] if s["id"] == "freezer")
FISH = measurements["interaction"]["hob"]["fish"]
MICRO_DOOR = measurements["interaction"]["microwave"]["door"]
# Things are put down on the kitchen floor in front of the oven: on the worktops the drawers' and the hob's use boxes
# under the view ray take E first, and the freezer's open door stands before them
FLOOR_SPOT = u.Vector(440, 300, 1.4)
BIRD_SPOT = u.Vector(440, 220, 1.4)
weather = u.EditorAssetLibrary.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("Compose L_Lunden with the oven before testing it")
capture_enabled = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(480)
FLOOR = 1.4  # cm: L1007's ground floor (test_coffee.py)


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "engine": u.SystemLibrary.get_engine_version(), "checks": []}
    out = project / "Saved" / "Oven2872"
    out.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    deadline = time.monotonic() + 450
    state = {}

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Oven test timed out")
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

    def ov(name):
        return state["oven"].get_editor_property(name)

    def hb(name):
        return state["hob"].get_editor_property(name)

    def power(on):
        u.MaterialLibrary.set_scalar_parameter_value(state["game"], weather, "PowerAvailable", 1 if on else 0)

    def play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hands = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C"]
                ovens = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:oven")
                hobs = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:hob")
                if hands and ovens and hobs and hands[0].get_editor_property("HomeReady"):
                    break
            yield from wait()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pawn.get_controller(), oven=ovens[0], hob=hobs[0])
        state.update(tray=actor("carry:" + spec["tray"]).get_attach_parent_actor(),
                     chicken=actor("carry:" + spec["chicken"]["id"]).get_attach_parent_actor(), door=actor("interact:" + spec["door"]))
        if capture_enabled:  # a summer afternoon, as test_hob does
            u.SystemLibrary.execute_console_command(game, "viewmode lit", state["pc"])
            skies = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
            if skies:
                skies[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 21, "Hour": 14,
                                                "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
                skies[0].call_method("UpdateSky")
        power(True)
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

    def use(target, where=None):
        state["oven"].set_editor_property("LastRefusal", "")
        where = where or (400, target.y)
        yield from stand(target, (where[0], target.y if where[1] is None else where[1]))
        yield from press()
        hit = state["hand"].get_editor_property("HitActor")
        result["lastAim"] = {"target": [target.x, target.y, target.z], "handHit": hit.get_actor_label() if hit else None}

    def hob_on():
        return state["hob"].get_editor_property("HobOn")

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

    def look_into():
        # a fixed view into the oven: from x 3.9 m on the oven's line, eye height, at the rack
        home = u.Vector(*spec["home"])
        yield from stand(home + u.Vector(0, 0, 6), (390, home.y + 6))
        yield from seconds(0.3)

    def at_spot(thing, rel):
        tray = state["tray"]
        spot = u.MathLibrary.transform_location(tray.get_actor_transform(), u.Vector(*rel))
        return (thing.get_actor_location() - spot).length()

    def door_box():
        return actor("storage-use:" + spec["door"]).get_actor_location()

    def set_door(open_):
        for _ in range(2):  # (a second press when the first was lost in a hitch: the press is one frame long)
            if state["door"].get_editor_property("TargetOpen") != open_:
                yield from use(door_box())
                yield from seconds(ov("DoorSeconds") + 0.3)
        check(f"the oven door is {'open' if open_ else 'shut'}", state["door"].get_editor_property("TargetOpen") == open_,
              hit=result.get("lastAim"))

    def colour(mid):
        c = mid.get_vector_parameter_value("BaseColorFactor")
        return [round(c.r, 4), round(c.g, 4), round(c.b, 4)]

    home = u.Vector(*spec["home"])
    cavity = u.Vector(*spec["cavity"]["centre"])
    chicken_rel, fish_rel = spec["chicken"]["onTray"]["location"], spec["fish"]["onTray"]["location"]
    try:
        yield from play()
        tray, chicken = state["tray"], state["chicken"]
        check("the tray starts on its rack and the lamp is dark", (tray.get_actor_location() - home).length() < 1 and not ov("LampOn"),
              at=str(tray.get_actor_location()))
        for door_id, kind in ((spec["door"], "Oven"), (MICRO_DOOR, "Micro")):
            door = actor("interact:" + door_id)
            names = [(door.get_editor_property(k) or door).get_name() for k in ("OpenSound", "CloseSound")]
            check(f"the {kind.lower()} door has its own sounds", names == [f"SW_Lunden{kind}Open", f"SW_Lunden{kind}Close"], sounds=names)
        result["chickenParts"] = [(a.get_actor_label(), a.static_mesh_component.get_material(0).get_name() if isinstance(a, u.StaticMeshActor) else None)
                                  for a in chicken.get_attached_actors()]
        result["keys"] = [str(k) for k in ov("SkinKeys")] + [ov("PlateKey")]
        check("the chicken's skin and plate were found", len(ov("Skins")) >= 3 and len(ov("Plates")) == 1 and len(ov("FishMids")) >= 1,
              skins=len(ov("Skins")), plates=len(ov("Plates")))
        raw = colour(ov("Skins")[0])
        # 1. the tray out of the open oven onto the worktop
        yield from set_door(True)
        check("the open oven's lamp glows", ov("LampOn"))
        yield from use(tray.get_actor_location() + u.Vector(-8, 0, 1))
        check("E on the tray in the open oven takes it out", held() == tray, hit=result["lastAim"])
        yield from use(FLOOR_SPOT, (370, FLOOR_SPOT.y))
        hand = state["hand"]
        check("the tray is put down on the floor", held() is None and (tray.get_actor_location() - home).length() > 30,
              at=str(tray.get_actor_location()), hit=result["lastAim"], valid=hand.get_editor_property("PlaceValid"),
              spot=str(hand.get_editor_property("PlaceLocation")), held=str(held()), oven=ov("LastRefusal"))
        # 2. the chicken from the fridge
        fridge = actor("interact:" + FRIDGE)
        bird_home = chicken.get_actor_location()
        front = (bird_home.x, bird_home.y - 110)
        if not fridge.get_editor_property("TargetOpen"):
            yield from use(actor("storage-use:" + FRIDGE).get_actor_location(), front)
            yield from seconds(0.9)
        yield from use(actor("carry:" + spec["chicken"]["id"]).get_actor_location(), front)
        check("the chicken is taken from the fridge", held() == chicken, hit=result["lastAim"])
        yield from use(cavity)
        check("food into the open oven without the tray is refused", held() == chicken and ov("LastRefusal") == T["tray"],
              refusal=ov("LastRefusal"), hit=result["lastAim"])
        yield from use(tray.get_actor_location() + u.Vector(0, 8, 1), (370, tray.get_actor_location().y))
        check("E on the tray lays the chicken on it", held() is None and ov("ChickenOnTray") and chicken.get_attach_parent_actor() == tray
              and at_spot(chicken, chicken_rel) < 1 and ov("LastSay") == T["trayChicken"],
              say=ov("LastSay"), hit=result["lastAim"], off=at_spot(chicken, chicken_rel))
        check("on the tray the bird lies without its plate", ov("Plates")[0].get_editor_property("hidden"))
        corner = tray.get_actor_location() + u.Vector(-14, -17, 1.5)  # (a corner: the bird's box covers the middle)
        yield from use(corner, (corner.x - 60, corner.y - 50))
        label = lambda a: a.get_actor_label() if a else None
        check("the tray is taken with the chicken on it", held() == tray and chicken.get_attach_parent_actor() == tray, hit=result["lastAim"],
              held=label(held()), tray=label(tray.get_attach_parent_actor()), chicken=label(chicken.get_attach_parent_actor()),
              slot=state["hand"].get_editor_property("Held"), heldActor=label(state["hand"].get_editor_property("HeldActor")))
        yield from use(cavity)
        check("E into the open oven slides the tray back with the chicken riding",
              held() is None and (tray.get_actor_location() - home).length() < 1 and at_spot(chicken, chicken_rel) < 1,
              hit=result["lastAim"], at=str(tray.get_actor_location()))
        yield from look_into()
        yield from picture("chicken-on-tray-open-oven")
        # 3. roasting
        yield from set_door(False)
        yield from seconds(0.2)
        check("the shut oven roasts the chicken and its lamp glows", ov("IsCooking") and ov("LampOn"))
        yield from seconds(2.0)
        roasted = ov("ChickenCook")
        check("the chicken cooks", 1.5 < roasted < spec["chicken"]["cookSeconds"], cook=roasted)
        power(False)
        yield from seconds(0.3)
        paused = ov("ChickenCook")
        check("a power cut stops the oven and darkens the lamp", not ov("IsCooking") and not ov("LampOn"))
        yield from seconds(0.8)
        check("no cooking without power", abs(ov("ChickenCook") - paused) < 0.01, cook=ov("ChickenCook"))
        power(True)
        yield from set_door(True)
        opened = ov("ChickenCook")
        yield from seconds(0.8)
        check("an open door stops the cooking", not ov("IsCooking") and abs(ov("ChickenCook") - opened) < 0.01)
        yield from set_door(False)
        while ov("ChickenCook") < spec["chicken"]["cookSeconds"] + 0.3:
            yield from wait()
        golden = colour(ov("Skins")[0])
        check("the chicken is roasted golden", golden != raw and sum(golden) < sum(raw), raw=raw, golden=golden)
        cooked = ov("ChickenCook")
        yield from stop()
        save = u.GameplayStatics.load_game_from_slot(save_isolation.SLOT, 0)
        values = save.get_editor_property("KitchenValues")
        saved = {k: values.get("l1007.oven." + k) for k in ("ChickenCook", "ChickenOnTray")}
        check("the chicken's cooking and place on the tray were written to the profile",
              saved["ChickenOnTray"] == 1 and abs(saved["ChickenCook"] - cooked) < 1.5, saved=saved)
        yield from play()
        tray, chicken = state["tray"], state["chicken"]
        yield from seconds(0.5)
        check("after a restart the tray is in the oven with the roasted chicken on it",
              (tray.get_actor_location() - home).length() < 1 and ov("ChickenOnTray") and ov("ChickenCook") >= spec["chicken"]["cookSeconds"]
              and at_spot(chicken, chicken_rel) < 1, cook=ov("ChickenCook"), off=at_spot(chicken, chicken_rel),
              at=str(tray.get_actor_location()))
        # (still in the shut oven, it went on roasting since the restart: a little darker than when the game was left)
        check("the restored chicken is golden", sum(colour(ov("Skins")[0])) <= sum(golden) + 0.002, colour=colour(ov("Skins")[0]), golden=golden)
        yield from set_door(True)
        yield from look_into()
        yield from picture("chicken-roasted-after-restart")
        # 4. the chicken off the tray, a fish finger on it
        yield from use(chicken.get_actor_location() + u.Vector(0, 0, 6))
        check("E on the chicken takes it off the tray", held() == chicken and not ov("ChickenOnTray"), hit=result["lastAim"])
        yield from use(BIRD_SPOT, (370, BIRD_SPOT.y))
        check("the chicken is put down on the floor", held() is None and not ov("ChickenOnTray"))
        pack = u.Vector(*FISH["packPick"]["centre"])
        pack_front = (pack.x, pack.y - 110)
        freezer = actor("interact:" + FREEZER)
        if not freezer.get_editor_property("TargetOpen"):
            yield from use(actor("storage-use:" + FREEZER).get_actor_location(), pack_front)
            yield from seconds(0.9)
        yield from use(pack, pack_front)
        fish = hb("Fish")
        check("a fish finger is taken from the freezer", held() == fish, refusal=hb("LastRefusal"))
        yield from set_door(True)
        yield from use(cavity)
        check("the fish finger goes onto the tray in the open oven", held() is None and ov("FishOnTray")
              and fish.get_attach_parent_actor() == tray and at_spot(fish, fish_rel) < 1, hit=result["lastAim"], held=str(held()),
              onTray=ov("FishOnTray"), parent=str(fish.get_attach_parent_actor()), off=at_spot(fish, fish_rel), refusal=ov("LastRefusal"),
              out=hb("FishOut"), at=str(fish.get_actor_location()))
        box = actor("carry:" + spec["chicken"]["id"]).get_actor_location()
        yield from use(box + u.Vector(0, 0, 6), (380, box.y))
        check("the chicken is taken again", held() == chicken, hit=result["lastAim"], at=str(box))
        yield from use(cavity)
        check("the chicken onto the tray with a fish finger is refused", held() == chicken and ov("LastRefusal") == T["chickenBusy"],
              refusal=ov("LastRefusal"))
        yield from use(BIRD_SPOT, (370, BIRD_SPOT.y))
        check("the chicken is put down again", held() is None)
        yield from set_door(False)
        while ov("FishCook") < spec["fish"]["seconds"] + 0.3:
            yield from wait()
        check("the fish finger bakes golden", ov("FishCook") >= spec["fish"]["seconds"], crumbs=colour(ov("FishMids")[0]))
        yield from set_door(True)
        yield from look_into()
        yield from picture("fish-finger-baked")
        yield from use(hb("FishBox").get_actor_location() + u.Vector(0, 0, 1.9))  # (its box's top: lower, the ray is in the tray's box first)
        check("E on the fish finger takes it off the tray", held() == fish and not ov("FishOnTray"), hit=result["lastAim"],
              held=str(held()), onTray=ov("FishOnTray"))
        if not freezer.get_editor_property("TargetOpen"):
            yield from use(actor("storage-use:" + FREEZER).get_actor_location(), pack_front)
            yield from seconds(0.9)
        yield from use(pack, pack_front)
        check("a baked fish finger does not go back into its pack", held() == fish and ov("LastRefusal") == T["fried"],
              refusal=ov("LastRefusal"))
        state["pc"].set_control_rotation(u.Rotator(0, 80, 0))
        yield from seconds(0.3)
        yield from press()
        check("E with no place in view takes a bite", held() == fish and ov("FishBitten") == 1)
        yield from press()
        yield from press()
        check("the third bite eats it up", held() is None and ov("FishBitten") == 0 and not hb("FishOut")
              and all(p.get_editor_property("hidden") for p in hb("FishParts")), out=hb("FishOut"), bitten=ov("FishBitten"))
        # 5. #2874: the frying pan out of its drawer onto the hob, switched on (as test_hob does it with E)
        hob_spec = measurements["interaction"]["hob"]
        pan = hb("Pan")
        drawer = actor("interact:" + hob_spec["pan"]["drawer"])
        if not drawer.get_editor_property("TargetOpen"):
            yield from use(actor("storage-use:" + hob_spec["pan"]["drawer"]).get_actor_location(), (400, None))
            yield from seconds(0.8)
        yield from use(pan.get_actor_location() + u.Vector(0, 0, 2), (400, None))
        check("the pan is taken out of its drawer", held() == pan, hit=result["lastAim"])
        glass = hb("HobBox").get_actor_location() + u.Vector(18, 14, 0)
        yield from use(glass, (430, None))
        check("the pan stands on the hob", held() is None and (pan.get_actor_location() - hb("PanOnHobLocation")).length() < 1)
        yield from use(glass, (430, None))
        check("the hob is on", hb("HobOn"), refusal=hb("LastRefusal"))
        pan_box = hb("PanBox").get_actor_location()
        at_pan = (430, pan_box.y)
        box = actor("carry:" + spec["chicken"]["id"]).get_actor_location()
        yield from use(box + u.Vector(0, 0, 6), (380, box.y))
        check("the chicken is taken for the pan", held() == chicken, hit=result["lastAim"])
        yield from use(pan_box, at_pan)
        check("the chicken is too big for the pan (#2874)", held() == chicken and ov("LastRefusal") == T["chickenPan"],
              refusal=ov("LastRefusal"), hit=result["lastAim"])
        tasks = next(c for c in state["pc"].get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenTasks_C")
        check("the refusal makes the hidden chicken task known (#2888)", tasks.call_method("IsShown", ("grillChicken",)))
        yield from use(BIRD_SPOT, (370, BIRD_SPOT.y))
        check("the chicken is put down once more", held() is None)
        if not freezer.get_editor_property("TargetOpen"):
            yield from use(actor("storage-use:" + FREEZER).get_actor_location(), pack_front)
            yield from seconds(0.9)
        yield from use(pack, pack_front)
        check("another fish finger is taken from the freezer", held() == fish and ov("FishCook") == 0, cook=ov("FishCook"))
        yield from use(pan_box, at_pan)
        pan_rel = spec["fish"]["inPan"]["location"]
        slot = u.MathLibrary.transform_location(pan.get_actor_transform(), u.Vector(*pan_rel))
        check("E at the pan on the hob lays the fish finger in it (#2874)", held() is None and ov("FishInPan")
              and fish.get_attach_parent_actor() == pan and (fish.get_actor_location() - slot).length() < 1,
              hit=result["lastAim"], inPan=ov("FishInPan"), parent=str(fish.get_attach_parent_actor()), refusal=ov("LastRefusal"))
        check("the pan with food is busy for the hob (#2874)", hb("PanBusy"))
        while ov("FishCook") < spec["fish"]["seconds"] + 0.3:
            yield from wait()
        check("it fries golden in the pan on the lit hob and sizzles (#2874)", ov("FishSizzles") >= 3,
              sizzles=ov("FishSizzles"), crumbs=colour(ov("FishMids")[0]))
        yield from picture("fish-finger-fried-in-pan")
        yield from use(glass, (430, None))
        check("E on the glass switches the hob off", not hob_on())
        yield from seconds(0.4)
        cooked = ov("FishCook")
        yield from seconds(0.6)
        check("the hob off, it stops frying", abs(ov("FishCook") - cooked) < 0.01)
        yield from use(hb("FishBox").get_actor_location(), at_pan)
        check("E on the fish finger in the pan takes it out (#2874)", held() == fish and not ov("FishInPan") and not hb("PanBusy"),
              hit=result["lastAim"], inPan=ov("FishInPan"))
        # 6. The empty tray cannot accept a raw egg (#2341).
        yield from use(FLOOR_SPOT, (370, FLOOR_SPOT.y))
        check("the fried fish is put aside", held() is None)
        yield from set_door(True)
        fridge = actor("interact:" + FRIDGE)
        if not fridge.get_editor_property("TargetOpen"):
            target = actor("storage-use:" + FRIDGE).get_actor_location()
            yield from use(target, (target.x, 405))
            yield from seconds(0.9)
        check("the fridge is open for the eggs", fridge.get_editor_property("TargetOpen"), hit=result["lastAim"])
        carton_box = actor("carry:" + hob_spec["carton"])
        target = carton_box.get_actor_location()
        yield from use(target, (target.x, 405))
        check("the egg carton is taken from the fridge", held() == carton_box.get_attach_parent_actor(), hit=result["lastAim"])
        # Keep the carton clear of the food already on the floor and the storage doors' use boxes.
        carton_spot = FLOOR_SPOT + u.Vector(0, 28, 0)
        yield from use(carton_spot, (370, None))
        check("the egg carton is put down", held() is None and not hb("CartonOpen"), hit=result["lastAim"])
        yield from use(carton_box.get_actor_location(), (370, None))
        check("E opens the egg carton", held() is None and hb("CartonOpen"), hit=result["lastAim"])
        yield from use(carton_box.get_actor_location(), (370, None))
        egg = hb("RawEgg")
        check("E takes a raw egg out of the carton", held() == egg and hb("RawOut"))
        check("the oven tray is empty", not ov("ChickenOnTray") and not ov("FishOnTray"))
        yield from use(cavity)
        check("the open oven refuses the raw egg and leaves it in the hand", held() == egg
              and ov("LastRefusal") == T["egg"] and not ov("IsCooking"),
              refusal=ov("LastRefusal"), hit=result["lastAim"])
        yield from picture("egg-refused-by-oven")
        u.log("LUNDEN_OVEN_PIE_OK")
    finally:
        try:
            if editor.get_game_world():
                yield from stop()
        finally:
            original.restore()
            (out / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
