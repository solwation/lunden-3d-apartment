"""#2840: doors, windows, cupboards, switches and lamps as the player left them, in Play In Editor on L_Lunden (home_keep.py).

Session 1, from an empty save: an inner door, a kitchen window, a cupboard, the fridge with one of its drawers and the fuse box's
cabinet are opened, the kitchen's light is switched on and the living room's floor lamp is put out by hand at dusk.
#3381: the living room's and a bedroom's TV and the cooker hood are switched on too.
Session 2 (the restart; only the file carries state): all of it stands as it was left, at once and without a change event;
the window is shut. Session 3: a second player finds the start state and opens another cupboard. Session 4: the first player
again: the window shut, the rest open. Then ResetHome (#2625), session 5: the start state.

Run: copy this file to unreal/Lunden/Content/Python/ (untracked) and run-tests.ps1 -Filter Editor.Python.Lunden.test_home_keep
(-WithRhi adds pictures). Writes Saved/HomeKeep2840; logs LUNDEN_HOME_KEEP_TEST_OK.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

OUT = PROJECT / "Saved/HomeKeep2840"
OUT.mkdir(parents=True, exist_ok=True)
M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
FRIDGE = next(s for s in M["interaction"]["storage"] if s["name"] == "kylskåpet" and s.get("blockedBy"))
CABINET = M["interaction"]["power"]["cabinet"]
DOOR, WINDOW, CUPBOARD = "door_l0_x85_z305", "window_l0_x385_z7", "int_skapet_l0_x495_z78"
DRAWER, SWITCH = FRIDGE["blockedBy"][0], "light_fixture_l0_x216_z165"
LAMP = "furn_floorlamp_l0_x39_z882"
ROOM_LAMPS = next(s["lamps"] for s in M["interaction"]["switches"] if s["id"] == SWITCH)
THINGS = [DOOR, WINDOW, CUPBOARD, FRIDGE["id"], DRAWER, CABINET, SWITCH]
OTHER = next(s["id"] for s in M["interaction"]["storage"] if s["id"] not in THINGS and not s.get("blockedBy") and s["mode"] == "hinge")
TVS = ("tv:lounge", "tv:bedroom1")
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
LIBRARY = u.get_default_object(u.load_class(None, "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"))
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("Compose L_Lunden first")
world.get_world_settings().set_editor_property(
    "default_game_mode", u.load_class(None, "/Game/Lunden/Player/BP_LundenGameMode.BP_LundenGameMode_C"))
sky, = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"))
for name, value in {"UseClock": False, "Hour": 22, "TimeScale": 0}.items():
    sky.set_editor_property(name, value)
eye = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
eye.tags = [u.Name("test:home-keep-capture")]
eye.capture_component2d.set_editor_property("capture_every_frame", False)
eye.capture_component2d.set_editor_property("capture_on_movement", False)
u.AutomationScheduler.set_latent_command_timeout(540)
saved_slot = save_isolation.isolate()


def call(name, *args):
    return LIBRARY.call_method(name, (*args, editor.get_game_world() or editor.get_editor_world()))


@u.AutomationScheduler.add_latent_command
def run():
    result, state = {}, {}
    deadline = time.monotonic() + 500

    def tick():
        if time.monotonic() > deadline:
            raise RuntimeError("The home keep test timed out")
        yield

    def one(tag):
        actor, = u.GameplayStatics.get_all_actors_with_tag(state["game"], tag)
        return actor

    def thing(i):
        return one("interact:" + i)

    def seconds(t):
        end = u.GameplayStatics.get_time_seconds(state["game"]) + t
        while u.GameplayStatics.get_time_seconds(state["game"]) < end:
            yield from tick()

    def session():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and u.GameplayStatics.get_all_actors_with_tag(game, "home-keep"):
                break
            yield from tick()
        state.update(game=game, pawn=pawn, keep=u.GameplayStatics.get_all_actors_with_tag(game, "home-keep")[0])
        while not (state["keep"].get_editor_property("HomeLoaded")
                   and all(u.GameplayStatics.get_all_actors_with_tag(game, t) for t in TVS)
                   and all(one(t).get_editor_property("HomeLoaded") for t in TVS)
                   and u.GameplayStatics.get_all_actors_with_tag(game, "lunden:oven")
                   and oven().get_editor_property("OvenLoaded")):
            yield from tick()

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from tick()

    def at_end(i, opened):
        """Open as wanted and standing at that end, not on the way there."""
        a = thing(i)
        if a.get_editor_property("TargetOpen") != opened:
            return False
        if a.get_editor_property("Kind") != 0:
            return True
        which = "Open" if opened else "Closed"
        root = a.root_component
        turn = u.MathLibrary.normalized_delta_rotator(root.get_editor_property("relative_rotation"), a.get_editor_property(which + "Rotation"))
        return ((root.get_editor_property("relative_location") - a.get_editor_property(which + "Location")).length() < .2
                and max(abs(turn.pitch), abs(turn.yaw), abs(turn.roll)) < .2)

    def lamps(ids):
        return [bool(one("lamp:" + i).get_editor_property("IsOn")) for i in ids]

    def oven():
        return one("lunden:oven")

    def power():
        """#3381: (the TVs on, the hood on with its LED shown)."""
        hood = oven().get_editor_property("HoodOn")
        assert oven().get_editor_property("HoodLed").get_editor_property("hidden") != hood
        return [bool(one(t).get_editor_property("Powered")) for t in TVS], bool(hood)

    def look(label):
        row = {"atEnd": {i: at_end(i, thing(i).get_editor_property("TargetOpen")) for i in THINGS + [OTHER]},
               "open": [i for i in THINGS + [OTHER] if thing(i).get_editor_property("TargetOpen")],
               "changes": sum(thing(i).get_editor_property("ChangeCount") for i in THINGS + [OTHER]),
               "roomLamps": lamps(ROOM_LAMPS), "floorLamp": lamps([LAMP])[0], "saves": state["keep"].get_editor_property("Saves")}
        result[label] = row
        return row

    def picture(name):
        if not RHI:
            return
        game, pawn, camera = state["game"], state["pawn"], one("test:home-keep-capture")
        target = u.RenderingLibrary.create_render_target2d(game, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8)
        target.set_editor_property("target_gamma", 2.2)
        comp = camera.capture_component2d
        for field, v in {"hidden_actors": [pawn, *pawn.get_attached_actors(True, True)], "texture_target": target,
                         "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR, "fov_angle": 95.0,
                         "always_persist_rendering_state": True}.items():
            comp.set_editor_property(field, v)
        camera.set_actor_location_and_rotation(u.Vector(265, 440, 165), u.Rotator(pitch=-6, yaw=-52), False, True)
        u.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(12):
            comp.capture_scene()
        u.RenderingLibrary.export_render_target(game, target, str(OUT), name + ".png")

    def disk(player=None):
        return {str(k): v for k, v in call("LoadSave").get_editor_property("KitchenValues").items() if str(k).startswith("home.")}

    try:
        yield from session()
        yield from seconds(1.5)
        fresh = look("fresh")
        fresh["disk"] = disk()
        assert not fresh["open"] and fresh["saves"] == 0 and fresh["floorLamp"], fresh  # the floor lamp: lit by the dusk
        assert not disk(), disk()
        assert power() == ([False, False], False), power()
        picture("start")
        for i in THINGS:
            thing(i).call_method("OpenDoor")
        one("lamp:" + LAMP).call_method("TurnOff")
        for tag in TVS:
            one(tag).call_method("Toggle")
        oven().call_method("UseHood", (oven().get_editor_property("HoodBox"),))
        yield from seconds(2)
        assert power() == ([True, True], True), power()
        left = look("left")
        assert sorted(left["open"]) == sorted(THINGS) and all(left["roomLamps"]) and not left["floorLamp"], left
        picture("left")
        yield from stop()
        result["disk"] = disk()

        yield from session()
        back = look("restart")
        assert power() == ([True, True], True), power()
        assert all(one(t).get_editor_property("TvClicks") == 0 for t in TVS)
        assert sorted(back["open"]) == sorted(THINGS) and all(back["atEnd"].values()) and back["changes"] == 0, back
        assert all(back["roomLamps"]) and not back["floorLamp"], back
        yield from seconds(1.5)
        back = look("restartLater")  # the sky has run: it is still the same dark
        assert all(back["roomLamps"]) and not back["floorLamp"] and back["saves"] == 0 and back["changes"] == 0, back
        pick, = u.GameplayStatics.get_all_actors_with_tag(state["game"], "fusebox-use")
        assert pick.get_actor_enable_collision()
        picture("restart")
        thing(FRIDGE["id"]).call_method("CloseDoor")  # its drawer is out: it stays open, as before the restart
        thing(WINDOW).call_method("CloseDoor")
        yield from seconds(1.5)
        assert at_end(FRIDGE["id"], True) and at_end(WINDOW, False)
        first = str(call("GetPlayerId"))
        yield from stop()

        second = call("CreatePlayer", "Andra testspelaren")
        assert call("SelectPlayer", second)
        yield from session()
        yield from seconds(1)
        other = look("secondPlayer")
        assert power() == ([False, False], False), power()
        assert not other["open"] and not any(other["roomLamps"]) and other["floorLamp"], other
        thing(OTHER).call_method("OpenDoor")
        yield from seconds(1.5)
        yield from stop()

        assert call("SelectPlayer", first)
        yield from session()
        again = look("firstAgain")
        assert power() == ([True, True], True), power()
        assert sorted(again["open"]) == sorted(i for i in THINGS if i != WINDOW) and all(again["atEnd"].values()), again
        yield from stop()

        assert LIBRARY.call_method("ResetHome", (editor.get_editor_world(),)) and not disk()
        yield from session()
        yield from seconds(1)
        reset = look("afterReset")
        assert power() == ([False, False], False), power()
        assert not reset["open"] and not any(reset["roomLamps"]) and reset["floorLamp"], reset
        u.log("LUNDEN_HOME_KEEP_TEST_OK " + json.dumps(result["disk"]))
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
