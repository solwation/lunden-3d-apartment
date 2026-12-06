"""#2626: move the remote and hold the basketball through PIE restart and across two isolated profiles.

Run via run-tests.ps1 -Filter Editor.Python.Lunden.test_home_save from a Windows editor checkout.
With -WithRhi, write matched evidence to Saved/Home2626 alongside the result JSON.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import player_view  # noqa: E402  #2620: the player camera's FOV is vertical
import save_isolation  # noqa: E402

SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
LIBRARY = u.get_default_object(u.load_class(None, SAVE))
LEVEL, OUT = "L_Lunden", PROJECT / "Saved/Home2626"
OUT.mkdir(parents=True, exist_ok=True)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/" + LEVEL)
if RHI:
    sky, = u.GameplayStatics.get_all_actors_of_class(
        world, u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"))
    sky.set_editor_properties({"UseClock": False, "Hour": 13, "TimeScale": 0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    capture = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
    capture.tags = [u.Name("test:home-save-capture")]
    capture.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})

rows = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["carry"]["items"]
remote = next(i["id"] for i in rows if i["id"].startswith("furn_remote_"))
ball = next(i["id"] for i in rows if "basketball" in i["id"])
remote_key, ball_key = LEVEL + ":" + remote, LEVEL + ":" + ball
u.AutomationScheduler.set_latent_command_timeout(540)


def call(name, *args):
    return LIBRARY.call_method(name, (*args, editor.get_game_world() or editor.get_editor_world()))


def recorded(slot):
    save = u.GameplayStatics.load_game_from_slot(slot, 0)
    return dict(save.get_editor_property("HomeTransforms")), {
        key: str(item) for key, item in save.get_editor_property("HandItems").items()}


def same_transform(a, b):
    a_xyz, a_rot = a.translation, a.rotation.rotator()
    b_xyz, b_rot = b.translation, b.rotation.rotator()
    errors = [abs((x - y + 180) % 360 - 180) for x, y in (
        (a_rot.pitch, b_rot.pitch), (a_rot.yaw, b_rot.yaw), (a_rot.roll, b_rot.roll))]
    return (a_xyz - b_xyz).length() < 0.3 and max(errors) < 0.3


def picture(game, pawn, camera, label):
    if not RHI:
        return
    actor, = u.GameplayStatics.get_all_actors_with_tag(game, "test:home-save-capture")
    actor.set_actor_location_and_rotation(camera.get_camera_location(), camera.get_camera_rotation(), False, True)
    target = u.RenderingLibrary.create_render_target2d(game, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    component = actor.capture_component2d
    component.set_editor_properties({"texture_target": target, "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                     "hidden_actors": [pawn, *pawn.get_attached_actors(True, True)],
                                     "fov_angle": player_view.capture_fov(camera, target), "always_persist_rendering_state": True,
                                     "override_custom_near_clipping_plane": True, "custom_near_clipping_plane": 28.0})
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(8):
        component.capture_scene()
    u.RenderingLibrary.export_render_target(game, target, str(OUT), label + ".png")


@u.AutomationScheduler.add_latent_command
def run():
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": []}
    slot_file = save_isolation.slot_file()
    slots = save_isolation.isolate()
    deadline = time.monotonic() + 420
    state = {}

    def check(label, assertion, **details):
        result["checks"].append({"check": label, "ok": bool(assertion), **details})
        if not assertion:
            raise RuntimeError(f"{label}: {details}")

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Timed out waiting for the local home save test")
        yield

    def settle(seconds):
        start = u.GameplayStatics.get_time_seconds(state["game"])
        while u.GameplayStatics.get_time_seconds(state["game"]) - start < seconds:
            yield from wait()

    def play(expected):
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hand = next((c for c in pawn.get_components_by_class(u.ActorComponent)
                             if c.get_class().get_name() == "BPC_LundenHand_C"), None)
                if hand and hand.get_editor_property("HomeReady"):
                    break
            yield from wait()
        pc = pawn.get_controller()
        state.update(game=game, pawn=pawn, hand=hand, pc=pc, camera=pc.player_camera_manager)
        check("home belongs to the selected profile", hand.get_editor_property("HomeProfile") == expected)
        yield from settle(1.0)

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()

    def thing(tag):
        actor, = u.GameplayStatics.get_all_actors_with_tag(state["game"], tag)
        return actor

    def holding():
        if state["hand"].get_editor_property("Held") >= 0:
            return state["hand"].get_editor_property("HeldActor")
        return None

    def stand(x, y, z, target):
        pawn, pc = state["pawn"], state["pc"]
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(x, y, z + half + 4), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from settle(0.5)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(state["camera"].get_camera_location(), target))
        yield from settle(0.3)

    def press():
        u.SystemLibrary.execute_console_command(state["game"], "Input.+key E 1", state["pc"])
        yield
        u.SystemLibrary.execute_console_command(state["game"], "Input.-key E", state["pc"])
        yield from settle(0.4)

    def shot(label):
        picture(state["game"], state["pawn"], state["camera"], label)

    try:
        fixture = (TESTS / "save-v1.sav").read_bytes()
        check("published v1 fixture has no v2 fields", all(f not in fixture for f in (b"HomeTransforms", b"HandItems")))
        slot_file.write_bytes(fixture)
        check("fixture opens as v1", u.GameplayStatics.load_game_from_slot("LundenSave", 0).get_editor_property("SaveVersion") == 1)
        loaded = call("LoadSave")
        first = loaded.get_editor_property("PlayerId")
        check("v1 migration keeps the profile and initializes its home",
              loaded.get_editor_property("SaveVersion") == call("CurrentVersion") and loaded.get_editor_property("LookCode") == "fixture-v1"
              and loaded.get_editor_property("PlayerName") == "V1 test profile"
              and first == "551bded0-9da2-42f3-a704-7d247846e097" and recorded("LundenSave") == ({}, {}))

        yield from play(first)
        check("both authored grab boxes are loaded",
              all(len(u.GameplayStatics.get_all_actors_with_tag(state["game"], "carry:" + item)) == 1
                  for item in (remote, ball)))
        initial_remote, initial_ball = thing(remote).get_actor_transform(), thing(ball).get_actor_transform()
        yield from stand(398, 985, 1.4, thing(remote).get_actor_location())
        yield from press()
        check("first profile takes the remote through E", holding() == thing(remote))
        yield from stand(398, 985, 1.4, u.Vector(370, 1060, 48.4))
        yield from press()
        first_remote = thing(remote).get_actor_transform()
        poses, hands = recorded("LundenSave")
        check("remote pose is written immediately", holding() is None and not same_transform(first_remote, initial_remote)
              and same_transform(poses[remote_key], first_remote) and not hands,
              xyz=list(first_remote.translation.to_tuple()))
        shot("remote-before-restart")
        yield from stand(110, 1108, 325, thing(ball).get_actor_location())
        yield from press()
        poses, hands = recorded("LundenSave")
        check("basketball held and written without a camera-space home pose",
              holding() == thing(ball) and hands == {LEVEL: ball} and ball_key not in poses)
        yield from stop()

        yield from play(first)
        check("restart restores the remote pose and basketball in hand",
              same_transform(thing(remote).get_actor_transform(), first_remote) and holding() == thing(ball)
              and thing(ball).get_attach_parent_actor() == state["camera"])
        yield from stand(398, 985, 1.4, u.Vector(370, 1060, 48.4))
        shot("remote-after-restart")
        yield from stop()
        first_disk = slot_file.read_bytes()

        second = call("CreatePlayer", "Second test profile")
        check("new profile selected", first != second and call("SelectPlayer", second))
        yield from play(second)
        check("second profile starts with authored poses and empty hand",
              holding() is None and same_transform(thing(remote).get_actor_transform(), initial_remote)
              and same_transform(thing(ball).get_actor_transform(), initial_ball))
        yield from stand(398, 985, 1.4, thing(remote).get_actor_location())
        yield from press()
        check("second profile takes the remote", holding() == thing(remote))
        yield from stand(398, 985, 1.4, u.Vector(458, 925, 0))
        yield from press()
        second_remote = thing(remote).get_actor_transform()
        poses, hands = recorded("LundenSave-" + second)
        check("second profile writes a distinct remote placement",
              holding() is None and not same_transform(second_remote, first_remote)
              and same_transform(poses[remote_key], second_remote) and not hands,
              xyz=list(second_remote.translation.to_tuple()))
        yield from stop()
        check("second profile did not rewrite first profile", slot_file.read_bytes() == first_disk)

        check("first profile selected again", call("SelectPlayer", first))
        yield from play(first)
        check("returning to first profile restores its home again",
              same_transform(thing(remote).get_actor_transform(), first_remote) and holding() == thing(ball))
        yield from stand(110, 1108, 325, initial_ball.translation)
        shot("basketball-restored-to-hand")
        yield from press()
        check("restored held basketball returns to its authored anchor",
              holding() is None and same_transform(thing(ball).get_actor_transform(), initial_ball)
              and recorded("LundenSave")[1] == {})
        yield from stand(398, 985, 1.4, thing(remote).get_actor_location())
        yield from press()
        check("restored remote is still movable", holding() == thing(remote))
        yield from stand(398, 985, 1.4, initial_remote.translation)
        yield from press()
        check("a restored remote returns to its original home and clears its saved placement",
              holding() is None and same_transform(thing(remote).get_actor_transform(), initial_remote)
              and recorded("LundenSave") == ({}, {}))
        u.log("LUNDEN_HOME_TEST_OK")
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(slots, editor)
