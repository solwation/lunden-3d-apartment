"""The clubhouse billiard table shared through the room (#2682), on the ordinary L_Lunden.

PIE with the launcher's bridge directory (BPC_LundenNetwork.ConfigureBridge) and the rows the launcher writes into its
peers table (unreal/Launcher/SharedRoom.cs; billiard-contract.json `shared`, made with the web's freshTable and
simulateStroke and checked against the launcher in unreal/Launcher.Tests/SharedBilliardsTests.cs). Through the real
receiver (BPC_LundenNetwork.ReadPeers -> BP_LundenBilliards.ReadRoom):
1. the room's 8-ball table is adopted (Shared, Seq, the room's balls);
2. our charged E-E stroke goes out once as `shared\tpool\ts\t<q>\t<dx>\t<dz>\t<w>` and is not played locally; a second E
   while it waits is refused; the room's refusal ('turn') shows on the board;
3. another player's stroke ('S', q + 1) is played with the same fixed-step physics and ends on the room's snapshot
   (Drift in mm), the message and turn are the room's; the same row again changes nothing;
4. a reconnect: rows without a table make the table local; the next connection's table (seated: "Du är Spelare 1") is adopted.
#2350: the four cues through the room's thing rows (python/billiard_cues.py): held, hung in another slot, laid, returned,
refused, an empty rack and offline.
#3002: that later table shows its message on the badge; another player's figure with a "cq" row (PlayerRoom.cs PeerCue) gets
a remote cue behind our cue ball along their aim, drawn back by their charge, and the board names the seat ("Kalle (Spelare
2)"); our own charge goes out as BPC_LundenNetwork.CueWire "dx,dz,w" and the held cue as `hi` 'cue' (HeldState).
Pictures under Saved/BilliardsShared2682 when rendering.
"""

import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import pie_walk
import save_isolation
import viewport_capture

WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/BilliardsShared2682"
BRIDGE = RESULTS / "bridge"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
CONTRACT = json.loads((REPO / "tools/unreal-engine/billiard-contract.json").read_text(encoding="utf-8"))
SHARED = CONTRACT["shared"]
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(420)


def xyz(vector):
    return [round(vector.x, 3), round(vector.y, 3), round(vector.z, 3)]


@u.AutomationScheduler.add_latent_command
def billiards_shared():
    measured = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]
    spec = measured["clubhouse"]
    if not u.EditorLoadingAndSavingUtils.load_map(WORLD):
        raise RuntimeError("The composed map is required")
    saved = save_isolation.isolate()
    deadline = time.monotonic() + 400
    result = {"engine": u.SystemLibrary.get_engine_version(), "walk": [], "shots": {}}
    RESULTS.mkdir(parents=True, exist_ok=True)

    def wait(reason):
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out while {reason}: {result}")
        yield

    def tagged(tag):
        return u.GameplayStatics.get_all_actors_with_tag(game, tag)

    def feet():
        return pawn.get_actor_location() - u.Vector(0, 0, pawn.capsule_component.get_scaled_capsule_half_height())

    def elapsed():
        return u.GameplayStatics.get_time_seconds(game)

    def frames(seconds):
        end = elapsed() + seconds
        while elapsed() < end:
            yield from wait("waiting for game frames")

    def press(key):
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", player)

    def release(key):
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", player)

    def face(target):
        camera = player.player_camera_manager
        player.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), target))
        yield from frames(.14)

    def use(expected=None):
        if expected is not None:
            camera = player.player_camera_manager
            eye = camera.get_camera_location()
            target = eye + u.MathLibrary.get_forward_vector(camera.get_camera_rotation()) * 220
            hit = u.SystemLibrary.line_trace_single(game, eye, target, u.TraceTypeQuery.ECC_VISIBILITY, False,
                                                   [pawn], u.DrawDebugTrace.NONE, True)
            if isinstance(hit, tuple):
                hit = hit[-1] if hit[0] else None
            actor = hit.to_tuple()[9] if hit and hit.to_tuple()[0] else None
            if actor != expected:
                actual = actor.get_actor_label() if actor else None
                raise RuntimeError(f"Ordinary E targets {actual} instead of {expected.get_actor_label()} at {xyz(eye)}")
        press("E")
        yield
        release("E")
        yield from frames(.26)

    def verify_anchors():
        for key, proxy in (("entrance", entrance), ("exit", exit_box)):
            centre = u.Vector(*spec[key]["center"])
            if (proxy.get_actor_location() - centre).length() > 0.1:
                raise RuntimeError(f"Ordinary E moved the {key} trigger from {xyz(centre)} to {xyz(proxy.get_actor_location())}")

    def reach(target, label):  # #3206, #3213: the shared low-fps-safe walk
        return (yield from pie_walk.reach(target, label, pawn=pawn, player=player, feet=feet, press=press, release=release,
                                          wait=wait, frames=frames, elapsed=elapsed, xyz=xyz, log=result["walk"]))

    def photo(name):
        if not RHI:
            return
        target = RESULTS / (name + ".png")
        target.unlink(missing_ok=True)
        requested = viewport_capture.request(game, target, player, (1280, 720))
        while not target.is_file() or target.stat().st_size < 24:
            yield from wait(f"capturing {name}")
        result["shots"][name] = viewport_capture.verify(target, requested)

    def check_landing(target, label):
        actual = feet()
        error = u.Vector(actual.x - target[0], actual.y - target[1], 0).length()
        if error > 12 or abs(actual.z - target[2]) > 50:
            raise RuntimeError(f"{label} landed at {xyz(actual)} for {target}, horizontal error {error:.1f} cm")
        result[label] = {"feetCm": xyz(actual), "horizontalErrorCm": round(error, 3)}

    def prop(name):
        return ctrl.get_editor_property(name)

    def vec2(v):
        return [v.x, v.y]

    def table_world(tx, tz, height=0):
        c, ax, az = (u.Vector(*CONTRACT["table"][k]) for k in ("centre", "axisX", "axisZ"))
        return c + ax * tx + az * tz + u.Vector(0, 0, height)

    def stand_and_aim(direction, label):
        """Stand on the table's far side from the stroke and look along it at the cue ball (the aim is the view)."""
        cue = prop("Positions")[0]
        ball = table_world(cue.x, cue.y, CONTRACT["table"]["heightCm"] + 3)
        tx, tz = direction
        ax, az = (u.Vector(*CONTRACT["table"][k]) / 100 for k in ("axisX", "axisZ"))
        world_dir = ax * tx + az * tz
        feet_at = ball - world_dir * 120
        feet_at.z = 0
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        if not pawn.set_actor_location(feet_at + u.Vector(0, 0, half + 3), False, True):
            raise RuntimeError("Could not stand at the table for " + label)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(.35)
        yield from face(ball)

    def room(*rows, figures=()):
        """The launcher's peers table as PlayerBridge writes it: our frame (and #3002: other figures' rows) and the Shared rows
        (header first)."""
        def esc(text):
            return text.replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t").replace('"', '""')
        shared_rows = "\n".join(["1\tself\t10\t10\t0\t", *rows])
        target = BRIDGE / "peers.csv"
        tmp = target.with_suffix(".tmp")
        frame, table_rows = esc("\n".join(["1\tself", *figures])), esc(shared_rows)
        tmp.write_text(f'Key,SourceString\n"Packet","{frame}"\n"Shared","{table_rows}"\n', encoding="utf-8-sig")
        tmp.replace(target)
        # (a bridge set at play time has no SyncPresence timer: the production importer runs here as that timer would)
        network.call_method("ReadPeers")

    def until(condition, reason, seconds=4):
        end = elapsed() + seconds
        while not condition():
            if elapsed() > end:
                table_id = network.get_editor_property("PeerTableId")
                raise RuntimeError(f"{reason}: shared={prop('Shared')} seq={prop('Seq')} played={prop('Played')} "
                                   f"block={prop('BlockReason')!r} sent={list(prop('SentPool'))} own={prop('OwnId')!r} "
                                   f"last={prop('LastPacket')[:300]!r} session={network.get_editor_property('SessionPath')!r} "
                                   f"away={network.get_editor_property('Away')} table={table_id} "
                                   f"entry={u.StringTableLibrary.get_table_entry_source_string(table_id, 'Shared')[:200]!r} "
                                   f"files={sorted(f.name for f in BRIDGE.iterdir())[:8]}")
            yield from wait(reason)

    def same_table(snapshot, label, tolerance=1e-9):
        got = [vec2(p) for p in prop("Positions")]
        want = [[snapshot["p"][2 * i] / 1000, snapshot["p"][2 * i + 1] / 1000] for i in range(16)]
        worst = max(abs(a - b) for p, q in zip(got, want) for a, b in zip(p, q))
        active = [bool(snapshot["a"] >> i & 1) for i in range(16)]
        if worst > tolerance or list(prop("Active")) != active or prop("Seq") != snapshot["q"] or prop("Turn") != snapshot["t"] \
                or prop("Message") != snapshot["s"] or prop("Mode") != (1 if snapshot["m"] == "eight" else 0):
            raise RuntimeError(f"{label}: the table differs from the room's: {worst} m, seq {prop('Seq')}, {prop('Message')!r}, "
                               f"adopted {prop('Adopted')} drift {prop('Drift')} pending {prop('HasPending')} played {prop('Played')} "
                               f"active {[int(x) for x in prop('Active')]} want {[int(x) for x in active]} got {got[:4]} want {want[:4]}")
        return worst

    def board():
        return "\n".join(str(row.get_editor_property("text")) for row in prop("BoardRows"))

    def packets():
        out = []
        for f in sorted(BRIDGE.glob("game-*.csv")):
            text = f.read_text(encoding="utf-8-sig", errors="replace").replace("\\t", "\t")
            if "shared\tpool" in text:
                out.append(text[text.index("shared\tpool"):].split('"')[0])
        return out

    try:
        BRIDGE.mkdir(parents=True, exist_ok=True)
        for old in list(BRIDGE.glob("game-*.csv")) + list(BRIDGE.glob("peers.*")):
            old.unlink()
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            ctrls = tagged("billiards:controller") if game else []
            if pawn and ctrls and len(tagged("clubhouse:portal")) == 2:
                break
            yield from wait("starting normal PIE")
        ctrl, = ctrls
        player = pawn.get_controller()
        network = pawn.get_component_by_class(u.load_class(None, NETWORK))
        picks = {}
        for key in ("table", "mode", "rack", "cues"):
            picks[key], = tagged("billiards:pick:" + key)
        table = picks["table"]
        if prop("Shared"):
            raise RuntimeError("Without the launcher the table must be local")

        # ordinary entry and the cue from the rack
        entrance, = tagged("clubhouse:pick:entrance")
        outside = u.Vector(*spec["outside"])
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(outside + u.Vector(0, 0, half + 20), False, True)
        yield from frames(.45)
        yield from face(entrance.get_actor_location())
        yield from use(entrance)
        floor = next(row for row in spec["boxes"] if row["role"] == "floor")
        centre = (u.Vector(*floor["min"]) + u.Vector(*floor["max"])) / 2
        centre.z = 0
        pt = lambda dx, dy, dz=0: centre + u.Vector(dx, dy, dz)
        for label, point in (("hall centre", pt(0, 330)), ("BILJARD passage", pt(0, 80)), ("BILJARD east", pt(230, 80)),
                             ("cue rack", pt(230, -275))):
            yield from reach(point, label)
        yield from face(picks["cues"].get_actor_location())
        yield from use(picks["cues"])
        if not prop("HasCue"):
            raise RuntimeError("E on the cue rack must give a cue")

        # 1. the launcher connects (the bridge) and the room's table arrives through the real receiver
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))
        rows = SHARED["rows"]
        room(rows["table"])
        yield from until(lambda: prop("Shared") and prop("Seq") == SHARED["start"]["q"], "the room's table was not adopted")
        result["table"] = {"seq": prop("Seq"), "worstM": same_table(SHARED["start"], "the room's table"), "board": board()}

        # 2. our own charged stroke goes to the room once and is not played here
        yield from stand_and_aim((1, 0), "own stroke")
        before = prop("Played"), prop("Strokes")
        yield from use(table)
        if not prop("Charging"):
            raise RuntimeError(f"The first E on the shared table must start charging: {prop('BlockReason')}")
        yield from frames(.5)
        # #3002: our aim and charge on the wire while charging (billiards.js cueState as main.js sends `cq`), the cue in the hand
        wire = network.get_editor_property("CueWire").split(",")
        held = network.call_method("HeldState")
        if len(wire) != 3 or abs(float(wire[0]) - 1) > 0.05 or abs(float(wire[1])) > 0.05 or not 0 < float(wire[2]) <= 1 or held != "cue":
            raise RuntimeError(f"Our charging cue must go out as dx,dz,w and the held cue as 'cue': {wire} {held!r}")
        result["ownCue"] = {"wire": ",".join(wire), "held": held}
        yield from use(table)
        sent = list(prop("SentPool"))
        yield from until(lambda: len(packets()) >= 1, "the stroke never reached the bridge")
        yield from use(table)  # a second E while the room has not answered
        yield from frames(.3)
        out = packets()
        head = f"shared\tpool\ts\t{SHARED['start']['q']}\t"
        if len(sent) != 1 or not sent[0].startswith(head) or len(out) != 1 or out[0] != sent[0]:
            raise RuntimeError(f"One stroke request must go to the launcher: {sent} {out}")
        if prop("InShot") or (prop("Played"), prop("Strokes")) != before or prop("BlockReason") != CONTRACT["texts"]["busy"]:
            raise RuntimeError(f"The shared stroke must wait for the room: inShot={prop('InShot')} block={prop('BlockReason')!r}")
        fields = sent[0].split("\t")
        result["ownStroke"] = {"packet": sent[0], "direction": [float(fields[4]), float(fields[5])], "power": float(fields[6])}
        room(rows["table"], rows["refusal"])
        yield from until(lambda: prop("BlockReason") == CONTRACT["texts"]["no"]["turn"], "the room's refusal was not shown")
        yield from frames(.2)
        result["refusal"] = {"block": prop("BlockReason"), "waitT": prop("WaitT"), "board": board()}

        # 3. another player's stroke through the room: played here and ended on the room's snapshot
        player.set_control_rotation(u.MathLibrary.find_look_at_rotation(player.player_camera_manager.get_camera_location(),
                                                                       table_world(0, 0, CONTRACT["table"]["heightCm"])))
        room(rows["stroke"])
        yield from until(lambda: prop("Played") == before[0] + 1, "the peer's stroke was not played")
        if not prop("InShot"):
            raise RuntimeError("The peer's stroke must roll here")
        yield from frames(.5)
        yield from photo("peer-stroke-rolling")
        while prop("InShot"):
            yield from wait("the peer's stroke to settle")
        yield from frames(.2)
        # (the adopted snapshot's whole millimetres can leave two touching balls a hair inside each other: the pair step parts
        # them on every client, so the resting table matches to a millimetre; Drift is the exact comparison)
        worst = same_table(SHARED["end"], "after the peer's stroke", tolerance=1e-3)
        drift = prop("Drift")
        if abs(drift - SHARED["driftMm"]) > 1e-3 or list(prop("Seats")) != ["peer-1", ""] or prop("LastBy") != "peer-1":
            raise RuntimeError(f"The peer's stroke: drift {drift} mm, seats {list(prop('Seats'))}")
        result["peerStroke"] = {"driftMm": drift, "webDriftMm": SHARED["driftMm"], "worstM": worst, "message": prop("Message"), "turn": prop("Turn"), "board": board()}
        if str(prop("BadgeText")) != prop("Message"):  # #2350: billiards.js finishNow -> onEvent
            raise RuntimeError(f"No verdict badge after the room's stroke: {prop('BadgeText')!r} {prop('Message')!r}")
        yield from photo("peer-stroke-settled")
        adopted = prop("Adopted")
        room(rows["stroke"])  # the same row again (a rewritten peers table) changes nothing
        yield from frames(.6)
        if prop("Played") != before[0] + 1 or prop("Adopted") != adopted:
            raise RuntimeError("The same stroke row must not play twice")

        # 4. a reconnect: no table row (the launcher's new connection before the room's table), then the room's table again
        room()
        yield from until(lambda: not prop("Shared"), "rows without a table must leave the table local")
        seated = rows["stroke"].split("\t")
        seated[1], seated[2], seated[18], seated[19] = "2.1", "T", "self", "peer-1"
        room("\t".join(seated))
        yield from until(lambda: prop("Shared") and prop("PoolStamp") == "2.1", "the next connection's table was not adopted")
        same_table(SHARED["end"], "after the reconnect", tolerance=1e-3)
        # #3002: a table that comes later shows its message on the badge (billiards.js onNet's onEvent for a later 'T')
        if prop("BadgeText") != prop("Message") or prop("BadgeT") <= 0:
            raise RuntimeError(f"The later table's message must show on the badge: {prop('BadgeText')!r} {prop('Message')!r}")
        result["laterTable"] = {"badge": prop("BadgeText")}
        # #3002: another player aims at the table: their figure and their cue row (dx 0.6, dz -0.8, charge 0.5)
        ball = prop("Positions")[0]
        figure = "\t".join(["peer-1", "Kalle", "012340100", *(f"{v:.1f}" for v in xyz(table_world(ball.x - 0.6, ball.y + 0.8))),
                            "0", "0", "0", "0", "0", "0"])
        room("\t".join(seated), figures=(figure, "cq\tpeer-1\t1\t0.6\t-0.8\t0.5"))
        yield from until(lambda: prop("RemoteShown") == 1, "the other player's cue was not shown")
        yield from frames(1.0)  # (their pull eases in)
        remote = prop("RemoteCues")[0]
        ax, az = (u.Vector(*CONTRACT["table"][k]) / 100 for k in ("axisX", "axisZ"))
        aim = ax * 0.6 + az * -0.8
        aim.normalize()
        tip_dir = remote.get_actor_up_vector()
        flat = u.Vector(tip_dir.x, tip_dir.y, 0)
        flat.normalize()
        tip = remote.get_actor_location() + tip_dir * CONTRACT["constants"]["cueLength"] * 50
        cue_ball = table_world(ball.x, ball.y, CONTRACT["table"]["heightCm"] + CONTRACT["constants"]["ballR"] * 100)
        back_cm = (cue_ball - tip).dot(aim) - 2 * CONTRACT["constants"]["ballR"] * 100
        want_cm = 0.5 * CONTRACT["constants"]["chargePull"] * 100
        result["remoteCue"] = {"shown": prop("RemoteShown"), "hidden": remote.get_editor_property("hidden"), "alongAim": round(flat.dot(aim), 4),
                               "backCm": round(back_cm, 2), "wantBackCm": round(want_cm, 2), "board": board()}
        if remote.get_editor_property("hidden") or flat.dot(aim) < 0.999 or abs(back_cm - want_cm) > 0.5:
            raise RuntimeError(f"The other player's cue must lie behind our cue ball along their aim: {result['remoteCue']}")
        if "Kalle (Spelare 2)" not in board():
            raise RuntimeError(f"The board must name the seat's player: {board()!r}")
        yield from photo("remote-cue")
        room("\t".join(seated), figures=(figure, "cq\tpeer-1\t0\t0\t0\t0"))
        yield from until(lambda: prop("RemoteShown") == 0 and remote.get_editor_property("hidden"), "the stopped aim's cue must go")
        for label, point in (("west of the table", pt(-150, -60)), ("board", pt(-200, -183))):
            yield from reach(point, label)
        yield from face(pt(-288, -183, 125))
        yield from frames(.3)
        if CONTRACT["texts"]["seat"] + "1" not in board():
            raise RuntimeError(f"A seated player's board must say so: {board()!r}")
        result["reconnect"] = {"board": board(), "played": prop("Played")}
        yield from photo("shared-board")
        # the board's mode button asks the room too (billiards.js toggleMode)
        yield from face(picks["mode"].get_actor_location())
        yield from use(picks["mode"])
        want = f"shared\tpool\tm\t{SHARED['end']['q']}"
        yield from until(lambda: want in packets(), "the mode button must ask the room")
        if prop("Mode") != 1:
            raise RuntimeError("A shared table keeps its mode until the room answers")
        result["modeRequest"] = want

        # 5. #2350: the four cues are the room's things (main.js `d<i>`). We hold cue 0 from the rack.
        def rack(k):
            return prop("RackCues")[k]

        def cue_hidden(k):
            return bool(rack(k).get_editor_property("hidden"))

        def sent_cues():
            return list(prop("CueSent"))

        def at(k, point):
            return (rack(k).get_actor_location() - point).length() < 0.5

        def things(*cue_rows):
            room("\t".join(seated), "things\t1", *cue_rows)

        home = list(prop("RackHome"))
        things()
        yield from until(lambda: "shared\tth\td0\ttake" in sent_cues(), "a new room state must hear of the cue we hold")
        # the held cue stood on the floor with E (`put`), then taken up again with E on it
        half_height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(pt(150, -150) + u.Vector(0, 0, half_height + 3), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(.4)
        spot = pt(230, -150)
        yield from face(spot)
        yield from use()
        put = [c for c in sent_cues() if c.startswith("shared\tth\td0\tput\t")]
        middle = rack(0).get_actor_location()
        half = CONTRACT["constants"]["cueLength"] * 50
        if prop("HasCue") or len(put) != 1 or cue_hidden(0) or not prop("CueLying")[0] \
                or (middle - u.Vector(spot.x, spot.y, middle.z)).length() > 12 or abs(middle.z - half - spot.z) > 6:
            raise RuntimeError(f"E on the floor lays the cue: {prop('HasCue')} {put} {xyz(middle)} {xyz(spot)}")
        result["laid"] = {"command": put[0], "middleCm": xyz(middle)}
        yield from face(middle + u.Vector(0, 0, 20))
        yield from frames(.3)
        yield from photo("cue-laid")
        yield from use()
        if not prop("HasCue") or prop("CueIndex") != 0 or not cue_hidden(0) or sent_cues()[-1] != "shared\tth\td0\ttake":
            raise RuntimeError(f"E on the lying cue takes it: {prop('HasCue')} {prop('CueIndex')} {sent_cues()[-3:]}")
        butt = home[3] + u.Vector(-70, 40, -home[3].z)
        things("th\td1\t1\theld\t0\t0", "th\td2\t2\tworld\t0\t0\t%.1f\t%.1f\t%.1f\t0\t0\t0\t3" % (home[3].x, home[3].y, home[3].z),
               "th\td3\t3\tworld\t0\t0\t%.1f\t%.1f\t%.1f\t0\t90\t0" % (butt.x, butt.y, butt.z))
        half = CONTRACT["constants"]["cueLength"] * 50
        yield from until(lambda: cue_hidden(1) and at(2, home[3]) and at(3, butt + u.Vector(0, 0, half)), "the others' cues")
        if list(prop("CueTaken")) != [False, True, False, True] or cue_hidden(2) or cue_hidden(3):
            raise RuntimeError(f"Held and laid cues are taken, one in another slot is not: {list(prop('CueTaken'))}")
        half_height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(pt(150, -240) + u.Vector(0, 0, half_height + 3), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(.4)
        yield from face(picks["cues"].get_actor_location())
        yield from use(picks["cues"])  # ours back into its slot
        yield from until(lambda: not prop("HasCue") and "shared\tth\td0\thome" in sent_cues() and not cue_hidden(0), "returning the cue")
        yield from use(picks["cues"])
        if not prop("HasCue") or prop("CueIndex") != 0 or not cue_hidden(0):
            raise RuntimeError(f"The first free cue is ours again: {prop('CueIndex')}")
        # we both took cue 0 at once and the room gave it to the other: our take is refused
        things("th\td0\t4\theld\t0\t1")
        yield from until(lambda: not prop("HasCue"), "a refused take must give the cue up")
        yield from face(pt(288, -262, 80))
        yield from frames(2.0)  # (the temporal history of a cue that just left the rack fades)
        yield from photo("cues-shared")  # two gone, one hung in another slot, one laid on the floor
        yield from face(picks["cues"].get_actor_location())
        yield from use(picks["cues"])  # cue 2, hung in slot 3, is the only one left
        if prop("CueIndex") != 2 or sent_cues()[-1] != "shared\tth\td2\ttake":
            raise RuntimeError(f"The hung cue is takeable: {prop('CueIndex')} {sent_cues()[-3:]}")
        yield from use(picks["cues"])
        things("th\td2\t5\theld\t0\t0")
        yield from until(lambda: cue_hidden(2), "the other player took the last cue")
        yield from use(picks["cues"])
        if prop("HasCue") or str(prop("BadgeText")) != CONTRACT["texts"]["empty"]:
            raise RuntimeError(f"An empty rack gives no cue: {prop('HasCue')} {prop('BadgeText')!r}")
        room()  # the connection's state is gone: a local rack again, every cue at home
        things_gone = lambda: all(not cue_hidden(k) and at(k, home[k]) for k in range(4))
        network.call_method("ConfigureBridge", ("",))
        yield from until(things_gone, "offline the rack is full again")
        result["cues"] = {"sent": sent_cues(), "emptyRack": CONTRACT["texts"]["empty"]}
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_BILLIARDS_SHARED_OK " + json.dumps(result, ensure_ascii=False))
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
