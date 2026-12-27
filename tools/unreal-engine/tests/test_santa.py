"""#2710: Christmas Eve's guest, his gifts and the programme on the ordinary map (-WithRhi, -WithSound's isolated mixer)
through the shared Sky clock (#2349's world-time bridge, as test_new_year.py), compared with
tools/unreal-engine/santa-contract.json (the web's santaState at the same civil times).

Run with -LundenPlayersBridge=<an empty private directory holding the santa-2710-fixture marker>. The test plays the
launcher's CinemaBridge for the living-room TV with a controlled picture (a small PNG it writes), and first without it.
  before (14:59:50): away, the sofa empty, the TV as it was (off);
  arrives (15:00:05) without the bridge: sitting, the TV on and locked (switching it off is undone), "kunde inte laddas";
  leaves (21:00:05): away, the TV off again with its programme back;
  with the bridge, sitting (15:30): the clip's picture and title on the TV;
  E on him: "HO HO HO" / "God jul", the laugh at 0.8 s before the end, then a wrapped parcel in the hand;
  E: opened into the toy ("Du fick …!"); a click puts it down on the floor; E takes it up; a greeting while holding it
      says the web's busy line and gives nothing; a click puts it down again;
  asleep (18:00): the sleeping pose and "Zzzzz"; leaves (21:00:05): away, the TV back, the gift still where it lies;
  the game restarted at 18:00 (asleep, the TV locked at once) and on 25 December (away, the TV off);
  the tree's own parcels stay decor (seasonal, without the gift's life).
Pictures of each phase. Writes Saved/Santa2710/result.json; logs LUNDEN_SANTA_TEST_OK.
"""
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import struct
import sys
import time
import zlib

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

C = json.loads((PROJECT.parents[1] / "tools/unreal-engine/santa-contract.json").read_text(encoding="utf-8"))
VISITS = {v["label"]: v for v in C["visits"]}
STATES = {"away": 0, "sitting": 1, "sleeping": 2}
MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/Santa2710"
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(1600)  # (the whole visit with two restarts; slow when other editors run)
SOFA = ((377, 905, 150), 90, -12)       # from the TV's side: the sofa, Santa and the coffee table
TV = ((400, 1100, 150), -90, -6)        # from the sofa: the living-room TV
GREET = ((377, 1010, 150), 90, -20)     # a step in front of him: within HOLD.reach of his pick box (SOFA is just beyond it)


def ms(value):
    return round(value.timestamp() * 1000)


def civil(text):
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc)


def png(path, w=64, h=36):
    """A controlled stand-in picture for the clip: red over green with a white band (the launcher's thumbnail)."""
    rows = b"".join(b"\x00" + b"".join(bytes((230, 40, 40) if y < h // 2 else (40, 160, 60)) if abs(y - h // 2) > 2 else b"\xff\xff\xff"
                                            for _ in range(w)) for y in range(h))
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)  # noqa: E731
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


@u.AutomationScheduler.add_latent_command
def santa_test():
    bridge = u.SystemLibrary.parse_param_value(u.SystemLibrary.get_command_line(), "-LundenPlayersBridge=")
    if not bridge:
        raise RuntimeError("The test needs a dedicated -LundenPlayersBridge directory")
    for encoded, decoded in (("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")):
        bridge = bridge.replace(encoded, decoded)
    bridge = Path(bridge)
    if not (bridge / "santa-2710-fixture").is_file():
        raise RuntimeError("Use a private bridge directory with the santa-2710-fixture marker")
    quick = (bridge / "quick").is_file()
    packet = bridge / "world-time.csv"
    packet.unlink(missing_ok=True)
    cinema = bridge / "cinema"
    cinema.mkdir(exist_ok=True)
    for old in cinema.iterdir():
        old.unlink()
    picture = bridge / "kalle-test.png"
    png(picture)
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("The ordinary composed world is required")
    OUT.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "visits": [], "shots": {}}
    failures = []
    deadline = time.monotonic() + 1500
    revision = 0
    state = {}

    def check(name, ok, **detail):
        result["checks"][name] = {"ok": bool(ok), **detail}
        u.log(f"LUNDEN_SANTA_TEST {name}: {'ok' if ok else 'FAILED'} {detail}")
        if not ok:
            failures.append(f"{name}: {detail}")

    def write(target, paused=True):
        nonlocal revision
        revision += 1
        payload = r"\t".join(map(str, (1, revision, ms(target), ms(datetime.now(timezone.utc)), int(paused), 0)))
        pending = packet.with_suffix(".tmp")
        pending.write_text(f'Key,SourceString\n"Packet","{payload}"\n', encoding="utf-8-sig")
        pending.replace(packet)

    def wait(reason):
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out while {reason}")
        yield

    def frames(n):
        for _ in range(n):
            yield from wait("frames")

    def seconds(s):
        game = state["game"]
        end = u.GameplayStatics.get_time_seconds(game) + s
        while u.GameplayStatics.get_time_seconds(game) < end:
            yield from wait("game time")

    def play():
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                santa = u.GameplayStatics.get_all_actors_with_tag(game, "santa:l1007")
                if len(santa) == 1:
                    state.update(game=game, pawn=pawn, santa=santa[0], pc=pawn.get_controller())
                    yield from seconds(2.0)  # (the PIE view draws the game only after a moment)
                    u.SystemLibrary.execute_console_command(game, "DisableAllScreenMessages", state["pc"])
                    return
            yield from wait("opening the ordinary map")

    def get(name):
        return state["santa"].get_editor_property(name)

    def tv():
        return get("Tv")

    def answer_films():
        """The launcher's CinemaBridge: each request answered with the controlled picture."""
        for request in cinema.glob("cinema-*.csv"):
            ident = request.stem[len("cinema-"):]
            request.unlink()
            row = f"x\t{C['tv']['title']} (testbild)\t0\t{picture.as_posix()}"
            (cinema / f"result-{ident}.csv").write_text(f'Key,SourceString\n"Packet","ok"\n"Kind","film"\n"I0","{row}"\n', encoding="utf-8-sig")
            result.setdefault("films", []).append(ident)

    def reach(target):
        key = target.year * 10000 + target.month * 100 + target.day
        hour = target.hour + target.minute / 60 + target.second / 3600
        while not (get("CivilDate") == key and abs(get("CivilHour") - hour) * 3600 < .05):
            answer_films()
            yield from wait(f"the clock at {target}")
        yield from frames(4)

    def visit(label):
        v = VISITS[label]
        write(civil(v["civil"]))
        yield from reach(civil(v["civil"]))
        t = tv()
        row = {"label": label, "civil": v["civil"], "state": get("State"), "web": v["state"], "tvOn": t.get_editor_property("Powered"),
               "locked": get("TvLocked"), "words": get("TvWords"),
               "shown": not get("Parts")[0].get_editor_property("hidden"), "glass": not get("GlassParts")[0].get_editor_property("hidden"),
               "lean": round(get("TorsoX"), 3)}  # (#3239: one figure; the glass only while he sits, the torso leans back asleep)
        ok = (row["state"] == STATES[v["state"]] and row["shown"] == (row["state"] > 0) and row["glass"] == (row["state"] == 1)
              and (row["state"] == 0 or (row["lean"] < -0.2) == (row["state"] == 2)))
        result["visits"].append(row)
        check("visit_" + label, ok, **row)
        return row

    def view(where):
        (x, y, z), yaw, pitch = where
        pawn, pc = state["pawn"], state["pc"]
        eye = pc.player_camera_manager.get_camera_location()
        pawn.set_actor_location(pawn.get_actor_location() + u.Vector(x, y, z) - eye, False, True)
        pc.set_control_rotation(u.Rotator(yaw=yaw, pitch=pitch, roll=0))

    def look_at(point):
        pc = state["pc"]
        d = point - pc.player_camera_manager.get_camera_location()
        pc.set_control_rotation(u.Rotator(yaw=math.degrees(math.atan2(d.y, d.x)), pitch=math.degrees(math.atan2(d.z, math.hypot(d.x, d.y))), roll=0))

    def key(name):
        """As test_river_fishing.press: held until the game sees it down (its frames are slower than the editor's)."""
        game, pc = state["game"], state["pc"]
        bound = u.Key()
        bound.import_text(name)
        u.SystemLibrary.execute_console_command(game, f"Input.+key {name} 1", pc)
        while not pc.is_input_key_down(bound):
            yield from wait(name + " down")
        # (#3239: released at once, as test_use_once.py: a console key held over several frames reaches the hand's
        # use more than once, so a gift put down was taken straight up again)
        u.SystemLibrary.execute_console_command(game, f"Input.-key {name}", pc)
        while pc.is_input_key_down(bound):
            yield from wait(name + " up")
        yield from seconds(.3)

    def watch():
        """#3057: E on the locked TV opens the clip in the browser at the web's wall-clock place (NoBrowser: no window)."""
        W = C["tv"]["watch"]
        state["santa"].set_editor_property("NoBrowser", True)  # (never a window on the user's desktop)
        screen = tv().get_editor_property("Screen").get_world_location()
        view(((screen.x, screen.y + 200, 150), -90, 0))
        yield from frames(3)
        look_at(screen)
        yield from frames(10)
        line = get("LastLine")
        yield from photo("unreal-watch-prompt")
        before, refused = time.time(), get("Refusals")
        yield from key("E")
        link, prefix = get("LastLink"), f"{W['url']}{C['tv']['video']}&t="
        at = int(link[len(prefix):-1]) if link.startswith(prefix) and link.endswith("s") else None
        off = None if at is None else (at - before % W["seconds"] + W["seconds"] / 2) % W["seconds"] - W["seconds"] / 2
        check("watch_prompt", line == f"{W['prompt']} · E", line=line)
        check("watch_link", get("Watches") == 1 and off is not None and -2 <= off <= 10, link=link, off=off)
        check("watch_tv_stays", tv().get_editor_property("Powered") and get("TvLocked") and get("Refusals") == refused,
              refusals=get("Refusals") - refused)

    def photo(label, where=None):
        if "-nullrhi" in u.SystemLibrary.get_command_line().lower():
            return
        if where:
            view(where)
        yield from frames(10)
        img = OUT / (label + ".png")
        for _ in range(4):
            img.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(state["game"], f'shot showui filename="{img.as_posix()}" -nosuffix', state["pc"])
            while not img.is_file() or img.stat().st_size < 24:
                yield from wait(f"capturing {label}")
            yield from frames(2)
            size = viewport_capture.verify(img, None)
            if tuple(size) == (1280, 720):
                break
            yield from frames(10)
        result["shots"][label] = size

    try:
        write(civil(VISITS["before"]["civil"]))
        yield from play()
        lounge = tv()
        if not quick:  # (a `quick` marker in the bridge: only the greeting and the gift, for working on them)
            row = yield from visit("before")
            check("before_tv_untouched", not row["tvOn"] and not row["locked"], **row)
            yield from photo("unreal-before", SOFA)

            # without the launcher: the programme cannot be loaded, the TV still his
            row = yield from visit("arrives")
            check("tv_locked_on", row["tvOn"] and row["locked"] and row["words"] == C["tv"]["words"]["unloadable"], **row)
            lounge.call_method("Toggle")  # (E / the remote: the web refuses it)
            yield from frames(4)
            check("tv_refuses_off", lounge.get_editor_property("Powered") and get("Refusals") >= 1, refusals=get("Refusals"))
            row = yield from visit("leaves")
            check("tv_given_back", not row["tvOn"] and not row["locked"] and str(lounge.get_editor_property("Caption").get_editor_property("text")) == "", **row)

            # with the launcher's film check (controlled picture)
            lounge.set_editor_property("Bridge", cinema.as_posix())
            yield from visit("before")
            row = yield from visit("sitting")
            t0 = time.monotonic()
            while get("TvWords") != f"{C['tv']['title']} (testbild)" and time.monotonic() - t0 < 20:
                answer_films()
                yield from wait("the film's answer")
            dyn = lounge.get_editor_property("Dynamic")
            check("programme_picture", get("TvWords") == f"{C['tv']['title']} (testbild)" and lounge.get_editor_property("FilmState") == 1
                  and dyn.get_scalar_parameter_value("HasThumb") == 1.0 and dyn.get_scalar_parameter_value("Film") == 1.0,
                  words=get("TvWords"), films=result.get("films"))
            yield from photo("unreal-sitting", SOFA)
            yield from photo("unreal-programme", TV)
            yield from watch()
        else:
            yield from visit("sitting")

        # the greeting, the laugh and the gift
        view(GREET)
        yield from frames(3)  # (the camera follows the pawn a frame later; look_at aims from where it is)
        look_at(get("SitCentre"))
        yield from frames(10)
        cam = state["pc"].player_camera_manager
        eye = cam.get_camera_location()
        check("prompt_santa", get("LastLine") == "Hälsa på tomten · E", line=get("LastLine"), reach=get("Reach"),
              toCentre=round((get("SitCentre") - eye).length(), 1), eye=str(eye), view=str(cam.get_camera_rotation()),
              aim=state["santa"].call_method("AimSanta"), box=state["santa"].call_method("AimBox", (get("SitCentre"), get("PickExtent"), get("PickYaw"))),
              sight=state["santa"].call_method("ClearSight", (eye, get("SitCentre"))), allowed=state["santa"].call_method("InputAllowed", (False,)))
        # #3183: looked at, he is seen in the Djurbok (his own body does not hide him); the greeting finds him
        book = state["pc"].get_component_by_class(u.load_class(None, "/Game/Lunden/Bestiary/BPC_LundenBestiary.BPC_LundenBestiary_C"))

        def booked(field):
            return [str(i) for i in book.get_editor_property("Book").get_editor_property(field)]

        yield from seconds(2.0)
        check("book_sees_santa", "figure:santa" in booked("SeenIds") and "figure:santa" not in booked("FoundIds"), seen=booked("SeenIds"))
        yield from key("E")
        words = str(get("Speech").get_editor_property("text"))
        moved = (state["pc"].player_camera_manager.get_camera_location() - eye).length()
        check("greeting_words", get("Greeted") == 1 and words in ("HO HO HO", "God jul") and not get("Speech").get_editor_property("hidden_in_game"), words=words)
        check("book_finds_santa", "figure:santa" in booked("FoundIds")
              and "figure:santa|greet" in [str(k) for k in book.get_editor_property("Book").get_editor_property("ActionKeys")], found=booked("FoundIds"))
        check("greeting_not_a_seat", moved < 5 and get("SeatsMoved") > 0, moved=round(moved, 1), seatsTaken=get("SeatsMoved"))  # (E on him does not sit down on the sofa behind him)
        yield from photo("unreal-greeting")
        t0 = time.monotonic()
        while get("Given") < 1 and time.monotonic() - t0 < 20:
            yield from wait("the gift")
        check("laugh_then_gift", get("Laughs") == 1 and get("Given") == 1 and get("Held") >= 0 and get("SlotUsed")[get("Held")],
              laughs=get("Laughs"), given=get("Given"), held=get("Held"))
        slot = get("Held")
        anchor = get("GiftAnchors")[slot]
        eye = state["pc"].player_camera_manager.get_camera_location()
        check("gift_in_hand", (anchor.get_actor_location() - eye).length() < 60, distance=(anchor.get_actor_location() - eye).length())
        # #3239: the gift is one of the hand's carry items, in one of its five places, and E came through the hand
        hand = state["pawn"].get_component_by_class(u.load_class(None, "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"))
        tags = [str(t) for t in hand.get_editor_property("ItemTags")]
        item = tags.index(f"santa-gift-{slot}") if f"santa-gift-{slot}" in tags else -1
        places = list(hand.get_editor_property("SlotItems"))
        check("gift_in_hand_place", item >= 0 and hand.get_editor_property("Held") == item and hand.get_editor_property("HeldActor") == anchor
              and places[hand.get_editor_property("ActiveSlot")] == item and len(places) == 5,
              item=item, held=hand.get_editor_property("Held"), places=places, active=hand.get_editor_property("ActiveSlot"))
        check("e_through_hand", get("HandPresses") >= 1 and hand.get_editor_property("ClaimUses") >= 1
              and hand.get_editor_property("ClaimMarker") == get("Claim"), presses=get("HandPresses"), uses=hand.get_editor_property("ClaimUses"))
        yield from photo("unreal-gift")
        # open it: E looking away from him
        state["pc"].set_control_rotation(u.Rotator(yaw=0, pitch=10, roll=0))
        yield from frames(3)
        yield from key("E")
        kind = get("SlotKind")[slot]
        name = get("ToyNames")[kind - 1] if hasattr(get("ToyNames"), "__getitem__") else ""
        check("opened", get("Opened") == 1 and get("SlotOpened")[slot] and get("Message") == f"Du fick {name}!", message=get("Message"), kind=kind)
        yield from photo("unreal-opened")
        # put it down on the floor, take it up, put it down again
        view(((330, 1000, 150), 90, -80))  # (#3239: the hand puts it on the floor within its reach)
        yield from frames(3)
        yield from key("LeftMouseButton")
        placed_at = anchor.get_actor_location()
        hd = state["pawn"].get_component_by_class(u.load_class(None, "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"))
        check("placed", get("Held") == -1 and get("SlotPlaced")[slot] and placed_at.z < 60, at=str(placed_at),  # (the floor or the coffee table)
              hand={k: str(hd.get_editor_property(k)) for k in ("Held", "PlaceValid", "PlaceLocation", "ClaimUses", "LastUse", "HomeReady", "HitActor")},
              uses=state["pc"].get_editor_property("HandUses"))
        look_at(placed_at + u.Vector(0, 0, 4))
        yield from frames(3)
        yield from key("E")
        check("taken_again", get("Held") == slot, held=get("Held"))
        view(GREET)
        yield from frames(3)  # (the camera follows the pawn a frame later; look_at aims from where it is)
        look_at(get("SitCentre"))
        yield from frames(10)
        before = {"line": get("LastLine"), "aim": state["santa"].call_method("AimSanta"), "held": get("Held"),
                  "eye": str(state["pc"].player_camera_manager.get_camera_location())}
        yield from key("E")
        yield from seconds(3.0)
        check("busy_hands", get("Given") == 1 and get("Message") == C["gifts"]["words"]["busy"] and get("Greeted") == 2, message=get("Message"), greeted=get("Greeted"), before=before)
        view(((330, 1000, 150), 90, -80))  # (#3239: the hand puts it on the floor within its reach)
        yield from frames(3)
        yield from key("LeftMouseButton")
        check("placed_again", get("Held") == -1 and get("Placed") == 2)
        if quick:
            return

        row = yield from visit("sleeping")
        check("asleep", row["state"] == 2 and not get("Zzz").get_editor_property("hidden_in_game"), zzz=str(get("Zzz").get_editor_property("text")))
        yield from photo("unreal-sleeping", SOFA)
        row = yield from visit("leaves")
        check("after_visit", not row["tvOn"] and not row["shown"] and get("SlotPlaced")[slot]
              and not anchor.get_editor_property("hidden") and get("SeatsMoved") == 0, seatsTaken=get("SeatsMoved"), **row)
        yield from photo("unreal-after", SOFA)
        screen = tv().get_editor_property("Screen").get_world_location()  # (#3057: E is the set's own again)
        view(((screen.x, screen.y + 200, 150), -90, 0))
        yield from frames(3)
        look_at(screen)
        yield from frames(10)
        yield from key("E")
        check("tv_e_again", tv().get_editor_property("Powered") and get("Watches") == (0 if quick else 1), watches=get("Watches"))
        yield from key("E")

        # the game restarted: asleep (late join), and on Christmas Day
        LEVELS.editor_request_end_play()
        while EDITOR.get_game_world():
            yield from wait("closing the first visit")
        write(civil(VISITS["sleeping"]["civil"]))
        yield from play()
        row = yield from visit("sleeping")
        check("restart_asleep", row["state"] == 2 and row["tvOn"] and row["locked"], **row)
        LEVELS.editor_request_end_play()
        while EDITOR.get_game_world():
            yield from wait("closing the second visit")
        write(civil(VISITS["christmasDay"]["civil"]))
        yield from play()
        row = yield from visit("christmasDay")
        check("restart_outside", row["state"] == 0 and not row["tvOn"] and not row["locked"], **row)
        yield from visit("dayBefore")
        decor = u.GameplayStatics.get_all_actors_with_tag(state["game"], "season:christmas")
        gifts = list(get("GiftAnchors")) + list(get("GiftParts"))
        check("decor_apart", len(decor) > 0 and not any(g.actor_has_tag("seasonal") or g.actor_has_tag("season:christmas") for g in gifts),
              decor=len(decor), gifts=len(gifts))
    except Exception as e:
        failures.append(f"exception: {e!r}")
        raise
    finally:
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, EDITOR)
        packet.unlink(missing_ok=True)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_SANTA_TEST_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_SANTA_TEST_OK")
