"""#2672: greeting another player and the greeter's wave, with seated and lying players, on the ordinary L_Lunden.

Three other players arrive through the production receiver (BPC_LundenNetworkPeers.ApplyPeers, the launcher's peers
table) with the player's own look code: one standing in front of the player, one seated (pose 1) and one lying
(pose 2). Checks:
1. Poses and looks: each figure plays the wire pose with the same look code as the player's own save.
2. A greeting arrives (BPC_LundenSharedRoom.ReadRoomEvent, the launcher's row "g", sender, to, phrase 0): the sender's
   figure waves its right hand up beside its head (BPC_LundenLook.WaveT / WaveAlpha, ABP_LundenLook's two-bone IK on
   handR reaching HandRTarget), smiles, talks and its line "Hej <own name>!" is in the chat; the wave ends after
   GHOSTS.wave s. (The matched picture of the wave is capture_avatar_gaze_weather.py's "wave" shot.)
3. E (BPC_LundenHand.TryUse) aimed at the standing figure opens "prata med" in its choice menu and E again greets it
   ("hälsa på", test_player_menu.py has the rest of the menu): the game writes "shared\\tg\\t<id>\\t<phrase>" for the
   launcher (unreal/Launcher/SharedRoom.cs; the launcher-to-room leg is SharedRoomTests'
   GreetingsTravelBothWaysThroughTheLocalWorker) and shows our own line in the chat.
Run:  copy tools\\unreal-engine\\tests\\test_social_greet.py unreal\\Lunden\\Content\\Python\\   (untracked copy)
      run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_social_greet
Writes Saved/social-greet-2672/result.json; logs LUNDEN_SOCIAL_GREET_OK.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

SOCIAL = json.loads((REPO / "tools/unreal-engine/avatar-social.json").read_text(encoding="utf-8"))
LOOKS = json.loads((REPO / "tools/unreal-engine/avatar-looks.json").read_text(encoding="utf-8"))
MAP = "/Game/Lunden/Maps/L_Lunden"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
PEERS = "/Game/Lunden/Network/BPC_LundenNetworkPeers.BPC_LundenNetworkPeers_C"
SHARED = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom.BPC_LundenSharedRoom_C"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
LOOK = "012340100177"  # the plain look of the #2671 captures (no beard over the mouth)
OUT = PROJECT / "Saved/social-greet-2672"
BRIDGE = OUT / "bridge"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
NEVER = u.PropertyAccessChangeNotifyMode.NEVER

u.AutomationScheduler.set_latent_command_timeout(240)
u.EditorLoadingAndSavingUtils.load_map(MAP)
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "look": LOOK, "checks": {}}
failures = []


def check(name, ok, detail=""):
    result["checks"][name] = {"ok": bool(ok), "detail": detail}
    u.log(f"LUNDEN_SOCIAL_GREET {name}: {'ok' if ok else 'FAILED'} {detail}")
    if not ok:
        failures.append(f"{name}: {detail}")


def wait_for(action, reason, timeout=30.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        found = action()
        if found:
            return found
        yield
    raise RuntimeError(reason)


def wait(game, seconds):
    finish = u.GameplayStatics.get_time_seconds(game) + seconds
    yield from wait_for(lambda: u.GameplayStatics.get_time_seconds(game) >= finish, "PIE stopped advancing")


def look_of(avatar):
    return [c for c in avatar.get_components_by_class(u.ActorComponent) if c.get_name() == "Look"][0]


def peer_row(frame, pid, name, feet, yaw, pose):
    """A launcher peers-table row (unreal/Launcher/PlayerRoom.cs Sync) from our own presence frame."""
    f = list(frame)
    f[3:6] = [f"{v:.2f}" for v in (feet.x, feet.y, feet.z)]
    f[6] = f"{yaw:.2f}"
    f[8], f[9] = "0", str(pose)
    return "\t".join([pid, name, *f[2:9], "0", *f[9:]])


original = save_isolation.isolate()


@u.AutomationScheduler.add_latent_command
def run():
    try:
        OUT.mkdir(parents=True, exist_ok=True)
        BRIDGE.mkdir(parents=True, exist_ok=True)
        for old in BRIDGE.glob("game-*.csv"):
            old.unlink()
        LEVELS.editor_request_begin_play()
        game = yield from wait_for(EDITOR.get_game_world, "No PIE world", 60.0)
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(game, 0), "No production pawn")
        controller = pawn.get_controller()
        network, receiver, shared, hand = (pawn.get_component_by_class(u.load_class(None, p)) for p in (NETWORK, PEERS, SHARED, HAND))
        if not all((network, receiver, shared, hand)):
            raise RuntimeError("The production player lacks the network, peers, shared room or hand component")
        store = u.get_default_object(u.load_class(None, SAVE))
        check("look_saved", store.call_method("SetLookCode", (LOOK, game)))
        v = LOOKS["mirror"]["view"]  # the hall in front of the mirror: a known floor in L1007
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(*v["unreal"]) + u.Vector(0, 0, half + 3), False, True)
        controller.set_control_rotation(u.Rotator(yaw=v["unrealYaw"], pitch=0))
        yield from wait(game, 1.0)
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))
        frame = network.call_method("LocalFrame").rstrip("\n").split("\n")
        result["frame"] = frame
        own = frame[1] if len(frame) > 1 else ""
        for key, char in (("%22", '"'), ("%27", "'"), ("%5C", "\\"), ("%25", "%")):
            own = own.replace(key, char)
        own = own or "Anonym"
        feet = pawn.get_nav_agent_location()
        yaw = controller.get_control_rotation().yaw
        ahead, side = u.Rotator(yaw=yaw).get_forward_vector(), u.Rotator(yaw=yaw + 90).get_forward_vector()
        # the standing player stands in clear view: short of the first thing the view ray meets at its pick height
        start = feet + u.Vector(0, 0, 122.0)
        hit = u.SystemLibrary.line_trace_single(game, start, start + ahead * 400.0, u.TraceTypeQuery.ECC_VISIBILITY, False, [pawn],
                                                u.DrawDebugTrace.NONE, True)
        hit = hit[-1] if isinstance(hit, tuple) and hit[0] else (None if isinstance(hit, tuple) else hit)
        parts = hit.to_tuple() if hit else None
        clear = parts[3] if parts and parts[0] else 400.0
        stand = max(80.0, min(170.0, clear - 45.0))
        result["standCm"] = {"clear": clear, "stand": stand}
        spots = {"p-stand": (feet + ahead * stand, 0), "p-sit": (feet + ahead * 170.0 + side * 110.0, 1),
                 "p-lie": (feet + ahead * 170.0 - side * 130.0, 2)}
        packet = "1\tself\n" + "\n".join(peer_row(frame, pid, "Avatarprov", at, yaw + 180.0, pose) for pid, (at, pose) in spots.items())
        receiver.call_method("ApplyPeers", (packet,))
        peer_class = u.load_class(None, PEER)

        def peers():
            found = {a.get_editor_property("PeerId"): a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class)}
            return found if len(found) == 3 else None
        figures = yield from wait_for(peers, "The receiver did not spawn the three players")
        avatars = {pid: actor.get_component_by_class(u.ChildActorComponent).get_editor_property("child_actor") for pid, actor in figures.items()}
        yield from wait_for(lambda: all(a and a.get_editor_property("LookCode") == LOOK for a in avatars.values()), "The players kept another look")
        yield from wait(game, 0.8)
        poses = {pid: avatars[pid].get_editor_property("Pose") for pid in spots}
        check("poses_over_receiver", poses == {pid: pose for pid, (_, pose) in spots.items()}, f"poses={poses}")
        codes = {pid: a.get_editor_property("LookCode") for pid, a in avatars.items()}
        check("same_look_code", set(codes.values()) == {LOOK}, f"codes={codes}")

        # 2. A greeting from the standing player (the launcher's row: seq, g, sender, to, phrase)
        shared.call_method("ReadRoomHeader", (["1", "self", "10", "10", "", ""],))
        shared.call_method("ReadRoomEvent", (["1", "g", "p-stand", "self", "0"],))
        stander = avatars["p-stand"]
        look = look_of(stander)
        check("wave_started", float(look.get_editor_property("WaveT")) > 0 and float(look.get_editor_property("CueWave")) > 0.5,
              f"waveT={look.get_editor_property('WaveT')}")
        others = {pid: float(look_of(avatars[pid]).get_editor_property("WaveT")) for pid in ("p-sit", "p-lie")}
        check("only_the_greeter_waves", all(w == 0 for w in others.values()), f"{others}")
        mouth = 0.0
        finish = u.GameplayStatics.get_time_seconds(game) + 1.0
        while u.GameplayStatics.get_time_seconds(game) < finish:  # the line is short: the mouth is sampled while it talks
            mouth = max(mouth, float(look.get_editor_property("MouthValue")))
            yield
        fig = look.get_editor_property("Figure")

        def wave_target():
            return fig.get_world_transform().transform_location(look.get_editor_property("HandRTarget"))

        # #3037: the target swings and the drawn bones are up to a frame behind it, some centimetres at a low frame rate:
        # the hand is measured to the stretch the target moved since the previous frame, in five frames
        samples, wrist = [], []
        target = wave_target()
        for _ in range(5):
            before = target
            yield
            hand_at, head_at, target = fig.get_socket_location("handR"), fig.get_socket_location("head"), wave_target()
            # #2993: the wrist stays straight as the arm swings. Use this same frame's
            # displayed elbow and wrist so the test is independent of the frame rate.
            wrist_frame = fig.get_socket_transform("handR", u.RelativeTransformSpace.RTS_WORLD)
            fingers = wrist_frame.transform_location(u.Vector(0, 0, -1)) - hand_at
            lower = hand_at - fig.get_socket_location("elbowR")
            wrist.append(u.Vector.dot(fingers, lower) / (fingers.length() * lower.length()))
            nearest = u.MathLibrary.find_closest_point_on_segment(hand_at, before, target)
            samples.append(((hand_at - nearest).length(), (hand_at - target).length(), (target - before).length()))
        miss = max(near for near, _, _ in samples)
        local = fig.get_world_transform().inverse_transform_location(hand_at)
        result["wave"] = {"hand": [hand_at.x, hand_at.y, hand_at.z], "head": [head_at.x, head_at.y, head_at.z],
                          "target": [target.x, target.y, target.z], "missCm": round(miss, 2), "samples": [[round(v, 2) for v in row] for row in samples],
                          "handComponent": [round(local.x, 2), round(local.y, 2), round(local.z, 2)],
                          "alpha": float(look.get_editor_property("WaveAlpha")), "smile": float(look.get_editor_property("ExprSmile")),
                          "mouth": mouth, "wristDot": wrist}
        u.log("LUNDEN_SOCIAL_GREET wave " + json.dumps(result["wave"]))
        check("hand_reaches_wave_target", miss < 3.0 and float(look.get_editor_property("WaveAlpha")) > 0.99, f"miss={miss:.2f} cm")
        check("wave_straight_wrist", min(wrist) > 0.995, f"wrist alignment {wrist}")
        check("hand_up_beside_head", hand_at.z > head_at.z and local.x < 0, f"hand z {hand_at.z:.1f} over head {head_at.z:.1f}, x {local.x:.1f}")
        check("greeter_smiles_and_talks", result["wave"]["smile"] > 0.2 and result["wave"]["mouth"] > 0.02,
              f"smile={result['wave']['smile']:.2f} mouth={result['wave']['mouth']:.2f}")
        lines = list(shared.get_editor_property("ChatLines"))
        want = "Avatarprov: " + SOCIAL["greet"]["hello"][0].replace("{n}", own)
        check("greeting_line_in_chat", bool(lines) and lines[-1] == want, f"last={lines[-1] if lines else None!r} want={want!r}")
        yield from wait(game, SOCIAL["wave"]["seconds"] + 0.4)
        check("wave_ends", float(look.get_editor_property("WaveT")) == 0 and float(look.get_editor_property("WaveAlpha")) == 0
              and float(look.get_editor_property("CueWave")) == 0, f"alpha={look.get_editor_property('WaveAlpha')}")

        # 3. E aimed at the standing player greets it through the launcher's shared commands
        eye = u.GameplayStatics.get_player_camera_manager(game, 0).get_camera_location()
        pick = figures["p-stand"].get_actor_location() + u.Vector(0, 0, 122.0)
        controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, pick))
        yield from wait(game, 0.3)
        for old in BRIDGE.glob("game-*.csv"):
            old.unlink()
        before = len(list(shared.get_editor_property("ChatLines")))
        yield from wait_for(lambda: hand.get_editor_property("HomeReady"), "The hand never cached the home")
        # the keyboard's own presses: E opens "prata med" in the player's menu, E again runs its first row, "hälsa på"
        for _ in range(2):
            u.SystemLibrary.execute_console_command(game, "Input.+key E 1", controller)
            yield
            u.SystemLibrary.execute_console_command(game, "Input.-key E", controller)
            yield from wait(game, 0.3)
        hit = hand.get_editor_property("HitActor")
        used = hit is not None and hit.get_name() == figures["p-stand"].get_name()
        result["outgoing"] = {"hit": hit.get_name() if hit else None}
        written = [f.read_text(encoding="utf-8-sig", errors="replace") for f in BRIDGE.glob("game-*.csv")]
        sent = [w for w in written if "shared\\tg\\tp-stand\\t" in w or "shared\tg\tp-stand\t" in w]
        result["outgoing"].update({"files": len(written), "greet": sent[:1]})
        check("e_greets_the_player", bool(used) and len(sent) == 1, f"used={used} files={len(written)} greet={sent[:1]}")
        lines = list(shared.get_editor_property("ChatLines"))
        said = {own + ": " + h.replace("{n}", "Avatarprov") for h in SOCIAL["greet"]["hello"]}
        check("own_line_in_chat", lines[before:] and lines[-1] in said and len(lines) == before + 1, f"new={lines[before:]}")
    except Exception as e:
        failures.append(f"exception: {e!r}")
        raise
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_SOCIAL_GREET_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_SOCIAL_GREET_OK")
