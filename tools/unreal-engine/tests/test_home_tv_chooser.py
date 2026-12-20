"""#3016: the home TVs' film chooser and the bedroom sets shared through the room, on the ordinary L_Lunden (-WithRhi).

The launcher's rows reach the game the way PlayerBridge writes them (peers.csv: Packet + Shared, imported by
BPC_LundenNetwork.ReadPeers) in the `hometv screen q owner on ch video playing position name` format SharedHomeTv.cs
writes (SharedHomeTvTests checks that format against the real RoomCinema, and its live run sends this test's packets).
The CinemaBridge answers (search and film) are written in the launcher's result format in the TVs' bridge directory.
1. Sovrum 1 and Sovrum 3, each in turn: entering, the room's TV shows on that set only; our wheel claims; in control the
   programme goes out once with a release; another player's control refuses E with the web's notice.
2. The real remote is taken with E. In Sovrum 1 its click opens the film dialog titled "TV · Sovrum 1": a claim goes
   out, the launcher's search answers the suggestions; in control the dialog says so and control is kept while it is
   open; a picked film is selected, the dialog closes and control is let go; the room's film covers the screen.
3. A pick before control came waits for it (claim, then select once control comes); the controller's Pausa sends the
   room's position; closing the dialog lets go.
4. Out of a room the remote keeps its local click (no dialog).
5. #3222: "Titta i webbläsaren": off without an approved film; on the set's film it builds the YouTube link at the room's
   time position (±2 s); the BIO's dialog does the same for the room's checked film and turns off for an unavailable
   one. The test reads the built link (NoBrowser), it does not start a browser.
Writes Saved/HomeTvChooser3016/result.json and pictures; logs LUNDEN_HOME_TV_CHOOSER_OK.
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
OUT = PROJECT / "Saved/HomeTvChooser3016"
BRIDGE = OUT / "bridge"
FILMS = OUT / "films"
CINEMA = OUT / "cinema"
WATCH = "https://www.youtube.com/watch?v="
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
PICTURE = REPO / "docs/verification/2687/web-lounge-undervattensvarld.png"  # (a stand-in for the films' thumbnails)
FILM = "IAVdGTQxxR4"
OTHER = "aqz-KE-bpKQ"
STAND = {"lounge": 175, "bedroom1": 150, "bedroom3": 110}
NAMES = {"lounge": "TV · Vardagsrummet", "bedroom1": "TV · Sovrum 1", "bedroom3": "TV · Sovrum 3"}
OWNED = "Någon annan styr TV:n just nu."
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(600)


def esc(text):
    for plain, escaped in (("\\", "\\\\"), ("\n", "\\n"), ("\r", "\\r"), ("\t", "\\t"), ("'", "\\'"), ('"', '\\"')):
        text = text.replace(plain, escaped)
    return text.replace('"', '""')


def table(rows):
    """PresencePacket.Write / Row: the launcher's CSV string table."""
    return "Key,SourceString\n" + "".join(f'"{key}","{esc(value)}"\n' for key, value in rows)


def tv_row(screen, q, owner, on, ch, video="", playing=0, position=0, name=""):
    return "\t".join(map(str, ["hometv", screen, q, owner, on, ch, video, playing, position, name]))


@u.AutomationScheduler.add_latent_command
def run():
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": [], "packets": []}
    deadline = time.monotonic() + 560
    isolation = save_isolation.isolate()

    def check(name, passed, **details):
        result["checks"].append({"name": name, "pass": bool(passed), **details})
        if not passed:
            raise RuntimeError(f"{name}: {details}")

    def frames(count):
        for _ in range(count):
            if time.monotonic() > deadline:
                raise RuntimeError("The home TV chooser PIE test timed out")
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

    def capture(name, ui=False):
        if not RHI:
            return
        yield from seconds(1.0)
        target = OUT / (name + ".png")
        target.unlink(missing_ok=True)
        expected = None
        if ui:  # (the film dialog is UMG: only "shot showui" draws it)
            u.SystemLibrary.execute_console_command(game, f'shot showui filename="{target.as_posix()}" -nosuffix', pc)
        else:
            expected = viewport_capture.request(game, target, pc)
        while not target.exists():
            yield from frames(1)
        yield from frames(3)
        viewport_capture.verify(target, expected)

    def room(*rows, own="self"):
        shared = "\n".join([f"1\t{own}\t10\t10\t0\t", *rows])
        target = BRIDGE / "peers.csv"
        tmp = target.with_suffix(".tmp")
        tmp.write_text(table([("Packet", "1\t" + own), ("Shared", shared)]), encoding="utf-8-sig")
        tmp.replace(target)
        network.call_method("ReadPeers")

    def packets():
        out = []
        for f in sorted(BRIDGE.glob("game-*.csv"), key=lambda f: f.stat().st_mtime_ns):
            text = f.read_text(encoding="utf-8-sig", errors="replace").replace("\\t", "\t")
            if "shared\ttv" in text:
                out.append(text[text.index("shared\ttv"):].split('"')[0])
        return out

    def state(tv):
        return {k: tv.get_editor_property(k) for k in ("Shared", "RoomOwner", "Powered", "Channel", "RoomVideo", "FilmState",
                                                        "Said", "WantsControl", "PendingChoice", "ChooserOpens")}

    def until(condition, reason, tv, wait=5):
        end = u.GameplayStatics.get_time_seconds(game) + wait
        while not condition():
            if u.GameplayStatics.get_time_seconds(game) > end:
                raise RuntimeError(f"{reason}: {state(tv)} packets={packets()}")
            yield from frames(1)

    def answer(kind, rows, message="", folder=FILMS):
        """The launcher's CinemaBridge answer to the next request of `kind` (Table(kind, ...))."""
        end = time.monotonic() + 12
        while True:
            for asked in folder.glob("cinema-*.csv"):
                request = asked.read_text(encoding="utf-8-sig", errors="replace")
                packet = request.split('"Packet","')[1].split('"')[0].replace("\\t", "\t")
                if packet.split("\t")[0] != kind:
                    continue
                ident = asked.stem[len("cinema-"):]
                asked.unlink()
                body = [("Packet", "ok" if rows else "no"), ("Kind", kind), ("Message", message), ("Count", str(len(rows)))]
                for i, (vid, title) in enumerate(rows):
                    body.append((f"I{i}", "\t".join([vid, title, "Blender", str(PICTURE).replace("\\", "/"), title])))
                (folder / f"result-{ident}.csv").write_text(table(body), encoding="utf-8-sig")
                return packet
            if time.monotonic() > end:
                raise RuntimeError(f"No {kind} request reached the launcher")
            yield from frames(1)

    def hit_under_crosshair(reach=900):
        eye = camera.get_camera_location()
        end = eye + camera.get_camera_rotation().get_forward_vector() * reach
        hit = u.SystemLibrary.line_trace_single(game, eye, end, u.TraceTypeQuery.ECC_VISIBILITY, True,
                                                [pawn, hand.get_editor_property("HeldActor")], u.DrawDebugTrace.NONE, True)
        if isinstance(hit, tuple):
            hit = hit[-1] if hit[0] else None
        return hit.to_tuple()[9] if hit else None

    def dialog_text(tv, key):
        dialog = tv.get_editor_property("Dialog")
        widget = dialog.get_editor_property(key)
        if isinstance(widget, u.InvalidationBox):
            widget = widget.get_content()
        return str(widget.get_text())

    try:
        for folder in (BRIDGE, FILMS, CINEMA):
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
        network = pawn.get_component_by_class(u.load_class(None, NETWORK))
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Year": 2026, "Month": 6, "Day": 15,
                                   "Hour": 13.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
        sky.call_method("UpdateSky")
        tvs = {name: u.GameplayStatics.get_all_actors_with_tag(game, "tv:" + name)[0] for name in NAMES}
        for name, tv in tvs.items():
            tv.set_editor_property("Bridge", str(FILMS).replace("\\", "/"))
            check(f"{name}: the screen's name", tv.get_editor_property("ScreenName") == NAMES[name])
        half = pawn.capsule_component.get_scaled_capsule_half_height()

        def go_to(name):
            tv = tvs[name]
            panel = tv.get_editor_property("Screen")
            aim, _ = panel.get_owner().get_actor_bounds(False)
            housing = min((a for a in tv.get_editor_property("Parts") if a != panel.get_owner()),
                          key=lambda a: -a.get_actor_bounds(False)[1].z)
            back, _ = housing.get_actor_bounds(False)
            front = u.Vector(aim.x - back.x, aim.y - back.y, 0).normal()
            spot = aim + front * STAND[name]
            down = u.SystemLibrary.line_trace_single(game, u.Vector(spot.x, spot.y, aim.z + 40), u.Vector(spot.x, spot.y, aim.z - 400),
                                                     u.TraceTypeQuery.ECC_VISIBILITY, True, [pawn, hand.get_editor_property("HeldActor")],
                                                     u.DrawDebugTrace.NONE, True)
            if isinstance(down, tuple):
                down = down[-1] if down[0] else None
            ground = down.to_tuple()[4].z if down else aim.z - 130
            pawn.set_actor_location(u.Vector(spot.x, spot.y, ground + half + 6), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from frames(30)
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), aim))
            yield from frames(8)

        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))

        # 1. the bedroom sets shared through the room
        q = 0
        for name in ("bedroom1", "bedroom3"):
            tv = tvs[name]
            yield from go_to(name)
            sent = len(packets())
            q += 1
            room(tv_row(name, q, 0, 1, 3))
            yield from until(lambda: tv.get_editor_property("Shared") and tv.get_editor_property("Channel") == 3
                             and tv.get_editor_property("Powered"), f"{name}: the room's TV did not show", tv)
            others = [n for n, t in tvs.items() if n != name and t.get_editor_property("Shared")]
            check(f"{name}: the room's TV shows on this set only", not others, others=others)
            if name == "bedroom1":
                yield from capture("unreal-bedroom1-shared-on")
            hit = hit_under_crosshair()
            check(f"{name}: the crosshair is on the set", hit in list(tv.get_editor_property("Parts")),
                  hit=hit.get_name() if hit else None, eye=str(camera.get_camera_location()))
            for _ in range(3):  # (a wheel notch is a one-frame pulse: an injected one can fall between the TV's ticks)
                yield from press("MouseScrollUp")
                if len(packets()) > sent:
                    break
            yield from until(lambda: packets()[sent:] == [f"shared\ttv\t{name}\tclaim\t{q}"], f"{name}: the wheel must claim", tv)
            q += 1
            room(tv_row(name, q, 1, 1, 3))
            yield from until(lambda: len(packets()) == sent + 3, f"{name}: the change did not follow the claim", tv)
            check(f"{name}: in control the programme once, then control let go",
                  packets()[sent + 1:] == [f"shared\ttv\t{name}\ttv\t{q}\t1\t4", f"shared\ttv\t{name}\trelease\t{q}"],
                  packets=packets()[sent:])
            q += 1
            room(tv_row(name, q, 0, 1, 4))
            yield from until(lambda: tv.get_editor_property("Channel") == 4, f"{name}: the room's programme 4 did not show", tv)
            q += 1
            room(tv_row(name, q, 2, 1, 4, name="Webb"))
            yield from until(lambda: tv.get_editor_property("RoomOwner") == 2, f"{name}: the web player's control did not show", tv)
            sent = len(packets())
            yield from press("E")
            yield from until(lambda: tv.get_editor_property("Said") == OWNED, f"{name}: E must be refused", tv)
            check(f"{name}: refused: nothing goes out, the TV stays", len(packets()) == sent and tv.get_editor_property("Powered"))
            q += 1
            room(tv_row(name, q, 0, 1, 4))
            yield from until(lambda: tv.get_editor_property("RoomOwner") == 0, f"{name}: control was not let go", tv)

        # 2. the remote's click on a shared set opens the film chooser
        remote_tag = str(tvs["lounge"].get_editor_property("RemoteTag"))
        box, = u.GameplayStatics.get_all_actors_with_tag(game, "carry:" + remote_tag)
        for position in ((365, 1000), (445, 1050), (365, 1135), (330, 1070)):
            pawn.set_actor_location(u.Vector(*position, half + 6), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from frames(10)
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), box.get_actor_location()))
            yield from frames(6)
            hand.call_method("Look")
            if hand.get_editor_property("HitActor") == box:
                u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
                yield from frames(2)
                u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
                yield from frames(1)
                end = u.GameplayStatics.get_time_seconds(game) + 2.0
                while hand.get_editor_property("Held") < 0 and u.GameplayStatics.get_time_seconds(game) < end:
                    yield from frames(1)
                break
        else:
            raise RuntimeError("No hand trace hit the remote's grab box")
        check("ordinary E takes the remote", hand.get_editor_property("Held") >= 0,
              held=hand.get_editor_property("Held"), actor=str(hand.get_editor_property("HeldActor")))

        tv = tvs["bedroom1"]
        yield from go_to("bedroom1")
        q += 1
        room(tv_row("bedroom1", q, 0, 1, 4))  # (the room sends a TV's state to the players in front of it)
        yield from until(lambda: tv.get_editor_property("Shared") and tv.get_editor_property("RoomQ") == q,
                         "the room's Sovrum 1 row did not come back", tv)
        sent = len(packets())
        yield from press("LeftMouseButton")
        yield from until(lambda: tv.get_editor_property("ChooserOpens") == 1, "the remote's click must open the chooser", tv)
        dialog = tv.get_editor_property("Dialog")
        check("the chooser is open, titled with the screen's name, and asks for control",
              dialog.get_editor_property("Open") and dialog_text(tv, "Title") == "TV · Sovrum 1"
              and tv.get_editor_property("WantsControl") and pc.get_editor_property("show_mouse_cursor"),
              title=dialog_text(tv, "Title"))
        yield from until(lambda: packets()[sent:] == [f"shared\ttv\tbedroom1\tclaim\t{q}"], "opening must claim", tv)
        yield from frames(3)
        check("#3222: no film on the set: Titta i webbläsaren is off",
              not dialog.get_editor_property("BrowserButton").get_is_enabled() and dialog.get_editor_property("FilmId") == "")
        search = yield from answer("search", [(FILM, "Big Buck Bunny"), (OTHER, "Sintel")])
        check("the suggestions go to the launcher's search", search == "search\tanimerad kortfilm", search=search)
        yield from until(lambda: len(dialog.get_editor_property("ResultIds")) == 8
                         and dialog.get_editor_property("ResultIds")[0] == FILM, "the results did not reach the dialog", tv)
        check("the dialog shows the results", dialog_text(tv, "Status") in ("Välj vad alla ska se på TV-skärmen.",
                                                                             "Ingen styr TV · Sovrum 1 just nu."),
              status=dialog_text(tv, "Status"))
        q += 1
        room(tv_row("bedroom1", q, 1, 1, 4))
        yield from until(lambda: tv.get_editor_property("RoomOwner") == 1, "our control did not show", tv)
        yield from frames(5)
        check("in control: the dialog says so and control is kept while it is open",
              dialog_text(tv, "Status") == "Du styr TV · Sovrum 1. Filmen visas på TV-skärmen."
              and len(packets()) == sent + 1, status=dialog_text(tv, "Status"), packets=packets()[sent:])
        yield from capture("unreal-bedroom1-chooser", ui=True)
        dialog.call_method("Pick", (0,))
        yield from until(lambda: len(packets()) == sent + 3, "the pick did not go to the room", tv)
        check("a picked film is selected, then control let go; the dialog closes",
              packets()[sent + 1:] == [f"shared\ttv\tbedroom1\tselect\t{q}\t{FILM}", f"shared\ttv\tbedroom1\trelease\t{q}"]
              and not dialog.get_editor_property("Open") and not pc.get_editor_property("show_mouse_cursor")
              and not tv.get_editor_property("WantsControl"), packets=packets()[sent:])
        q += 1
        room(tv_row("bedroom1", q, 1, 1, 4, FILM, 1, 0))
        film = yield from answer("film", [(FILM, "Big Buck Bunny")])
        check("the room's film is checked by the launcher", film == "film\t" + FILM, film=film)
        q += 1
        room(tv_row("bedroom1", q, 0, 1, 4, FILM, 1, 0.5))
        yield from until(lambda: tv.get_editor_property("FilmState") == 1, "the film's picture did not come", tv)
        check("no second release", len(packets()) == sent + 3, packets=packets()[sent:])
        yield from capture("unreal-bedroom1-film")

        # 3. a pick before control came; the controller's Pausa; closing lets go
        sent = len(packets())
        yield from frames(10)
        yield from press("LeftMouseButton")
        yield from until(lambda: tv.get_editor_property("ChooserOpens") == 2, "the chooser did not open again", tv)
        dialog = tv.get_editor_property("Dialog")
        yield from answer("search", [(OTHER, "Sintel")])
        yield from until(lambda: list(dialog.get_editor_property("ResultIds"))[:1] == [OTHER], "the second search did not show", tv)
        dialog.call_method("Pick", (0,))
        yield from frames(5)
        check("picked before control: claimed, the choice waits", tv.get_editor_property("PendingChoice") == OTHER
              and packets()[sent:] == [f"shared\ttv\tbedroom1\tclaim\t{q}"] * len(packets()[sent:]) and len(packets()) > sent,
              packets=packets()[sent:])
        q += 1
        room(tv_row("bedroom1", q, 1, 1, 4, FILM, 1, 2))
        yield from until(lambda: packets()[-2:] == [f"shared\ttv\tbedroom1\tselect\t{q}\t{OTHER}", f"shared\ttv\tbedroom1\trelease\t{q}"],
                         "the waiting choice must be selected once control came, then control let go", tv)
        q += 1
        room(tv_row("bedroom1", q, 0, 1, 4, OTHER, 1, 0))
        yield from answer("film", [(OTHER, "Sintel")])
        sent = len(packets())
        yield from frames(10)
        yield from press("LeftMouseButton")
        yield from until(lambda: tv.get_editor_property("ChooserOpens") == 3, "the chooser did not open a third time", tv)
        dialog = tv.get_editor_property("Dialog")
        yield from answer("search", [(FILM, "Big Buck Bunny")])
        q += 1
        room(tv_row("bedroom1", q, 1, 1, 4, OTHER, 1, 30))
        since = u.GameplayStatics.get_time_seconds(game)
        yield from until(lambda: tv.get_editor_property("RoomOwner") == 1, "our control did not show again", tv)
        # 5a. #3222: the set's approved film in the player's browser at the room's position (playing from 30 s)
        dialog.set_editor_property("NoBrowser", True)
        browser = dialog.get_editor_property("BrowserButton")
        yield from frames(3)
        check("#3222: the set's approved film: Titta i webbläsaren is on", browser.get_is_enabled(),
              film=dialog.get_editor_property("FilmId"), state=state(tv))
        yield from capture("unreal-bedroom1-browser", ui=True)
        browser.on_clicked.broadcast()
        yield from frames(1)
        link = dialog.get_editor_property("LastLink")
        expected = 30 + u.GameplayStatics.get_time_seconds(game) - since
        at = int(link.rsplit("&t=", 1)[-1].rstrip("s")) if link.startswith(WATCH + OTHER + "&t=") and link.endswith("s") else -99
        check("#3222: the link opens the set's film at the room's time position (±2 s)", abs(at - expected) <= 2,
              link=link, expected=round(expected, 2))
        pause = dialog.get_editor_property("PauseButton")
        check("in control of a film: the controls are enabled", pause.get_is_enabled())
        pause.on_clicked.broadcast()  # (the dialog's Pausa, as a click)
        yield from until(lambda: any(p.startswith(f"shared\ttv\tbedroom1\tpause\t{q}\t3") for p in packets()[sent:]),
                         "Pausa must send the room's position", tv)
        dialog.call_method("End")
        yield from until(lambda: packets()[-1] == f"shared\ttv\tbedroom1\trelease\t{q}", "closing must let control go", tv)
        check("Pausa with the position, then closing lets go", True, packets=packets()[sent:])

        # 4. out of a room the remote keeps its local click
        room(own="self")
        yield from until(lambda: not tv.get_editor_property("Shared"), "rows without the TV must leave the set local", tv)
        opens, was = tv.get_editor_property("ChooserOpens"), tv.get_editor_property("Channel")
        yield from frames(10)
        yield from press("LeftMouseButton")
        yield from frames(5)
        check("out of a room: no dialog, the local click", tv.get_editor_property("ChooserOpens") == opens
              and not pc.get_editor_property("show_mouse_cursor"), state=state(tv), was=was)

        # 5b. #3222: the BIO's dialog: the room's checked film at its (paused) position; an unavailable film turns it off
        cinema, = u.GameplayStatics.get_all_actors_with_tag(game, "cinema:2677:listener")
        cinema.set_editor_property("BridgeOverride", str(CINEMA).replace("\\", "/"))
        cinema.call_method("Setup")
        room("\t".join(["cinema", "1", "2", FILM, "0", "42.5", "Webb"]))
        film = yield from answer("film", [(FILM, "Big Buck Bunny")], folder=CINEMA)
        check("the BIO's room film is checked", film == "film\t" + FILM, film=film)
        yield from until(lambda: cinema.get_editor_property("Chosen") == FILM, "the BIO's film did not show", tv)
        cinema.call_method("OpenDialog")
        yield from frames(3)
        bio = cinema.get_editor_property("Dialog")
        bio.set_editor_property("NoBrowser", True)
        button = bio.get_editor_property("BrowserButton")
        check("#3222: the BIO's checked film: Titta i webbläsaren is on", button.get_is_enabled(),
              film=bio.get_editor_property("FilmId"))
        yield from capture("unreal-cinema-browser", ui=True)
        button.on_clicked.broadcast()
        yield from frames(1)
        check("#3222: the BIO's link: the room's film at its paused position", bio.get_editor_property("LastLink") == WATCH + FILM + "&t=42s",
              link=bio.get_editor_property("LastLink"))
        room("\t".join(["cinema", "2", "2", OTHER, "1", "0", "Webb"]))
        yield from until(lambda: cinema.get_editor_property("RoomVideo") == OTHER, "the BIO's new room film did not come", tv)
        yield from frames(3)
        check("#3222: a new room film not yet checked: off", not button.get_is_enabled(), film=bio.get_editor_property("FilmId"))
        yield from answer("film", [], "Filmen går inte att visa här.", folder=CINEMA)
        yield from until(lambda: cinema.get_editor_property("Notice") != "", "the unavailable film's notice did not come", tv)
        yield from frames(3)
        check("#3222: an unavailable film: off", not button.get_is_enabled(), film=bio.get_editor_property("FilmId"))
        bio.call_method("End")
        result["packets"] = packets()
        u.log("LUNDEN_HOME_TV_CHOOSER_OK")
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, editor)
