"""#3238: New Year shared-room toast, auto-reply (no ping-pong), Olof's car reply, and late-join shared clock alignment
in PIE (-WithRhi) using the real world-time.csv + peers.csv / game-*.csv launcher bridge.

Run with:
  copy tools\\unreal-engine\\tests\\test_new_year_shared_toast.py unreal\\Lunden\\Content\\Python\\   (untracked copy)
  run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_new_year_shared_toast -ExtraArgs "-LundenPlayersBridge=<dir>"
Writes Saved/NewYearSharedToast3238/result.json and RHI screenshots; logs LUNDEN_NEW_YEAR_SHARED_TOAST_OK.
"""
import codecs
import csv
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

C = json.loads((REPO / "tools/unreal-engine/newyear-contract.json").read_text(encoding="utf-8"))
CAR_SPEC = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["car"]
MAP = "/Game/Lunden/Maps/L_Lunden"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
PEERS = "/Game/Lunden/Network/BPC_LundenNetworkPeers.BPC_LundenNetworkPeers_C"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
SHARED = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom.BPC_LundenSharedRoom_C"
SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
OLOF = "/Game/Lunden/Generated/Car/Olof/BP_LundenOlof.BP_LundenOlof_C"
CAR = "/Game/Lunden/Generated/Car/BP_LundenCar.BP_LundenCar_C"
LOOK = "012340100177"
OUT = PROJECT / "Saved/NewYearSharedToast3238"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(560)


def ms(value):
    return round(value.timestamp() * 1000)


def civil(text):
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc)


def peer_row(frame, pid, name, feet, yaw):
    f = list(frame)
    f[3:6] = [f"{v:.2f}" for v in (feet.x, feet.y, feet.z)]
    f[6] = f"{yaw:.2f}"
    f[8], f[9] = "0", "0"
    return "\t".join([pid, name, *f[2:9], "0", *f[9:]])


def write_peers_csv(path, packet_text, shared_text):
    escapes = [("\\", "\\\\"), ("\n", "\\n"), ("\r", "\\r"), ("\t", "\\t"), ("'", "\\'"), ('"', '\\"')]
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["Key", "SourceString"])
        for key, text in [("Packet", packet_text), ("Events", ""), ("Shared", shared_text)]:
            for ch, enc in escapes:
                text = text.replace(ch, enc)
            writer.writerow([key, text])
    tmp.replace(path)


def read_game_packets(bridge):
    packets = []
    for file in sorted(bridge.glob("game-*.csv")):
        data = file.read_bytes()
        text = data.decode("utf-16" if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)) else "utf-8-sig")
        for row in csv.DictReader(io.StringIO(text)):
            packets.append(row["SourceString"].replace("\\t", "\t"))
    return packets


@u.AutomationScheduler.add_latent_command
def new_year_shared_toast():
    bridge_arg = u.SystemLibrary.parse_param_value(u.SystemLibrary.get_command_line(), "-LundenPlayersBridge=")
    if not bridge_arg:
        raise RuntimeError("Need -LundenPlayersBridge=<dir>")
    for enc, dec in (("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")):
        bridge_arg = bridge_arg.replace(enc, dec)
    bridge = Path(bridge_arg)
    bridge.mkdir(parents=True, exist_ok=True)
    world_time_csv = bridge / "world-time.csv"
    peers_csv = bridge / "peers.csv"
    world_time_csv.unlink(missing_ok=True)
    peers_csv.unlink(missing_ok=True)
    for old in bridge.glob("game-*.csv"):
        old.unlink()

    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("Could not load L_Lunden")
    OUT.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "shots": {}}
    failures = []
    deadline = time.monotonic() + 520
    rev = 0
    state = {}

    def check(name, ok, **detail):
        result["checks"][name] = {"ok": bool(ok), **detail}
        u.log(f"LUNDEN_NEW_YEAR_SHARED_TOAST {name}: {'ok' if ok else 'FAILED'} {detail}")
        if not ok:
            failures.append(f"{name}: {detail}")

    def wait(reason):
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out while {reason}")
        yield

    def frames(n):
        for _ in range(n):
            yield from wait("frames")

    def seconds(span):
        end = u.GameplayStatics.get_time_seconds(state["game"]) + span
        while u.GameplayStatics.get_time_seconds(state["game"]) < end:
            yield from wait(f"{span}s")

    def write_clock(target, paused=True):
        nonlocal rev
        rev += 1
        sent = ms(datetime.now(timezone.utc))
        payload = r"\t".join(map(str, (1, rev, ms(target), sent, int(paused), 0)))
        tmp = world_time_csv.with_suffix(".tmp")
        tmp.write_text(f'Key,SourceString\n"Packet","{payload}"\n', encoding="utf-8-sig")
        tmp.replace(world_time_csv)

    def play():
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                ny = u.GameplayStatics.get_all_actors_with_tag(game, "new-year:l1007")
                skies = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
                if len(ny) == 1 and len(skies) == 1:
                    net = pawn.get_component_by_class(u.load_class(None, NETWORK))
                    peers = pawn.get_component_by_class(u.load_class(None, PEERS))
                    shared = pawn.get_component_by_class(u.load_class(None, SHARED))
                    if net and peers and shared:
                        state.update(game=game, pawn=pawn, ny=ny[0], sky=skies[0], pc=pawn.get_controller(),
                                     net=net, peers=peers, shared=shared)
                        yield from seconds(2.0)
                        return
            yield from wait("starting PIE")

    def get(name):
        return state["ny"].get_editor_property(name)

    def reach(target, running=False):
        key = target.year * 10000 + target.month * 100 + target.day
        hour = target.hour + target.minute / 60 + (target.second + target.microsecond / 1e6) / 3600
        while True:
            if get("CivilDate") == key and abs(get("CivilHour") - hour) * 3600 < (1.5 if running else 0.02):
                break
            yield from wait(f"clock {target}")
        yield from frames(4)

    def clear_game():
        for old in bridge.glob("game-*.csv"):
            old.unlink(missing_ok=True)

    def photo(label):
        if not RHI:
            return
        img = OUT / (label + ".png")
        for _ in range(4):
            img.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(state["game"], f'shot showui filename="{img.as_posix()}" -nosuffix', state["pc"])
            while not img.is_file() or img.stat().st_size < 24:
                yield from wait(f"capturing {label}")
            yield from frames(2)
            size = viewport_capture.verify(img, None)
            if tuple(size) in ((1280, 720), (1280, 800)):
                break
            yield from frames(10)
        result["shots"][label] = {"path": str(img), "size": size}

    try:
        # 1. Shared world clock alignment: countdown -> midnight -> greeting + fireworks
        write_clock(civil("2026-12-31T23:59:55.500000"), paused=True)
        yield from play()
        u.SystemLibrary.execute_console_command(state["game"], "DisableAllScreenMessages", state["pc"])
        yield from reach(civil("2026-12-31T23:59:55.500000"))
        check("shared_clock_countdown", get("Phase") == 1 and get("Left") == 5 and get("GlassesOut"),
              phase=get("Phase"), left=get("Left"), glasses=get("GlassesOut"))

        write_clock(civil("2026-12-31T23:59:58.800000"), paused=False)
        while get("Phase") != 2:
            yield from wait("midnight cheer")
        while get("Launches") < 1:
            yield from wait("first firework launch")
        check("shared_clock_midnight_fireworks", get("Phase") == 2 and get("Shows") == 1 and get("Launches") >= 1,
              phase=get("Phase"), shows=get("Shows"), launches=get("Launches"))

        # Late join: restart PIE with shared world-time already in greeting (00:00:25)
        LEVELS.editor_request_end_play()
        while EDITOR.get_game_world():
            yield from wait("ending first PIE")
        write_clock(civil("2027-01-01T00:00:25.000000"), paused=True)
        yield from play()
        u.SystemLibrary.execute_console_command(state["game"], "DisableAllScreenMessages", state["pc"])
        yield from reach(civil("2027-01-01T00:00:25.000000"))
        tvs = list(get("Tvs"))
        check("late_join_alignment",
              get("Phase") == 2 and get("GlassesOut") and get("Shows") == 1 and all(t.get_editor_property("Powered") for t in tvs),
              phase=get("Phase"), glasses=get("GlassesOut"), shows=get("Shows"),
              tvsOn=[t.get_editor_property("Powered") for t in tvs])

        # 2. Join shared room via real peers.csv bridge and spawn nearby peer Sarah in living room
        store = u.get_default_object(u.load_class(None, SAVE))
        store.call_method("SetLookCode", (LOOK, state["game"]))
        store.call_method("SetPlayerName", ("Olof", state["game"]))
        yield from frames(4)
        state["net"].call_method("RefreshProfile")

        # Stand in living room near coffee table facing the TV and Sarah
        pawn, pc = state["pawn"], state["pc"]
        eye_now = pc.player_camera_manager.get_camera_location()
        room_eye = u.Vector(330, 1210, 150)
        pawn.set_actor_location(pawn.get_actor_location() + room_eye - eye_now, False, True)
        pc.set_control_rotation(u.Rotator(yaw=-76, pitch=-6, roll=0))
        yield from frames(6)

        frame = state["net"].call_method("LocalFrame").rstrip("\n").split("\n")
        sarah_feet = u.Vector(420, 995, pawn.get_nav_agent_location().z)
        peers_packet = "1\tself\n" + peer_row(frame, "p-sarah", "Sarah", sarah_feet, 110.0)
        shared_header = "1\tself\t10\t10\t\t"
        write_peers_csv(peers_csv, peers_packet, shared_header)

        while not state["shared"].get_editor_property("Joined"):
            yield from wait("joining shared room via peers.csv")
        peer_cls = u.load_class(None, PEER)
        while len(u.GameplayStatics.get_all_actors_of_class(state["game"], peer_cls)) < 1:
            yield from wait("spawning peer Sarah")
        yield from seconds(0.6)
        check("room_joined_peer_spawned", bool(state["shared"].get_editor_property("Joined")),
              roomId=str(state["shared"].get_editor_property("RoomId")))

        # Take flute 0 so local player is holding a champagne flute
        state["ny"].set_editor_property("FluteState", [1, 0, 0, 0])
        state["ny"].set_editor_property("Holding", 0)
        state["ny"].set_editor_property("ToastT", 0.0)
        yield from frames(6)

        # Outbound shared toast (reply=0)
        clear_game()
        state["ny"].call_method("FluteToast", (False,))
        yield from seconds(0.25)
        pkts = read_game_packets(bridge)
        toast_pkts = [p for p in pkts if p.startswith("shared\ttoast\t")]
        k_out = int(get("LastToastIndex"))
        check("outbound_toast_sent",
              len(toast_pkts) == 1 and toast_pkts[0] == f"shared\ttoast\t{k_out}\t0"
              and k_out in (1, 2) and str(get("LastToast")) in C["toast"]["newYear"]
              and int(state["shared"].get_editor_property("ToastsSent")) == 1,
              packets=toast_pkts, k=k_out, line=str(get("LastToast")))

        # Cooldown (< 2 s): second toast is blocked by SendToast
        clear_game()
        state["ny"].set_editor_property("ToastT", 0.0)
        before_toasts = int(get("Toasts"))
        state["ny"].call_method("FluteToast", (False,))
        yield from seconds(0.2)
        blocked_pkts = [p for p in read_game_packets(bridge) if p.startswith("shared\ttoast\t")]
        check("outbound_cooldown_blocks", int(get("Toasts")) == before_toasts and len(blocked_pkts) == 0,
              toasts=int(get("Toasts")), before=before_toasts, packets=blocked_pkts)

        # 3. Inbound peer toast (reply=0) while holding flute -> display + clink + auto-reply once (reply=1)
        yield from seconds(2.2)
        clear_game()
        state["ny"].set_editor_property("ToastT", 0.0)
        write_peers_csv(peers_csv, peers_packet, shared_header + "\n10\ttoast\tp-sarah\t1\t0")
        while int(get("PeerToastsSeen")) < 1:
            yield from wait("inbound peer toast")
        yield from seconds(0.25)
        reply_pkts = [p for p in read_game_packets(bridge) if p.startswith("shared\ttoast\t")]
        chat_lines = [str(x) for x in state["shared"].get_editor_property("ChatLines")]
        k_reply = int(get("LastToastIndex"))
        check("inbound_toast_auto_reply",
              int(get("PeerToastsSeen")) == 1
              and int(get("PeerToastClinks")) == 1
              and int(get("PeerToastReplies")) == 1
              and str(get("LastPeerToast")) == "Skål! Gott nytt år!"
              and not bool(get("LastPeerToastReply"))
              and bool(get("LastToastBack"))
              and k_reply in (3, 4)
              and len(reply_pkts) == 1 and reply_pkts[0] == f"shared\ttoast\t{k_reply}\t1"
              and any("Sarah: Skål! Gott nytt år!" in c for c in chat_lines),
              replyPkts=reply_pkts, kReply=k_reply, lastToast=str(get("LastToast")), chat=chat_lines)

        # Capture RHI screenshot #1: raised flute facing Sarah + New Year TV ("Gott nytt år! 2027")
        u.GameplayStatics.set_global_time_dilation(state["game"], 0.0001)
        state["ny"].set_editor_property("ToastT", 0.5)
        yield from frames(4)
        yield from photo("unreal-shared-toast")
        u.GameplayStatics.set_global_time_dilation(state["game"], 1.0)

        # 4. Inbound peer toast with reply=1 -> clink + raise glass, NO second reply (no ping-pong)
        yield from seconds(2.2)
        clear_game()
        state["ny"].set_editor_property("ToastT", 0.0)
        write_peers_csv(peers_csv, peers_packet, shared_header + "\n10\ttoast\tp-sarah\t1\t0\n11\ttoast\tp-sarah\t4\t1")
        while int(get("PeerToastsSeen")) < 2:
            yield from wait("inbound reply toast")
        yield from seconds(0.25)
        no_loop_pkts = [p for p in read_game_packets(bridge) if p.startswith("shared\ttoast\t")]
        chat_lines = [str(x) for x in state["shared"].get_editor_property("ChatLines")]
        check("inbound_reply_no_loop",
              int(get("PeerToastsSeen")) == 2
              and int(get("PeerToastClinks")) == 2
              and int(get("PeerToastReplies")) == 1
              and bool(get("LastPeerToastReply"))
              and float(get("ToastT")) > 0.0
              and len(no_loop_pkts) == 0
              and any("Sarah: Skål på dig!" in c for c in chat_lines),
              packets=no_loop_pkts, replies=int(get("PeerToastReplies")), toastT=float(get("ToastT")))

        # 5. Olof answers from his parked car within TOAST.olof (6 m) after 0.9 s
        car = next(iter(u.GameplayStatics.get_all_actors_of_class(state["game"], u.load_class(None, CAR))), None)
        olof = next(iter(u.GameplayStatics.get_all_actors_of_class(state["game"], u.load_class(None, OLOF))), None)
        if not car or not olof:
            raise RuntimeError("Missing BP_LundenCar or BP_LundenOlof")
        park = CAR_SPEC["routes"]["garageOut"]["points"][-1]
        car.set_actor_location_and_rotation(u.Vector(park[0], park[1], park[2]),
                                            u.Rotator(roll=0, pitch=park[4], yaw=park[3]), False, True)
        car.set_editor_property("State", 2)  # PARKED
        car.set_editor_property("Olof", True)
        car.set_editor_property("Aboard", False)
        while not (olof.get_editor_property("Shown") and olof.get_editor_property("Greetable") and olof.get_editor_property("Figure")):
            yield from wait("Olof parked and greetable")

        # Move local player outside beside driver's side (< 6 m from Olof's head), facing Olof
        fig = olof.get_editor_property("Figure")
        olof_head = fig.get_socket_location("head")
        # Stand 260 cm off the driver side (-Y in car local frame -> left side of car)
        stand = car.get_actor_transform().transform_location(u.Vector(40, -260, 160))
        pawn.set_actor_location(pawn.get_actor_location() + stand - pc.player_camera_manager.get_camera_location(), False, True)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(stand, olof_head + u.Vector(0, 0, 25)))
        yield from frames(8)

        yield from seconds(2.2)
        state["ny"].set_editor_property("ToastT", 0.0)
        state["ny"].call_method("FluteToast", (False,))
        while int(get("OlofReplies")) < 1:
            yield from wait("Olof delayed toast reply")
        yield from frames(6)
        bubble = olof.get_editor_property("Bubble")
        words = olof.get_editor_property("Words")
        olof_text = str(words.get_editor_property("text"))
        check("olof_car_reply",
              int(get("OlofReplies")) == 1
              and str(get("LastOlofReply")) == "Skål, Olof!"
              and olof_text == "Skål, Olof!"
              and bool(olof.get_editor_property("Joking"))
              and not bool(bubble.get_editor_property("hidden")),
              reply=str(get("LastOlofReply")), words=olof_text, joking=bool(olof.get_editor_property("Joking")),
              bubbleHidden=bool(bubble.get_editor_property("hidden")))

        # Capture RHI screenshot #2: Olof's "Skål, Olof!" bubble over the parked car with raised flute
        u.GameplayStatics.set_global_time_dilation(state["game"], 0.0001)
        state["ny"].set_editor_property("ToastT", 0.5)
        yield from frames(4)
        yield from photo("unreal-olof-toast")
        u.GameplayStatics.set_global_time_dilation(state["game"], 1.0)
    except Exception as e:
        failures.append(f"exception: {e!r}")
        raise
    finally:
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, EDITOR)
        world_time_csv.unlink(missing_ok=True)
        peers_csv.unlink(missing_ok=True)
        for old in bridge.glob("game-*.csv"):
            old.unlink(missing_ok=True)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_NEW_YEAR_SHARED_TOAST_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_NEW_YEAR_SHARED_TOAST_OK")
