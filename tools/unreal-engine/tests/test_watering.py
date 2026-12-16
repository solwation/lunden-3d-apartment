"""Exercise the normal L1007 watering controls and profile save in private PIE (#2342), and the plants shared with
the web's players (#2650): the room's `wat` rows (unreal/Launcher/SharedRoom.cs; the launcher's own xUnit test drives the
same rows through a local Worker and the web's LifeParts) are fed to the production component's StepShared. Since #2893
a window-board pot is watered with normal E: wet soil, its perked-up (wet) leaves shown and the dry ones hidden, saved.
Since #2894 the pour is visible (the can tilts, the stream runs to the soil, the pour sound plays) and normal E at the
can's stand (its home) puts it back there. The pour steps wait on the component's state, not on fixed delays."""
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
POUR_WAVE = "/Game/Lunden/Generated/Kitchen/CoffeeAudio/SW_LundenCoffeePour"
SOUND = "-nosound" not in u.SystemLibrary.get_command_line().lower()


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


def photo(world, where, angle, name, hide=(), fov=48.0, keep=None):
    view = one(world, "test:2342-camera")
    view.set_actor_location_and_rotation(where, angle, False, True)
    comp = view.capture_component2d
    target = u.RenderingLibrary.create_render_target2d(world, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    pawn = u.GameplayStatics.get_player_character(world, 0)
    comp.set_editor_properties({"texture_target": target, "always_persist_rendering_state": True,
                                "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                "hidden_actors": [view, pawn, *hide], "fov_angle": fov})
    comp.clear_hidden_components()
    if keep is not None:  # (#2894: the pawn's other parts hidden, `keep` (the stream, a pawn component) shown)
        comp.set_editor_property("hidden_actors", [a for a in comp.get_editor_property("hidden_actors") if a != pawn])
        for part in pawn.get_components_by_class(u.PrimitiveComponent):
            if part != keep:
                comp.hide_component(part)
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
    can_home = one(source_world, SPEC["can"]).get_actor_location()  # #2894: the stand (src/watering.js rack)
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

    def aims_at(index):
        def accepts(_hit):
            look_fields = ("Eye", "Ahead", "HitDistance")
            return care.call_method("AimPlant", tuple(hand.get_editor_property(field) for field in look_fields)) == index
        return accepts

    aims_at_first_plant = aims_at(0)
    ids = [row["id"] for row in SPEC["plants"]]

    def by_id(ident):
        return SPEC["plants"][ids.index(ident)]

    def dry_soil_matches(world, plant):
        for part in plant["soil"]:
            material = soil_material(world, part)
            if isinstance(material, u.MaterialInstanceDynamic):
                rgb = material.get_vector_parameter_value("BaseColorFactor")
                if any(abs(a - b) >= .001 for a, b in zip((rgb.r, rgb.g, rgb.b), part["dryColour"])):
                    return False
        return True

    def leaves_show(world, plant, wet):
        # #2893: the variant matching the plant's state shows, the other is hidden
        return all(one(world, leaf["actorId"]).get_editor_property("hidden") == (leaf["wet"] != wet) for leaf in plant["leaves"])

    sills = [row for row in SPEC["plants"] if row["id"].startswith("sill:")]
    # a ground-floor pot (the test's pawn stands on the ground floor)
    sill_pot = next(row["id"] for row in sills if row["centreCm"][2] < 250)

    def soil_photo(world, plant, name):
        soil = u.Vector(*plant["soil"][0]["centreCm"])
        # steep enough to see into the pots; under the string shelf's next board, lower (docs/verification/2650/web-shots.cjs: the same)
        eye = soil + (u.Vector(40, -30, 45) if plant["id"].endswith(":stringhyllan") else u.Vector(22, -16, 50))
        photo(world, eye, u.MathLibrary.find_look_at_rotation(eye, soil), name)

    def spout_z(care, can):
        return can.get_actor_transform().transform_location(care.get_editor_property("SpoutLocal")).z

    def poured(care, before):
        # #2894: wait on the component's state (the pour started and ended), not a fixed delay
        yield from until(lambda: care.get_editor_property("Pours") > before and not care.get_editor_property("Pouring"),
                         time.monotonic() + 20, "The pour did not finish")
        yield from seconds(world, .1)

    def press_until(done, label, tries=3):
        # an E press that a loaded editor drops is pressed again (state, not a fixed delay, decides)
        for _ in range(tries):
            yield from press(world, pc)
            try:
                yield from until(done, time.monotonic() + 2, label)
                return
            except RuntimeError:
                u.log_warning(f"LUNDEN_2894_RETRY {label}: held={hand.get_editor_property('HeldActor')} "
                              f"pouring={care.get_editor_property('Pouring')} ml={care.get_editor_property('WaterMl')} "
                              f"hit={hand.get_editor_property('HitActor')} held={hand.get_editor_property('Held')}")
        raise RuntimeError(label)

    def pour_photo(care, can, plant, name):
        # mid-pour, over the player's shoulder, without the player's body and arm (the zamioculcas stands in a corner
        # behind a bar cabinet, so the picture is taken at the palm; docs/verification/2894/web-shots.cjs: the same pose)
        yield from until(lambda: care.get_editor_property("Pouring") and .3 <= care.get_editor_property("PourK") <= .75,
                         time.monotonic() + 10, "The pour did not reach its middle")
        spout, soil_at = care.get_editor_property("SpoutAt"), u.Vector(*plant["soil"][0]["centreCm"])
        manager = pc.player_camera_manager
        view_at, ahead = manager.get_camera_location(), manager.get_actor_forward_vector()
        flat = u.Vector(ahead.x, ahead.y, 0).normal()
        middle = (spout + soil_at) * .5
        eye = view_at - flat * 45 + u.Vector(0, 0, 25) + u.Vector(-flat.y, flat.x, 0) * 20
        view_rot = manager.get_camera_rotation()
        u.log(f"LUNDEN_2894_VIEW eye {eye.x:.2f} {eye.y:.2f} {eye.z:.2f} at {middle.x:.2f} {middle.y:.2f} {middle.z:.2f} "
              f"player {view_at.x:.2f} {view_at.y:.2f} {view_at.z:.2f} pitch {view_rot.pitch:.3f} yaw {view_rot.yaw:.3f} "
              f"k={care.get_editor_property('PourK'):.2f}")
        body = [a for owner in (pawn, manager) for a in owner.get_attached_actors(True) if a != can]
        body += [a for a in u.GameplayStatics.get_all_actors_of_class(world, u.Actor)
                 if a.get_owner() == pawn or "avatar" in a.get_class().get_name().lower()]
        photo(world, eye, u.MathLibrary.find_look_at_rotation(eye, middle), name, (manager, *body), 70.0,
              care.get_editor_property("Stream"))

    def step(care, rows):
        care.call_method("StepShared", ("1\tme0000\t-1\t-1\t1\t\n" + "\n".join(rows),))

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
        check("every window-board pot is a watering target with dry soil and its dry leaves shown", len(sills) >= 8
              and all(dry_soil_matches(world, row) and leaves_show(world, row, False) for row in sills))
        check("the normal coffee actor loads its earlier profile value", abs(coffee.get_editor_property("Water") - .25) < .001)
        yield from fixture_aim(grab.get_actor_location(), lambda hit: hit == grab)
        yield from press_until(lambda: hand.get_editor_property("HeldActor") == can, "E did not take the can")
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
        level_z = spout_z(care, can)
        pours = care.get_editor_property("Pours")
        yield from press(world, pc)
        check("watering does not commit before its duration", source_values(care)[0] == SPEC["capacityMl"])
        # #2894: mid-pour: the can tilted, the stream from the spout to the soil, the pour sound
        yield from until(lambda: care.get_editor_property("Pouring") and .3 <= care.get_editor_property("PourK") <= .75,
                         time.monotonic() + 10, "The pour did not reach its middle")
        stream = care.get_editor_property("Stream")
        spout, soil_at = care.get_editor_property("SpoutAt"), u.Vector(*plant["soil"][0]["centreCm"])
        u.log(f"LUNDEN_2894_POUR k={care.get_editor_property('PourK'):.2f} visible={stream and stream.is_visible()} "
              f"at={stream and stream.get_world_location()} scale={stream and stream.get_world_scale()} spout={spout} "
              f"streamAt={care.get_editor_property('StreamAt')} rel={stream and stream.get_editor_property('relative_location')} "
              f"soil={soil_at} level={level_z:.1f} now={spout_z(care, can):.1f}")
        check("the pour shows the stream from the can's spout to the plant's soil", stream and stream.is_visible()
              and (stream.get_world_location() - (spout + soil_at) * .5).length() < 1
              and abs(stream.get_world_scale().z * 100 - (soil_at - spout).length()) < 1)
        tilt = level_z - spout_z(care, can)
        check("the can tilts its spout down while pouring", tilt > 3)
        voice = care.get_editor_property("PourVoice")
        check("the pour sound plays at the can", care.get_editor_property("Pours") == pours + 1
              and care.get_editor_property("PourSound").get_path_name().startswith(POUR_WAVE)
              and (not SOUND or (voice and voice.is_playing())))
        yield from poured(care, pours)
        check("after the pour the stream is hidden and the can upright again",
              not stream.is_visible() and abs(spout_z(care, can) - level_z) < .5)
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
        # #2650: the other exported plants with soil (the furniture's pot plants), by the web's ids
        things = [i for i in ids if i.startswith("thing:")]
        check("the export's pot plants in furniture are watering targets with the web's ids", len(things) >= 4
              and all(len(u.GameplayStatics.get_all_actors_with_tag(world, part["actorId"])) == 1 for row in SPEC["plants"] for part in row["soil"]))
        yucca, kaktus = "thing:yuccapalmen:sekretären", "thing:kaktusen:byrån"
        zamia, palm, sill = SPEC["plants"][0]["id"], SPEC["plants"][1]["id"], "sill:99:0"  # (no such pot: another game's id)
        if RHI:
            for ident in things:
                soil_photo(world, by_id(ident), f"dry-{ids.index(ident)}-{ident.split(':')[1]}")
        care.call_method("SetManual", (True,))
        # A room without a word yet: ours is told (LifeParts: the room does not have it, so ours goes)
        step(care, ["wat\t1\t1\t0"])
        check("joining a room without a watering word tells it ours", list(care.get_editor_property("SentShared"))[-1:] == ["shared\tlx\twatering\t" + zamia])
        # Another player's word: theirs replaces ours, a window-board id is kept, the zamioculcas dries again
        step(care, ["wat\t1\t2\t1\t" + yucca + "\t" + sill])
        check("the room's word replaces ours, keeping ids without a Windows planting",
              list(care.get_editor_property("WateredIds")) == [yucca] and list(care.get_editor_property("ForeignIds")) == [sill])
        check("the other player's watered yucca shows wet soil and the zamioculcas dry soil",
              wet_soil_matches(world, by_id(yucca)) and dry_soil_matches(world, plant))
        saved = profile_values()
        check("the room's word is kept in the profile", saved.get(PLANT_WET + yucca) == 1 and saved.get(wet_key) == 0)
        sent = len(care.get_editor_property("SentShared"))
        step(care, ["wat\t1\t2\t1\t" + yucca + "\t" + sill])
        check("an unchanged room word is neither loaded again nor answered", len(care.get_editor_property("SentShared")) == sent)
        # Normal E waters the palm: told to the room with the kept window pot
        yield from fixture_aim(u.Vector(*by_id(palm)["centreCm"]), aims_at(ids.index(palm)))
        pours = care.get_editor_property("Pours")
        yield from press_until(lambda: care.get_editor_property("Pours") > pours, "E did not start the pour")
        if RHI:
            yield from pour_photo(care, one(world, SPEC["can"]), by_id(palm), "pour-mid")
        yield from poured(care, pours)
        check("normal E waters the palm with the next dose", source_values(care) == (expected[0] - SPEC["doseMl"], [yucca, palm]))
        step(care, ["wat\t1\t2\t1\t" + yucca + "\t" + sill])
        check("our watering is told to the room as the web's whole list",
              list(care.get_editor_property("SentShared"))[-1] == "shared\tlx\twatering\t" + "\t".join([sill, palm, yucca]))
        # #2893: normal E waters a window-board pot: wet soil, the perked-up leaves, saved and told
        pot = by_id(sill_pot)
        yield from fixture_aim(u.Vector(*pot["centreCm"]), aims_at(ids.index(sill_pot)))
        if RHI:
            # from the room, above the board (docs/verification/2893/web-shots.cjs: the same camera)
            centre = u.Vector(*pot["centreCm"])
            eye = centre + u.Vector(0, -70 if centre.y > 600 else 70, 80)
            sill_view = (eye, u.MathLibrary.find_look_at_rotation(eye, centre))
            photo(world, *sill_view, "sill-dry")
        pours = care.get_editor_property("Pours")
        yield from press_until(lambda: care.get_editor_property("Pours") > pours, "E did not start the pour")
        yield from poured(care, pours)
        check("normal E waters a window-board pot with the next dose",
              source_values(care) == (expected[0] - 2 * SPEC["doseMl"], [yucca, palm, sill_pot]))
        check("the watered window pot shows wet soil and its perked-up leaves, the dry ones hidden",
              wet_soil_matches(world, pot) and leaves_show(world, pot, True))
        check("the other window pots keep dry soil and dry leaves",
              all(dry_soil_matches(world, row) and leaves_show(world, row, False) for row in sills if row["id"] != sill_pot))
        check("the window pot's watering is saved in the profile", profile_values().get(PLANT_WET + sill_pot) == 1)
        step(care, ["wat\t1\t2\t1\t" + yucca + "\t" + sill])
        check("the watered window pot is told to the room by the web's id",
              list(care.get_editor_property("SentShared"))[-1] == "shared\tlx\twatering\t" + "\t".join([sill, palm, yucca, sill_pot]))
        if RHI:
            photo(world, *sill_view, "sill-wet")
        # The room's word with every pot plant in furniture watered (the pictures compare them with the web's)
        step(care, ["wat\t1\t6\t1\t" + "\t".join(things)])
        check("the room's word makes each pot plant in furniture wet", all(wet_soil_matches(world, by_id(i)) for i in things)
              and dry_soil_matches(world, by_id(palm)))
        if RHI:
            for ident in things:
                soil_photo(world, by_id(ident), f"wet-{ids.index(ident)}-{ident.split(':')[1]}")
        # A reconnection (a new welcome) with what the room kept while we were away
        care.call_method("OfflineShared")
        step(care, ["wat\t2\t5\t1\t" + zamia + "\t" + kaktus])
        check("a reconnection loads the room's word again", list(care.get_editor_property("WateredIds")) == [zamia, kaktus]
              and not care.get_editor_property("ForeignIds") and wet_soil_matches(world, by_id(kaktus)) and dry_soil_matches(world, by_id(yucca)))
        shared_ml = care.get_editor_property("WaterMl")
        LEVELS.editor_request_end_play()
        yield from until(lambda: not UWS.get_game_world(), time.monotonic() + 35, "PIE did not exit")
        world, pawn, pc, hand, care = yield from play()
        check("a restart offline keeps the room's last word and the can's water",
              source_values(care) == (shared_ml, [zamia, kaktus]))
        check("after the restart the right plants have wet soil", wet_soil_matches(world, by_id(kaktus)) and wet_soil_matches(world, plant)
              and all(dry_soil_matches(world, by_id(i)) for i in ids if i not in (zamia, kaktus))
              and all(leaves_show(world, row, False) for row in sills))
        if RHI:
            for ident in (kaktus, zamia):
                soil_photo(world, by_id(ident), f"shared-restart-{ids.index(ident)}-{ident.split(':')[1]}")
        # #2894: the can's stand: normal E at its home puts it back there (src/watering.js rack, `wateringCanRack`)
        can, grab = one(world, SPEC["can"]), one(world, "carry:" + SPEC["can"])
        if hand.get_editor_property("Held") < 0 or hand.get_editor_property("HeldActor") != can:
            yield from fixture_aim(grab.get_actor_location(), lambda hit: hit == grab)
            yield from press_until(lambda: hand.get_editor_property("HeldActor") == can, "E did not take the can")
        # (aimed at the home, not at another thing's carry box, which E would take instead)
        yield from fixture_aim(can_home, lambda hit: hand.call_method("AimsHome")
                               and not (hit and any(str(t).startswith("carry:") for t in hit.tags)))
        u.log(f"LUNDEN_2894_STAND hit={hand.get_editor_property('HitActor')} home={can_home}")
        yield from press_until(lambda: hand.get_editor_property("Held") < 0, "E did not put the can back")
        check("normal E at the stand puts the can back at its home", can.get_attach_parent_actor() != pc.player_camera_manager
              and (can.get_actor_location() - can_home).length() < 1 and care.get_editor_property("WaterMl") == shared_ml)
        if RHI:
            eye = can_home + u.Vector(60, -45, 40)
            photo(world, eye, u.MathLibrary.find_look_at_rotation(eye, can_home), "stand")
        report = {"engine": u.SystemLibrary.get_engine_version(), "checks": checked, "plant": expected[1][0], "waterMl": expected[0],
                  "sill": sill_pot, "shared": {"plants": ids, "afterRestart": [zamia, kaktus], "waterMl": shared_ml}}
        (OUT / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_WATERING_PIE_OK " + json.dumps(report))
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, UWS)
