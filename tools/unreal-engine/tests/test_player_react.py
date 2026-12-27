"""#2996: the BIO reactions (cry, laugh, scream) on our own figures and on other players', on the ordinary L_Lunden.

The player ("Olof", saved name) is put in the clubhouse's BIO (the floor box of measurements.json interaction.clubhouse,
inside BP_LundenCinema's RoomCentre / RoomExtent) and joins a room (BPC_LundenSharedRoom's launcher rows). Three other
players arrive through the production receiver (BPC_LundenNetworkPeers.ApplyPeers) in a row in front of us. With the
keyboard's own presses (Input.+key):
1. InBio is true and the HUD hint was given on entering (ReactInBio);
2. U (laugh) writes `shared\\trx\\t1`, our mirror image and first-person body laugh (ReactKind 1, CueLaugh = ReactAmt, the
   lean and head of src/reactpose.js, both hands at the belly, the mouth open over the talking one) and our line shows in
   the chat; I (scream) within REACT.every s sends nothing;
3. the room's rows `rx <id> <k>` make Sarah cry, Anna laugh and "Olof B" scream (their lines in the chat; the cry bows the
   head and puts the hands at the face, the scream's hands up beside the head); a picture of the three;
4. after REACT.duration everything is back (ReactT < 0, the arms' weights, lean and head 0);
5. outside the BIO, Y sends nothing.
#3210 (gamepad): after 4, injected pad keys: left stick click cries (`rx 0`), Y laughs (`rx 1`), right stick click screams
(`rx 2`), each on our figures; then, having left the BIO, coming back in with the pad last used names the pad's buttons
in the HUD line.
#3210 (voice): the three kinds' baked waves are ReactVoices; with -WithSound our laugh is heard (the submix's recording
over the BIO's quiet before it).
#3210 (hair): in the reaction camera our own body shows its hair, as the mirror image's.
#3210: our own reaction moves the camera (BP_LundenMirror.ReactCam, the view target) out 1.3 m in front of us with our
whole body shown, and back after the reaction; the hips shake (ReactDy into BP_LundenAvatar.KissDrop); the cry's head
goes down against the torso and the laugh's back (#3207's sign of GestureHeadPitch, measured on the bones).
Run:  copy tools\\unreal-engine\\tests\\test_player_react.py unreal\\Lunden\\Content\\Python\\   (untracked copy)
      run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_player_react
Writes Saved/player-react-2996/result.json and, with an RHI, the viewport pictures; logs LUNDEN_PLAYER_REACT_OK.
"""
import json
import math
import struct
import wave
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

SOCIAL = json.loads((REPO / "tools/unreal-engine/avatar-social.json").read_text(encoding="utf-8"))
CLUB = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["clubhouse"]
MAP = "/Game/Lunden/Maps/L_Lunden"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
PEERS = "/Game/Lunden/Network/BPC_LundenNetworkPeers.BPC_LundenNetworkPeers_C"
SHARED = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom.BPC_LundenSharedRoom_C"
MIRROR = "/Game/Lunden/Avatar/Looks/BP_LundenMirror.BP_LundenMirror_C"
SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
TASKS = "/Game/Lunden/Tasks/BPC_LundenTasks.BPC_LundenTasks_C"
LOOK = "012340100177"
OUT = PROJECT / "Saved/player-react-2996"
BRIDGE = OUT / "bridge"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
R = SOCIAL["react"]
DEG = 180.0 / math.pi

u.AutomationScheduler.set_latent_command_timeout(400)
world = u.EditorLoadingAndSavingUtils.load_map(MAP)
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "look": LOOK, "checks": {}, "shots": {}}
failures = []
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
SOUND = "-nosound" not in u.SystemLibrary.get_command_line().lower()  # run-tests.ps1 -WithSound
VOICE = json.loads((REPO / "tools/unreal-engine/voice/react-voice.json").read_text(encoding="utf-8-sig"))


def check(name, ok, detail=""):
    result["checks"][name] = {"ok": bool(ok), "detail": detail}
    u.log(f"LUNDEN_PLAYER_REACT {name}: {'ok' if ok else 'FAILED'} {detail}")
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


def energy(path):
    """RMS and peak of a recorded wave (test_new_year_glasses.py)."""
    with wave.open(str(path), "rb") as w:
        n, width = w.getnframes(), w.getsampwidth()
        raw = w.readframes(n)
    values = struct.unpack(f"<{len(raw) // 4}f", raw) if width == 4 else [v / 32768 for v in struct.unpack(f"<{len(raw) // 2}h", raw)]
    return {"rms": round(math.sqrt(sum(v * v for v in values) / max(1, len(values))), 5),
            "peak": round(max((abs(v) for v in values), default=0.0), 4), "frames": n}


def wav_seconds(path):
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / w.getframerate()


def hair(avatar):
    """#3210: what the figure's head and hair show: each piece's mesh, visibility, the head bone's hiding and scale and the
    hair's morphs (hair_long / hair_short / hair_hat)."""
    look = look_of(avatar)
    rows = []
    for c in [look.get_editor_property("Figure")] + list(look.get_editor_property("PieceComps")):
        mesh = c.get_editor_property("skeletal_mesh_asset")
        if not mesh:
            continue
        names = [str(n) for n in mesh.get_all_morph_target_names() if str(n).startswith("hair_")]
        rows.append({"mesh": mesh.get_name(), "visible": c.is_visible() and not c.get_editor_property("hidden_in_game"),
                     "headHidden": c.is_bone_hidden_by_name("head"),
                     "headScale": round(c.get_socket_transform("head", u.RelativeTransformSpace.RTS_WORLD).scale3d.z, 3),
                     "morphs": {n: round(c.get_morph_target(n), 3) for n in names}})
    return rows


def peer_row(frame, pid, name, feet, yaw, pose=0):
    f = list(frame)
    f[3:6] = [f"{v:.2f}" for v in (feet.x, feet.y, feet.z)]
    f[6] = f"{yaw:.2f}"
    f[8], f[9] = "0", str(pose)
    return "\t".join([pid, name, *f[2:9], "0", *f[9:]])


def state(look):
    v = lambda n: float(look.get_editor_property(n))  # noqa: E731
    return {"t": round(v("ReactT"), 3), "kind": int(look.get_editor_property("ReactKind")), "amt": round(v("ReactAmt"), 3),
            "cues": [round(v(n), 3) for n in ("CueCry", "CueLaugh", "CueScream")], "lean": round(v("GestureLeanDeg"), 2),
            "head": round(v("GestureHeadPitch"), 2), "mouth": round(v("ReactMouth"), 3), "mouthValue": round(v("MouthValue"), 3),
            "alpha": [round(v("HandLAlpha"), 3), round(v("HandRAlpha"), 3)],
            "targetL": [round(c, 1) for c in (look.get_editor_property("HandLTarget").x, look.get_editor_property("HandLTarget").y,
                                              look.get_editor_property("HandLTarget").z)]}


def posed(s, kind):
    """src/reactpose.js: the cue of the kind at the blend, the lean K.lean x amt (the laugh's own sway 0.05 rad on top),
    the head K.head x amt within its wobble, both hands at the blend (as the web's mixHand)."""
    K = R["kinds"][kind]
    a = s["amt"]
    sway = 0.05 * DEG if kind == 1 else 0.0
    wobble = {0: 0.05, 1: 0.06, 2: 0.03}[kind] * DEG
    return (s["kind"] == kind and a > 0.3 and abs(s["cues"][kind] - a) < 1e-3 and sum(s["cues"]) - s["cues"][kind] == 0
            and abs(s["lean"] + K["lean"] * DEG * a) <= sway * a + 0.05 and abs(s["head"] + K["head"] * DEG * a) <= wobble * a + 0.05
            and min(s["alpha"]) >= a - 1e-3 and s["mouth"] > 0.1 and s["mouthValue"] >= s["mouth"] - 1e-3)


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
            yield from seconds(0.15)
            u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", control)
            yield from seconds(0.25)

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
            yield from seconds(0.3)
            u.SystemLibrary.execute_console_command(game, f'shot showui filename="{path.as_posix()}" -nosuffix', control)
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 32, "no picture " + name)
            result["shots"][name] = str(path)

        # #3265: the BIO's floor and BP_LundenCinema come from build_clubhouse.py ... build_cinema.py on the kvarteret
        # interaction level; a standalone build_interaction.py run drops them, and the player would then fall through
        # the absent floor. Say so at once instead of failing later on InBio.
        yield from wait_for(lambda: u.GameplayStatics.get_all_actors_with_tag(game, "cinema:2677:listener"),
                            "The clubhouse's BIO is not built in this checkout (no cinema:2677 actor): run sync-import.ps1, "
                            "or build_clubhouse.py ... build_cinema.py after build_interaction.py", 30.0)
        store = u.get_default_object(u.load_class(None, SAVE))
        store.call_method("SetLookCode", (LOOK, game))
        store.call_method("SetPlayerName", ("Olof", game))
        floor = next(row for row in CLUB["boxes"] if row["role"] == "floor")
        centre = (u.Vector(*floor["min"]) + u.Vector(*floor["max"])) / 2
        spot = u.Vector(centre.x - 600, centre.y - 160, floor["max"][2])  # the BIO's central aisle (test_cinema_shared.py)
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(spot + u.Vector(0, 0, half + 5), False, True)
        yaw = 0.0
        control.set_control_rotation(u.Rotator(yaw=yaw, pitch=0))
        yield from seconds(1.5)
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))
        frame = network.call_method("LocalFrame").rstrip("\n").split("\n")
        check("own_name", frame[1] == "Olof", f"frame name={frame[1]!r}")
        feet = pawn.get_nav_agent_location()
        result["feet"] = [round(feet.x, 1), round(feet.y, 1), round(feet.z, 1)]
        ahead, side = u.Rotator(yaw=yaw).get_forward_vector(), u.Rotator(yaw=yaw + 90).get_forward_vector()
        spots = {"p-sarah": ("Sarah", feet + ahead * 220.0 - side * 90.0), "p-anna": ("Anna", feet + ahead * 220.0),
                 "p-olof": ("Olof B", feet + ahead * 220.0 + side * 90.0)}
        packet = "1\tself\n" + "\n".join(peer_row(frame, pid, name, p, yaw + 180.0) for pid, (name, p) in spots.items())
        receiver.call_method("ApplyPeers", (packet,))
        peer_class = u.load_class(None, PEER)
        figures = yield from wait_for(lambda: (lambda d: d if len(d) == 3 else None)(
            {a.get_editor_property("PeerId"): a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class)}), "No players")
        avatars = {pid: a.get_component_by_class(u.ChildActorComponent).get_editor_property("child_actor") for pid, a in figures.items()}
        yield from wait_for(lambda: all(a and a.get_editor_property("LookCode") == LOOK for a in avatars.values()), "Looks not applied")
        shared.call_method("ReadRoomHeader", (["1", "self", "10", "10", "", ""],))
        mirror = yield from wait_for(lambda: next(iter(u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, MIRROR))), None),
                                     "The stock mirror did not stream")
        own_mirror = yield from wait_for(lambda: mirror.get_editor_property("Avatar"), "No mirror figure")
        own_body = yield from wait_for(lambda: mirror.get_editor_property("FirstPersonRest"), "No first-person body")
        own = {"mirror": look_of(own_mirror), "body": look_of(own_body)}
        lines = lambda: list(shared.get_editor_property("ChatLines"))  # noqa: E731

        # 1. in the BIO, the hint given
        yield from seconds(0.5)
        check("in_bio", shared.call_method("InBio") and shared.get_editor_property("ReactInBio"),
              f"in={shared.call_method('InBio')} hinted={shared.get_editor_property('ReactInBio')} hint={shared.get_editor_property('ReactHint')!r}")

        # #3210: the lines' voices are the baked waves, one per kind, at their own length
        voices = list(shared.get_editor_property("ReactVoices"))
        result["voices"] = [{"name": v.get_name() if v else None, "seconds": round(v.get_editor_property("duration"), 3) if v else 0,
                             "wave": round(wav_seconds(REPO / "tools/unreal-engine/voice" / k["file"]), 3)} for v, k in zip(voices, VOICE["kinds"])]
        check("voice_waves", len(voices) == len(R["kinds"]) == len(VOICE["kinds"])
              and all(r["name"] == "SW_LundenReactVoice" + k["id"].capitalize() and abs(r["seconds"] - r["wave"]) < 0.05
                      for r, k in zip(result["voices"], R["kinds"])), json.dumps(result["voices"]))
        mixer = u.AudioMixerLibrary

        def recording(name):
            target = OUT / (name + ".wav")
            target.unlink(missing_ok=True)
            mixer.stop_recording_output(game, u.AudioRecordingExportType.WAV_FILE, name, str(OUT))
            end = time.monotonic() + 8
            while not (target.is_file() and target.stat().st_size > 1000) and time.monotonic() < end:
                yield
            yield from seconds(0.1)
            return energy(target) if target.is_file() else {"rms": 0.0, "peak": 0.0, "noData": True}

        if SOUND:  # the BIO's quiet before our laugh
            mixer.start_recording_output(game, 3.0)
            yield from seconds(1.0)
            result["quiet"] = yield from recording("react-quiet")

        # 2. U: our laugh; I too soon after it sends nothing
        clear_bridge()
        chat_before = len(lines())
        if SOUND:
            mixer.start_recording_output(game, 3.0)
        yield from press("U")
        laughed = sent("shared\trx\t1")
        yield from seconds(0.8)
        mine = {k: state(v) for k, v in own.items()}
        if SOUND:  # #3210: our laugh is heard (the voice, over the quiet)
            result["laughVoice"] = yield from recording("react-own-laugh-voice")
            check("own_voice", result["laughVoice"]["rms"] > max(0.003, 4 * result["quiet"]["rms"]),
                  json.dumps({"quiet": result["quiet"], "laugh": result["laughVoice"]}))
        # #3210: our own hair in the reaction camera: the body wears the mirror image's pieces (the hair piece among them,
        # its morphs the same), all shown, the head bone neither hidden nor scaled away
        result["hair"] = {"body": hair(own_body), "mirror": hair(own_mirror)}
        tresses = [r for r in result["hair"]["body"] if r["morphs"]]
        check("own_hair", result["hair"]["body"] == result["hair"]["mirror"] and tresses
              and all(r["visible"] and not r["headHidden"] and r["headScale"] > 0.9 for r in result["hair"]["body"]),
              json.dumps(result["hair"]))
        result["ownLaugh"] = mine
        check("own_laugh_sent", len(laughed) == 1 and lines()[chat_before:] == ["Olof: " + R["kinds"][1]["line"]],
              f"sent={laughed} chat={lines()[chat_before:]}")
        check("own_laugh_pose", all(posed(s, 1) for s in mine.values()), json.dumps(mine))
        # #3210: the reaction camera: the view on BP_LundenMirror's ReactCam, ~1.3 m in front of us, our whole body shown
        rc = mirror.get_editor_property("ReactCam")
        cam_at = camera.get_camera_location()
        pfeet = pawn.get_nav_agent_location()
        ahead_cm = u.Vector.dot(cam_at - pfeet, u.Rotator(yaw=yaw).get_forward_vector())
        result["reactCam"] = {"on": bool(mirror.get_editor_property("ReactCamOn")), "view": str(control.get_view_target().get_name()),
                              "aheadCm": round(ahead_cm, 1), "upCm": round(cam_at.z - pfeet.z, 1),
                              "whole": bool(mirror.get_editor_property("SelfAllShown"))}
        check("react_camera", rc is not None and result["reactCam"]["on"] and control.get_view_target() == rc
              and abs(ahead_cm - 130) < 10 and abs(result["reactCam"]["upCm"] - 141) < 10 and result["reactCam"]["whole"],
              json.dumps(result["reactCam"]))
        yield from shot("unreal-react-camera")
        control.set_control_rotation(u.Rotator(yaw=yaw, pitch=-70))
        yield from shot("unreal-react-own-laugh")
        control.set_control_rotation(u.Rotator(yaw=yaw, pitch=0))
        clear_bridge()
        yield from press("I")
        check("react_every", not sent("shared\trx\t2") and int(own["mirror"].get_editor_property("ReactKind")) == 1,
              f"sent={sent('shared' + chr(9) + 'rx' + chr(9) + '2')}")

        # 3. the room's rows: Sarah cries, Anna laughs, Olof B screams
        def rots(a):
            fig = look_of(a).get_editor_property("Figure")
            return {b: fig.get_socket_transform(b, u.RelativeTransformSpace.RTS_COMPONENT).rotation for b in ("torso", "head")}

        def head_over_torso(rest, now):
            up = {}
            for b in rest:
                f = now[b].rotate_vector(rest[b].unrotate_vector(u.Vector(0, 1, 0)))
                up[b] = math.degrees(math.asin(max(-1.0, min(1.0, f.z))))
            return round(up["head"] - up["torso"], 2)
        rest_rot = {pid: rots(a) for pid, a in avatars.items()}
        chat_before = len(lines())
        for seq, (pid, kind) in enumerate((("p-sarah", 0), ("p-anna", 1), ("p-olof", 2))):
            shared.call_method("ReadRoomEvent", ([str(20 + seq), "rx", pid, str(kind)],))
        yield from seconds(0.9)
        peers = {pid: state(look_of(a)) for pid, a in avatars.items()}
        result["peers"] = peers
        # #3210: the cry's head down against the torso, the laugh's back (+ up); the hips shake (ReactDy -> KissDrop)
        tilt = {pid: head_over_torso(rest_rot[pid], rots(a)) for pid, a in avatars.items()}
        result["headOverTorsoDeg"] = tilt
        check("peer_heads", tilt["p-sarah"] < -10 and tilt["p-anna"] > 10, json.dumps(tilt))
        shake = []
        for _ in range(6):
            sl = look_of(avatars["p-sarah"])
            dy = float(sl.get_editor_property("ReactDy"))
            drop = float(avatars["p-sarah"].get_editor_property("KissDrop"))
            shake.append([round(dy * 100, 3), round(drop, 3), round(-dy * 100 / sl.get_editor_property("FigureScale").z, 3)])
            yield
        result["sarahShakeCm"] = shake
        check("peer_hips_shake", max(abs(x[0]) for x in shake) > 0.3 * R["kinds"][0]["shake"] * 100
              and all(abs(x[1] - x[2]) < 0.02 for x in shake), json.dumps(shake))
        hips = {}
        for pid, a in avatars.items():
            fig = look_of(a).get_editor_property("Figure")
            sh = fig.get_socket_transform("shoulderR", u.RelativeTransformSpace.RTS_COMPONENT).translation
            hips[pid] = round(look_of(a).get_editor_property("HandLTarget").z - sh.z, 1)
        result["handAboveShoulderCm"] = hips
        want = [f"{n}: {R['kinds'][k]['line']}" for n, k in (("Sarah", 0), ("Anna", 1), ("Olof B", 2))]
        check("peer_lines", lines()[chat_before:] == want, f"chat={lines()[chat_before:]}")
        check("peer_poses", posed(peers["p-sarah"], 0) and posed(peers["p-anna"], 1) and posed(peers["p-olof"], 2)
              and peers["p-sarah"]["head"] > 10 and peers["p-anna"]["head"] < -10, json.dumps(peers))
        # the hands' heights against the shoulder: the cry's at the face (hips + 0.58 m), the laugh's at the belly (+ 0.28 m),
        # the scream's beside the head (+ 0.80 m); the web's shoulder sits at hips + 0.55 m
        sh_hip = SOCIAL["wave"]["shoulder"][1] - R["hip"] + R["hipDrop"]
        want_up = {pid: round((R["kinds"][k]["hands"]["L"]["at"][1] - sh_hip) * 100, 1) for pid, k in (("p-sarah", 0), ("p-anna", 1), ("p-olof", 2))}
        result["wantHandAboveShoulderCm"] = want_up
        check("peer_hands", all(abs(hips[p] - want_up[p]) < 12 for p in hips), f"got={hips} want={want_up}")
        control.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), feet + ahead * 220.0 + u.Vector(0, 0, 110)))
        yield from shot("unreal-react-players")

        # 4. all back after REACT.duration
        yield from seconds(R["duration"])
        back = {k: state(look_of(v)) for k, v in avatars.items()} | {k: state(v) for k, v in own.items()}
        result["back"] = back
        result["reactCamBack"] = {"on": bool(mirror.get_editor_property("ReactCamOn")), "view": str(control.get_view_target().get_name()),
                                  "whole": bool(mirror.get_editor_property("SelfAllShown")),
                                  "drop": float(avatars["p-sarah"].get_editor_property("KissDrop"))}
        check("react_camera_back", not result["reactCamBack"]["on"] and control.get_view_target() == pawn
              and not result["reactCamBack"]["whole"] and result["reactCamBack"]["drop"] == 0, json.dumps(result["reactCamBack"]))
        check("react_ends", all(s["t"] < 0 and s["amt"] == 0 and s["alpha"] == [0.0, 0.0] and s["lean"] == 0 and s["head"] == 0
                                and sum(s["cues"]) == 0 for s in back.values()), json.dumps(back))

        # 4b. #3210: the gamepad's three buttons
        pad = {}
        for key, kind in (("Gamepad_LeftThumbstick", 0), ("Gamepad_FaceButton_Top", 1), ("Gamepad_RightThumbstick", 2)):
            yield from seconds(max(R["every"] - R["duration"], 0.0) + 0.2)
            clear_bridge()
            yield from press(key)
            went = sent(f"shared\trx\t{kind}")
            yield from seconds(0.6)
            pad[key] = {"sent": len(went), "mirror": state(own["mirror"]), "body": state(own["body"])}
            yield from shot("unreal-react-pad-" + ("cry", "laugh", "scream")[kind])  # the reaction camera's view
            yield from seconds(R["duration"])
        result["pad"] = pad
        check("pad_reactions", all(row["sent"] == 1 and posed(row["mirror"], k) and posed(row["body"], k)
                                   for k, row in enumerate(pad.values())), json.dumps(pad))

        # 5. outside the BIO no reaction goes out
        pawn.set_actor_location(spot + u.Vector(0, 3000, half + 5000), False, True)
        yield from seconds(0.5)
        clear_bridge()
        yield from press("Y")
        check("outside_bio", not shared.call_method("InBio") and not sent("shared\trx\t0") and not shared.get_editor_property("ReactInBio"),
              f"in={shared.call_method('InBio')} sent={len(list(BRIDGE.glob('game-*.csv')))}")

        # 6. #3210: back in with the pad used last: the HUD line names its buttons
        tasks = control.get_component_by_class(u.load_class(None, TASKS))
        yield from press("Gamepad_FaceButton_Top")  # outside: no reaction, only the device
        said_before = len(tasks.get_editor_property("Said"))
        pawn.set_actor_location(spot + u.Vector(0, 0, half + 5), False, True)
        yield from seconds(1.0)
        said = [str(x) for x in tasks.get_editor_property("Said")][said_before:]
        want_hint = str(shared.get_editor_property("ReactPadHint"))
        check("pad_hint", shared.call_method("PadActive") and want_hint in said and "spakklick" in want_hint,
              f"said={said} want={want_hint!r}")
        yield from shot("unreal-react-pad-hint")
    except Exception as e:
        failures.append(f"exception: {e!r}")
        raise
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str, ensure_ascii=False), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_PLAYER_REACT_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_PLAYER_REACT_OK")
