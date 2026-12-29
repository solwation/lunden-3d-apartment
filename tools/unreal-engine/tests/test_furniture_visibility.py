"""#3409: the pause menu, real streamed geometry, rest targets, collision and a saved PIE restart.

Run with -RenderOffScreen. The camera matches furniture-visibility.cjs.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
import pie_input
import save_isolation
import viewport_capture

OUT = PROJECT / "Saved/Furniture3409"
UI = u.load_class(None, "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C")
REST = u.load_class(None, "/Game/Lunden/Player/BPC_LundenRest.BPC_LundenRest_C")
SAVE = u.get_default_object(u.load_class(None, "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"))
ACTION = u.load_object(None, "/Game/Lunden/UI/Input/IA_LundenMenu.IA_LundenMenu")
SKY = u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C")
MANIFEST = json.loads((TOOLS / "furniture-visibility.json").read_text(encoding="utf-8"))
SOFA = "furn_sofa_l0_x410_z1126"
CHAIR = "furn_armchair_l0_x79_z839"
TABLE = "furn_coffeetable_l0_x364_z1056"
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
if RHI:
    u.SystemLibrary.execute_console_command(world, "LevelEditor.ToggleImmersive")
host = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.Actor, u.Vector(0, 0, -20000))
host.tags = [u.Name("test:furniture-keys")]
subobjects = u.get_engine_subsystem(u.SubobjectDataSubsystem)
_, failure = subobjects.add_new_subobject(u.AddNewSubobjectParams(
    parent_handle=subobjects.k2_gather_subobject_data_for_instance(host)[0], new_class=u.WidgetInteractionComponent))
if str(failure):
    raise RuntimeError(f"Could not add the WidgetInteractionComponent: {failure}")
if RHI:
    sky, = u.GameplayStatics.get_all_actors_of_class(world, SKY)
    sky.set_editor_properties({"UseClock": False, "Hour": 14.0, "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
u.AutomationScheduler.set_latent_command_timeout(540)


def state(a):
    return [bool(a.get_editor_property("hidden")), bool(a.get_actor_enable_collision())]


def disabled(a):
    hidden, collides = state(a)
    # The hob and oven update these seven actors every frame. Their meshes
    # are masked at the root component so the original counters stay live.
    if not hidden and a.tags and str(a.tags[0]) in (
            "furn_fridge_chicken__1", *(f"furn_life_fridge_2__{i}" for i in range(2, 13, 2))):
        hidden = a.root_component.get_editor_property("hidden_in_game")
    return hidden and not collides


def vector(v):
    return [round(n, 2) for n in (v.x, v.y, v.z)]


def first(value):
    return value[0] if isinstance(value, tuple) else value


@u.AutomationScheduler.add_latent_command
def run():
    OUT.mkdir(parents=True, exist_ok=True)
    isolated = save_isolation.isolate()
    deadline = time.monotonic() + 480
    result = {"views": {}, "menu": []}

    def frames(n=1):
        for _ in range(n):
            if time.monotonic() > deadline:
                raise RuntimeError("Furniture test timed out")
            yield

    def settle(seconds):
        end = u.GameplayStatics.get_time_seconds(game) + seconds
        while u.GameplayStatics.get_time_seconds(game) < end:
            yield from frames()

    def preference():
        return SAVE.call_method("GetSetting", ("furniture", "missing", game))[0]

    def click(name):
        p(name).get_editor_property("on_clicked").broadcast()

    def label():
        return str(p("ExtFurnitureLabel").get_content().get_text())

    def press(name):
        key = u.Key()
        key.import_text(name)
        assert key.export_text() == name
        pad.press_key(key, False)
        pad.release_key(key)
        yield from frames(5)

    def switch(shown, keys=None):
        ui.get_editor_property("InputSubsystem").inject_input_vector_for_action(ACTION, u.Vector(1, 0, 0), [], [])
        yield from frames(5)
        assert u.GameplayStatics.is_game_paused(game)
        assert not p("FurnitureCameraCut")
        click("BtnSettings")
        yield from frames(3)
        button = p("ExtFurniture")
        assert button.get_visibility() == u.SlateVisibility.VISIBLE
        assert button.get_editor_property("is_focusable")
        before = label()
        if keys:
            pad.set_focus(p("ExtStats"))
            yield from frames(4)
            yield from press(keys[0])
            assert button.has_any_user_focus(), keys
            button.set_keyboard_focus()
            yield from frames(3)
            yield from press(keys[1])
        else:
            click("ExtFurniture")
        yield from frames(3)
        after = label()
        result["menu"].append([before, after, preference()])
        u.log("LUNDEN_FURNITURE_TOGGLE " + str(result["menu"][-1]))
        assert p("FurnitureOff") != shown and before != after
        assert p("FurnitureCameraCut")
        assert after.endswith("PÅ" if shown else "AV")
        assert preference() == ("true" if shown else "false")
        if not keys and RHI:
            path = OUT / "menu.png"
            path.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(game, f'shot showui filename="{path.as_posix()}" -nosuffix', pc)
            while not path.exists() or path.stat().st_size < 1000:
                yield from frames()
        click("BtnBack")
        click("BtnPlay")
        assert not p("FurnitureCameraCut")
        yield from frames(3)
        assert not u.GameplayStatics.is_game_paused(game)

    def stand(x, y, target):
        pawn.set_actor_location(u.Vector(x, y, half + 3), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from settle(0.7)
        eye = pc.player_camera_manager.get_camera_location()
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, target))
        yield from settle(0.6)

    def picture(name):
        yield from stand(410, 850, u.Vector(410, 1130, 65))
        cam = pc.player_camera_manager
        eye = cam.get_camera_location()
        view = {"eyeCm": vector(eye), "forward": vector(u.MathLibrary.get_forward_vector(cam.get_camera_rotation())),
                "horizontalFov": cam.get_fov_angle()}
        result["views"][name] = view
        u.log("LUNDEN_FURNITURE_VIEW " + name + " " + str(view))
        if RHI:
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            expected = viewport_capture.request(game, path, pc)
            while not path.exists() or path.stat().st_size < 32:
                yield from frames()
            view["size"] = viewport_capture.verify(path, expected)

    def chair(hidden):
        # The web entry used by test_rest_pieces.py. A geometric seat target persists
        # independently of the furniture meshes unless PickSpot also honours the switch.
        aim = rest.get_editor_property("SpotAim")[index]
        yield from stand(197.91, 865.99, aim)
        selected = first(rest.call_method("PickSpot"))
        result["hiddenSeat" if hidden else "restoredSeat"] = selected
        assert selected == (-1 if hidden else index), (hidden, selected, index)
        rest.call_method("SetTaken", (index, True))
        try:
            blocked = first(rest.call_method("PickBlocked"))
            result["hiddenBlocked" if hidden else "restoredBlocked"] = blocked
            assert blocked == selected, (hidden, blocked, selected)
        finally:
            rest.call_method("SetTaken", (index, False))
        yield from pie_input.press_counted(game, pc)
        yield from settle(0.9)
        assert rest.get_editor_property("Spot") == (-1 if hidden else index)
        if not hidden:
            yield from pie_input.press_counted(game, pc)
            yield from settle(1)
            assert rest.get_editor_property("Spot") == -1

    def height(name):
        # Visibility rays ignore furniture so a player can aim at the seat.
        # Drop the actual capsule from above and measure where its feet stop.
        box = next(b for b in MANIFEST["boxes"] if b["root"] == SOFA and b["half"][2] < 40)
        center = u.MathLibrary.transform_location(actors[SOFA].get_actor_transform(), u.Vector(*box["center"]))
        pawn.set_actor_location(u.Vector(center.x, center.y, half + 94), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from settle(1.2)
        assert pawn.character_movement.is_moving_on_ground()
        top = round(pawn.get_actor_location().z - half, 2)
        result.setdefault("surfaceCm", {})[name] = top
        u.log("LUNDEN_FURNITURE_SURFACE " + name + " " + str(top))
        return top

    def walk(name):
        yield from stand(410, 850, u.Vector(410, 1150, 162))
        before = pawn.get_actor_location()
        # Follow the same path with the pawn collision profile. Capture the
        # first blocker as well as the actual input result for diagnosis.
        contacts = result.setdefault("contacts", {})[name] = {}
        for x in (350, 385, 410):
            start = u.Vector(x, before.y, before.z)
            hit = u.SystemLibrary.capsule_trace_single_by_profile(
                game, start, start + u.Vector(0, 340, 0), pawn.capsule_component.get_scaled_capsule_radius(),
                half, "Pawn", False, [pawn], u.DrawDebugTrace.NONE, True)
            if isinstance(hit, tuple):
                hit = hit[-1] if hit[0] else None
            if hit:
                _, _, _, _, _, impact, _, _, _, root, component, *_ = hit.to_tuple()
                contacts[x] = [vector(impact), root.get_name(), [str(t) for t in root.tags], component.get_name()]
        u.log("LUNDEN_FURNITURE_CONTACT " + str(result["contacts"]))
        u.SystemLibrary.execute_console_command(game, "Input.+key W 1", pc)
        try:
            deadline = u.GameplayStatics.get_time_seconds(game) + 4
            while pawn.get_actor_location().y < 1145 and u.GameplayStatics.get_time_seconds(game) < deadline:
                yield from frames()
            u.log("LUNDEN_FURNITURE_SPEED " + str([name, vector(pawn.get_velocity()), pawn.character_movement.max_walk_speed]))
        finally:
            u.SystemLibrary.execute_console_command(game, "Input.-key W", pc)
        yield from settle(0.2)
        after = pawn.get_actor_location()
        result.setdefault("walkCm", {})[name] = [vector(before), vector(after)]
        u.log("LUNDEN_FURNITURE_WALK " + str(result["walkCm"]))
        assert abs(after.z - before.z) < 10, result["walkCm"]

    try:
        for restart in (False, True):
            levels.editor_request_begin_play()
            while True:
                game = editor.get_game_world()
                pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
                if pawn and pawn.get_controller():
                    break
                yield from frames()
            pc = pawn.get_controller()
            half = pawn.capsule_component.get_scaled_capsule_half_height()
            ui, = pc.get_components_by_class(UI)
            rest, = pawn.get_components_by_class(REST)
            yield from settle(1.2)
            menu = ui.get_editor_property("Menu")
            p = menu.get_editor_property
            index = list(rest.get_editor_property("SpotItem")).index(CHAIR)
            actors = {str(a.tags[0]): a for z in ("l1007", "l1007-uteplats", "l1007-entre")
                      for a in u.GameplayStatics.get_all_actors_with_tag(game, "zone:" + z)}
            assert p("FurnitureReady")
            assert p("FurnitureOff") == restart, "Wrong startup preference"
            helper, = u.GameplayStatics.get_all_actors_with_tag(game, "test:furniture-keys")
            pad = helper.get_component_by_class(u.WidgetInteractionComponent)
            pad.activate(True)
            pad.set_editor_property("enable_hit_testing", False)
            pad.set_editor_property("interaction_source", u.WidgetInteractionSource.CUSTOM)
            missing = sorted(set(MANIFEST["roots"]) - actors.keys())
            result["missing"] = missing
            assert not missing, missing
            u.log("LUNDEN_FURNITURE_MISSING " + str(missing))
            for part in MANIFEST["parts"]:
                actors[part], = u.GameplayStatics.get_all_actors_with_tag(game, part)
            cafe = [key for key in MANIFEST["roots"] if key.startswith("furn_aborg")]
            assert len(cafe) == 3
            tracked = [CHAIR, SOFA, TABLE, *cafe, *MANIFEST["parts"],
                       *(tag for tag in MANIFEST["roots"] if tag.startswith("mesh_cabinet-stock-"))]
            assert all(actors[b["root"]].actor_has_tag("lunden:furniture-box-" + str(i))
                       for i, b in enumerate(MANIFEST["boxes"]))
            if restart:
                assert preference() == "false" and state(actors[SOFA]) == [True, False]
                result["cafeRestart"] = {key: state(actors[key]) for key in cafe}
                assert all(disabled(actors[key]) for key in cafe)
                hub = p("FurnitureHub")
                # Exercise the same invalidation event used on unloading a level.
                # FurnitureHub is a read-only reference on the live widget.
                menu.call_method("ForgetFurniture")
                assert not p("FurnitureReady") and not p("FurnitureOff") and preference() == "false"
                yield from settle(0.7)
                assert p("FurnitureReady") and p("FurnitureOff") and p("FurnitureHub") == hub
                assert state(actors[SOFA]) == [True, False]
                assert all(disabled(actors[key]) for key in cafe)
                # This is the dispatch made on an accepted /möblera unlock.
                hub.call_method("AcceptEdit", ("unlocked",))
                yield from settle(0.7)
                result["editRestored"] = not p("FurnitureOff") and preference() == "true"
                assert result["editRestored"] and state(actors[SOFA]) == baseline[SOFA]
                result["cafeAfterEdit"] = {key: state(actors[key]) for key in cafe}
                assert all(state(actors[key]) == baseline[key] for key in cafe)
                yield from picture("unreal-restart-edit")
                # The Christmas tree and chair occupy nearly the same spot.
                # A surviving or duplicated blocker after reload would spoil the summer layout.
                season, = pc.get_components_by_class(u.load_class(
                    None, "/Game/Lunden/Seasons/BPC_LundenSeasons.BPC_LundenSeasons_C"))
                tree = actors["furn_xmastree_l0_x82_z846"]
                tree_box, = tree.get_components_by_class(u.BoxComponent)
                result["tree"] = {}
                for month in (6, 12):
                    season.call_method("ApplySeasonAt", (2026, month, 20, 14))
                    enabled = tree_box.get_collision_enabled() != u.CollisionEnabled.NO_COLLISION
                    result["tree"][month] = [*state(tree), enabled]
                    assert result["tree"][month] == [month == 6, month == 12, month == 12], result["tree"]
            else:
                baseline = {k: state(actors[k]) for k in tracked}
                result["original"] = baseline
                doors = {k.split("__")[0] for k in MANIFEST["parts"]}
                doors.update(("int_kylskapet_l0_x375_z513", "int_toalettlocket_l0_x53_z633", "int_toalettlocket_l1_x108_z728"))
                fixed = {k: state(actors[k]) for k in doors}
                result["fixed"] = fixed
                yield from picture("unreal-on")
                yield from height("on")
                yield from walk("on")
                yield from stand(410, 850, u.Vector(410, 1130, 65))
                yield from switch(False)
                result["changed"] = [len(p("FurnitureHidden")), len(p("FurnitureDisabled"))]
                assert all(state(actors[k]) == [True, False] for k in tracked)
                assert {k: state(actors[k]) for k in doors} == fixed
                yield from picture("unreal-off-still")
                # Inspect the same floor after turning back. Temporal history
                # can briefly retain the rug's stripes in a stationary view.
                pc.set_control_rotation(u.Rotator(yaw=-90, pitch=0, roll=0))
                yield from settle(1.0)
                yield from picture("unreal-off")
                yield from height("off")
                yield from chair(True)
                yield from walk("off")
                # A controller can restore visibility or collision on its next tick.
                # Check the whole tree again after walking, including invisible picks.
                affected = {actors[k] for k in [*MANIFEST["roots"], *MANIFEST["parts"]]}
                affected.update(child for root in tuple(affected) for child in root.get_attached_actors(True, True))
                result["affectedActors"] = len(affected)
                result["stillActive"] = {a.get_name(): [str(a.tags[0]) if a.tags else "", *state(a)]
                                         for a in affected if not disabled(a)}
                u.log("LUNDEN_FURNITURE_RECHECK " + str(len(affected)) + " " + str(result["stillActive"]))
                yield from stand(410, 850, u.Vector(410, 1130, 65))
                yield from switch(True, ("Down", "Enter"))
                assert {k: state(actors[k]) for k in tracked} == baseline
                assert not p("FurnitureHidden") and not p("FurnitureDisabled")
                yield from picture("unreal-restored")
                yield from height("restored")
                yield from walk("restored")
                yield from chair(False)
                # Exercise a separate owner masking a visible, collidable root beforehand.
                keep = actors[SOFA]
                keep.set_actor_hidden_in_game(True)
                keep.set_actor_enable_collision(False)
                yield from switch(False, ("Gamepad_DPad_Down", "Gamepad_FaceButton_Bottom"))
                assert keep not in p("FurnitureHidden") and keep not in p("FurnitureDisabled")
            levels.editor_request_end_play()
            while editor.get_game_world():
                yield from frames()
        surface = result["surfaceCm"]
        assert surface["off"] < surface["on"] - 15 and abs(surface["restored"] - surface["on"]) < 1, surface
        walked = result["walkCm"]
        assert walked["off"][1][1] > 1142, walked
        # The table must be the first obstruction in all three lanes.
        # Sweeping farther also catches seasonal decorations behind it.
        for mode, lanes in result["contacts"].items():
            if mode == "off":
                assert all(not {"santa:part", "new-year:part"}.intersection(tags)
                           for _, _, tags, _ in lanes.values()), lanes
            else:
                assert len(lanes) == 3 and all(TABLE in tags for _, _, tags, _ in lanes.values()), lanes
        assert all(900 < walked[k][1][1] < 1026 for k in ("on", "restored")), walked
        assert not result["stillActive"], result["stillActive"]
        u.log("LUNDEN_FURNITURE_VISIBILITY_OK")
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated, editor)
