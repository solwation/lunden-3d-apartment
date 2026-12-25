"""The fried egg and a grilled sausage warmed on a plate in the microwave, with a PIE restart in between (#2341,
build_microwave.py HeatEgg, build_sausages.py; src/microwave.js heatables / heatOne, src/life.js putOn, src/cooking.js eat).

Copy to Content/Python and run run-tests.ps1 -WithRhi with filter Editor.Python.Lunden.test_microwave_food on the composed map.
The test owns a temporary save profile and puts the previous local save files back even on failure. Frying the egg and
grilling the sausage are test_hob's and test_sausages' ground: the egg is served onto the plate and the sausage grilled in the
hand by script; every other step is an E press with the view on its target.

1. A plate out of its cupboard onto the open microwave's turntable (as test_microwave).
2. The sausage pack set down on the floor: E opens it, E takes a sausage (grilled by script), E on the plate in the microwave
   lays it on the plate's middle, riding the plate. The fried egg served on the same plate (by script).
3. The door shut, 1:00: both warm ("varm", not "het": heat 60 display seconds), one 'microwaved' each; their looks stay.
4. Another 1:00: past heat.burn both are burnt (three 'microwaved' each; cookBurn: the egg's cooking time at least EGG.burnAt,
   the sausage's at least SAUSAGE.burnAt).
5. Restart: the heat is kept, the sausage still lies on the plate in the microwave.
6. E takes the sausage off the plate (it remembers the plate), a bite chews.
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
MW, SPEC, HOB = I["microwave"], I["sausages"], I["hob"]
carry = I["carry"]
PLATE_FRONT = next(i["store"]["front"] for i in carry["items"] if i["id"] == MW["plates"][0])
HEAT = MW["heat"]
weather = u.EditorAssetLibrary.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("Compose L_Lunden with the microwave and the sausages before testing them")
capture_enabled = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(420)
FLOOR = 1.4  # cm: L1007's ground floor (test_coffee.py)
ON_PLATE = 8  # build_sausages.py SState


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "engine": u.SystemLibrary.get_engine_version(), "checks": []}
    out = project / "Saved" / "MicrowaveFood2341"
    out.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    deadline = time.monotonic() + 390
    state = {}

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Microwave food test timed out")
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

    def mw(name):
        return state["mw"].get_editor_property(name)

    def sv(name):
        return state["s"].get_editor_property(name)

    def hv(name):
        return state["hob"].get_editor_property(name)

    def arr(name, i=0):
        return list(sv(name))[i]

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
                ovens = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:microwave")
                found = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sausages")
                hobs = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:hob")
                if hands and ovens and found and hobs and hands[0].get_editor_property("HomeReady") \
                        and found[0].get_editor_property("Pack") and found[0].get_editor_property("Microwave") \
                        and len(found[0].get_editor_property("SMids")) > 0 and hobs[0].get_editor_property("HobLoaded"):
                    break
            yield from wait()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pawn.get_controller(), mw=ovens[0], s=found[0], hob=hobs[0])
        if capture_enabled:  # a summer afternoon, as test_microwave
            u.SystemLibrary.execute_console_command(game, "viewmode lit", state["pc"])
            skies = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
            if skies:
                skies[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 21, "Hour": 14,
                                                "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
                skies[0].call_method("UpdateSky")
        u.MaterialLibrary.set_scalar_parameter_value(game, weather, "PowerAvailable", 1)
        yield from seconds(0.3)

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()

    def stand(target, x=None, y=None):
        pawn, pc = state["pawn"], state["pc"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        where = u.Vector(target.x, y, 0) if y is not None else u.Vector(x, target.y, 0)
        pawn.set_actor_location(u.Vector(where.x, where.y, FLOOR + height + 2), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(0.35)
        eye = pc.player_camera_manager.get_camera_location()
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, target))
        yield from seconds(0.25)

    def press():
        pc, game = state["pc"], state["game"]
        u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
        yield
        u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
        yield from seconds(0.35)

    def use(at, x=430, y=None):
        state["s"].set_editor_property("LastRefusal", "")
        yield from stand(at, x, y)
        yield from press()
        hit = state["hand"].get_editor_property("HitActor")
        result["lastAim"] = {"target": [at.x, at.y, at.z], "handHit": hit.get_actor_label() if hit else None}

    def sky():
        """E with the view up at the ceiling's far side (no place: the held thing's own action)."""
        state["pc"].set_control_rotation(u.Rotator(0, 80, 0))
        yield from seconds(0.25)
        yield from press()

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

    def look():
        # into the open microwave from x 4.0 m on the turntable's line, 25 degrees down (the plate's top), as test_frozen_meals
        turn = mw("Turntable")
        pawn, pc = state["pawn"], state["pc"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(400, turn.y + 8, FLOOR + height + 2), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(0.35)
        eye = pc.player_camera_manager.get_camera_location()
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, turn))
        yield from seconds(0.5)
        eye = pc.player_camera_manager.get_camera_location()  # (for microwave-food-web.cjs: the same eye and target)
        result["view"] = {"eye": [eye.x, eye.y, eye.z], "target": [turn.x, turn.y, turn.z],
                          "fov": pc.player_camera_manager.get_fov_angle()}

    def heat_run():
        """Door shut, the panel pressed, one whole programme (the default 1:00)."""
        yield from use(actor(door_box).get_actor_location())
        yield from seconds(0.7)
        check("the door is shut", not actor(door_tag).get_editor_property("TargetOpen"))
        yield from use(panel)
        check("the microwave runs", mw("Running"), refusal=mw("LastRefusal"))
        yield from seconds(MW["presets"][MW["preset"]] / MW["clock"] + 0.6)
        check("and has finished", not mw("Running"))
        yield from use(actor(door_box).get_actor_location())
        yield from seconds(0.7)

    door_tag = "interact:" + MW["door"]
    door_box = "storage-use:" + MW["door"]
    panel = u.Vector(*MW["panel"]["centre"]) + u.Vector(0, 0, -6)
    turntable = u.Vector(*MW["turntable"])
    try:
        yield from play()
        sausages = list(sv("Sausages"))
        # 1. a plate onto the open microwave's turntable
        cupboard = actor("interact:" + PLATE_FRONT)
        if not cupboard.get_editor_property("TargetOpen"):
            yield from use(actor("storage-use:" + PLATE_FRONT).get_actor_location(), 440)
            yield from seconds(0.6)
        yield from use(actor("carry:" + MW["plates"][0]).get_actor_location() + u.Vector(0, 0, 1), 440)
        plate = held()
        check("a plate is taken from its cupboard", plate is not None, hit=result["lastAim"])
        yield from use(actor(door_box).get_actor_location())
        yield from seconds(0.7)
        yield from use(turntable + u.Vector(0, 0, 6), 420)
        check("the plate stands on the turntable", held() is None and (plate.get_actor_location() - turntable).length() < 1,
              hit=result["lastAim"])
        plate_box = next(a for a in plate.get_attached_actors() if any(str(t).startswith("carry:") for t in a.tags))
        plate_id = str(plate_box.tags[0])[len("carry:"):]
        state["plate"] = MW["plates"].index(plate_id)
        # 2a. the sausage pack set down on the floor in front of the worktop (out of the fridge)
        pack = sv("Pack")
        pack.detach_from_actor(u.DetachmentRule.KEEP_WORLD, u.DetachmentRule.KEEP_WORLD, u.DetachmentRule.KEEP_WORLD)
        pack.set_actor_location(u.Vector(turntable.x - 65, turntable.y - 35, FLOOR + 1), False, True)
        yield from seconds(0.3)
        yield from use(sv("PackBox").get_actor_location(), 385)
        check("the first E opens the pack with a click", sv("PackOpen") and sv("Clicks") == 1, clicks=sv("Clicks"), hit=result["lastAim"])
        yield from use(sv("PackBox").get_actor_location(), 385)
        check("E takes a sausage, with a rustle", held() == sausages[0] and arr("SState") == 1 and sv("Rustles") == 1,
              hit=result["lastAim"], rustles=sv("Rustles"))
        setv("SCook", 0, float(SPEC["seconds"]))  # (grilled: test_sausages)
        yield from use(plate_box.get_actor_location() + u.Vector(0, 0, 1), 420)
        check("E on the plate in the microwave lays the sausage on its middle, riding it", held() is None
              and arr("SState") == ON_PLATE and arr("SPlate") == state["plate"] and sausages[0].get_attach_parent_actor() == plate,
              hit=result["lastAim"], state=arr("SState"), refusal=sv("LastRefusal"), parent=str(sausages[0].get_attach_parent_actor()))
        # 2b. the fried egg served on it beside (frying and serving it are test_hob's; after the sausage, so the egg's
        #     grab box is not in the way of the plate's)
        egg_plate = [str(x) for x in hv("PlateIds")].index(plate_id)
        state["hob"].set_editor_properties({"EggState": 2, "Cook": float(HOB["eggs"]["seconds"]), "EggPlate": egg_plate + 1,
                                            "EggHeat": 0.0})
        yield from seconds(0.4)
        egg = hv("Egg")
        check("the fried egg lies on the plate (set by script)", egg.get_attach_parent_actor() == plate,
              parent=str(egg.get_attach_parent_actor()))
        cook_before = arr("SCook")
        yield from look()
        yield from picture("egg-and-sausage-on-plate")
        # 3. one programme: warm
        yield from heat_run()
        check("60 display seconds warm the sausage (varm, not het), one 'microwaved'",
              HEAT["warm"] <= arr("SHeat") < HEAT["hot"] and sv("Microwaved") == 1 and abs(arr("SCook") - cook_before) < 0.01,
              heat=arr("SHeat"), microwaved=sv("Microwaved"), cook=arr("SCook"))
        check("and the egg (varm), one 'microwaved'", HEAT["warm"] <= hv("EggHeat") < HEAT["hot"] and mw("EggMicrowaved") == 1
              and abs(hv("Cook") - HOB["eggs"]["seconds"]) < 0.01, heat=hv("EggHeat"), microwaved=mw("EggMicrowaved"), cook=hv("Cook"))
        yield from look()
        yield from picture("warm-in-microwave")
        # 4. another: burnt
        yield from heat_run()
        check("another 60 burn the sausage: three 'microwaved', its cooking time at least SAUSAGE.burnAt",
              arr("SHeat") >= HEAT["burn"] and sv("Microwaved") == 3 and arr("SCook") >= SPEC["burnAt"],
              heat=arr("SHeat"), microwaved=sv("Microwaved"), cook=arr("SCook"))
        check("and the egg: three 'microwaved', its cooking time at least EGG.burnAt",
              hv("EggHeat") >= HEAT["burn"] and mw("EggMicrowaved") == 3 and hv("Cook") >= HOB["eggs"]["burnAt"],
              heat=hv("EggHeat"), microwaved=mw("EggMicrowaved"), cook=hv("Cook"))
        # 5. restart
        yield from stop()
        values = u.GameplayStatics.load_game_from_slot(save_isolation.SLOT, 0).get_editor_property("KitchenValues")
        check("the heat was written to the profile", values.get("l1007.sausages.s0.heat", 0) >= HEAT["burn"]
              and values.get("l1007.sausages.s0.state") == ON_PLATE and values.get("l1007.sausages.s0.plate") == state["plate"] + 1
              and values.get("l1007.hob.EggHeat", 0) >= HEAT["burn"],
              s0=[values.get("l1007.sausages.s0." + k) for k in ("state", "plate", "heat")], egg=values.get("l1007.hob.EggHeat"))
        yield from play()
        sausages = list(sv("Sausages"))
        plate = actor("carry:" + MW["plates"][state["plate"]]).get_attach_parent_actor()
        yield from seconds(0.4)
        check("after a restart the sausage still lies on the plate in the microwave, burnt",
              arr("SState") == ON_PLATE and sausages[0].get_attach_parent_actor() == plate and arr("SHeat") >= HEAT["burn"]
              and (plate.get_actor_location() - turntable).length() < 1 and hv("EggHeat") >= HEAT["burn"],
              state=arr("SState"), heat=arr("SHeat"), parent=str(sausages[0].get_attach_parent_actor()))
        # 6. off the plate and a bite (the egg put away first by script: its grab box lies over the plate's middle too)
        state["hob"].set_editor_properties({"EggState": 0, "EggPlate": 0})
        yield from seconds(0.3)
        door = actor(door_tag)
        if not door.get_editor_property("TargetOpen"):
            yield from use(actor(door_box).get_actor_location())
            yield from seconds(0.7)
        yield from use(list(sv("SBoxes"))[0].get_actor_location(), 420)
        check("E takes the sausage off the plate, remembering it", held() == sausages[0] and arr("SState") == 1
              and arr("SFrom") == state["plate"] and arr("SPlate") == -1, hit=result["lastAim"], held=str(held()))
        chews = sv("Chews")
        yield from sky()
        check("a bite chews", arr("SBites") == 1 and sv("Chews") == chews + 1, bites=arr("SBites"), chews=sv("Chews"))
        u.log("LUNDEN_MICROWAVE_FOOD_PIE_OK")
    finally:
        try:
            if editor.get_game_world():
                yield from stop()
        finally:
            original.restore()
            result["ok"] = all(c["ok"] for c in result["checks"])
            (out / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
