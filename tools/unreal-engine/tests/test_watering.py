"""Exercise the normal L1007 watering controls and profile save in private PIE (#2342)."""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
sys.path.insert(0, str(TOOLS / "python"))
from png_export import export_png
import save_isolation

MEASURE = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]
SPEC = MEASURE["watering"]
UWS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "Watering2342"
MAP = "/Game/Lunden/Maps/L_Lunden"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
WATERING = "/Game/Lunden/Watering/BPC_LundenWatering.BPC_LundenWatering_C"
SAVE_LIBRARY = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
CAN_VOLUME = "l1007.watering.can.ml"
PLANT_WET = "l1007.watering.plant."
COFFEE_WATER = "l1007.coffee.Water"


def one(world, tag):
    found = u.GameplayStatics.get_all_actors_with_tag(world, tag)
    if len(found) != 1:
        raise RuntimeError(f"Expected a single {tag}: {len(found)}")
    return found[0]


def need(condition, label):
    if not condition:
        raise RuntimeError(label)


def until(get, deadline, label):
    while time.monotonic() < deadline:
        outcome = get()
        if outcome:
            return outcome
        yield
    raise RuntimeError(label)


def seconds(world, duration):
    end = u.GameplayStatics.get_time_seconds(world) + duration
    expiry = time.monotonic() + 30
    yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= end, expiry, "PIE clock stalled")


def press(world, pc, key="E"):
    u.SystemLibrary.execute_console_command(world, f"Input.+key {key} 1", pc)
    yield
    u.SystemLibrary.execute_console_command(world, f"Input.-key {key}", pc)
    yield from seconds(world, .3)


def photo(world, where, angle, name):
    view = one(world, "test:2342-camera")
    view.set_actor_location_and_rotation(where, angle, False, True)
    comp = view.capture_component2d
    target = u.RenderingLibrary.create_render_target2d(world, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    pawn = u.GameplayStatics.get_player_character(world, 0)
    comp.set_editor_properties({"texture_target": target, "always_persist_rendering_state": True,
                                "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                "hidden_actors": [view, pawn], "fov_angle": 48.0})
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(24):
        comp.capture_scene()
    path = OUT / (name + ".png")
    path.unlink(missing_ok=True)
    export_png(u.RenderingLibrary.export_render_target, world, target, OUT, name, 960, 600)


u.AutomationScheduler.set_latent_command_timeout(240)


@u.AutomationScheduler.add_latent_command
def run():
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    need(source_world, "Compose L_Lunden first")
    hand_cls, care_cls = u.load_class(None, HAND), u.load_class(None, WATERING)
    need(hand_cls and care_cls, "Build the production hand and watering components first")
    library = u.get_default_object(u.load_class(None, SAVE_LIBRARY))
    OUT.mkdir(parents=True, exist_ok=True)
    sky = one(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Hour": 13, "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        capture = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        capture.tags = [u.Name("test:2342-camera")]
        capture.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    isolation = save_isolation.isolate()
    checked = []

    def check(label, condition):
        need(condition, label)
        checked.append(label)

    def play():
        LEVELS.editor_request_begin_play()
        until_time = time.monotonic() + 50
        world = yield from until(UWS.get_game_world, until_time, "No PIE world")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), until_time, "No production pawn")
        hand, care = pawn.get_component_by_class(hand_cls), pawn.get_component_by_class(care_cls)
        need(hand and care, "The production character is missing the registered watering component or hand")
        yield from until(lambda: hand.get_editor_property("HomeReady") and care.get_editor_property("Ready"),
                         until_time, "The hand or profile watering state did not initialize")
        if RHI:
            one(world, "lunden:sky").call_method("UpdateSky")
        return world, pawn, pawn.get_controller(), hand, care

    def source_values(care):
        return care.get_editor_property("WaterMl"), list(care.get_editor_property("WateredIds"))

    def profile_call(method, *args):
        context = UWS.get_game_world() or source_world
        return library.call_method(method, (*args, context))

    def profile_values():
        slot = profile_call("SlotName")
        saved = u.GameplayStatics.load_game_from_slot(slot, 0)
        need(saved, "The production profile slot was not written")
        return dict(saved.get_editor_property("KitchenValues"))

    def soil_material(world, part):
        actor = one(world, part["actorId"])
        return actor.get_component_by_class(u.StaticMeshComponent).get_material(0)

    def wet_soil_matches(world, plant):
        for part in plant["soil"]:
            material = soil_material(world, part)
            if not isinstance(material, u.MaterialInstanceDynamic):
                return False
            rgb = material.get_vector_parameter_value("BaseColorFactor")
            expected = [channel * SPEC["wetDarkening"] for channel in part["dryColour"]]
            if any(abs(a - b) >= .001 for a, b in zip((rgb.r, rgb.g, rgb.b), expected)):
                return False
            if abs(material.get_scalar_parameter_value("RoughnessFactor") - SPEC["wetRoughness"]) >= .001:
                return False
        return True

    def look(world, pawn, pc, pos, point):
        floor = 1.4
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(pos[0], pos[1], floor + half + 4), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(world, .4)
        camera = pc.player_camera_manager
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), point))
        yield from seconds(world, .3)

    def fixture_aim(target, accepts):
        offsets = ((90, 0), (0, -95), (0, 95), (110, -30), (-95, 0), (60, 75))
        for dx, dy in offsets:
            yield from look(world, pawn, pc, (target.x + dx, target.y + dy), target)
            hand.call_method("Look")
            hit = hand.get_editor_property("HitActor")
            if accepts(hit):
                return
        raise RuntimeError(f"Could not aim a normal hand ray at {target}")

    def aims_at_first_plant(_hit):
        look_fields = ("Eye", "Ahead", "HitDistance")
        aim = care.call_method("AimPlant", tuple(hand.get_editor_property(field) for field in look_fields))
        return aim == 0

    try:
        # A profile with coffee data can predate the watering feature and contain no watering keys.
        prior = profile_call("LoadSave")
        prior.set_editor_property("KitchenValues", {COFFEE_WATER: .25})
        need(profile_call("WriteSave", prior), "Could not seed the private pre-watering fixture")
        world, pawn, pc, hand, care = yield from play()
        can, grab = one(world, SPEC["can"]), one(world, "carry:" + SPEC["can"])
        check("a profile with no watering keys starts with an empty can and dry plants",
              source_values(care) == (SPEC["initialMl"], []))
        coffee = one(world, "lunden:coffee")
        yield from until(lambda: coffee.get_editor_property("CoffeeLoaded"), time.monotonic() + 10, "The coffee profile did not initialize")
        check("the normal coffee actor loads its earlier profile value", abs(coffee.get_editor_property("Water") - .25) < .001)
        yield from fixture_aim(grab.get_actor_location(), lambda hit: hit == grab)
        yield from press(world, pc)
        check("normal E takes the exported watering can", hand.get_editor_property("HeldActor") == can and can.get_attach_parent_actor() == pc.player_camera_manager)
        tap_row = next(row for row in MEASURE["taps"] if "kök" in row["name"] and row["id"] in SPEC["taps"])
        tap = one(world, "interact:" + tap_row["id"])
        target = u.Vector(*tap_row["pick"]["unreal"])
        yield from fixture_aim(target, lambda hit: hit and hit.get_attach_parent_actor() == tap)
        if not tap.get_editor_property("TargetOpen"):
            yield from press(world, pc)
        check("normal E opens the basin tap while holding the can", tap.get_editor_property("TargetOpen"))
        yield from press(world, pc)
        check("fill does not commit before its duration", source_values(care)[0] == SPEC["initialMl"])
        yield from seconds(world, SPEC["fillSeconds"] + .3)
        check("the running tap fills the can to configured capacity", source_values(care)[0] == SPEC["capacityMl"])
        yield from press(world, pc)
        check("normal E closes the tap with a full can", not tap.get_editor_property("TargetOpen")
              and hand.get_editor_property("HeldActor") == can)
        plant = SPEC["plants"][0]
        check("dry soil starts without the wet material", not wet_soil_matches(world, plant))
        centre = u.Vector(*plant["centreCm"])
        soil = u.Vector(*plant["soil"][0]["centreCm"])
        shot_eye = soil + u.Vector(45, -35, 40)
        shot_angle = u.MathLibrary.find_look_at_rotation(shot_eye, soil)
        if RHI:
            photo(world, shot_eye, shot_angle, "soil-before")
        yield from fixture_aim(centre, aims_at_first_plant)
        yield from press(world, pc)
        check("watering does not commit before its duration", source_values(care)[0] == SPEC["capacityMl"])
        yield from seconds(world, SPEC["pourSeconds"] + .3)
        expected = (SPEC["capacityMl"] - SPEC["doseMl"], [plant["id"]])
        check("normal E waters exactly one plant and consumes one dose", source_values(care) == expected)
        check("the watered plant shows the configured wet soil material", wet_soil_matches(world, plant))
        check("other plants keep their dry soil", all(not wet_soil_matches(world, row) for row in SPEC["plants"][1:]))
        yield from press(world, pc)
        yield from seconds(world, SPEC["pourSeconds"] + .3)
        check("a wet plant will not consume a second dose", source_values(care) == expected)
        if RHI:
            photo(world, shot_eye, shot_angle, "soil-after")
        profile = care.get_editor_property("Profile")
        wet_key = PLANT_WET + expected[1][0]
        saved = profile_values()
        check("the same profile saves watering while preserving the original coffee value",
              saved.get(CAN_VOLUME) == expected[0] and saved.get(wet_key) == 1 and abs(saved.get(COFFEE_WATER, 0) - .25) < .001)
        # Use the coffee actor's normal fill, transfer and save functions after the watering write.
        check("the coffee actor fills and transfers a fresh jug", coffee.call_method("FillJug", (True,))
              and coffee.call_method("PourWater") and abs(coffee.get_editor_property("Water") - 1) < .001)
        coffee.call_method("SaveCoffee")
        saved = profile_values()
        check("a later coffee write preserves the saved watering",
              saved.get(CAN_VOLUME) == expected[0] and saved.get(wet_key) == 1 and abs(saved.get(COFFEE_WATER, 0) - 1) < .001)
        LEVELS.editor_request_end_play()
        yield from until(lambda: not UWS.get_game_world(), time.monotonic() + 35, "PIE did not exit")
        world, pawn, pc, hand, care = yield from play()
        check("normal restart restores the dose and same watered plant", care.get_editor_property("Profile") == profile and source_values(care) == expected)
        check("normal restart restores the same visible wet soil", wet_soil_matches(world, plant))
        coffee = one(world, "lunden:coffee")
        yield from until(lambda: coffee.get_editor_property("CoffeeLoaded"), time.monotonic() + 10, "The restarted coffee profile did not initialize")
        check("normal restart keeps the later coffee value", abs(coffee.get_editor_property("Water") - 1) < .001)
        if RHI:
            photo(world, shot_eye, shot_angle, "soil-after-restart")
        report = {"engine": u.SystemLibrary.get_engine_version(), "checks": checked, "plant": expected[1][0], "waterMl": expected[0]}
        (OUT / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_WATERING_PIE_OK " + json.dumps(report))
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, UWS)
