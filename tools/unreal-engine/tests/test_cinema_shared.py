"""#2678: the BIO's shared film in a room, over the game's real receiver, on the ordinary map.

The room's rows come from tools/unreal-engine/wire/cinema-shared.json: messages played by the real room code
(cloudflare/cinema.js RoomCinema, cinema-wire.mjs) turned into the launcher's rows by unreal/Launcher/SharedCinema.cs
(SharedCinemaTests checks them). They reach the game the way the launcher writes them: the players bridge's peers.csv
(Packet + Shared) that BPC_LundenNetwork imports and BPC_LundenSharedRoom reads; BP_LundenCinema takes its row from there.
The film checks and pictures come from the launcher's real CinemaBridge on the live Worker (LUNDEN_TEST_CINEMA_BRIDGE_FILE,
as test_cinema.py).
1. Entering: the room's BIO (nobody, no film) and the screen at rest.
2. Another player chooses a film: its picture, "Spelar" and who controls; then pauses at 42.5 s: "Pausad 0:42".
3. E on the screen asks for control (`shared ci claim`); in control the dialog's Spela / Pausa send `play` / `pause q p`
   for the room's revision; closing the dialog lets control go (`release`).
4. The other player chooses an unavailable film: the web's error on a dark screen; a poster choice while the other
   controls is refused in the game's words; the room's refusal of an old command is shown once.
5. A reconnect (a new welcome, the same film) is applied at once. The way out stays free.
Writes Saved/CinemaShared2678/result.json and pictures (-WithRhi); logs LUNDEN_CINEMA_SHARED_OK.
"""
import json
import os
from pathlib import Path
import shutil
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
import save_isolation  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
WIRE = json.loads((TOOLS / "wire/cinema-shared.json").read_text(encoding="utf-8"))
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
SHARED = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom.BPC_LundenSharedRoom_C"
OUT = PROJECT / "Saved/CinemaShared2678"
BRIDGE = OUT / "bridge"
FILM_FILE = Path(os.environ.get("LUNDEN_TEST_CINEMA_BRIDGE_FILE", Path(os.environ.get("TEMP", "/tmp")) / "cinema2677-bridge.txt"))
MISSING = "Filmen saknas eller är privat. Välj en annan film."
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "steps": {}, "shots": {}, "walk": []}
u.AutomationScheduler.set_latent_command_timeout(300)


def xyz(v):
    return [round(v.x, 1), round(v.y, 1), round(v.z, 1)]


def escape(text):  # unreal/Launcher/PlayerBridge.cs PresencePacket.Row
    for plain, escaped in (("\\", "\\\\"), ("\n", "\\n"), ("\r", "\\r"), ("\t", "\\t"), ("'", "\\'"), ('"', '\\"')):
        text = text.replace(plain, escaped)
    return text.replace('"', '""')


@u.AutomationScheduler.add_latent_command
def run():
    film_bridge = FILM_FILE.read_text(encoding="utf-8").strip()
    if not Path(film_bridge).is_dir():
        raise RuntimeError(f"No running CinemaBridge at {film_bridge}")
    club = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]
    spec, club = club["cinema"], club["clubhouse"]
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("Could not load L_Lunden")
    saved = save_isolation.isolate()
    OUT.mkdir(parents=True, exist_ok=True)
    BRIDGE.mkdir(parents=True, exist_ok=True)
    for old in [*BRIDGE.glob("game-*.csv"), *BRIDGE.glob("peers.*")]:
        old.unlink()
    deadline = time.monotonic() + 270
    rows = WIRE["rows"]

    def wait(reason):
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out while {reason}: {json.dumps(result)[:1500]}")
        yield

    def until(check, reason, seconds=20):
        end = time.monotonic() + seconds
        while not check():
            if time.monotonic() > end:
                raise RuntimeError(f"Timed out while {reason}: {state()}")
            yield from wait(reason)

    def elapsed():
        return u.GameplayStatics.get_time_seconds(game)

    def frames(seconds):
        end = elapsed() + seconds
        while elapsed() < end:
            yield from wait("waiting for game frames")

    def feet():
        return pawn.get_actor_location() - u.Vector(0, 0, pawn.capsule_component.get_scaled_capsule_half_height())

    def press(key):
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", player)

    def release(key):
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", player)

    def face(target):
        camera = player.player_camera_manager
        player.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), target))
        yield from frames(.14)

    def aimed():
        camera = player.player_camera_manager
        eye = camera.get_camera_location()
        hit = u.SystemLibrary.line_trace_single(game, eye, eye + u.MathLibrary.get_forward_vector(camera.get_camera_rotation()) * 250,
                                               u.TraceTypeQuery.ECC_VISIBILITY, False, [pawn], u.DrawDebugTrace.NONE, True)
        if isinstance(hit, tuple):
            hit = hit[-1] if hit[0] else None
        return hit.to_tuple()[9] if hit and hit.to_tuple()[0] else None

    def use(expected):
        if aimed() != expected:
            actual = aimed()
            raise RuntimeError(f"Ordinary E targets {actual.get_actor_label() if actual else None} instead of {expected.get_actor_label()}")
        press("E")
        yield
        release("E")
        yield from frames(.3)

    def reach(target, label):
        first, flat = elapsed(), u.Vector(target.x, target.y, 0)
        try:
            press("W")
            while True:
                here = feet()
                delta = flat - u.Vector(here.x, here.y, 0)
                if delta.length() <= 22:
                    break
                player.set_control_rotation(u.MathLibrary.find_look_at_rotation(u.Vector(), delta))
                if elapsed() - first > 10:
                    raise RuntimeError(f"Ordinary W could not reach {label}: {xyz(here)} -> {xyz(target)}")
                yield from wait(label)
        finally:
            release("W")
        yield from frames(.2)
        result["walk"].append(label)

    def photo(name, ui=False):
        if not RHI:
            return
        files = Path(u.Paths.convert_relative_path_to_full(u.Paths.screen_shot_dir()))
        before = set(files.rglob("*.png")) if files.exists() else set()
        u.SystemLibrary.execute_console_command(game, "shot showui" if ui else "shot", player)
        found, end = None, time.monotonic() + 15
        while found is None:
            fresh = [p for p in (set(files.rglob("*.png")) if files.exists() else set()) - before if p.stat().st_size > 1000]
            found = fresh[0] if fresh else None
            if found is None:
                if time.monotonic() > end:
                    raise RuntimeError("No screenshot for " + name)
                yield from wait("capturing " + name)
        yield from frames(.3)
        shutil.copyfile(found, OUT / (name + ".png"))
        result["shots"][name] = name + ".png"

    def write_room(own, index):
        """The launcher's peers.csv after fixture message `index`: the peers packet and the Shared table."""
        events = [r for r in rows[index] if not r.startswith("cinema\t")]
        film = [r for r in rows[index] if r.startswith("cinema\t")]
        shared = "\n".join([f"1\t{own}\t3\t3\t\t", *events, *film])
        text = "Key,SourceString\n" + "".join(f'"{k}","{escape(v)}"\n' for k, v in (("Packet", "1\t" + own), ("Shared", shared)))
        (BRIDGE / "peers.tmp").write_text(text, encoding="utf-8-sig")
        (BRIDGE / "peers.tmp").replace(BRIDGE / "peers.csv")
        network.call_method("ReadPeers")
        room.call_method("RefreshShared")

    def sent(text):
        found = []
        for f in BRIDGE.glob("game-*.csv"):
            data = f.read_bytes()
            body = data.decode("utf-16") if data[:2] == b"\xff\xfe" else data.decode("utf-8-sig", errors="replace")
            if text in body or text.replace("\t", "\\t") in body:
                found.append(f.name)
        return found

    def text(actor):
        return str(actor.get_component_by_class(u.TextRenderComponent).get_editor_property("text"))

    def screen_param(name):
        return cinema.get_editor_property("Materials")[0].get_scalar_parameter_value(name)

    def state():
        out = {n: str(cinema.get_editor_property(n)) for n in ("InRoom", "RoomQ", "RoomOwner", "RoomVideo", "RoomPlaying", "RoomPosition",
                                                               "WantsControl", "PendingChoice", "Choosing", "Chosen", "Shown", "Notice")}
        out["title"] = text(cinema.get_editor_property("FilmTitle"))
        out["caption"] = text(cinema.get_editor_property("Caption"))
        return out

    def dialog():
        d = cinema.get_editor_property("Dialog")
        return d if d and d.is_in_viewport() else None

    def step(name, ok, detail=None):
        result["steps"][name] = {"ok": bool(ok), "state": state(), **({"detail": detail} if detail else {})}
        if not ok:
            raise RuntimeError(f"{name} failed: {json.dumps(result['steps'][name], ensure_ascii=False)}")

    try:
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and len(u.GameplayStatics.get_all_actors_with_tag(game, "cinema:2677:listener")) == 1:
                break
            yield from wait("starting normal PIE")
        player = pawn.get_controller()
        tagged = lambda tag: u.GameplayStatics.get_all_actors_with_tag(game, tag)
        cinema, = tagged("cinema:2677:listener")
        cinema.set_editor_property("BridgeOverride", film_bridge)
        cinema.call_method("Setup")
        network, room = (pawn.get_component_by_class(u.load_class(None, p)) for p in (NETWORK, SHARED))
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))
        entrance, = tagged("clubhouse:pick:entrance")
        exit_box, = tagged("clubhouse:pick:exit")
        screen_use = next(a for a in tagged("cinema:2677:pick") if a.get_attach_parent_actor().get_editor_property("Id") == "cinema-screen")
        poster_use = next(a for a in tagged("cinema:2677:pick") if a.get_attach_parent_actor().get_editor_property("Id") == "cinema-poster-4")

        # into the clubhouse with E and to the screen with W
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(*club["outside"]) + u.Vector(0, 0, half + 20), False, True)
        yield from frames(.45)
        player.set_control_rotation(u.Rotator(yaw=-90))
        yield from frames(.3)
        arrived = u.Vector(*club["arrived"])
        inside = lambda: u.Vector(feet().x - arrived.x, feet().y - arrived.y, 0).length() < 60
        for _ in range(3):
            yield from face(entrance.get_actor_location())
            yield from use(entrance)
            yield from frames(.5)
            if inside():
                break
        if not inside():
            raise RuntimeError("E at the playhouse did not lead in")
        floor = next(row for row in club["boxes"] if row["role"] == "floor")
        centre = (u.Vector(*floor["min"]) + u.Vector(*floor["max"])) / 2
        centre.z = 0
        pt = lambda dx, dy: centre + u.Vector(dx, dy, 0)
        for label, point in (("hall west", pt(-560, 350)), ("BIO passage", pt(-600, 95)), ("BIO south-east aisle", pt(-370, 95)),
                             ("BIO rear aisle", pt(-370, -160)), ("BIO central aisle", pt(-600, -160))):
            yield from reach(point, label)
        screen = u.Vector(*spec["screen"]["centre"])

        # 1. the room's BIO on entering
        write_room("self", 1)
        yield from until(lambda: cinema.get_editor_property("InRoom") and cinema.get_editor_property("RoomQ") == 0, "the room's BIO")
        step("entering", screen_param("Show") == 0 and cinema.get_editor_property("RoomOwner") == 0)

        # 2. another player chooses a film and pauses it
        write_room("self", 2)
        write_room("self", 3)
        yield from until(lambda: cinema.get_editor_property("Chosen") == "IAVdGTQxxR4", "the other player's film", 25)
        yield from until(lambda: "Spelar" in text(cinema.get_editor_property("FilmTitle")), "the film's line")
        title = text(cinema.get_editor_property("FilmTitle"))
        step("peer_chose", screen_param("HasThumb") == 1 and "Webb styr" in title, title)
        yield from reach(pt(-450, -160), "BIO seats")
        yield from face(screen)
        yield from photo("unreal-shared-peer-playing")
        write_room("self", 4)
        yield from until(lambda: "Pausad 0:42" in text(cinema.get_editor_property("FilmTitle")), "the paused film")
        yield from frames(1.0)
        step("peer_paused", "Pausad 0:42" in text(cinema.get_editor_property("FilmTitle")))
        yield from photo("unreal-shared-peer-paused")
        write_room("self", 5)
        yield from until(lambda: cinema.get_editor_property("RoomOwner") == 0, "nobody in control")

        # 3. E on the screen asks for control; in control Spela and Pausa go to the room; closing lets go
        yield from reach(pt(-600, -160), "BIO central aisle again")
        yield from reach(pt(-760, -160), "BIO screen front")
        yield from face(screen)
        yield from use(screen_use)
        yield from until(lambda: dialog() is not None, "the film dialog")
        yield from until(lambda: sent("shared\tci\tclaim\t4"), "the claim")
        write_room("self", 6)
        yield from until(lambda: dialog().get_editor_property("PlayButton").get_is_enabled(), "the controller's buttons")
        yield from frames(.5)
        yield from photo("unreal-shared-dialog-control", ui=True)
        dialog().get_editor_property("PlayButton").on_clicked.broadcast()
        yield from until(lambda: sent("shared\tci\tplay\t5"), "play")
        write_room("self", 7)
        yield from until(lambda: cinema.get_editor_property("RoomPlaying"), "playing")
        yield from frames(1.2)
        dialog().get_editor_property("PauseButton").on_clicked.broadcast()
        yield from until(lambda: sent("shared\tci\tpause\t6\t"), "pause")
        paused = sent("shared\tci\tpause\t6\t")
        write_room("self", 8)
        dialog().get_editor_property("CloseButton").on_clicked.broadcast()
        yield from until(lambda: dialog() is None and sent("shared\tci\trelease\t7"), "letting go")
        step("controlled", not player.get_editor_property("show_mouse_cursor"), {"pause": paused})
        write_room("self", 9)

        # 4. the other player's unavailable film; a poster while the other controls; the room's refusal
        write_room("self", 10)
        write_room("self", 11)
        yield from until(lambda: cinema.get_editor_property("Notice") == MISSING, "the unavailable film's message", 25)
        step("peer_unavailable", screen_param("Show") == 1 and screen_param("HasThumb") == 0
             and text(cinema.get_editor_property("Caption")) == MISSING)
        yield from reach(pt(-450, -160), "BIO seats again")
        yield from face(screen)
        yield from photo("unreal-shared-unavailable")
        target = spec["posters"][4]
        yield from reach(pt(-370, u.Vector(*target["centre"]).y - centre.y), "east wall poster")
        yield from face(u.Vector(*target["centre"]))
        yield from use(poster_use)
        yield from until(lambda: text(cinema.get_editor_property("Caption")) == "Någon annan styr skärmen just nu.", "the owner's refusal", 25)
        step("poster_while_owned", not sent("shared\tci\tselect")
             and cinema.get_editor_property("Shown") == "AAAAAAAAAAA" and cinema.get_editor_property("Choosing") == "")
        write_room("self", 12)
        yield from until(lambda: text(cinema.get_editor_property("Caption")) == "Bara den som styr får ändra filmen.", "the room's refusal")
        step("room_refused", cinema.get_editor_property("LastRefusal") == 1)

        # 5. a reconnect: a new welcome, the same film at once; then out through the door
        write_room("self2", 14)
        write_room("self2", 15)
        yield from until(lambda: cinema.get_editor_property("RoomQ") == 10, "the state after the reconnect")
        step("reconnected", cinema.get_editor_property("RoomVideo") == "AAAAAAAAAAA" and cinema.get_editor_property("RoomOwner") == 2)
        for label, point in (("BIO rear aisle out", pt(-370, -160)), ("BIO south aisle", pt(-370, 95)), ("BIO passage out", pt(-600, 95)),
                             ("hall", pt(-600, 330)), ("hall centre", pt(0, 330))):
            yield from reach(point, label)
        yield from reach(arrived, "clubhouse exit")
        yield from face(exit_box.get_actor_location())
        yield from use(exit_box)
        out = feet()
        step("way_out", u.Vector(out.x - club["outside"][0], out.y - club["outside"][1], 0).length() < 15, xyz(out))
        result["sent"] = sorted(n for n in ("claim\t4", "play\t5", "pause\t6\t", "release\t7", "select") if sent("shared\tci\t" + n))
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_CINEMA_SHARED_OK " + json.dumps(result["steps"], ensure_ascii=False)[:2000])
    finally:
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, EDITOR)
