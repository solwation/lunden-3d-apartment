"""#3224: the room's sip / bite sound events (#2160): ours go out, other players' raise their figure's arm to the mouth.

On the ordinary L_Lunden the player joins a room (BPC_LundenSharedRoom's launcher rows) and two other players arrive through
the production receiver (BPC_LundenNetworkPeers.ApplyPeers) in front of us.
1. Our own: a bite of the hob's fried egg and of the oven's fries (BP_LundenHob.BiteEgg, src/cooking.js eat: sfx.mouth('bite')) writes
   `shared\\tsnd\\tbite`; a sip within SOUNDS.every s after it sends nothing (src/ghosts.js sound), a sip after it does.
2. The room's rows `snd <id> sip` / `snd <id> bite` start Sarah's sip and Anna's bite (src/ghosts.js startMouth): at the
   top of the move the right wrist's IK target is MOUTH's hand (figure frame) at full weight, the hand bone reaches it,
   the head tips back by MOUTH.head and the torso leans back by MOUTH.lean (GestureHeadPitch / GestureLeanDeg < 0); a
   picture of both.
3. After the move everything is back (MouthT < 0, the right arm's weight, head and lean 0); a `bell` row moves nothing.
Run:  copy tools\\unreal-engine\\tests\\test_player_mouth.py unreal\\Lunden\\Content\\Python\\   (untracked copy)
      run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_player_mouth
Writes Saved/player-mouth-3224/result.json and, with an RHI, a picture; logs LUNDEN_PLAYER_MOUTH_OK.
"""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

SOCIAL = json.loads((REPO / "tools/unreal-engine/avatar-social.json").read_text(encoding="utf-8"))
MAP = "/Game/Lunden/Maps/L_Lunden"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
PEERS = "/Game/Lunden/Network/BPC_LundenNetworkPeers.BPC_LundenNetworkPeers_C"
SHARED = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom.BPC_LundenSharedRoom_C"
HOB = "/Game/Lunden/Kitchen/BP_LundenHob.BP_LundenHob_C"
OVEN = "/Game/Lunden/Kitchen/BP_LundenOven.BP_LundenOven_C"
SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
LOOK = "012340100177"
OUT = PROJECT / "Saved/player-mouth-3224"
BRIDGE = OUT / "bridge"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
MO = {k["id"]: k for k in SOCIAL["mouth"]["kinds"]}
DEG = 180.0 / math.pi

u.AutomationScheduler.set_latent_command_timeout(400)
world = u.EditorLoadingAndSavingUtils.load_map(MAP)
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "shots": {}}
failures = []
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()


def check(name, ok, detail=""):
    result["checks"][name] = {"ok": bool(ok), "detail": detail}
    u.log(f"LUNDEN_PLAYER_MOUTH {name}: {'ok' if ok else 'FAILED'} {detail}")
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


def look_of(avatar):
    return [c for c in avatar.get_components_by_class(u.ActorComponent) if c.get_name() == "Look"][0]


def peer_row(frame, pid, name, feet, yaw, pose=0):
    f = list(frame)
    f[3:6] = [f"{v:.2f}" for v in (feet.x, feet.y, feet.z)]
    f[6] = f"{yaw:.2f}"
    f[8], f[9] = "0", str(pose)
    return "\t".join([pid, name, *f[2:9], "0", *f[9:]])


def state(look):
    v = lambda n: float(look.get_editor_property(n))  # noqa: E731
    t = look.get_editor_property("HandRTarget")
    fig = look.get_editor_property("Figure")
    hand = fig.get_socket_transform("handR", u.RelativeTransformSpace.RTS_COMPONENT).translation
    return {"t": round(v("MouthT"), 3), "kind": int(look.get_editor_property("MouthKind")), "w": round(v("MouthW"), 3),
            "alpha": round(v("HandRAlpha"), 3), "head": round(v("GestureHeadPitch"), 2), "lean": round(v("GestureLeanDeg"), 2),
            "target": [round(t.x, 1), round(t.y, 1), round(t.z, 1)], "hand": [round(hand.x, 1), round(hand.y, 1), round(hand.z, 1)]}


def posed(s, kind):
    """src/avatarmouth.js at the top of the move: full weight, MOUTH's hand (web x left, y up, z forward -> component x, y=z,
    z=y in cm), the head back by `head` and the torso back by `lean` (- in Unreal's + bows / leans forward)."""
    M = MO[kind]
    want = [M["hand"][0] * 100, M["hand"][2] * 100, M["hand"][1] * 100]
    return (s["kind"] == (1 if kind == "bite" else 0) and s["w"] > 0.95 and abs(s["alpha"] - s["w"]) < 1e-3
            and all(abs(a - b) < 0.5 for a, b in zip(s["target"], want))
            and abs(s["head"] + M["head"] * DEG * s["w"]) < 0.2 and abs(s["lean"] + M["lean"] * DEG * s["w"]) < 0.2)


original = save_isolation.isolate()


@u.AutomationScheduler.add_latent_command
def run():
    try:
        OUT.mkdir(parents=True, exist_ok=True)
        BRIDGE.mkdir(parents=True, exist_ok=True)
        LEVELS.editor_request_begin_play()
        game = yield from wait_for(EDITOR.get_game_world, "No PIE world", 60.0)
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(game, 0), "No production pawn")
        control = pawn.get_controller()
        camera = u.GameplayStatics.get_player_camera_manager(game, 0)
        network, receiver, shared = (pawn.get_component_by_class(u.load_class(None, p)) for p in (NETWORK, PEERS, SHARED))
        clock = lambda: u.GameplayStatics.get_time_seconds(game)  # noqa: E731

        def seconds(n):
            end = clock() + n
            yield from wait_for(lambda: clock() >= end, "PIE stopped advancing", n + 30)

        def sent(text):
            found = [f.read_text(encoding="utf-8-sig", errors="replace") for f in BRIDGE.glob("game-*.csv")]
            return [w for w in found if text.replace("\t", "\\t") in w or text in w]

        def clear_bridge():
            for old in BRIDGE.glob("game-*.csv"):
                old.unlink()

        def shot(name):
            if not RHI:
                return
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            yield from seconds(0.2)
            u.SystemLibrary.execute_console_command(game, f'shot filename="{path.as_posix()}" -nosuffix', control)
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 32, "no picture " + name)
            result["shots"][name] = str(path)

        for sky in u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky"):  # (daylight for the picture)
            sky.set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Year": 2026, "Month": 6, "Day": 15,
                                       "Hour": 13.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
            sky.call_method("UpdateSky")
        store = u.get_default_object(u.load_class(None, SAVE))
        store.call_method("SetLookCode", (LOOK, game))
        store.call_method("SetPlayerName", ("Olof", game))
        yaw = float(control.get_control_rotation().yaw)
        control.set_control_rotation(u.Rotator(yaw=yaw, pitch=0))
        yield from seconds(1.5)
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))
        frame = network.call_method("LocalFrame").rstrip("\n").split("\n")
        feet = pawn.get_nav_agent_location()
        ahead, side = u.Rotator(yaw=yaw).get_forward_vector(), u.Rotator(yaw=yaw + 90).get_forward_vector()
        spots = {"p-sarah": ("Sarah", feet + ahead * 200.0 - side * 50.0), "p-anna": ("Anna", feet + ahead * 200.0 + side * 50.0)}
        packet = "1\tself\n" + "\n".join(peer_row(frame, pid, name, p, yaw + 180.0) for pid, (name, p) in spots.items())
        receiver.call_method("ApplyPeers", (packet,))
        peer_class = u.load_class(None, PEER)
        figures = yield from wait_for(lambda: (lambda d: d if len(d) == 2 else None)(
            {a.get_editor_property("PeerId"): a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class)}), "No players")
        avatars = {pid: a.get_component_by_class(u.ChildActorComponent).get_editor_property("child_actor") for pid, a in figures.items()}
        yield from wait_for(lambda: all(a and a.get_editor_property("LookCode") == LOOK for a in avatars.values()), "Looks not applied")
        shared.call_method("ReadRoomHeader", (["1", "self", "10", "10", "", ""],))
        yield from seconds(0.5)

        # 1. our own bite (the hob's fried egg), a sip too soon after it, a sip later
        hob = yield from wait_for(lambda: next(iter(u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, HOB))), None),
                                  "No BP_LundenHob")
        clear_bridge()
        before = int(shared.get_editor_property("MouthsSent"))
        hob.call_method("BiteEgg")
        yield from seconds(0.15)
        bitten = sent("shared\tsnd\tbite")
        early = shared.call_method("SendMouth", ("sip",))
        yield from seconds(0.15)
        too_soon = sent("shared\tsnd\tsip")
        check("own_bite_sent", len(bitten) == 1 and int(shared.get_editor_property("MouthsSent")) == before + 1
              and shared.get_editor_property("LastMouth") == "bite", f"sent={bitten}")
        check("own_pace", not early and not too_soon, f"early={early} sent={too_soon}")
        yield from seconds(SOCIAL["mouth"]["every"])
        later = shared.call_method("SendMouth", ("sip",))
        yield from seconds(0.15)
        check("own_sip_later", later and len(sent("shared\tsnd\tsip")) == 1, f"returned={later}")
        check("no_other_kind", not shared.call_method("SendMouth", ("bell",)))
        # a bite of the oven's fries (BP_LundenOven.EatOven, src/fries.js: sfx.mouth('bite'); the fish finger shares the path)
        oven = next(iter(u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, OVEN))), None)
        fries = oven.get_editor_property("FriesBunches")[0] if oven else None
        yield from seconds(SOCIAL["mouth"]["every"])
        clear_bridge()
        eaten = oven.call_method("EatOven", (fries,)) if fries else None
        yield from seconds(0.15)
        check("own_fries_bite", fries is not None and len(sent("shared\tsnd\tbite")) == 1, f"fries={fries} returned={eaten}")

        # 2. the room's rows: Sarah sips, Anna bites; at the top of each move
        rest = {pid: state(look_of(a)) for pid, a in avatars.items()}
        result["rest"] = rest
        seen = int(shared.get_editor_property("MouthsSeen"))
        shared.call_method("ReadRoomEvent", (["40", "snd", "p-sarah", "sip"],))
        shared.call_method("ReadRoomEvent", (["41", "snd", "p-anna", "bite"],))
        check("rows_read", int(shared.get_editor_property("MouthsSeen")) == seen + 2)
        yield from seconds(MO["bite"]["dur"] / 2)
        anna = state(look_of(avatars["p-anna"]))
        yield from seconds(MO["sip"]["dur"] / 2 - MO["bite"]["dur"] / 2)
        sarah = state(look_of(avatars["p-sarah"]))
        result["top"] = {"p-sarah": sarah, "p-anna": anna}
        check("sip_pose", posed(sarah, "sip"), json.dumps(sarah))
        check("bite_pose", posed(anna, "bite"), json.dumps(anna))
        reach = {pid: round(math.dist(s["hand"], s["target"]), 1) for pid, s in result["top"].items()}
        result["handToTargetCm"] = reach
        check("hand_at_mouth", all(d < 8 for d in reach.values()), json.dumps(reach))
        control.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), feet + ahead * 200.0 + u.Vector(0, 0, 120)))
        shared.call_method("ReadRoomEvent", (["42", "snd", "p-sarah", "sip"],))
        shared.call_method("ReadRoomEvent", (["43", "snd", "p-anna", "bite"],))
        yield from seconds(MO["bite"]["dur"] / 2 - 0.2)
        yield from shot("unreal-mouth-players")

        # 3. all back after the move; a bell row moves nothing
        yield from seconds(MO["sip"]["dur"] + 0.3)
        back = {pid: state(look_of(a)) for pid, a in avatars.items()}
        result["back"] = back
        check("mouth_ends", all(s["t"] < 0 and s["w"] == 0 and s["alpha"] == 0 and s["head"] == 0 and s["lean"] == 0 for s in back.values()),
              json.dumps(back))
        seen = int(shared.get_editor_property("MouthsSeen"))
        shared.call_method("ReadRoomEvent", (["44", "snd", "p-sarah", "bell"],))
        yield from seconds(0.3)
        check("bell_ignored", int(shared.get_editor_property("MouthsSeen")) == seen
              and float(look_of(avatars["p-sarah"]).get_editor_property("MouthT")) < 0)
    except Exception as e:
        failures.append(f"exception: {e!r}")
        raise
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str, ensure_ascii=False), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_PLAYER_MOUTH_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_PLAYER_MOUTH_OK")
