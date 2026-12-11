"""#2695: onlookers, player switches, reconnects and the shared records on the clubhouse computer Lime, over the game's
real receiver on the ordinary L_Lunden (-WithRhi).

The room's rows come from tools/unreal-engine/wire/screens-shared.json: the web's own Meteoriter frames (meteors-wire.mjs,
src/screenshare.js) as the launcher decodes them (SharedMeteors.cs) and a shared top list as SharedGames.cs writes it
(SharedScreensTests checks both). They reach the game the way the launcher writes them (the players bridge's peers.csv);
what the game sends is read back from the bridge's game-*.csv packets.
1. Spectating: the web player plays Meteoriter on Lime: their picture is drawn on our monitor (the very rocks, bullets,
   ship and score), the newer one replaces it; they switch to Klossar: the Meteoriter picture goes, the Klossar one comes.
2. Player switch: they leave; E claims; in control the lists are asked for once; 3 asks for Meteoriter, the room's answer
   shows it; Space plays; our Meteoriter picture goes out for the launcher, paced.
3. Records: the shared list arrives: Meteoriter's card shows it with our row marked; a finished round is posted once.
4. Reconnect: rows without Lime leave it local; the next connection's rows: the web player's Meteoriter at once.
Writes Saved/LimeScreens2695/result.json and pictures; logs LUNDEN_LIME_SCREENS_OK.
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
OUT = PROJECT / "Saved/LimeScreens2695"
BRIDGE = OUT / "bridge"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
WIRE = json.loads((REPO / "tools/unreal-engine/wire/screens-shared.json").read_text(encoding="utf-8"))
KLOSSAR = json.loads((REPO / "tools/unreal-engine/wire/computers-shared.json").read_text(encoding="utf-8"))["rows"]
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(420)


def esc(text):
    for plain, escaped in (("\\", "\\\\"), ("\n", "\\n"), ("\r", "\\r"), ("\t", "\\t"), ("'", "\\'"), ('"', '\\"')):
        text = text.replace(plain, escaped)
    return text.replace('"', '""')


def table(rows):
    return "Key,SourceString\n" + "".join(f'"{key}","{esc(value)}"\n' for key, value in rows)


@u.AutomationScheduler.add_latent_command
def run():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["clubhouseBlocks"]
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": [], "shots": {}}
    deadline = time.monotonic() + 380
    isolation = save_isolation.isolate()

    def check(name, passed, **details):
        result["checks"].append({"name": name, "pass": bool(passed), **details})
        if not passed:
            raise RuntimeError(f"{name}: {details}")

    def frames(count):
        for _ in range(count):
            if time.monotonic() > deadline:
                raise RuntimeError("The Lime screens PIE test timed out")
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
        u.SystemLibrary.execute_console_command(game, "fov 34", pc)
        yield from seconds(1.2)
        target = OUT / (name + ".png")
        target.unlink(missing_ok=True)
        expected = viewport_capture.request(game, target, pc, (1280, 720))
        while not target.exists():
            yield from frames(1)
        yield from frames(3)
        result["shots"][name] = viewport_capture.verify(target, expected)
        u.RenderingLibrary.export_render_target(game, prop("RenderTarget"), str(OUT), name + "-screen")
        u.SystemLibrary.execute_console_command(game, "fov 0", pc)

    def room(rows, own="self"):
        shared = "\n".join([f"1\t{own}\t10\t10\t0\t", *rows])
        target = BRIDGE / "peers.csv"
        tmp = target.with_suffix(".tmp")
        tmp.write_text(table([("Packet", "1\t" + own), ("Shared", shared)]), encoding="utf-8-sig")
        tmp.replace(target)
        network.call_method("ReadPeers")

    def prop(name):
        return lime.get_editor_property(name)

    def state():
        return {n: prop(n) for n in ("Shared", "RoomOwner", "RoomApp", "Session", "Watching", "FeedApp", "FeedN", "MScore",
                                     "MRunning", "MetFramesSent", "RoundsPosted", "TopsAsked")}

    def until(condition, reason, wait=4):
        end = u.GameplayStatics.get_time_seconds(game) + wait
        while not condition():
            if u.GameplayStatics.get_time_seconds(game) > end:
                raise RuntimeError(f"{reason}: {state()} packets={packets('pc')[-4:]}")
            yield from frames(1)

    def packets(kind):
        out = []
        for f in sorted(BRIDGE.glob("game-*.csv"), key=lambda f: f.stat().st_mtime_ns):
            text = f.read_text(encoding="utf-8-sig", errors="replace").replace("\\t", "\t")
            head = "shared\t" + kind + "\t"
            if head in text:
                out.append(text[text.index(head):].split('"')[0])
        return out

    def near(a, b):
        return abs(a - b) < 2e-3

    def shows(row):
        """The relayed Meteoriter picture in the game's own variables."""
        f = row.split("\t")
        shots = [s.split(",") for s in f[14].split(";")] if f[14] else []
        rocks = [s.split(",") for s in f[15].split(";")] if f[15] else []
        return (prop("FeedN") == int(f[2]) and prop("MScore") == int(f[3]) and prop("MWave") == int(f[4]) and prop("MLives") == int(f[5])
                and prop("MRunning") == (f[6] == "r") and near(prop("MSX"), float(f[11])) and near(prop("MSY"), float(f[12]))
                and len(prop("MBX")) == len(shots) and all(near(prop("MBX")[i], float(s[0])) for i, s in enumerate(shots))
                and len(prop("MRX")) == len(rocks) and all(near(prop("MRX")[i], float(r[0])) and prop("MRSize")[i] == int(r[3]) for i, r in enumerate(rocks)))

    pc_row = lambda q, owner, app, name: f"pc\tpc-lime\t{q}\t{owner}\t1\t{app}\t{name}"  # noqa: E731
    pcmet = WIRE["pcmet"]

    try:
        BRIDGE.mkdir(parents=True, exist_ok=True)
        for old in BRIDGE.glob("*.csv"):
            old.unlink()
        if not u.EditorLoadingAndSavingUtils.load_map(MAP):
            raise RuntimeError("Could not load L_Lunden")
        levels.editor_request_begin_play()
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
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))

        # 1. spectating the web player's Meteoriter, then their Klossar
        room([pc_row(3, 2, "meteors", "Webb"), pcmet[1]])
        yield from until(lambda: prop("Watching") and prop("FeedApp") == "meteors", "the web player's Meteoriter was not taken")
        check("their Meteoriter is drawn from their picture", shows(pcmet[1]), state=state())
        room([pc_row(3, 2, "meteors", "Webb"), pcmet[3]])
        yield from until(lambda: shows(pcmet[3]), "the newer Meteoriter picture did not replace the first")
        check("watching never plays: nothing steps, nothing goes out", not prop("Session") and prop("MetFramesSent") == 0)
        yield from capture("unreal-watch-meteoriter")
        room([pc_row(3, 2, "meteors", "Webb"), pcmet[7]])  # (the grid form: more rocks than outlines fit)
        yield from until(lambda: shows(pcmet[7]), "the grid picture was not taken")
        yield from capture("unreal-watch-meteoriter-grid")
        klossar = next(r for r in KLOSSAR[5] if r.startswith("pcscr\t"))
        room([pc_row(4, 2, "blocks", "Webb")])
        yield from until(lambda: not prop("Watching") and prop("RoomApp") == "blocks", "another app must drop the Meteoriter picture")
        check("the Meteoriter picture is forgotten", len(prop("MRX")) == 0 or not prop("MRunning"), state=state())
        room([pc_row(4, 2, "blocks", "Webb"), klossar])
        yield from until(lambda: prop("Watching") and prop("FeedApp") == "blocks", "the web player's Klossar was not taken")
        check("their Klossar is drawn", list(prop("Cells")) == [int(c) for c in klossar.split("\t")[3]])
        yield from capture("unreal-watch-klossar")

        # 2. player switch: the web player leaves; we take Lime and play Meteoriter
        room([pc_row(5, 0, "blocks", "")])
        yield from until(lambda: prop("RoomOwner") == 0 and not prop("Watching"), "their leaving did not show")
        yield from press("E")
        yield from until(lambda: packets("pc")[-1:] == ["shared\tpc\tpc-lime\tclaim\t5"], "E must claim the free computer")
        room([pc_row(6, 1, "blocks", "Klara")])
        yield from until(lambda: prop("Session"), "in control the game did not start")
        yield from until(lambda: sorted(p.split("\t")[3] for p in packets("game")) == ["klossar", "meteoriter"],
                         "taking the computer must ask for both lists once")
        asks = packets("game")
        check("the lists are asked for with our profile", all(p.split("\t")[2] == "get" and len(p.split("\t")) == 5 for p in asks), asks=asks)
        yield from press("Three")
        yield from until(lambda: packets("pc")[-1] == "shared\tpc\tpc-lime\tapp\t6\tmeteors", "3 must ask the room for Meteoriter")
        room([pc_row(7, 1, "meteors", "Klara")])
        yield from until(lambda: prop("RoomApp") == "meteors", "the room's Meteoriter did not show")
        yield from press("SpaceBar")
        yield from until(lambda: prop("MRunning"), "Space did not start Meteoriter on the shared computer")
        yield from until(lambda: prop("MetFramesSent") >= 3, "our Meteoriter picture did not go out", wait=6)
        mine = packets("scr")
        frame = mine[-1].split("\t")
        check("our Meteoriter picture for the launcher", frame[:4] == ["shared", "scr", "pc-lime", "meteors"] and len(frame) == 17
              and frame[7] == "r" and len([r for r in frame[16].split(";") if r]) == len(prop("MRX")), frame=frame)
        sent = prop("MetFramesSent")
        yield from seconds(2.0)
        check("paced: at most SCREEN_SHARE.hz a second", prop("MetFramesSent") - sent <= 9, sent=prop("MetFramesSent") - sent)

        # 3. the shared list arrives; a finished round is posted once
        room([pc_row(7, 1, "meteors", "Klara"), WIRE["gtop"]])
        yield from until(lambda: list(prop("TopBoards")) == ["meteoriter", "meteoriter"], "the shared list was not read")
        check("the shared list: names, scores, our row", list(prop("TopNames")) == ["Webb", "Klara"]
              and list(prop("TopScores")) == [720, 500] and list(prop("TopMe")) == [False, True])
        lime.set_editor_properties({"MLives": 1, "MSafeUntil": 0.0})
        before = len(packets("game"))
        yield from until(lambda: not prop("MRunning"), "the round did not end", wait=40)
        yield from until(lambda: len(packets("game")) > before, "the finished round was not posted")
        yield from seconds(1.0)
        posted = packets("game")[before:]
        check("one post for the round", len(posted) == 1 and posted[0].split("\t")[2:4] == ["put", "meteoriter"]
              and int(posted[0].split("\t")[5]) == prop("MScore") and prop("RoundsPosted") == 1, posted=posted)
        yield from capture("unreal-meteoriter-shared-top")
        yield from press("E")
        yield from until(lambda: not prop("Session") and packets("pc")[-1] == "shared\tpc\tpc-lime\trelease\t7", "E must leave and let go")

        # 4. a reconnect: rows without Lime; the next connection's rows: the web player's Meteoriter at once
        room([pc_row(8, 0, "meteors", "")])
        yield from until(lambda: prop("RoomOwner") == 0, "nobody controls after leaving")
        count = len(packets("pc")) + len(packets("game"))
        room([], own="self2")
        yield from until(lambda: not prop("Shared"), "rows without Lime must leave it local")
        room([pc_row(9, 2, "meteors", "Webb"), pcmet[5], WIRE["gtop"]], own="self2")
        yield from until(lambda: prop("Shared") and prop("Watching") and shows(pcmet[5]), "the next connection's picture was not taken")
        yield from frames(5)
        check("no duplicate command across the reconnect", len(packets("pc")) + len(packets("game")) == count)
        yield from capture("unreal-reconnect-watch")
        result["state"] = state()
        u.log("LUNDEN_LIME_SCREENS_OK")
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, editor)
