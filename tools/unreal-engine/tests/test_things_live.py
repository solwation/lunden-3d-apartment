"""#2773: the real PIE leg of the three-client shared things test (a real browser, the launcher and the Windows game).

PlayerBridgeTests.WindowsGameAndBrowserShareTheRemoteLive (opt-in: LUNDEN_TEST_THINGS_LIVE_DIR) runs a private local Worker
(cloudflare/dev.mjs on loopback, never production), the launcher's PlayerBridge and a real browser on the real game page
(things-live-web.cjs under tools/browsertest.sh). This script is the Windows player: PIE on L_Lunden, started with the
bridge's own `-LundenPlayersBridge=<dir>` and LUNDEN_NETWORK_LIVE_DIR=<dir>. Everything between the game and the room
travels through the production components (BPC_LundenSharedThings, BPC_LundenSharedRoom, the string tables, the
launcher's WebSocket); the JSON files in the bridge folder only synchronise the steps:
  the game writes things-live.json {stage, e0, nonHome, live} every few frames; the C# side writes live-step.json {stage}.
Steps: ready (in the room, the things live) -> `take` (a real E on the remote where it lies) -> `put` (a real E on the
living-room floor) -> `away` (the launcher's away and back: a new connection and the room's welcome) -> `shot:<name>`
(a picture of the remote) -> `done`.
Pictures (with an RHI) under Saved/ThingsLive2773.
"""
import json
import math
import os
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import player_view  # noqa: E402
import save_isolation  # noqa: E402

ROOM = Path(os.environ["LUNDEN_NETWORK_LIVE_DIR"])
OUT = PROJECT / "Saved/ThingsLive2773"
SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
NET = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
PUT = u.Vector(330, 930, 0)  # the living-room floor, 1.5 m from the remote's home on the coffee table (398, 1072, 48.4)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
OUT.mkdir(parents=True, exist_ok=True)
u.AutomationScheduler.set_latent_command_timeout(1200)


def publish(stage, **data):
    """False when the reader on the other side holds the file this moment (Windows refuses the replace); the caller's loop
    publishes again a few frames later."""
    out = ROOM / "things-live.json"
    tmp = out.with_suffix(".tmp")
    try:
        tmp.write_text(json.dumps({"stage": stage, **data}, ensure_ascii=False), encoding="utf-8")
        tmp.replace(out)
        return True
    except OSError:
        return False


def step():
    f = ROOM / "live-step.json"
    try:
        return json.loads(f.read_text(encoding="utf-8"))["stage"] if f.exists() else None
    except (ValueError, OSError):
        return None


@u.AutomationScheduler.add_latent_command
def live_things():
    isolation = save_isolation.isolate()
    log = {"engine": u.SystemLibrary.get_engine_version(), "steps": [], "shots": {}}
    try:
        lib = u.get_default_object(u.load_class(None, SAVE))
        world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
        world.get_world_settings().set_editor_property(
            "default_game_mode", u.load_class(None, "/Game/Lunden/Player/BP_LundenGameMode.BP_LundenGameMode_C"))
        sky, = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"))
        for name, value in {"UseClock": False, "Hour": 13, "TimeScale": 0}.items():
            sky.set_editor_property(name, value)
        eye = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        eye.tags = [u.Name("test:things-live-capture")]
        eye.capture_component2d.set_editor_property("capture_every_frame", False)
        eye.capture_component2d.set_editor_property("capture_on_movement", False)
        if not lib.call_method("SetPlayerName", ("Klara", world)):
            raise RuntimeError("Could not name the test profile")
        levels.editor_request_begin_play()
        deadline = time.monotonic() + 1100

        def until(action, reason, timeout=90):
            end = min(time.monotonic() + timeout, deadline)
            while time.monotonic() < end:
                if action():
                    return
                yield
            raise RuntimeError(reason)

        game = None
        pawn = None
        while not pawn:
            if time.monotonic() > deadline:
                raise RuntimeError("PIE did not possess a pawn")
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            yield
        pc, movement = pawn.get_controller(), pawn.character_movement
        now = lambda: u.GameplayStatics.get_time_seconds(game)
        comps = {x.get_class().get_name(): x for x in pawn.get_components_by_class(u.ActorComponent)}
        hand, share, net = comps["BPC_LundenHand_C"], comps["BPC_LundenSharedThings_C"], comps["BPC_LundenNetwork_C"]
        yield from until(lambda: share.get_editor_property("Ready"), "the shared things never became ready")
        wires = list(share.get_editor_property("WireIds"))
        items = [str(n) for n in share.get_editor_property("ItemIds")]
        k = wires.index("e0")
        remote = list(share.get_editor_property("Things"))[k]
        box = list(share.get_editor_property("Boxes"))[k]
        tags = [str(t) for t in hand.get_editor_property("ItemTags")]
        index = tags.index(items[k])
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        home = remote.get_actor_location()

        def seconds(t):
            end = now() + t
            while now() < end:
                if time.monotonic() > deadline:
                    raise RuntimeError("The live things test timed out")
                yield

        def state():
            v, r = remote.get_actor_location(), remote.get_actor_rotation()
            modes = [str(m) for m in share.get_editor_property("RoomMode")]
            return {"live": share.get_editor_property("Live"), "e0": {
                "at": [round(v.x, 1), round(v.y, 1), round(v.z, 1)], "yaw": round(r.yaw, 2),
                "visible": not remote.get_editor_property("hidden") and box.get_actor_enable_collision(),
                "heldByOther": bool(share.get_editor_property("HeldByOther")[k]), "room": modes[k] if k < len(modes) else "",
                "mine": bool(share.get_editor_property("RoomMine")[k]), "inHand": hand.get_editor_property("Held") == index},
                "nonHome": sum(1 for m in modes if m and m != "home"), "notHome": sorted(w for w, m in zip(wires, modes) if m and m != "home"),
                "sent": [str(s) for s in share.get_editor_property("Sent")][-4:],
                "roomRows": [r for r in str(share.get_editor_property("Room").get_editor_property("Previous")).split("\n") if r.startswith(("th\t", "things\t", "1\t"))][:6], "home": [round(home.x, 1), round(home.y, 1), round(home.z, 1)]}

        def stand(x, y, z, target):
            pawn.set_actor_location(u.Vector(x, y, z + half + 4), False, True)
            movement.stop_movement_immediately()
            yield from seconds(0.5)
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), target))
            yield from seconds(0.3)

        def press():
            u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
            yield
            u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
            yield from seconds(0.4)

        def picture(name):
            if not RHI:
                return
            camera = u.GameplayStatics.get_player_camera_manager(game, 0)
            actor = u.GameplayStatics.get_all_actors_with_tag(game, "test:things-live-capture")[0]
            actor.set_actor_location_and_rotation(camera.get_camera_location(), camera.get_camera_rotation(), False, True)
            comp = actor.capture_component2d
            target = u.RenderingLibrary.create_render_target2d(game, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8)
            target.set_editor_property("target_gamma", 2.2)
            for field, value in {"hidden_actors": [pawn, *pawn.get_attached_actors(True, True)], "texture_target": target,
                                 "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR, "fov_angle": player_view.capture_fov(camera, target),
                                 "always_persist_rendering_state": True, "override_custom_near_clipping_plane": True,
                                 "custom_near_clipping_plane": 28.0}.items():
                comp.set_editor_property(field, value)
            u.AutomationLibrary.finish_loading_before_screenshot()
            for _ in range(8):
                comp.capture_scene()
            u.RenderingLibrary.export_render_target(game, target, str(OUT), name + ".png")
            loc, rot = camera.get_camera_location(), camera.get_camera_rotation()
            log["shots"][name] = {"location": [round(loc.x, 1), round(loc.y, 1), round(loc.z, 1)], "pitch": round(rot.pitch, 2), "yaw": round(rot.yaw, 2)}

        def look_from_near(target):
            """Stand 0.75 m from the remote toward the room's middle (the hall / living room), looking at it."""
            d = u.Vector(398 - target.x, 920 - target.y, 0)
            d = d.normal() if d.length() > 1 else u.Vector(0, -1, 0)
            spot = target + d * 75
            floor = 0.0 if target.z < 150 else 325.0
            yield from stand(spot.x, spot.y, floor, target)

        yield from until(lambda: share.get_editor_property("Live"), "the room's welcome never reached the shared things", 120)
        current = "ready"
        publish(current, **state())
        done = set()
        tick = 0
        while True:
            want = step()
            if want and want not in done:
                done.add(want)
                row = {"step": want, "before": state()}
                if want == "take":
                    yield from look_from_near(remote.get_actor_location())
                    yield from press()
                    if hand.get_editor_property("Held") != index:
                        row["retry"] = True  # (an injected key is now and then not seen; noted)
                        yield from press()
                    yield from seconds(0.6)
                elif want == "put":
                    yield from stand(398, 985, 0, PUT)
                    yield from press()
                    if hand.get_editor_property("Held") == index:
                        row["retry"] = True
                        yield from press()
                    yield from seconds(0.6)
                elif want == "away":
                    net.call_method("SetPresenceAway", (True,))
                    end = now() + 8
                    while now() < end and share.get_editor_property("Live"):
                        yield
                    row["offlineWhileAway"] = not share.get_editor_property("Live")
                    yield from seconds(1.0)
                    net.call_method("SetPresenceAway", (False,))
                    yield from until(lambda: share.get_editor_property("Live"), "no welcome after the return", 120)
                    yield from seconds(1.0)
                elif want.startswith("shot:"):
                    back = pawn.get_actor_location()
                    yield from look_from_near(remote.get_actor_location())
                    yield from seconds(0.4)
                    picture(want[5:])
                    # (back where we stood: the web player looks from this very spot for its picture)
                    pawn.set_actor_location(back, False, True)
                    movement.stop_movement_immediately()
                elif want == "done":
                    row["after"] = state()
                    log["steps"].append(row)
                    for _ in range(50):
                        if publish("done", **state()):
                            break
                        yield
                    break
                row["after"] = state()
                log["steps"].append(row)
                u.log("LUNDEN_THINGS_LIVE " + json.dumps(row, ensure_ascii=False))
                current = want + "-done"
                publish(current, **state())
            tick += 1
            if tick % 3 == 0:
                publish(current, **state())
            if tick % 600 == 0:  # (a standing player is idle to the launcher after PlayerRoom.StillnessMs: look a hair aside now and then)
                r = pc.get_control_rotation()
                pc.set_control_rotation(u.Rotator(roll=0, pitch=r.pitch, yaw=r.yaw + (0.5 if tick % 1200 else -0.5)))
            log["welcomes"] = [r for r in str(share.get_editor_property("Room").get_editor_property("Previous")).split("\n") if r.startswith("things\t")]
            yield
        (OUT / "result.json").write_text(json.dumps(log, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_THINGS_LIVE_OK")
    finally:
        (OUT / "result.json").write_text(json.dumps(log, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, editor)
