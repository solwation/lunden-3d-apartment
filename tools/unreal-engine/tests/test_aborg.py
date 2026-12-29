"""#3412: walk at each entrance chair and table. Use -LundenAborgBefore for the pre-fix level."""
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

OUT = PROJECT / "Saved/Cafe3412"
UI = u.load_class(None, "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C")
SKY = u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C")
HAND = u.load_class(None, "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C")
REST = u.load_class(None, "/Game/Lunden/Player/BPC_LundenRest.BPC_LundenRest_C")
BEFORE = "-LundenAborgBefore" in u.SystemLibrary.get_command_line()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
if RHI:
    u.SystemLibrary.execute_console_command(world, "LevelEditor.ToggleImmersive")
    sky, = u.GameplayStatics.get_all_actors_of_class(world, SKY)
    sky.set_editor_properties({"UseClock": False, "Hour": 14.0, "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
u.AutomationScheduler.set_latent_command_timeout(540)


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

    def stand(x, y, target):
        pawn.set_actor_location(u.Vector(x, y, half + 3), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from settle(0.7)
        eye = pc.player_camera_manager.get_camera_location()
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, target))
        yield from settle(0.6)

    def picture(name):
        cam = pc.player_camera_manager
        eye = cam.get_camera_location()
        view = {"eyeCm": vector(eye), "forward": vector(u.MathLibrary.get_forward_vector(cam.get_camera_rotation())),
                "horizontalFov": cam.get_fov_angle()}
        result["views"][name] = view
        u.log("LUNDEN_ABORG_VIEW " + name + " " + str(view))
        if RHI:
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            expected = viewport_capture.request(game, path, pc)
            while not path.exists() or path.stat().st_size < 32:
                yield from frames()
            view["size"] = viewport_capture.verify(path, expected)

    def walk(name, x):
        yield from stand(x, -190, u.Vector(x, 0, 162))
        before = pawn.get_actor_location()
        u.SystemLibrary.execute_console_command(game, "Input.+key W 1", pc)
        try:
            end = u.GameplayStatics.get_time_seconds(game) + 1.8
            while (not BEFORE or pawn.get_actor_location().y < -36) and u.GameplayStatics.get_time_seconds(game) < end:
                yield from frames()
        finally:
            u.SystemLibrary.execute_console_command(game, "Input.-key W", pc)
        yield from settle(.2)
        after = pawn.get_actor_location()
        row = [vector(before), vector(after)]
        result.setdefault("walkCm", {}).setdefault(name, {})[x] = row
        u.log("LUNDEN_ABORG_WALK " + str([name, x, row]))

        if name in ("before", "off"):
            assert after.y > -36, row
        else:
            assert abs(after.y - (-85 if x == 385 else -73)) < 1.5, row

    def chair(name, x, index):
        hidden = name == "off"
        item = str(rest.get_editor_property("SpotItem")[index])
        assert item == f"furn_aborgchair_l0_x{x}_zm27", item
        aim = rest.get_editor_property("SpotAim")[index]
        assert vector(aim) == [x, -29, 45], vector(aim)
        yield from stand(x, -130, aim)
        row = result.setdefault("chairs", {}).setdefault(name, {})[x] = {
            "item": item, "index": index, "selected": first(rest.call_method("PickSpot"))}
        rest.call_method("SetTaken", (index, True))
        try:
            row["taken"] = first(rest.call_method("PickBlocked"))
        finally:
            rest.call_method("SetTaken", (index, False))
        assert row["selected"] == row["taken"] == (-1 if hidden else index), row
        yield from pie_input.press_counted(game, pc)
        yield from settle(1)
        assert rest.get_editor_property("Spot") == row["selected"]
        if not hidden:
            eye = pc.player_camera_manager.get_camera_location()
            row["eyeCm"] = vector(eye)
            row["yaw"] = round(pc.player_camera_manager.get_camera_rotation().yaw, 2)
            u.log("LUNDEN_ABORG_CHAIR " + str(row))
            if name == "on":
                yield from picture("chair-" + str(x))
            yield from pie_input.press_counted(game, pc)
            yield from settle(1)
            assert rest.get_editor_property("Spot") == -1
            row["stoodCm"] = vector(pawn.get_actor_location())
            assert (eye - u.Vector(x, -29, 117)).length() < 2, row

    def placement(name):
        hidden = name == "off"
        yield from stand(385, -140, u.Vector(385, -33, 71))
        get = hand.get_editor_property
        row = result.setdefault("table", {})[name] = {
            "shown": hand.call_method("TopShown", (1,)), "fixed": hand.call_method("TopShown", (21,))}
        assert row["shown"] != hidden and row["fixed"], row
        assert vector(get("TopMin")[1]) == [359, -59, 71]
        assert vector(get("TopMax")[1]) == [411, -7, 71]
        # The switch also returns carried items home. With an empty hand the
        # ray should still miss the hidden table's geometric target.
        if not hidden:
            remote = "furn_remote_l0_x398_z1072"
            i = [str(n) for n in get("ItemTags")].index(remote)
            box, = u.GameplayStatics.get_all_actors_with_tag(game, "carry:" + remote)
            thing = box.get_attach_parent_actor()
            hand.call_method("Take", (i, thing, box))
            yield from settle(.4)
            assert get("Held") == i
        hand.call_method("Look")
        hand.call_method("FindSpot" if hidden else "PlaceSpot")
        row.update(top=get("SpotTop"), distanceCm=round(get("SpotDistance"), 2))
        u.log("LUNDEN_ABORG_TABLE " + str(row))
        if hidden:
            assert row["top"] == -1, row
            # The fixed kitchen counter still accepts a ray from the aisle.
            yield from stand(420, 190, u.Vector(525, 190, 93))
            hand.call_method("Look")
            hand.call_method("FindSpot")
            row.update(counter=get("SpotTop"), counterPointCm=vector(get("Spot")))
            assert row["counter"] == 21 and row["counterPointCm"] == [525, 190, 93], row
            return
        assert row["top"] == 1 and get("PlaceValid"), row
        row["pointCm"] = vector(get("Spot"))
        assert row["pointCm"] == [385, -35, 71], row
        yield from pie_input.press_counted(game, pc)
        yield from settle(.6)
        row["remoteCm"] = vector(thing.get_actor_location())
        assert get("Held") == -1 and (thing.get_actor_location() - u.Vector(385, -35, 71)).length() < 2, row
        yield from picture("placed-" + name)

    try:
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
        hand, = pawn.get_components_by_class(HAND)
        yield from settle(1.5)
        menu = ui.get_editor_property("Menu")
        assert menu.get_editor_property("FurnitureReady") and not menu.get_editor_property("FurnitureOff")
        roots = [a for a in u.GameplayStatics.get_all_actors_with_tag(game, "zone:l1007-entre")
                 if str(a.tags[0]).startswith("furn_aborg")]
        result["roots"] = [str(a.tags[0]) for a in roots]
        assert len(set(result["roots"])) == len(roots)
        if not BEFORE:
            expected = {"furn_aborgchair_l0_x328_zm27", "furn_aborgchair_l0_x442_zm27", "furn_aborgtable_l0_x385_zm33"}
            assert set(result["roots"]) == expected, result["roots"]
        for name in (("before",) if BEFORE else ("on", "off", "restored")):
            if name in ("off", "restored"):
                menu.call_method("Open", (False,))
                menu.call_method("ShowSettings")
                menu.call_method("ToggleFurniture")
                menu.call_method("Close")
                assert menu.get_editor_property("FurnitureOff") == (name == "off")
            hidden = name == "off"
            result["menu"].append({"name": name, "off": menu.get_editor_property("FurnitureOff")})
            yield from stand(385, -235, u.Vector(385, -33, 55))
            assert all(a.get_editor_property("hidden") == hidden for a in roots)
            yield from picture(name)
            for x in (328, 385, 442):
                yield from walk(name, x)
            if not BEFORE:
                yield from chair(name, 328, 161)
                yield from chair(name, 442, 162)
                yield from placement(name)
        assert len(roots) == (0 if BEFORE else 3), result["roots"]
        u.log("LUNDEN_ABORG_OK")
    finally:
        path = OUT / ("before.json" if BEFORE else "result.json")
        path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated, editor)
