"""Run the scoped household regression through the Windows production map and components."""
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

UWS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
HOB = "/Game/Lunden/Kitchen/BP_LundenHob.BP_LundenHob_C"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
ROOM = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom.BPC_LundenSharedRoom_C"
SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"


def need(condition, label):
    if not condition:
        raise RuntimeError(label)


def until(get, deadline, label):
    while time.monotonic() < deadline:
        result = get()
        if result:
            return result
        yield
    raise RuntimeError(label)


u.AutomationScheduler.set_latent_command_timeout(180)


@u.AutomationScheduler.add_latent_command
def run():
    need(u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"), "Compose L_Lunden first")
    library = u.get_default_object(u.load_class(None, SAVE))
    hob_cls, hand_cls, room_cls = (u.load_class(None, path) for path in (HOB, HAND, ROOM))
    isolation = save_isolation.isolate()
    checked = []
    try:
        LEVELS.editor_request_begin_play()
        deadline = time.monotonic() + 100
        world = yield from until(UWS.get_game_world, deadline, "No PIE world")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), deadline, "No production pawn")
        hob = yield from until(lambda: u.GameplayStatics.get_actor_of_class(world, hob_cls), deadline, "No kitchen actor")
        hand = pawn.get_component_by_class(hand_cls)
        room = pawn.get_component_by_class(room_cls)
        need(hand and room, "Missing production components")
        yield from until(lambda: hob.get_editor_property("HobLoaded") and hand.get_editor_property("HomeReady")
                         and hand.get_editor_property("StoresReady"), deadline, "Kitchen or hand did not load")
        pc = pawn.get_controller()
        capture = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
        height = pawn.capsule_component.get_scaled_capsule_half_height()

        def pause(seconds):
            settled = time.monotonic() + seconds
            yield from until(lambda: time.monotonic() >= settled, deadline, "Camera did not settle")

        def use(box, target=None):
            if target is None:
                target = box.get_actor_location()
            pawn.set_actor_location(u.Vector(400, target.y, 3.4 + height), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from pause(0.35)
            eye = pc.player_camera_manager.get_camera_location()
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, target))
            yield from pause(0.25)
            hand.call_method("Look")
            hit = hand.get_editor_property("HitActor")
            need(hit == box, f"Input ray hit {hit} instead of {box}; eye={eye}, target={target}")
            pc.call_method("UseDoor")

        def profile():
            saved = u.GameplayStatics.load_game_from_slot(library.call_method("SlotName", (world,)), 0)
            need(saved, "The profile slot was not written")
            return saved

        def check(label, condition):
            need(condition, label)
            checked.append(label)

        def run_household_action():
            need(room.call_method("RunLine", ("clean",)), "Production action failed")

        pan = hob.get_editor_property("Pan")
        pan_box = hob.get_editor_property("PanBox")
        smear = hob.get_editor_property("Smear")
        pan_meshes = [part for part in pan.get_attached_actors()
                      if isinstance(part, u.StaticMeshActor) and part not in (pan_box, smear)]
        need(pan_meshes, "Expected visible meshes on the production map")
        pan_tag = str(hob.get_editor_property("PanTag"))
        pan_index = [str(t) for t in hand.get_editor_property("ItemTags")].index(pan_tag)
        pan_slot = hand.get_editor_property("ItemHomeSlots")[pan_index]
        pan_drawer = hob.get_editor_property("Drawer")
        pan_home = pan.get_actor_location()
        drawer_home = pan_drawer.get_actor_location()
        pan_away = hob.get_editor_property("PanOnHobLocation")
        pan_turn = hob.get_editor_property("PanOnHobRotation")
        hand.call_method("Unsettle", (pan_index,))
        pan.detach_from_actor(u.DetachmentRule.KEEP_WORLD, u.DetachmentRule.KEEP_WORLD, u.DetachmentRule.KEEP_WORLD)
        pan.set_actor_location_and_rotation(pan_away, pan_turn, False, True)
        hand.call_method("RememberHome", (True, pan_index, pan, False))
        pan_key = "L_Lunden:" + pan_tag
        need(pan_key in dict(profile().get_editor_property("HomeTransforms")), "Expected a saved placement")

        run_household_action()
        check("already-clean placement is preserved", (pan.get_actor_location() - pan_away).length() < 1)
        hob.set_editor_property("EggState", 1)
        hob.set_editor_property("Dirty", True)
        run_household_action()
        check("food and its placement are preserved", not hob.get_editor_property("Dirty")
              and hob.get_editor_property("EggState") == 1 and (pan.get_actor_location() - pan_away).length() < 1)
        hob.set_editor_property("EggState", 0)
        hob.set_editor_property("Dirty", True)
        run_household_action()

        def at_home():
            expected = pan_home + (pan_drawer.get_actor_location() - drawer_home)
            return (pan.get_attach_parent_actor() == pan_drawer and (pan.get_actor_location() - expected).length() < 1
                    and hand.get_editor_property("ItemPlaces")[pan_index] == pan_slot and pan_box.get_actor_enable_collision()
                    and all(not part.get_editor_property("hidden") for part in pan_meshes)
                    and smear.get_editor_property("hidden") and not hob.get_editor_property("Dirty"))

        check("empty item returns to its normal slot and follows the drawer", at_home())
        check("old placement is removed from the save", pan_key not in dict(profile().get_editor_property("HomeTransforms")))
        fronts = u.GameplayStatics.get_all_actors_with_tag(world, hob.get_editor_property("DrawerUseTag"))
        need(len(fronts) == 1, "Expected the drawer front on the production map")
        front = fronts[0]
        yield from use(front)
        yield from until(lambda: (pan_drawer.get_actor_location() - drawer_home).length() > 5,
                         min(time.monotonic() + 5, deadline), "Drawer did not slide open")
        yield from pause(0.8)
        check("normal input opens the drawer and its contents follow", pan_drawer.get_editor_property("TargetOpen") and at_home())
        yield from use(pan_box, pan.get_actor_location() + u.Vector(0, 0, 2))
        check("normal input picks up the item", hand.get_editor_property("Held") == pan_index)
        need(pan_index in hand.get_editor_property("SlotItems") and profile().get_editor_property("InventorySlots"),
             "Expected the held item in the inventory and save")
        hob.set_editor_property("Dirty", True)
        run_household_action()
        check("a held item returns and frees the hand and inventory", at_home() and hand.get_editor_property("Held") == -1
              and pan_index not in hand.get_editor_property("SlotItems") and not profile().get_editor_property("HandItems")
              and not profile().get_editor_property("InventorySlots"))
        yield from use(front)
        yield from until(lambda: (pan_drawer.get_actor_location() - drawer_home).length() < 1,
                         min(time.monotonic() + 5, deadline), "Drawer did not slide shut")
        check("normal input closes the drawer and its contents follow", not pan_drawer.get_editor_property("TargetOpen") and at_home())
        if capture:
            skies = u.GameplayStatics.get_all_actors_with_tag(world, "lunden:sky")
            need(len(skies) == 1, "Expected the production game's lighting")
            sky = skies[0]
            for name, value in (("UseClock", False), ("TimeScale", 0.0), ("Month", 6), ("Day", 20), ("Hour", 13.0)):
                sky.set_editor_property(name, value, u.PropertyAccessChangeNotifyMode.NEVER)
            sky.call_method("UpdateSky")
            pawn.set_actor_location(u.Vector(400, pan_away.y, 3.4 + height), False, True)
            pawn.character_movement.stop_movement_immediately()
            pc.set_control_rotation(u.Rotator(pitch=-22, yaw=0, roll=0))
            yield from pause(0.8)
            target = PROJECT / "Saved" / "HouseholdWindows" / "windows-kitchen.png"
            target.parent.mkdir(exist_ok=True)
            target.unlink(missing_ok=True)
            size = viewport_capture.request(world, target, pc)
            yield from until(target.is_file, deadline, "No result image")
            viewport_capture.verify(target, size)
        u.log("LUNDEN_HOUSEHOLD_WINDOWS_TEST_OK checks=" + str(len(checked)) + " " + "; ".join(checked))
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, UWS)
