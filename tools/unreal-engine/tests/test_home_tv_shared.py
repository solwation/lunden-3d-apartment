"""#2688: the living-room TV shared through the room, over the game's real receiver, on the ordinary L_Lunden (-WithRhi).

The room's rows come from tools/unreal-engine/wire/hometv-shared.json: messages played by the real room code
(cloudflare/cinema.js RoomCinema for TV_MEDIA screen `lounge`, hometv-wire.mjs) turned into the launcher's rows by
unreal/Launcher/SharedHomeTv.cs (SharedHomeTvTests checks them). They reach the game the way the launcher writes them: the
players bridge's peers.csv (Packet + Shared) that BPC_LundenNetwork imports (ReadPeers) and BP_LundenLoungeTV reads
(ReadRoom). The film checks are answered in the launcher's CinemaBridge result format (CinemaBridge.Table) in the TV's
bridge directory.
1. Entering: the room's TV (nobody, no picture); the web player switches it on at programme 4: the set shows it.
2. Our wheel asks the room (a claim, nothing changes here); in control the change goes out once with a release; the
   room's programme 5 shows.
3. The web player keeps control: E and the remote are refused with the web's notice, no packet goes out; the room's
   refusal of an old claim is shown.
4. An approved film: its picture covers the screen and the caption follows the room's time position (playing, then paused
   at 0:42); a film that cannot be shown: a dark screen and the web's YouTube error; the film stopped: programme 5 again.
5. A reconnect: rows without the TV leave the set local; the next connection's row is applied at once; the web player
   switches the TV off: the set goes to standby.
Writes Saved/HomeTvShared2688/result.json and pictures; logs LUNDEN_HOME_TV_SHARED_OK.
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
OUT = PROJECT / "Saved/HomeTvShared2688"
BRIDGE = OUT / "bridge"
FILMS = OUT / "films"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
WIRE = json.loads((REPO / "tools/unreal-engine/wire/hometv-shared.json").read_text(encoding="utf-8"))
ROWS = WIRE["rows"]
PICTURE = REPO / "docs/verification/2687/web-lounge-undervattensvarld.png"  # (a stand-in for the film's thumbnail)
MISSING = "Filmen saknas eller är privat. Välj en annan film."           # CinemaBridge.Missing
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
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": [], "packets": []}
    deadline = time.monotonic() + 380
    isolation = save_isolation.isolate()
    events = [0]

    def check(name, passed, **details):
        result["checks"].append({"name": name, "pass": bool(passed), **details})
        if not passed:
            raise RuntimeError(f"{name}: {details}")

    def frames(count):
        for _ in range(count):
            if time.monotonic() > deadline:
                raise RuntimeError("The shared home TV PIE test timed out")
            yield

    def seconds(s):
        end = u.GameplayStatics.get_time_seconds(game) + s
        while u.GameplayStatics.get_time_seconds(game) < end:
            yield from frames(1)

    def press(key):
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", pc)
        yield from frames(3)
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", pc)
        yield from frames(6)

    def capture(name):
        if not RHI:
            return
        yield from seconds(1.0)  # (the caption's text is new geometry: let the temporal history settle)
        target = OUT / (name + ".png")
        target.unlink(missing_ok=True)
        expected = viewport_capture.request(game, target, pc)
        while not target.exists():
            yield from frames(1)
        yield from frames(3)
        viewport_capture.verify(target, expected)

    def room(index=None, own="self"):
        """The launcher's peers table as PlayerBridge writes it: our frame and the Shared rows (header first); a fixture
        refusal row gets a new event number."""
        rows = []
        if index is not None:
            for row in ROWS[index]:
                if row.startswith("N\t"):
                    events[0] += 1
                    row = str(40 + events[0]) + row[1:]
                rows.append(row)
        shared = "\n".join([f"1\t{own}\t10\t10\t0\t", *rows])
        target = BRIDGE / "peers.csv"
        tmp = target.with_suffix(".tmp")
        tmp.write_text(table([("Packet", "1\t" + own), ("Shared", shared)]), encoding="utf-8-sig")
        tmp.replace(target)
        # (a bridge set at play time has no SyncPresence timer: the production importer runs here as that timer would)
        network.call_method("ReadPeers")

    def prop(name):
        return tv.get_editor_property(name)

    def until(condition, reason, wait=4):
        end = u.GameplayStatics.get_time_seconds(game) + wait
        while not condition():
            if u.GameplayStatics.get_time_seconds(game) > end:
                raise RuntimeError(f"{reason}: shared={prop('Shared')} owner={prop('RoomOwner')} powered={prop('Powered')} "
                                   f"channel={prop('Channel')} video={prop('RoomVideo')!r} film={prop('FilmState')} "
                                   f"said={prop('Said')!r} packets={packets()} caption={caption()!r}")
            yield from frames(1)

    def packets():
        out = []
        for f in sorted(BRIDGE.glob("game-*.csv"), key=lambda f: f.stat().st_mtime_ns):
            text = f.read_text(encoding="utf-8-sig", errors="replace").replace("\\t", "\t")
            if "shared\ttv" in text:
                out.append(text[text.index("shared\ttv"):].split('"')[0])
        return out

    def caption():
        return str(prop("Caption").get_editor_property("text"))

    def answer(ok, words=""):
        """The launcher's CinemaBridge answer to the TV's film request (Table("film", ...))."""
        asked = None
        end = time.monotonic() + 10
        while asked is None:
            found = [f for f in FILMS.glob("cinema-*.csv")]
            if found:
                asked = found[0]
                break
            if time.monotonic() > end:
                raise RuntimeError("The TV never asked the launcher to check the film")
            yield from frames(1)
        request = asked.read_text(encoding="utf-8-sig", errors="replace")
        ident = asked.stem[len("cinema-"):]
        asked.unlink()
        film = request.split('"Packet","')[1].split('"')[0].replace("\\t", "\t")
        rows = [("Packet", "ok" if ok else "no"), ("Kind", "film"), ("Message", words), ("Count", "1" if ok else "0")]
        if ok:
            rows.append(("I0", "\t".join([film.split("\t")[1], "Big Buck Bunny", "Blender", str(PICTURE).replace("\\", "/"), "Big Buck Bunny"])))
        (FILMS / f"result-{ident}.csv").write_text(table(rows), encoding="utf-8-sig")
        return film

    try:
        for folder in (BRIDGE, FILMS):
            folder.mkdir(parents=True, exist_ok=True)
            for old in folder.glob("*.csv"):
                old.unlink()
        if not u.EditorLoadingAndSavingUtils.load_map(MAP):
            raise RuntimeError("Could not load L_Lunden")
        levels.editor_request_begin_play()
        pawn = hand = None
        while not hand or not hand.get_editor_property("HomeReady"):
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hand = next((c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C"), None)
            yield from frames(1)
        pc = pawn.get_controller()
        camera = pc.player_camera_manager
        stats = pc.get_component_by_class(u.load_class(None, "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"))

        def tv_count():
            saved = stats.call_method("LoadStats")
            return next((int(value) for key, value in saved.get_editor_property("Counters").items() if str(key) == "tv"), 0)

        before_tv_count = tv_count()
        network = pawn.get_component_by_class(u.load_class(None, NETWORK))
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Year": 2026, "Month": 6, "Day": 15,
                                   "Hour": 13.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
        sky.call_method("UpdateSky")
        tv, = u.GameplayStatics.get_all_actors_with_tag(game, "tv:lounge")
        tv.set_editor_property("Bridge", str(FILMS).replace("\\", "/"))
        panel = tv.get_editor_property("Screen")
        aim, _ = panel.get_owner().get_actor_bounds(False)
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(aim.x, aim.y + 175, half + 6), False, True)  # (test_lounge_tv.py's place)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(35)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), aim))
        yield from frames(8)
        check("local standby before the room", not prop("Shared") and not prop("Powered"))

        # 1. the launcher connects; the room's TV arrives, then the web player's switch
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))
        room(1)
        yield from until(lambda: prop("Shared"), "the room's TV row was not taken")
        check("entering: the room's TV, nobody controls", prop("RoomOwner") == 0 and not prop("Powered"))
        room(4)
        yield from until(lambda: prop("Powered") and prop("Channel") == 4, "the web player's switch did not show")
        yield from seconds(.6)
        yield from capture("unreal-shared-web-on")
        check("the web player's switch: on, programme 4", prop("Powered") and prop("Channel") == 4 and prop("RoomOwner") == 0)

        # 2. our wheel asks the room; in control the change goes out once with a release
        yield from press("MouseScrollUp")
        yield from until(lambda: packets() == ["shared\ttv\tlounge\tclaim\t3"], "the wheel must ask the room for control")
        check("the wheel claims instead of switching here", prop("Channel") == 4 and prop("Pending"), packets=packets())
        room(5)
        yield from until(lambda: len(packets()) == 3, "the change did not follow the claim")
        check("in control: the programme once, then control let go", packets()[1:] == ["shared\ttv\tlounge\ttv\t4\t1\t5",
                                                                                         "shared\ttv\tlounge\trelease\t4"], packets=packets())
        room(6)
        yield from until(lambda: prop("Channel") == 5, "the room's programme 5 did not show")
        room(7)
        yield from frames(5)
        check("no duplicate command", len(packets()) == 3 and prop("Channel") == 5 and prop("RoomOwner") == 0, packets=packets())

        # 3. the web player keeps control
        room(8)
        yield from until(lambda: prop("RoomOwner") == 2, "the web player's control did not show")
        yield from press("E")
        yield from until(lambda: prop("Said") == "Någon annan styr TV:n just nu.", "E while the web player controls must be refused")
        check("refused here: nothing goes out, the TV stays", len(packets()) == 3 and prop("Powered") and prop("Channel") == 5)
        check("shared power, room updates and refused E did not count", tv_count() == before_tv_count)
        yield from capture("unreal-shared-refused")
        room(9)
        yield from until(lambda: prop("Said") == "Någon annan styr skärmen just nu.", "the room's refusal did not show")

        # 4. films
        room(11)
        film = yield from answer(True)
        check("an approved film is checked by the launcher", film == "film\tIAVdGTQxxR4", film=film)
        yield from until(lambda: prop("FilmState") == 1, "the film's picture did not come")
        yield from seconds(3.2)
        playing = caption()
        yield from capture("unreal-shared-film-playing")
        check("the film covers the screen; the caption follows the room's time", prop("RoomVideo") == "IAVdGTQxxR4"
              and "Big Buck Bunny" in playing and "Spelar 0:0" in playing and "Webb styr" in playing, caption=playing)
        room(12)
        yield from until(lambda: "Pausad 0:42" in caption(), "the paused position did not show")
        yield from seconds(1.5)
        check("paused: the time position stays", "Pausad 0:42" in caption(), caption=caption())
        yield from capture("unreal-shared-film-paused")
        room(13)
        film = yield from answer(False, MISSING)
        yield from until(lambda: prop("FilmState") == 2 and MISSING in caption(), "the unavailable film's error did not show")
        yield from capture("unreal-shared-film-missing")
        check("a film that cannot be shown: a dark screen and the web's error", film == "film\tAAAAAAAAAAA", caption=caption())
        room(14)
        yield from until(lambda: prop("RoomVideo") == "" and caption() == "", "the stopped film did not leave the screen")
        check("the film stopped: programme 5 again", prop("Powered") and prop("Channel") == 5)

        # 5. a reconnect: no TV row first, then the next connection's state; the web player switches off
        room(16, own="self2")
        yield from until(lambda: not prop("Shared"), "rows without the TV must leave the set local")
        room(17, own="self2")
        yield from until(lambda: prop("Shared") and prop("RoomOwner") == 0, "the next connection's TV row was not taken")
        check("after the reconnect: the room's TV at once", prop("Powered") and prop("Channel") == 5)
        room(20, own="self2")
        yield from until(lambda: not prop("Powered"), "the web player's switch-off did not show")
        yield from frames(5)
        check("switched off by the web player: standby", panel.get_material(prop("ScreenSlot")) == prop("OffMaterial"))
        yield from capture("unreal-shared-web-off")
        result["packets"] = packets()
        check("room reconnect and restored TV state did not count", tv_count() == before_tv_count)
        u.log("LUNDEN_HOME_TV_SHARED_OK")
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, editor)
