"""#2348: a standing avatar's living rest (src/avataridle.js; BPC_LundenLook.StepIdle, avatar_idle.py) on L_Lunden.

One other player arrives through the production receiver (BPC_LundenNetworkPeers.ApplyPeers) with our own look code and
stands still. Checks:
1. Left alone, by the web's own waits: the hips shift over one foot (IdleSway into BP_LundenAvatar.DanceSway) while the
   feet stay where they are, the head glances aside, and after AVATAR_IDLE.gesture.after s a gesture starts.
2. Each gesture (crossed arms, hands in the pockets, a stretch) brings both hands to the web's targets; a picture each.
3. A held thing (the launcher's "i" row) keeps the arms from crossing; a seated player (pose 1) rests no more.
4. Our own mirror image and first-person body rest too, and the mirror image keeps its head on the view (no glance).
Run:  copy tools\\unreal-engine\\tests\\test_avatar_idle.py unreal\\Lunden\\Content\\Python\\   (untracked copy)
      run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_avatar_idle
Writes Saved/avatar-idle-2348/result.json and pictures; logs LUNDEN_AVATAR_IDLE_OK.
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

IDLE = json.loads((REPO / "tools/unreal-engine/avatar-social.json").read_text(encoding="utf-8"))["idle"]
SOCIAL = json.loads((REPO / "tools/unreal-engine/avatar-social.json").read_text(encoding="utf-8"))
LOOKS = json.loads((REPO / "tools/unreal-engine/avatar-looks.json").read_text(encoding="utf-8"))
MAP = "/Game/Lunden/Maps/L_Lunden"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
PEERS = "/Game/Lunden/Network/BPC_LundenNetworkPeers.BPC_LundenNetworkPeers_C"
MIRROR = "/Game/Lunden/Avatar/Looks/BP_LundenMirror.BP_LundenMirror_C"
SHARED = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom.BPC_LundenSharedRoom_C"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
LOOK = "012340100177"  # the plain look of the #2671 captures (no beard over the mouth)
OUT = PROJECT / "Saved/avatar-idle-2348"
BRIDGE = OUT / "bridge"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
NEVER = u.PropertyAccessChangeNotifyMode.NEVER

u.AutomationScheduler.set_latent_command_timeout(400)
u.EditorLoadingAndSavingUtils.load_map(MAP)
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "look": LOOK, "checks": {}}
failures = []


def check(name, ok, detail=""):
    result["checks"][name] = {"ok": bool(ok), "detail": detail}
    u.log(f"LUNDEN_AVATAR_IDLE {name}: {'ok' if ok else 'FAILED'} {detail}")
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


def get(look, name):
    return look.get_editor_property(name)


def put(look, name, value):
    look.set_editor_property(name, value, NEVER)


original = save_isolation.isolate()


@u.AutomationScheduler.add_latent_command
def run():
    try:
        OUT.mkdir(parents=True, exist_ok=True)
        BRIDGE.mkdir(parents=True, exist_ok=True)
        LEVELS.editor_request_begin_play()
        game = yield from wait_for(EDITOR.get_game_world, "No PIE world", 60.0)
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(game, 0), "No production pawn")
        controller = pawn.get_controller()
        network, receiver = (pawn.get_component_by_class(u.load_class(None, p)) for p in (NETWORK, PEERS))
        store = u.get_default_object(u.load_class(None, SAVE))
        check("look_saved", store.call_method("SetLookCode", (LOOK, game)))
        v = LOOKS["mirror"]["view"]  # the hall in front of the mirror: a known floor in L1007
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(*v["unreal"]) + u.Vector(0, 0, half + 3), False, True)
        controller.set_control_rotation(u.Rotator(yaw=v["unrealYaw"], pitch=0))
        yield from wait(game, 1.0)
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))
        frame = network.call_method("LocalFrame").rstrip("\n").split("\n")
        feet = pawn.get_nav_agent_location()
        yaw = controller.get_control_rotation().yaw
        ahead = u.Rotator(yaw=yaw).get_forward_vector()
        at = feet + ahead * 130.0

        def apply(pose=0, held=""):
            rows = ["1\tself", peer_row(frame, "p-rest", "Avatarprov", at, yaw + 180.0, pose)]
            if held is not None:
                rows.append("i\tp-rest\t" + held)
            receiver.call_method("ApplyPeers", ("\n".join(rows),))

        apply()
        peer_class = u.load_class(None, PEER)
        figure = yield from wait_for(lambda: next(iter(u.GameplayStatics.get_all_actors_of_class(game, peer_class)), None), "No peer")
        avatar = figure.get_component_by_class(u.ChildActorComponent).get_editor_property("child_actor")
        yield from wait_for(lambda: avatar.get_editor_property("LookCode") == LOOK, "The peer kept another look")
        look = look_of(avatar)
        fig = get(look, "Figure")
        yield from wait(game, 0.3)

        def bones():
            return {b: fig.get_socket_location(b) for b in ("hips", "footL", "footR", "handL", "handR", "head")}

        start = bones()
        check("bones_known", all(fig.does_socket_exist(b) for b in start), str(list(start)))
        eye = u.GameplayStatics.get_player_camera_manager(game, 0).get_camera_location()
        controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, at + u.Vector(0, 0, 100)))

        def shot(name):
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            yield from wait(game, 0.2)
            u.SystemLibrary.execute_console_command(game, f'shot showui filename="{path.as_posix()}" -nosuffix', controller)
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 32, "no picture " + name)

        def reached():
            """How far each drawn hand is from the look's IK target, cm."""
            out = []
            for key in ("L", "R"):
                target = fig.get_world_transform().transform_location(get(look, f"Hand{key}Target"))
                out.append(round((fig.get_socket_location("hand" + key) - target).length(), 2))
            return out

        # 1. left alone: the web's own waits. The viewer stands more than AVATAR_GAZE.range away meanwhile: a figure
        # that looks at someone near (as at our camera) glances at nothing else, as on the web
        home = pawn.get_actor_location()
        pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_FLYING)
        pawn.set_actor_location(home + u.Rotator(yaw=yaw + 180).get_forward_vector() * 900.0, False, True)
        yield from wait(game, 0.8)  # past the gaze's next look around
        began = u.GameplayStatics.get_time_seconds(game)
        seen = {"sway": 0.0, "hipsCm": 0.0, "footCm": 0.0, "turn": 0.0, "dance": 0.0, "act": 0, "actAt": None, "gaze": 0}

        def watch():
            now = bones()
            sway = float(get(look, "IdleSway"))
            seen["sway"] = max(seen["sway"], abs(sway))
            seen["dance"] = max(seen["dance"], abs(float(avatar.get_editor_property("DanceSway")) - sway))
            seen["turn"] = max(seen["turn"], abs(float(get(look, "IdleTurn"))))
            seen["hipsCm"] = max(seen["hipsCm"], ((now["hips"] - start["hips"]) * u.Vector(1, 1, 0)).length())
            seen["gaze"] = seen["gaze"] + bool(get(look, "HasGazeTarget"))
            if not int(get(look, "IdleAct")):
                seen["footCm"] = max(seen["footCm"], (now["footL"] - start["footL"]).length(), (now["footR"] - start["footR"]).length())
            elif seen["actAt"] is None:
                seen["act"], seen["actAt"] = int(get(look, "IdleAct")), round(u.GameplayStatics.get_time_seconds(game) - began, 1)
            return seen["actAt"] is not None

        yield from wait_for(watch, "No gesture started by itself", 90.0)
        result["natural"] = {k: round(x, 2) if isinstance(x, float) else x for k, x in seen.items()}
        check("weight_shifts", 1.0 < seen["sway"] <= IDLE["weight"]["shift"] * 100 + 0.01 and seen["hipsCm"] > 1.0 and seen["dance"] < 0.2,
              json.dumps(result["natural"]))
        check("feet_stay", seen["footCm"] < 2.0, f"foot={seen['footCm']:.2f} cm")
        check("glances", seen["turn"] > 0.2, f"turn={seen['turn']:.2f} rad")
        check("gesture_after_the_wait", IDLE["gesture"]["after"][0] - 1.0 < seen["actAt"] and seen["act"] in (1, 2, 3),
              f"act={seen['act']} at {seen['actAt']} s")

        check("nobody_near", seen["gaze"] == 0, f"frames with a gaze target: {seen['gaze']}")
        pawn.set_actor_location(home, False, True)
        pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_WALKING)
        yield from wait(game, 1.0)
        check("near_viewer_no_glance", bool(get(look, "HasGazeTarget")) and abs(float(get(look, "IdleTurn"))) < 0.05,
              f"gaze={get(look, 'HasGazeTarget')} turn={get(look, 'IdleTurn')}")

        # 2. each gesture, both hands at the web's targets
        gestures = {}
        for kind, name in ((1, "cross"), (2, "pockets"), (3, "stretch")):
            put(look, "IdleAct", 0)
            yield from wait(game, 0.2)
            put(look, "IdleActDur", 100.0 if kind != 3 else sum(IDLE["stretch"][k] for k in ("up", "top", "down")))
            put(look, "IdleActT", 1.3)  # past the blend (and the stretch's rise)
            put(look, "IdleAct", kind)
            yield from wait(game, 0.35)
            now = bones()
            rel = {b: round(now[b].z - now["hips"].z, 1) for b in ("handL", "handR", "head")}
            gestures[name] = {"amt": round(float(get(look, "IdleAmt")), 3), "missCm": reached(), "aboveHipsCm": rel,
                              "alpha": [float(get(look, "HandLAlpha")), float(get(look, "HandRAlpha"))]}
            yield from shot("unreal-peer-" + name)
        result["gestures"] = gestures
        for name, g in gestures.items():
            check(name + "_hands_reach", g["amt"] > 0.95 and max(g["missCm"]) < 6.0 and min(g["alpha"]) > 0.95, json.dumps(g))
        c, p, s = (gestures[n]["aboveHipsCm"] for n in ("cross", "pockets", "stretch"))
        check("gesture_heights", 15 < c["handL"] < c["head"] and abs(p["handL"]) < 15 and s["handL"] > s["head"] - 12,
              json.dumps([c, p, s]))

        # 3. a held thing keeps the arms; a seated player rests no more
        put(look, "IdleAct", 1)
        put(look, "IdleActT", 2.0)
        put(look, "IdleActDur", 100.0)
        apply(held="cup")
        yield from wait(game, 1.5)
        held = {"busy": bool(get(look, "IdleArmsBusy")), "act": int(get(look, "IdleAct")), "amt": float(get(look, "IdleAmt")),
                "alpha": [float(get(look, "HandLAlpha")), float(get(look, "HandRAlpha"))]}
        check("held_thing_keeps_the_arms", held["busy"] and held["act"] == 0 and held["amt"] < 0.01 and held["alpha"][0] < 0.01 and held["alpha"][1] > 0.95,
              json.dumps(held))
        apply(pose=1)
        yield from wait(game, 1.5)
        sat = {"busy": bool(get(look, "IdleArmsBusy")), "live": float(get(look, "IdleLive")), "sway": float(get(look, "IdleSway")),
               "dance": float(avatar.get_editor_property("DanceSway")), "turn": float(get(look, "IdleTurn"))}
        check("seated_rests_no_more", not sat["busy"] and sat["live"] < 0.01 and abs(sat["sway"]) < 0.05 and abs(sat["dance"]) < 0.05
              and abs(sat["turn"]) < 0.01, json.dumps(sat))

        # 4. our own figures
        mirror = yield from wait_for(lambda: next(iter(u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, MIRROR))), None),
                                     "The stock mirror did not stream")
        own = {"mirror": mirror.get_editor_property("Avatar"), "body": mirror.get_editor_property("FirstPersonRest")}
        apply(pose=1)
        controller.set_control_rotation(u.Rotator(yaw=v["unrealYaw"], pitch=0))
        looks = {k: look_of(a) for k, a in own.items()}
        yield from wait(game, 1.5)
        for one in looks.values():
            put(one, "IdleActT", 2.0)
            put(one, "IdleActDur", 100.0)
            put(one, "IdleAct", 1)
        yield from wait(game, 1.0)
        mine = {k: {"amt": float(get(one, "IdleAmt")), "live": float(get(one, "IdleLive")), "turn": float(get(one, "IdleTurn")),
                    "sway": float(get(one, "IdleSway"))} for k, one in looks.items()}
        result["own"] = mine
        check("own_figures_rest", all(m["amt"] > 0.95 and m["live"] > 0.9 for m in mine.values()) and mine["mirror"]["turn"] == 0,
              json.dumps(mine))
        yield from shot("unreal-mirror-cross")
    except Exception as e:
        failures.append(f"exception: {e!r}")
        raise
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_AVATAR_IDLE_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_AVATAR_IDLE_OK")
