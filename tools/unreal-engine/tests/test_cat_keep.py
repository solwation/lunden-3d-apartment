"""#2344: the indoor cat after a restart (src/keep.js `cat`, cat_keep.py), in Play In Editor on L_Lunden.

Session 1, from an empty save: a real door of L1007 opens and a cat turns up (pinned: the chair scene of
indoor-cats-scenes.json). Session 2 (only the save file carries it): the same model, name, place, heading and door, sitting;
it is photographed. It is petted, taken up and put down on the floor outdoors-style (`Outside`), so it stays. Session 3: it is
still there and still stays. It then walks off. Session 4: no cat. A kitten is found and kept the same way (session 5), and
ResetHome forgets it (session 6).

Run: copy to unreal/Lunden/Content/Python/ (untracked) and run-tests.ps1 -Filter Editor.Python.Lunden.test_cat_keep
(-WithRhi adds pictures). Writes Saved/CatKeep2344; logs LUNDEN_CAT_KEEP_TEST_OK.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

OUT = PROJECT / "Saved/CatKeep2344"
OUT.mkdir(parents=True, exist_ok=True)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
LIBRARY = u.get_default_object(u.load_class(None, "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"))
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(900)


def xyz(p):
    return [round(p.x, 1), round(p.y, 1), round(p.z, 1)]


@u.AutomationScheduler.add_latent_command
def cat_keep():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["indoorCats"]
    scene = next(s for s in json.loads((TESTS / "indoor-cats-scenes.json").read_text(encoding="utf-8"))["scenes"] if s["file"] == "chair-sit")
    door = next(d for d in spec["doors"] if d["id"] == scene["door"])
    world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
    if not world:
        raise RuntimeError("Compose L_Lunden first")
    sky, = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, SKY))
    sky.set_editor_properties({"UseClock": False, "Hour": float(scene["hour"]), "Month": 7, "Day": 15, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0, "WeatherOvercast": 0.0})
    saved_slot = save_isolation.isolate()
    until = time.monotonic() + 800
    result, state = {}, {}

    def wait():
        if time.monotonic() > until:
            raise RuntimeError("Timed out in the cat keep test")
        yield

    def frames(seconds):
        end = u.GameplayStatics.get_time_seconds(state["game"]) + seconds
        while u.GameplayStatics.get_time_seconds(state["game"]) < end:
            yield from wait()

    def session():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and u.GameplayStatics.get_all_actors_with_tag(game, "indoor-cat"):
                break
            yield from wait()
        cat, = u.GameplayStatics.get_all_actors_with_tag(game, "indoor-cat")
        state.update(game=game, pawn=pawn, cat=cat, control=pawn.get_controller())
        while not cat.get_editor_property("KeepLoaded"):
            yield from wait()
        yield from frames(0.5)

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()

    def get(name):
        return state["cat"].get_editor_property(name)

    def figure():
        return get("FigureActors")[get("Figure")]

    def disk():
        values = LIBRARY.call_method("LoadSave", (editor.get_game_world() or editor.get_editor_world(),)).get_editor_property("KitchenValues")
        return {str(k): round(float(v), 1) for k, v in values.items() if str(k).startswith("l1007.cat.")}

    def look(label):
        row = {"visible": bool(get("Visible")), "disk": disk(), "restores": get("Restores")}
        if row["visible"]:
            actor = figure()
            row.update(figure=get("Figure"), name=str(get("CatName")), door=str(get("CatDoor")), at=xyz(actor.get_actor_location()),
                       yaw=round(actor.get_actor_rotation().yaw, 1), shown=not actor.get_editor_property("hidden"), on=get("On"), outdoor=bool(get("Outdoor")),
                       kitten=bool(get("IsKitten")), clip=get("Clip"), model=spec["cats"][get("Figure")]["name"])
        result[label] = row
        return row

    def stand(at, look_at):
        pawn, control = state["pawn"], state["control"]
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(at.x, at.y, at.z + half + 5), False, True)
        pawn.character_movement.stop_movement_immediately()
        camera = control.player_camera_manager
        control.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), look_at))

    def at_door(cm=90):
        c, n = door["centreCm"], door["normal"]
        sign = 1 if scene["side"] == 0 else -1
        return u.Vector(c[0] + n[0] * cm * sign, c[1] + n[1] * cm * sign, c[2])

    def find(kitten, set_index, spot):
        leaf, = u.GameplayStatics.get_all_actors_with_tag(state["game"], "interact:" + scene["door"])
        leaf.call_method("CloseDoor")
        yield from frames(0.3)
        stand(at_door(), u.Vector(*door["centreCm"]))
        yield from frames(0.3)
        state["cat"].set_editor_properties({"ForceRoll": 0.0, "ForceSet": set_index, "ForceSpot": spot,
                                            "ForceFigure": scene["figure"], "ForceKitten": kitten, "ForceMiele": False,
                                            "KittenChance": 0.0, "PlayWait": 99.0})
        leaf.call_method("OpenDoor")
        yield from frames(0.4)
        state["cat"].set_editor_property("TailWait", 99.0)

    def picture(name):
        if not RHI or not get("Visible"):
            return
        target = figure().get_actor_location()
        control = state["control"]
        camera = control.player_camera_manager
        control.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), target))
        yield from frames(0.6)
        path = OUT / (name + ".png")
        path.unlink(missing_ok=True)
        expected = viewport_capture.request(state["game"], path, control)
        while not path.is_file() or path.stat().st_size < 32:
            yield from wait()
        viewport_capture.verify(path, expected)

    def same(a, b, what):
        for key in ("figure", "name", "door", "on", "outdoor", "kitten", "model"):
            assert a[key] == b[key], (what, key, a, b)
        assert max(abs(x - y) for x, y in zip(a["at"], b["at"])) < 1.0 and abs(a["yaw"] - b["yaw"]) < 1.0, (what, a, b)

    try:
        yield from session()
        fresh = look("fresh")
        assert not fresh["visible"] and not fresh["disk"], fresh
        yield from find(False, scene["set"], scene["spot"])
        yield from frames(1.5)
        found = look("found")
        assert found["visible"] and found["disk"].get("l1007.cat.have") == 1.0, found
        here = at_door(cm=30)
        stand(here, figure().get_actor_location())
        yield from picture("found")
        yield from stop()

        yield from session()
        back = look("restart")
        assert back["visible"] and back["shown"] and back["restores"] == 1 and back["clip"] == 2, back  # 2: Wash, sitting
        same(found, back, "restart")
        stand(here, figure().get_actor_location())
        yield from picture("restart")
        # petted, taken up: in the arms it is not kept; put down to stay, it is
        state["cat"].call_method("Pet")
        yield from frames(0.3)
        state["cat"].call_method("PickUp")
        yield from frames(1.6)
        carried = look("carried")
        assert get("Carried") and carried["disk"].get("l1007.cat.have") == 0.0, carried
        spot = found["at"]
        state["cat"].call_method("PutDown", (u.Vector(spot[0], spot[1], spot[2]), True, True))
        yield from frames(float(get("LingerSeconds")) + 1.5)
        down = look("putDown")
        assert down["visible"] and down["outdoor"] and down["disk"]["l1007.cat.have"] == 1.0 and down["disk"]["l1007.cat.out"] == 1.0, down
        yield from stop()

        yield from session()
        again = look("putDownRestart")
        assert again["visible"], again
        same(down, again, "put down")
        state["cat"].call_method("StartLeave")
        yield from frames(2.5)  # past the next look (and, on the spot, maybe already gone)
        leaving = look("leaving")
        assert (get("Leaving") or not get("Visible")) and leaving["disk"].get("l1007.cat.have") == 0.0, leaving
        yield from stop()

        yield from session()
        gone = look("afterLeaving")
        assert not gone["visible"] and gone["restores"] == 0, gone
        yield from find(True, 0, 0)
        yield from frames(1.5)
        kitten = look("kitten")
        assert kitten["visible"] and kitten["kitten"], kitten
        yield from stop()

        yield from session()
        kept = look("kittenRestart")
        assert kept["visible"], kept
        same(kitten, kept, "kitten")
        stand(at_door(cm=30), figure().get_actor_location())
        yield from picture("kitten-restart")
        yield from stop()

        assert LIBRARY.call_method("ResetHome", (editor.get_editor_world(),)) and not disk()
        yield from session()
        yield from frames(1.5)
        reset = look("afterReset")
        assert not reset["visible"] and not reset["disk"], reset
        u.log("LUNDEN_CAT_KEEP_TEST_OK " + json.dumps(result["restart"]))
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
