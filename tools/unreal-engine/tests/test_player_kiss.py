"""#2995: the Sarah/Olof kiss, our own body in a hug or a kiss, and an embrace let go early, on the ordinary L_Lunden.

The player ("Olof", saved name) stands at the web's start spot and joins a room (BPC_LundenSharedRoom's launcher rows).
Other players arrive through the production receiver (BPC_LundenNetworkPeers.ApplyPeers): Sarah in front (within
KISS.range), Anna beside her, and "Olof B" further off (for a kiss between two other players). With the keyboard's own
presses (Input.+key) and the view on each:
1. Sarah's menu has "pussa Sarah" (src/hug.js playerChoices: a complementary Sarah/Olof pair); Anna's has none;
2. 3 (pussa) writes `shared\\tg\\tp-sarah\\t15`; the room's receipt (`kiss self p-sarah …`) turns Sarah to us and leans
   her in (no arms, the kiss cue, GestureLeanDeg = KISS.lean x reach, the head up), our own figures (mirror image and
   first-person body) kiss too, the sound and the hearts come at contact (SW_LundenKiss, BP_LundenKissHearts), `love`
   counts once; nothing goes to the chat; after KISS.duration all let go; a receipt for a pair that cannot kiss (Anna)
   does nothing;
3. a hug with Sarah: our own figures embrace (both hands, HugArms) and stand (distance - HUG.gap) / 2 nearer to her, the
   first-person body as well; back after HUG.duration;
4. updateHugs: a hug ended early when Sarah walks off past HUG.serverRange, and when she draws a Nerf blaster (`h`);
5. Sarah and Olof B kiss (picture from the side, with the hearts).
#3207: the kiss's head tips up against the lean (the head's tilt against the torso's, measured on the bones), the pout's
material parameter, and the taller partner's hips sinking (Olof B is 195 cm: his KissLift, BP_LundenAvatar.KissDrop and
his hips bone lower by the mouths' difference; a close picture of the pair's faces).
Run:  copy tools\\unreal-engine\\tests\\test_player_kiss.py unreal\\Lunden\\Content\\Python\\   (untracked copy)
      run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_player_kiss
Writes Saved/player-kiss-2995/result.json and, with an RHI, the viewport pictures; logs LUNDEN_PLAYER_KISS_OK.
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
START = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["spawn"]["start"]
MAP = "/Game/Lunden/Maps/L_Lunden"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
PEERS = "/Game/Lunden/Network/BPC_LundenNetworkPeers.BPC_LundenNetworkPeers_C"
SHARED = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom.BPC_LundenSharedRoom_C"
MIRROR = "/Game/Lunden/Avatar/Looks/BP_LundenMirror.BP_LundenMirror_C"
SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
LOOK = "012340100177"
LOOK_TALL = "012340100195"  # #3207: Olof B, 195 cm
OUT = PROJECT / "Saved/player-kiss-2995"
BRIDGE = OUT / "bridge"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
ACTORS = u.get_editor_subsystem(u.EditorActorSubsystem)
H, K = SOCIAL["hug"], SOCIAL["kiss"]

u.AutomationScheduler.set_latent_command_timeout(400)
world = u.EditorLoadingAndSavingUtils.load_map(MAP)
slab = ACTORS.spawn_actor_from_class(u.StaticMeshActor, u.Vector(START["unreal"][0], START["unreal"][1], START["unreal"][2] - 5.0))
slab.static_mesh_component.set_static_mesh(u.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube"))
slab.set_actor_scale3d(u.Vector(8, 8, 0.1))  # (a checkout without the imported world has no ground here)
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "look": LOOK, "checks": {}, "shots": {}}
failures = []
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()


def check(name, ok, detail=""):
    result["checks"][name] = {"ok": bool(ok), "detail": detail}
    u.log(f"LUNDEN_PLAYER_KISS {name}: {'ok' if ok else 'FAILED'} {detail}")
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


def peer_row(frame, pid, name, feet, yaw, pose=0, look=None):
    # Olof's own frame carries his portrait (#3421). The test peers have
    # independent look codes, including the heights used for the kiss.
    f = frame.copy()
    f[2] = look or LOOK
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

        def press(key):
            u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", control)
            yield from seconds(0.15)  # (held over a few frames: at a low frame rate one tick may never see it)
            u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", control)
            yield from seconds(0.25)

        def rows():
            return list(shared.get_editor_property("MenuIds"))

        def sent(text):
            found = [f.read_text(encoding="utf-8-sig", errors="replace") for f in BRIDGE.glob("game-*.csv")]
            return [w for w in found if text in w or text.replace("\t", "\\t") in w]

        def clear_bridge():
            for old in BRIDGE.glob("game-*.csv"):
                old.unlink()

        def shot(name):
            if not RHI:
                return
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            yield from seconds(0.3)
            u.SystemLibrary.execute_console_command(game, f'shot showui filename="{path.as_posix()}" -nosuffix', control)
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 32, "no picture " + name)
            result["shots"][name] = str(path)

        store = u.get_default_object(u.load_class(None, SAVE))
        store.call_method("SetLookCode", (LOOK, game))
        store.call_method("SetPlayerName", ("Olof", game))
        if RHI:
            sky = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
            if sky:
                sky[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14,
                                              "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
                sky[0].call_method("UpdateSky")
        sx, sy, sz = START["unreal"]
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(sx, sy, sz + half + 3), False, True)
        yaw = START["unrealYaw"]
        control.set_control_rotation(u.Rotator(yaw=yaw, pitch=0))
        yield from seconds(1.0)
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))
        frame = network.call_method("LocalFrame").rstrip("\n").split("\n")
        check("own_name", frame[1] == "Olof", f"frame name={frame[1]!r}")
        feet = pawn.get_nav_agent_location()
        ahead, side = u.Rotator(yaw=yaw).get_forward_vector(), u.Rotator(yaw=yaw + 90).get_forward_vector()
        sarah_at = feet + ahead * 110.0
        spots = {"p-sarah": ("Sarah", sarah_at), "p-anna": ("Anna", feet + ahead * 110.0 + side * 120.0),
                 "p-olof": ("Olof B", feet + ahead * 110.0 - side * 115.0)}

        def apply(moved=None):
            at = dict(spots)
            if moved:
                at = {**at, **moved}
            packet = "1\tself\n" + "\n".join(peer_row(frame, pid, name, p, yaw + 180.0, look=LOOK_TALL if pid == "p-olof" else None) for pid, (name, p) in at.items())
            receiver.call_method("ApplyPeers", (packet,))
        apply()
        peer_class = u.load_class(None, PEER)
        figures = yield from wait_for(lambda: (lambda d: d if len(d) == 3 else None)(
            {a.get_editor_property("PeerId"): a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class)}), "No players")
        avatars = {pid: a.get_component_by_class(u.ChildActorComponent).get_editor_property("child_actor") for pid, a in figures.items()}
        yield from wait_for(lambda: all(a and a.get_editor_property("LookCode") in (LOOK, LOOK_TALL) for a in avatars.values()), "Looks not applied")
        shared.call_method("ReadRoomHeader", (["1", "self", "10", "10", "", ""],))
        shared.call_method("ReadRoomEvent", (["conv", "1"],))
        mirror = yield from wait_for(lambda: next(iter(u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, MIRROR))), None),
                                     "The stock mirror did not stream")
        own_mirror = yield from wait_for(lambda: mirror.get_editor_property("Avatar"), "No mirror figure")
        own_body = yield from wait_for(lambda: mirror.get_editor_property("FirstPersonRest"), "No first-person body")
        own_looks = {"mirror": look_of(own_mirror), "body": look_of(own_body)}
        sarah = look_of(avatars["p-sarah"])
        yield from seconds(0.8)
        lines = lambda: list(shared.get_editor_property("ChatLines"))  # noqa: E731

        def aim(pid):
            control.set_control_rotation(u.MathLibrary.find_look_at_rotation(
                camera.get_camera_location(), figures[pid].get_actor_location() + u.Vector(0, 0, 122.0)))

        # 1. the kiss row for the pair only
        aim("p-anna")
        yield from wait_for(lambda: shared.get_editor_property("MenuTarget") == "p-anna", "No menu on Anna", 10)
        yield from seconds(0.3)
        anna_rows = rows()
        aim("p-sarah")
        yield from wait_for(lambda: shared.get_editor_property("MenuTarget") == "p-sarah", "No menu on Sarah", 10)
        yield from seconds(0.3)
        shown = str(shared.get_editor_property("MenuShown"))
        result["menuSarah"] = shown
        check("menu_kiss_row", rows() == ["talk", "hug", "kiss"] and "Pussa Sarah" in shown and anna_rows == ["talk", "hug"],
              f"sarah={rows()} anna={anna_rows} shown={shown!r}")
        yield from shot("unreal-menu-kiss")

        # 2. pussa: the packet, the receipt, both sides' pose, the sound, the hearts, love
        clear_bridge()
        probe = {"joined": shared.get_editor_property("Joined"), "pair": shared.call_method("KissPair", ("Olof", "Sarah")),
                 "ownArmed": shared.call_method("OwnArmed"), "armed": shared.call_method("Armed", ("p-sarah",)),
                 "sel": shared.get_editor_property("MenuSel"), "reasons": list(shared.get_editor_property("MenuReasons"))}
        yield from press("Three")
        asked = sent("shared\tg\tp-sarah\t15")
        probe["lastGreet"] = shared.get_editor_property("LastGreet")
        check("kiss_sent", len(asked) == 1, f"sent={asked} probe={probe}")
        before = avatars["p-sarah"].get_actor_location()
        towards_us = (feet - before)
        towards_us.z = 0
        towards_us = towards_us.normal()
        sarah_fig = sarah.get_editor_property("Figure")
        def tilts(look):
            """#3207: how far (deg, + up) the torso's and the head's forward turned from where they were (component space)."""
            fig = look.get_editor_property("Figure")
            return {b: fig.get_socket_transform(b, u.RelativeTransformSpace.RTS_COMPONENT).rotation for b in ("torso", "head")}

        def tilt_from(rest, now):
            out = {}
            for b in rest:
                f = now[b].rotate_vector(rest[b].unrotate_vector(u.Vector(0, 1, 0)))  # (the figure's component faces +Y)
                out[b] = round(math.degrees(math.asin(max(-1.0, min(1.0, f.z)))), 2)
            return out
        rest_rot = tilts(sarah)
        head_before = u.Vector.dot(sarah_fig.get_socket_location("head") - avatars["p-sarah"].get_actor_location(), towards_us)
        chat_before = len(lines())
        shared.call_method("ReadRoomEvent", (["8", "kiss", "self", "p-sarah", "self:900"],))
        shared.call_method("ReadRoomEvent", (["9", "kiss", "self", "p-sarah", "self:900"],))  # (a duplicate: once)
        # StepGesture caps each frame at 0.25 s. UpdateEmbraces checks the
        # contact event separately every 0.1 s, so either can arrive first.
        def at_contact():
            return float(sarah.get_editor_property("HugAmount")) > 0.999 and list(shared.get_editor_property("EmbStage")) == [2]

        yield from wait_for(at_contact, "The kiss did not reach contact", 10)
        dist = math.hypot(sarah_at.x - feet.x, sarah_at.y - feet.y)
        reach = max(0.0, min(1.0, (dist - K["faceGap"] * 100) / ((K["range"] - K["faceGap"]) * 100)))
        moved = avatars["p-sarah"].get_actor_location()
        toward = feet - before
        toward.z = 0
        step = u.Vector.dot(moved - before, toward.normal())
        facing = u.Vector.dot(avatars["p-sarah"].get_actor_forward_vector(), toward.normal())
        lean = float(sarah.get_editor_property("GestureLeanDeg"))
        want_lean = K["lean"] * reach * 180 / math.pi
        hearts = shared.get_editor_property("KissHearts")
        head_now = u.Vector.dot(sarah_fig.get_socket_location("head") - avatars["p-sarah"].get_actor_location(), towards_us)
        kiss = {"amount": float(sarah.get_editor_property("HugAmount")), "kiss": bool(sarah.get_editor_property("HugKiss")),
                "cue": float(sarah.get_editor_property("CueKiss")), "arms": [float(sarah.get_editor_property("HandLAlpha")),
                                                                               float(sarah.get_editor_property("HandRAlpha"))],
                "leanDeg": round(lean, 2), "wantLeanDeg": round(want_lean, 2), "headPitch": float(sarah.get_editor_property("GestureHeadPitch")),
                "headForwardCm": [round(head_before, 1), round(head_now, 1)],
                "stepCm": round(step, 2), "wantStepCm": round(K["forward"] * 100 * reach, 2), "facing": round(facing, 4), "reach": round(reach, 3),
                "stages": list(shared.get_editor_property("EmbStage")), "loves": shared.get_editor_property("Loves"),
                "hearts": bool(hearts and hearts.get_editor_property("HeartsLive")),
                "own": {k: [float(v.get_editor_property("HugAmount")), bool(v.get_editor_property("HugKiss"))] for k, v in own_looks.items()},
                "chat": lines()[chat_before:]}
        result["kiss"] = kiss
        kiss["tiltUpDeg"] = tilt_from(rest_rot, tilts(sarah))
        kiss["wantHeadOverTorsoDeg"] = round(K["head"] * reach * kiss["amount"] * 180 / math.pi, 2)
        kiss["pout"] = float(sarah.get_editor_property("Mat").get_scalar_parameter_value("Kiss"))
        kiss["lift"] = {"sarah": float(sarah.get_editor_property("KissLift")),
                        "sarahDrop": float(avatars["p-sarah"].get_editor_property("KissDrop")),
                        "own": [float(v.get_editor_property("KissLift")) for v in own_looks.values()],
                        "ownDrop": [float(v.get_owner().get_editor_property("KissDrop")) for v in own_looks.values()]}
        a = kiss["amount"]
        kiss["heartsActor"] = str(hearts.get_path_name()) if hearts else None
        spawned = u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, "/Game/Lunden/Network/Shared/BP_LundenKissHearts.BP_LundenKissHearts_C"))
        kiss["heartsSpawned"] = [[str(x.get_name()), bool(x.get_editor_property("HeartsLive")), len(x.get_editor_property("Hearts"))] for x in spawned]
        kiss["soundRange"] = shared.get_editor_property("KissSoundRange")
        mouth = (feet + sarah_at) * 0.5 + u.Vector(0, 0, K["mouthHeight"] * 100)
        kiss["eyeToMouthCm"] = round((camera.get_camera_location() - mouth).length(), 1)
        kiss["sound"] = str(shared.get_editor_property("KissSound"))
        # the mouth point: the shorter figure's height scale x KISS.mouthHeight (src/ghosts.js look.tall)
        talls = [float(own_mirror.get_editor_property("HeightScale")), float(avatars["p-sarah"].get_editor_property("HeightScale"))]
        kiss["talls"] = talls
        kiss["heartsZ"] = round(hearts.get_actor_location().z, 1) if hearts else None
        kiss["wantHeartsZ"] = round(((feet + figures["p-sarah"].get_actor_location()) * 0.5).z + min(talls) * K["mouthHeight"] * 100, 1)
        check("kiss_pose", a > 0.95 and kiss["kiss"] and abs(kiss["cue"] - a) < 1e-6 and max(kiss["arms"]) == 0
              and abs(lean - want_lean * a) < 0.5 and kiss["headPitch"] < 0 and head_now - head_before > 20 and abs(step - kiss["wantStepCm"] * a) < 1.5 and facing > 0.99,
              json.dumps(kiss))
        check("kiss_effects", kiss["stages"] == [2] and kiss["loves"] == 1 and kiss["hearts"] and not kiss["chat"]
              and abs(kiss["heartsZ"] - kiss["wantHeartsZ"]) < 5, json.dumps(kiss))
        # #3207: the head tips up KISS.head x reach against the torso's lean (web src/avatar.js poseOlof), the pout at the
        # kiss cue. The taller player lowers their hips by the mouths' difference.
        # With Olof's portrait (#3421), the local figures can be taller than Sarah.
        t = kiss["tiltUpDeg"]
        want_lift = (talls[1] - talls[0]) * K["mouthHeight"] * 100
        check("kiss_head_up", t["torso"] < -0.8 * want_lean * a and abs((t["head"] - t["torso"]) - kiss["wantHeadOverTorsoDeg"]) < 6
              and abs(kiss["pout"] - a) < 0.01, json.dumps(kiss))
        def lowered(lift, drop, delta):
            if delta <= 0:
                return lift == 0 and drop == 0
            return abs(lift - delta) < 0.6 and drop > 0

        lifts = kiss["lift"]
        check("kiss_lift", abs(want_lift) > 0.6 and lowered(lifts["sarah"], lifts["sarahDrop"], want_lift)
              and all(lowered(lift, drop, -want_lift) for lift, drop in zip(lifts["own"], lifts["ownDrop"])),
              json.dumps(lifts) + f" want={want_lift:.2f}")
        check("kiss_own_figures", all(x > 0.95 and k for x, k in kiss["own"].values()), json.dumps(kiss["own"]))
        # the first-person view during the kiss: Sarah leaning in, the hearts between us
        control.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), (feet + sarah_at) * 0.5 + u.Vector(0, 0, 150)))
        yield from shot("unreal-kiss-first-person")
        yield from seconds(K["duration"])
        back = (avatars["p-sarah"].get_actor_location() - before).length()
        check("kiss_lets_go", float(sarah.get_editor_property("HugT")) < 0 and back < 1.0 and float(sarah.get_editor_property("GestureLeanDeg")) == 0
              and all(float(v.get_editor_property("HugT")) < 0 for v in own_looks.values()) and not list(shared.get_editor_property("EmbStage")),
              f"offset={back:.2f} stages={list(shared.get_editor_property('EmbStage'))}")
        # a pair that cannot kiss (Olof and Anna): the receipt is ignored
        shared.call_method("ReadRoomEvent", (["10", "kiss", "self", "p-anna", "self:901"],))
        yield from seconds(0.3)
        anna = look_of(avatars["p-anna"])
        check("kiss_needs_pair", float(anna.get_editor_property("HugT")) < 0 and not list(shared.get_editor_property("EmbStage")),
              f"annaT={anna.get_editor_property('HugT')}")

        # 3. a hug with Sarah: our own figures embrace and step in
        aim("p-sarah")
        rest = {k: v.get_owner().get_actor_location() for k, v in own_looks.items()}
        shared.call_method("ReadRoomEvent", (["11", "hug", "p-sarah", "self", "p-sarah:5"],))
        yield from seconds(1.2)
        held = {k: v.get_owner().get_actor_location() for k, v in own_looks.items()}
        own = {}
        for k, v in own_looks.items():
            gap = sarah_at - rest[k]
            gap.z = 0
            own[k] = {"arms": float(v.get_editor_property("HugArms")), "alphaL": float(v.get_editor_property("HandLAlpha")),
                      "stepCm": round(u.Vector.dot(held[k] - rest[k], gap.normal()), 2),
                      "wantCm": round((gap.length() - H["gap"] * 100) / 2, 2)}
        result["ownHug"] = own
        check("own_hug", all(o["arms"] > 0.99 and o["alphaL"] > 0.99 and abs(o["stepCm"] - o["wantCm"]) < 6 for o in own.values()),
              json.dumps(own))
        yield from seconds(H["duration"])
        check("own_hug_lets_go", all(float(v.get_editor_property("HugT")) < 0 and float(v.get_editor_property("HandLAlpha")) == 0
                                     for v in own_looks.values()), "")

        # 4. let go early: Sarah walks off past HUG.serverRange; then Sarah draws a blaster
        shared.call_method("ReadRoomEvent", (["12", "hug", "self", "p-sarah", "self:902"],))
        yield from seconds(0.6)
        running = float(sarah.get_editor_property("HugT"))
        apply({"p-sarah": ("Sarah", feet + ahead * (H["serverRange"] * 100 + 60))})
        yield from seconds(0.5)
        check("walk_off_lets_go", running > 0 and float(sarah.get_editor_property("HugT")) < 0
              and all(float(v.get_editor_property("HugT")) < 0 for v in own_looks.values()) and not list(shared.get_editor_property("EmbStage")),
              f"running={running:.2f} now={sarah.get_editor_property('HugT')} own={[v.get_editor_property('HugT') for v in own_looks.values()]}")
        apply()
        yield from seconds(0.8)
        shared.call_method("ReadRoomEvent", (["13", "hug", "self", "p-sarah", "self:903"],))
        yield from seconds(0.6)
        running = float(sarah.get_editor_property("HugT"))
        receiver.call_method("ReadHeld", (["i", "p-sarah", "nerf"],))
        yield from seconds(0.4)
        check("weapon_lets_go", running > 0 and float(sarah.get_editor_property("HugT")) < 0
              and all(float(v.get_editor_property("HugT")) < 0 for v in own_looks.values()),
              f"running={running:.2f} now={sarah.get_editor_property('HugT')}")
        aim("p-sarah")
        yield from wait_for(lambda: shared.get_editor_property("MenuTarget") == "p-sarah", "No menu on Sarah", 10)
        yield from seconds(0.3)
        reasons = list(shared.get_editor_property("MenuReasons"))
        check("armed_menu", rows() == ["talk", "hug", "kiss"] and reasons[1] and reasons[2], f"rows={rows()} reasons={reasons}")
        receiver.call_method("ReadHeld", (["i", "p-sarah", ""],))

        # 5. Sarah and Olof B kiss, seen from the side
        a0, b0 = avatars["p-sarah"].get_actor_location(), avatars["p-olof"].get_actor_location()
        olof_fig = look_of(avatars["p-olof"]).get_editor_property("Figure")
        hips_before = olof_fig.get_socket_location("hips").z - b0.z
        middle = (a0 + b0) * 0.5
        pawn.set_actor_location(middle - ahead * 230.0 + u.Vector(0, 0, half + 3), False, True)
        yield
        control.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), middle + u.Vector(0, 0, 120.0)))
        yield from seconds(1.5)
        loves_before = shared.get_editor_property("Loves")
        shared.call_method("ReadRoomEvent", (["14", "kiss", "p-olof", "p-sarah", "p-olof:3"],))
        yield from wait_for(at_contact, "The pair's kiss did not reach contact", 10)
        a1, b1 = avatars["p-sarah"].get_actor_location(), avatars["p-olof"].get_actor_location()
        facing = [u.Vector.dot(avatars[x].get_actor_forward_vector(), (o - avatars[x].get_actor_location()).normal())
                  for x, o in (("p-sarah", b1), ("p-olof", a1))]
        olof = look_of(avatars["p-olof"])
        hips_now = olof_fig.get_socket_location("hips").z - b1.z
        tall_b, tall_s = float(avatars["p-olof"].get_editor_property("HeightScale")), float(avatars["p-sarah"].get_editor_property("HeightScale"))
        want = (b0.z + tall_b * K["mouthHeight"] * 100) - (a0.z + tall_s * K["mouthHeight"] * 100)
        result["pairLift"] = {"talls": [tall_s, tall_b], "want": round(want, 2), "olof": float(olof.get_editor_property("KissLift")),
                              "sarah": float(sarah.get_editor_property("KissLift")), "drop": float(avatars["p-olof"].get_editor_property("KissDrop")),
                              "hipsCm": [round(hips_before, 2), round(hips_now, 2)]}
        check("pair_lift", want > 8 and abs(result["pairLift"]["olof"] - want) < 1.0 and result["pairLift"]["sarah"] == 0
              and abs((hips_before - hips_now) - want * float(olof.get_editor_property("CueKiss"))) < 2.5, json.dumps(result["pairLift"]))
        result["pair"] = {"facing": [round(f, 3) for f in facing], "amounts": [float(sarah.get_editor_property("CueKiss")),
                                                                              float(olof.get_editor_property("CueKiss"))],
                          "loves": shared.get_editor_property("Loves")}
        yield from shot("unreal-kiss-players")
        check("pair_kiss", min(facing) > 0.99 and min(result["pair"]["amounts"]) > 0.95 and result["pair"]["loves"] == loves_before,
              json.dumps(result["pair"]))
        # #3207: once more, closer: the pair's faces (the pout, Olof B's lowered hips) from the side
        yield from seconds(K["duration"])
        pawn.set_actor_location(middle - ahead * 75.0 + u.Vector(0, 0, half + 3), False, True)
        yield
        control.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), middle + u.Vector(0, 0, 138.0)))
        yield from seconds(1.0)
        shared.call_method("ReadRoomEvent", (["15", "kiss", "p-olof", "p-sarah", "p-olof:4"],))
        yield from wait_for(at_contact, "The second kiss did not reach contact", 10)
        yield from shot("unreal-kiss-close")
    except Exception as e:
        failures.append(f"exception: {e!r}")
        raise
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str, ensure_ascii=False), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_PLAYER_KISS_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_PLAYER_KISS_OK")
