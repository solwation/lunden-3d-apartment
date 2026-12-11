"""#2691: the Lime computer shared through the room, over the game's real receiver, on the ordinary L_Lunden (-WithRhi).

The room's rows come from tools/unreal-engine/wire/computers-shared.json: messages played by the real room code
(cloudflare/cinema.js RoomCinema for COMPUTER_MEDIA station `pc-lime` and its #2241 relay of a web player's real Klossar
picture, pc-wire.mjs) turned into the launcher's rows by unreal/Launcher/SharedComputers.cs (SharedComputersTests checks
them). They reach the game the way the launcher writes them: the players bridge's peers.csv (Packet + Shared) that
BPC_LundenNetwork imports (ReadPeers) and BP_LundenLime reads (ReadRoom). What the game sends is read back from the
bridge's game-*.csv packets.
1. Entering: Lime is off in the room: a dark monitor; E asks the room to switch it on (nothing changes here); the room's
   answer: the start page.
2. The web player plays Klossar: the card says who; their picture is drawn on our monitor (the very board of the relayed
   frame), the newer one replaces it; our E is refused with the web's words, and so is the room's refusal.
3. The web player leaves: no picture. Our E claims; in control we play Klossar there and our picture goes out for the
   launcher; 1 asks for the start page (the room's answer ends the round and shows it), 2 for Klossar, 0 to switch off.
4. E leaves and lets go. A reconnect: rows without Lime leave it local; the next connection's row at once; the web player
   switches it off: dark again.
Writes Saved/ComputersShared2691/result.json and pictures; logs LUNDEN_COMPUTERS_SHARED_OK.
"""

import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/ComputersShared2691"
BRIDGE = OUT / "bridge"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
WIRE = json.loads((REPO / "tools/unreal-engine/wire/computers-shared.json").read_text(encoding="utf-8"))
ROWS = WIRE["rows"]
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(420)


def esc(text):
    for plain, escaped in (("\\", "\\\\"), ("\n", "\\n"), ("\r", "\\r"), ("\t", "\\t"), ("'", "\\'"), ('"', '\\"')):
        text = text.replace(plain, escaped)
    return text.replace('"', '""')


def table(rows):
    """PresencePacket.Write / Row: the launcher's CSV string table."""
    return "Key,SourceString\n" + "".join(f'"{key}","{esc(value)}"\n' for key, value in rows)


@u.AutomationScheduler.add_latent_command
def run():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["clubhouseBlocks"]
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": [], "packets": []}
    deadline = time.monotonic() + 380
    isolation = save_isolation.isolate()

    def check(name, passed, **details):
        result["checks"].append({"name": name, "pass": bool(passed), **details})
        if not passed:
            raise RuntimeError(f"{name}: {details}")

    def frames(count):
        for _ in range(count):
            if time.monotonic() > deadline:
                raise RuntimeError("The shared computer PIE test timed out")
            yield

    def seconds(s):
        end = u.GameplayStatics.get_time_seconds(game) + s
        while u.GameplayStatics.get_time_seconds(game) < end:
            yield from frames(1)

    def press(key, hold=4):
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", pc)
        yield from frames(hold)
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", pc)
        yield from seconds(.25)

    def capture(name):
        if not RHI:
            return
        u.SystemLibrary.execute_console_command(game, "fov 34", pc)  # (the monitor large enough to read; restored after)
        yield from seconds(1.2)  # (the monitor's new picture: let the temporal history settle)
        target = OUT / (name + ".png")
        target.unlink(missing_ok=True)
        expected = viewport_capture.request(game, target, pc, (1280, 720))
        while not target.exists():
            yield from frames(1)
        yield from frames(3)
        viewport_capture.verify(target, expected)
        u.SystemLibrary.execute_console_command(game, "fov 0", pc)

    def room(index=None, own="self"):
        """The launcher's peers table as PlayerBridge writes it: our frame and the Shared rows; a fixture refusal row gets the
        number of the message that brought it."""
        rows = []
        if index is not None:
            for row in ROWS[index]:
                if row.startswith("N\t"):  # (the launcher's event keeps its number while it stays listed)
                    row = str(40 + next(i for i, rows in enumerate(ROWS) if row in rows)) + row[1:]
                rows.append(row)
        shared = "\n".join([f"1\t{own}\t10\t10\t0\t", *rows])
        target = BRIDGE / "peers.csv"
        tmp = target.with_suffix(".tmp")
        tmp.write_text(table([("Packet", "1\t" + own), ("Shared", shared)]), encoding="utf-8-sig")
        tmp.replace(target)
        network.call_method("ReadPeers")

    def prop(name):
        return lime.get_editor_property(name)

    def state():
        return {n: prop(n) for n in ("Shared", "RoomOwner", "RoomPower", "RoomApp", "Session", "Running", "Watching", "Said",
                                     "FramesSent")}

    def until(condition, reason, wait=4):
        end = u.GameplayStatics.get_time_seconds(game) + wait
        while not condition():
            if u.GameplayStatics.get_time_seconds(game) > end:
                raise RuntimeError(f"{reason}: {state()} packets={packets()}")
            yield from frames(1)

    def packets(kind="pc"):
        out = []
        for f in sorted(BRIDGE.glob("game-*.csv"), key=lambda f: f.stat().st_mtime_ns):
            text = f.read_text(encoding="utf-8-sig", errors="replace").replace("\\t", "\t")
            head = "shared\t" + kind + "\t"
            if head in text:
                out.append(text[text.index(head):].split('"')[0])
        return out

    def board(row):
        """The relayed picture's cells as the game's Cells array."""
        return [int(c) for c in row.split("\t")[3]]

    try:
        BRIDGE.mkdir(parents=True, exist_ok=True)
        for old in BRIDGE.glob("*.csv"):
            old.unlink()
        if not u.EditorLoadingAndSavingUtils.load_map(MAP):
            raise RuntimeError("Could not load L_Lunden")
        levels.editor_request_begin_play()
        pawn = None
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and len(u.GameplayStatics.get_all_actors_with_tag(game, "clubhouse-blocks:receiver")) == 1:
                break
            yield from frames(1)
        pc = pawn.get_controller()
        network = pawn.get_component_by_class(u.load_class(None, NETWORK))
        lime, = u.GameplayStatics.get_all_actors_with_tag(game, "clubhouse-blocks:receiver")
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Year": 2026, "Month": 6, "Day": 15,
                                   "Hour": 13.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
        sky.call_method("UpdateSky")
        centre = u.Vector(*spec["screen"]["centre"])
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(*spec["screen"]["approach"]) + u.Vector(45, 0, half + 20), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(.8)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), centre))
        yield from frames(8)
        check("local Lime before the room", not prop("Shared") and not prop("Session"))

        # 1. the launcher connects; Lime is off in the room
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))
        room(1)
        yield from until(lambda: prop("Shared"), "the room's computer row was not taken")
        check("entering: off, nobody", not prop("RoomPower") and prop("RoomOwner") == 0)
        yield from capture("unreal-lime-off")
        yield from press("E")
        yield from until(lambda: packets() == ["shared\tpc\tpc-lime\tpower\t0\t1"], "E must ask the room to switch Lime on")
        check("E on an off computer: only the room's power, no game here", not prop("Session") and not prop("RoomPower"))
        room(2)
        yield from until(lambda: prop("RoomPower"), "the room's power did not show")
        check("switched on: the start page", prop("RoomApp") == "menu" and not prop("Session"))
        yield from capture("unreal-lime-startsida")

        # 2. the web player plays Klossar on Lime
        room(4)
        yield from until(lambda: prop("RoomOwner") == 2 and prop("RoomApp") == "blocks", "the web player's control did not show")
        room(5)
        yield from until(lambda: prop("Watching"), "the web player's picture was not taken")
        picture = next(r for r in ROWS[5] if r.startswith("pcscr\t"))
        check("their picture is drawn: the very board", list(prop("Cells")) == board(picture) and prop("Running")
              and prop("Piece") == int(picture.split("\t")[4]) and prop("Score") == int(picture.split("\t")[9]))
        room(6)
        newer = next(r for r in ROWS[6] if r.startswith("pcscr\t"))
        yield from until(lambda: list(prop("Cells")) == board(newer), "the newer picture did not replace the first")
        check("the newest picture only", prop("FeedN") == 1002 and prop("Score") == int(newer.split("\t")[9]))
        yield from capture("unreal-lime-watching-web")
        sent = len(packets())
        yield from press("E")
        yield from until(lambda: prop("Said") == "Webb använder datorn.", "E while the web player controls must be refused")
        check("refused here: nothing goes out, nothing starts", len(packets()) == sent and not prop("Session"))
        room(7)
        yield from until(lambda: prop("Said") == "Någon annan styr skärmen just nu.", "the room's refusal did not show")
        yield from capture("unreal-lime-refused")

        # 3. the web player leaves; we take Lime and play there
        room(9)
        yield from until(lambda: prop("RoomOwner") == 0 and not prop("Watching"), "the web player's leaving did not show")
        yield from press("E")
        yield from until(lambda: packets()[sent:] == ["shared\tpc\tpc-lime\tclaim\t4"], "E must claim the free computer")
        check("the claim alone: no game before the room's answer", not prop("Session") and prop("WantControl"))
        room(10)
        yield from until(lambda: prop("Session"), "in control the game did not start")
        check("in control on Klossar: no app request", packets()[sent:] == ["shared\tpc\tpc-lime\tclaim\t4"])
        yield from press("SpaceBar")
        yield from until(lambda: prop("Running"), "Space did not start a round on the shared computer")
        yield from press("Left")
        yield from until(lambda: prop("FramesSent") >= 2, "our picture did not go out", wait=6)
        frame = packets("scr")[-1].split("\t")
        check("our picture for the launcher", frame[:4] == ["shared", "scr", "pc-lime", "blocks"] and len(frame) == 14
              and len(frame[4]) == 200 and set(frame[4]) <= set("01234567") and frame[13] == "r" and 0 <= int(frame[5]) <= 6,
              frame=frame)
        yield from seconds(1.2)
        check("paced: a few pictures a second, not one a frame", prop("FramesSent") <= 12, sent=prop("FramesSent"))
        yield from capture("unreal-lime-playing")
        yield from press("One")
        yield from until(lambda: packets()[-1] == "shared\tpc\tpc-lime\tapp\t5\tmenu", "1 must ask for the start page")
        check("the key asks; the room's answer changes the monitor", prop("Running") and prop("RoomApp") == "blocks")
        room(11)
        yield from until(lambda: prop("RoomApp") == "menu" and not prop("Running"), "the start page did not end the round")
        check("the start page: still in control, no round", prop("Session") and prop("RoomOwner") == 1)
        yield from capture("unreal-lime-own-startsida")
        yield from press("SpaceBar")
        check("no round on the start page", not prop("Running"))
        yield from press("Two")
        yield from until(lambda: packets()[-1] == "shared\tpc\tpc-lime\tapp\t6\tblocks", "2 must ask for Klossar")
        room(12)
        yield from until(lambda: prop("RoomApp") == "blocks", "Klossar did not come back")
        yield from press("Zero")
        yield from until(lambda: packets()[-1] == "shared\tpc\tpc-lime\tpower\t7\t0", "0 must ask the room to switch off")

        # 4. E leaves and lets go; a reconnect; the web player switches Lime off
        yield from press("E")
        yield from until(lambda: not prop("Session") and packets()[-1] == "shared\tpc\tpc-lime\trelease\t7", "E must leave and let go")
        room(13)
        yield from until(lambda: prop("RoomOwner") == 0, "nobody controls after leaving")
        count = len(packets())
        room(14, own="self2")
        yield from until(lambda: not prop("Shared"), "rows without Lime must leave it local")
        room(15, own="self2")
        yield from until(lambda: prop("Shared") and prop("RoomPower") and prop("RoomApp") == "blocks", "the next connection's row was not taken")
        room(16, own="self2")
        yield from until(lambda: not prop("RoomPower"), "the web player's switch-off did not show")
        yield from frames(5)
        check("no duplicate command across the reconnect", len(packets()) == count, packets=packets())
        yield from capture("unreal-lime-web-off")
        result["packets"] = packets()
        result["pictures"] = packets("scr")[-3:]
        u.log("LUNDEN_COMPUTERS_SHARED_OK")
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, editor)
