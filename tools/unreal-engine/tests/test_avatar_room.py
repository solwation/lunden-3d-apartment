"""#3417. Compare a fresh player and three saved players with two remote
appearances at different room ids. The launcher test checks the same game
packet field -> av,ax -> ApplyPeers row transition on the local Worker.
Run with -WithRhi for matching mirror and remote portrait photos.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
sys.path.insert(0, str(TOOLS / "python"))
import save_isolation
from png_export import export_png

OUT = PROJECT / "Saved/AvatarRoom3417"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
UWS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(540)


def bp(asset):
    return u.load_class(None, "/Game/Lunden/" + asset + "." + asset.split("/")[-1] + "_C")


def measure(avatar):
    look = avatar.get_editor_property("Look")
    head = look.get_editor_property("PortraitMesh")
    assert head and head.is_visible()
    tile = head.get_material(0).get_vector_parameter_value("Tile")
    return {"code": look.get_editor_property("LookCode"),
            "step": look.call_method("ChoiceValue", ("bodyBuild",)),
            "cm": round(175 * look.get_editor_property("FigureScale").z, 3),
            "skin": {"tile": int(tile.r + 4 * tile.g), "flip": int(tile.b), "strength": round(tile.a, 4)}}


def portrait(game, avatar, hidden, name):
    """As in test_session_start_look, take the production portrait relative to its head bone."""
    if not RHI:
        return
    view, = u.GameplayStatics.get_all_actors_with_tag(game, "test:3417-camera")
    capture = view.capture_component2d
    target = u.RenderingLibrary.create_render_target2d(game, 360, 360, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    capture.set_editor_properties({"texture_target": target, "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                   "capture_every_frame": False, "capture_on_movement": False,
                                   "hidden_actors": [u.GameplayStatics.get_player_pawn(game, 0), *hidden],
                                   "projection_type": u.CameraProjectionMode.ORTHOGRAPHIC, "ortho_width": 36.0,
                                   "always_persist_rendering_state": True})
    figure = avatar.get_editor_property("Look").get_editor_property("Figure")
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(10):
        bone = figure.get_socket_transform("head", u.RelativeTransformSpace.RTS_WORLD)
        center = bone.translation + u.Vector(0, 0, 9.6)
        eye = center + bone.rotation.rotate_vector(u.Vector(0, 1, 0)) * 55
        view.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, center), False, True)
        capture.capture_scene()
        yield
    (OUT / (name + ".png")).unlink(missing_ok=True)
    export_png(u.RenderingLibrary.export_render_target, game, target, OUT, name, 360, 360)


@u.AutomationScheduler.add_latent_command
def avatar_room_test():
    assert u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
    if RHI:
        sky, = u.GameplayStatics.get_all_actors_with_tag(UWS.get_editor_world(), "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14.0, "TimeScale": 0.0,
                                   "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
        view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        view.set_editor_property("tags", ["test:3417-camera"])
    OUT.mkdir(parents=True, exist_ok=True)
    store = u.get_default_object(bp("Save/BFL_LundenSave"))
    mirror_type = bp("Avatar/Looks/BP_LundenMirror")
    peer_type = bp("Network/BP_LundenPeer")
    rows = json.loads((TOOLS / "wire/avatar-room.json").read_text())
    deadline = time.monotonic() + 500
    isolation = save_isolation.isolate()
    try:
        for index, row in enumerate(rows):
            u.log("LUNDEN_AVATAR_ROOM_START " + row["name"])
            editor = UWS.get_editor_world()
            assert store.call_method("SetPlayerName", (row["name"], editor))
            assert store.call_method("SetLookCode", (row["saved"], editor))
            LEVELS.editor_request_begin_play()
            while True:
                assert time.monotonic() < deadline, row
                game = UWS.get_game_world()
                pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
                mirrors = u.GameplayStatics.get_all_actors_of_class(game, mirror_type) if pawn else []
                mirror = mirrors[0].get_editor_property("Avatar") if mirrors else None
                if mirror and u.GameplayStatics.get_time_seconds(game) > 1.5:
                    break
                yield
            network = pawn.get_component_by_class(bp("Network/BPC_LundenNetwork"))
            bridge = OUT / f"bridge-{index}"
            bridge.mkdir(exist_ok=True)
            network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(bridge).replace(" ", "%20"),))
            frame = network.call_method("LocalFrame").split("\n")
            network.call_method("ConfigureBridge", ("",))
            assert frame[1:3] == [row["name"], row["code"]], frame[1:3]
            row["mirror"] = measure(mirror)
            expected = {key: row[key] for key in ("code", "step", "cm", "skin")}
            if len(expected["code"]) == 7:
                expected["code"] += "00"
            assert row["mirror"] == expected, row
            yield from portrait(game, mirror, [], f"mirror-{index}")
            receiver = u.new_object(bp("Network/BPC_LundenNetworkPeers"), outer=pawn.get_controller())
            feet = pawn.get_actor_location() - u.Vector(0, 0, pawn.capsule_component.get_scaled_capsule_half_height())
            for key in ("97942386", "52c9a50a"):
                line = "\t".join(map(str, (key, row["name"], row["av"] + row["ax"], *feet.to_tuple(), 0, 0, 0, 0, 0, 0)))
                receiver.call_method("ApplyPeers", ("1\tself\n" + line,))
                peer, = u.GameplayStatics.get_all_actors_of_class(game, peer_type)
                assert peer.get_editor_property("PeerId") == key
                remote = peer.get_component_by_class(u.ChildActorComponent).get_editor_property("child_actor")
                row[key] = measure(remote)
                assert row[key] == row["mirror"], row
                if key == "52c9a50a":
                    yield from portrait(game, remote, [mirror], f"peer-{index}")
                receiver.call_method("ApplyPeers", ("1\tself",))
                yield
            assert store.call_method("LoadSave", (game,)).get_editor_property("LookCode") == row["saved"]
            u.log("LUNDEN_AVATAR_ROOM_CASE " + json.dumps(row))
            LEVELS.editor_request_end_play()
            while UWS.get_game_world():
                assert time.monotonic() < deadline, row
                yield
        (OUT / "result.json").write_text(json.dumps(rows, indent=2) + "\n")
        u.log("LUNDEN_AVATAR_ROOM_OK")
    finally:
        if UWS.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, UWS)
