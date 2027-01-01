"""#2709: New Year on the ordinary map (-WithRhi) through the shared Sky clock (#2349's world-time bridge, as
test_season_world_clock.py): the TV countdown, the greeting, the fireworks and the flutes, compared with
tools/unreal-engine/newyear-contract.json (the web's newYearPhase and glassesOut at the same civil times).

Run with -LundenPlayersBridge=<an empty private directory holding the new-year-2709-fixture marker>. The living-room TV is
switched on first (its own Toggle, as E does) and the bedroom sets are off. Then:
  before (23:59:45) and just before (23:59:49.5): no phase, no flutes, the sets as they were;
  in the countdown (23:59:55.5, paused): 'count' 5, every set on (the bedroom sets forced), the words and the flutes out;
  running over midnight from 23:59:58.6: 'cheer' and the fireworks started once; bursts follow;
  after the greeting (00:01:05): the overlay gone, the forced sets off with their programme back, the living room on its
      own programme, the flutes still out; no second show;
  the flutes' end (03:59:50 out, 04:00:05 gone);
  a jump back and over midnight again, and a pause over midnight (23:59:59 paused, then 00:00:20): one more show each;
  the game restarted at 00:00:30 (a late start in the greeting: the sets on, a show) and at 2 January (nothing);
  the ordinary E path afterwards: the set's own Toggle switches it on and off with its programme material.
Pictures of the room in each phase and of the fireworks from the courtyard. Writes Saved/NewYear2709/result.json; logs
LUNDEN_NEW_YEAR_TEST_OK.
"""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

C = json.loads((PROJECT.parents[1] / "tools/unreal-engine/newyear-contract.json").read_text(encoding="utf-8"))
VISITS = {v["label"]: v for v in C["visits"]}
MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/NewYear2709"
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(600)
ROOM = ((330, 1180, 150), -76, -8)        # eye (cm), yaw, pitch: the coffee table's flutes in front of the living-room TV
YARD = ((-1600, 1400, 162), 90, 35)       # the courtyard, looking up over the fireworks' area
PHASES = {"": 0, "count": 1, "cheer": 2}


def ms(value):
    return round(value.timestamp() * 1000)


def civil(text):
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc)


@u.AutomationScheduler.add_latent_command
def new_year():
    bridge = u.SystemLibrary.parse_param_value(u.SystemLibrary.get_command_line(), "-LundenPlayersBridge=")
    if not bridge:
        raise RuntimeError("The test needs a dedicated -LundenPlayersBridge directory")
    for encoded, decoded in (("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")):
        bridge = bridge.replace(encoded, decoded)
    bridge = Path(bridge)
    if not (bridge / "new-year-2709-fixture").is_file():
        raise RuntimeError("Use a private bridge directory with the new-year-2709-fixture marker")
    packet = bridge / "world-time.csv"
    packet.unlink(missing_ok=True)
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("The ordinary composed world is required")
    OUT.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "visits": [], "shots": {}}
    failures = []
    deadline = time.monotonic() + 560
    revision = 0
    state = {}

    def check(name, ok, **detail):
        result["checks"][name] = {"ok": bool(ok), **detail}
        u.log(f"LUNDEN_NEW_YEAR_TEST {name}: {'ok' if ok else 'FAILED'} {detail}")
        if not ok:
            failures.append(f"{name}: {detail}")

    def write(target, paused=True):
        nonlocal revision
        revision += 1
        sent = ms(datetime.now(timezone.utc))
        payload = r"\t".join(map(str, (1, revision, ms(target), sent, int(paused), 0)))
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

    def play():
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                ny = u.GameplayStatics.get_all_actors_with_tag(game, "new-year:l1007")
                skies = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
                if len(ny) == 1 and len(skies) == 1:
                    state.update(game=game, pawn=pawn, ny=ny[0], sky=skies[0], pc=pawn.get_controller())
                    warm = u.GameplayStatics.get_time_seconds(game) + 2.0  # (the PIE view draws the game only after a moment)
                    while u.GameplayStatics.get_time_seconds(game) < warm:
                        yield from wait("warming up")
                    return
            yield from wait("opening the ordinary map")

    def get(name):
        return state["ny"].get_editor_property(name)

    def tvs():
        return list(get("Tvs"))

    def tv_state():
        return [{"id": str(t.get_editor_property("TvId")), "on": t.get_editor_property("Powered"),
                 "channel": t.get_editor_property("Channel")} for t in tvs()]

    def reach(target, running=False):
        key = target.year * 10000 + target.month * 100 + target.day
        hour = target.hour + target.minute / 60 + (target.second + target.microsecond / 1e6) / 3600
        while True:
            have, h = get("CivilDate"), get("CivilHour")
            if have == key and abs(h - hour) * 3600 < (1.5 if running else .02):
                break
            yield from wait(f"the clock at {target}")
        yield from frames(4)

    def visit(label, paused=True):
        v = VISITS[label]
        target = civil(v["civil"])
        write(target, paused)
        yield from reach(target)
        row = {"label": label, "civil": v["civil"], "phase": get("Phase"), "left": get("Left"), "flutes": get("GlassesOut"),
               "year": get("ShowYear"), "tvs": tv_state(), "shows": get("Shows"),
               "web": {"phase": PHASES[v["phase"]], "left": v["left"], "glasses": v["glasses"], "year": v["year"]}}
        ok = row["phase"] == PHASES[v["phase"]] and row["left"] == v["left"] and row["flutes"] == v["glasses"]
        if v["phase"]:
            ok = ok and row["year"] == v["year"]
        visible = [not f.get_editor_property("hidden") for f in get("Glasses")]  # (#3048: the glasses; their champagne follows)
        row["flutesVisible"] = all(visible) if v["glasses"] else not any(visible)
        texts = [not t.get_editor_property("hidden_in_game") for t in list(get("Titles")) + list(get("Digits"))]
        row["words"] = [str(t.get_editor_property("text")) for t in list(get("Titles")) + list(get("Digits"))]
        row["wordsShown"] = all(texts) if v["phase"] else not any(texts)
        result["visits"].append(row)
        check("visit_" + label, ok and row["flutesVisible"] and row["wordsShown"], **{k: row[k] for k in ("phase", "left", "flutes", "year", "flutesVisible", "wordsShown")})
        return row

    def view(where):
        (x, y, z), yaw, pitch = where
        pawn, pc = state["pawn"], state["pc"]
        eye = pc.player_camera_manager.get_camera_location()
        pawn.set_actor_location(pawn.get_actor_location() + u.Vector(x, y, z) - eye, False, True)
        pc.set_control_rotation(u.Rotator(yaw=yaw, pitch=pitch, roll=0))

    def photo(label, where=ROOM):
        if "-nullrhi" in u.SystemLibrary.get_command_line().lower():
            return
        view(where)
        yield from frames(10)
        img = OUT / (label + ".png")
        # ('shot showui': the editor window with the PIE view; now and then the shot takes the level viewport instead,
        # 1014 x 550 here: then again)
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
        u.SystemLibrary.execute_console_command(state["game"], "DisableAllScreenMessages", state["pc"])  # (no stale-asset notices in the pictures)
        yield from reach(civil(VISITS["before"]["civil"]))
        lounge = next(t for t in tvs() if str(t.get_editor_property("TvId")) == "lounge")
        if not lounge.get_editor_property("Powered"):
            lounge.call_method("Toggle")
        for t in tvs():
            if t != lounge and t.get_editor_property("Powered"):
                t.call_method("Toggle")
        yield from frames(4)
        start = tv_state()
        result["start"] = start
        yield from visit("before")
        yield from photo("unreal-before")
        yield from visit("justBefore")

        row = yield from visit("count5")
        forced = list(get("Forced"))
        check("count_switches_on", all(t["on"] for t in row["tvs"]) and forced == [not t["on"] for t in start]
              and get("Engagements") == 1, forced=forced, tvs=row["tvs"])
        check("count_words", "5" in row["words"] and any(w == "Nyårsafton 2026" for w in row["words"]), words=row["words"])
        screen = lounge.get_editor_property("Screen")
        mat = screen.get_material(lounge.get_editor_property("ScreenSlot"))
        check("overlay_material", "M_LundenNewYearScreen" in mat.get_path_name() or "MaterialInstanceDynamic" in mat.get_class().get_name(),
              material=mat.get_path_name())
        yield from photo("unreal-count5")
        yield from visit("count1")

        # running over midnight
        write(civil("2026-12-31T23:59:58.600000"), paused=False)
        while get("Phase") != 2:
            yield from wait("the greeting")
        check("cheer_starts_show", get("Shows") == 1, shows=get("Shows"))
        check("cheer_words", any(w == "Gott nytt år!" for w in [str(t.get_editor_property("text")) for t in get("Titles")])
              and any(w == "2027" for w in [str(t.get_editor_property("text")) for t in get("Digits")]),
              words=[str(t.get_editor_property("text")) for t in list(get("Titles")) + list(get("Digits"))])
        yield from photo("unreal-cheer")
        t0 = time.monotonic()
        while get("Bursts") < 3 and time.monotonic() - t0 < 60:
            yield from wait("bursts")
        check("bursts", get("Bursts") >= 3 and get("Launches") >= 3, bursts=get("Bursts"), launches=get("Launches"))
        yield from photo("unreal-fireworks", YARD)
        yield from visit("cheer")

        row = yield from visit("afterCheer")
        restored = all(t["on"] == s["on"] for t, s in zip(row["tvs"], start)) and all(
            t["channel"] == s["channel"] for t, s in zip(row["tvs"], start) if not s["on"])
        lounge_kept = next(t for t in row["tvs"] if t["id"] == "lounge")
        check("release_restores", restored and lounge_kept["on"] and not any(get("Forced")), tvs=row["tvs"], start=start)
        own = screen.get_material(lounge.get_editor_property("ScreenSlot"))
        check("programme_back", own == lounge.get_editor_property("Dynamic"), material=own.get_path_name())
        check("one_show_per_passage", get("Shows") == 1, shows=get("Shows"))
        yield from photo("unreal-after")
        yield from visit("glassesLast")
        yield from visit("glassesGone")
        yield from photo("unreal-gone")

        # a jump back and over midnight again: one more show; a pause over midnight: one more
        write(civil("2026-12-31T23:59:59.300000"), paused=False)
        while get("Phase") != 2:
            yield from wait("the second greeting")
        yield from frames(20)
        check("jump_back_one_more", get("Shows") == 2, shows=get("Shows"))
        write(civil("2026-12-31T23:59:59"))
        yield from reach(civil("2026-12-31T23:59:59"))
        write(civil("2027-01-01T00:00:20"))
        yield from reach(civil("2027-01-01T00:00:20"))
        write(civil("2027-01-01T00:00:40"))
        yield from reach(civil("2027-01-01T00:00:40"))
        check("paused_over_midnight_one_more", get("Shows") == 3 and get("Phase") == 2, shows=get("Shows"))
        yield from visit("afterCheer")
        # #3381: KeepHome saves whether a TV was left on across visits; switch lounge off before restarting so visits 2–3 start dark.
        if lounge.get_editor_property("Powered"):
            lounge.call_method("Toggle")
            yield from frames(4)

        # the game restarted: late in the greeting, and outside the window
        LEVELS.editor_request_end_play()
        while EDITOR.get_game_world():
            yield from wait("closing the first visit")
        write(civil(VISITS["cheer"]["civil"]))
        yield from play()
        row = yield from visit("cheer")
        check("restart_in_greeting", all(t["on"] for t in row["tvs"]) and get("Shows") == 1, tvs=row["tvs"], shows=get("Shows"))
        row = yield from visit("afterCheer")
        check("restart_release", not any(t["on"] for t in row["tvs"]), tvs=row["tvs"])
        LEVELS.editor_request_end_play()
        while EDITOR.get_game_world():
            yield from wait("closing the second visit")
        write(civil(VISITS["otherDay"]["civil"]))
        yield from play()
        row = yield from visit("otherDay")
        check("reopen_outside", not any(t["on"] for t in row["tvs"]) and get("Shows") == 0 and not get("GlassesOut"), tvs=row["tvs"])

        # the ordinary on / off afterwards
        lounge = next(t for t in tvs() if str(t.get_editor_property("TvId")) == "lounge")
        lounge.call_method("Toggle")
        yield from frames(4)
        on_mat = lounge.get_editor_property("Screen").get_material(lounge.get_editor_property("ScreenSlot"))
        on = lounge.get_editor_property("Powered") and on_mat == lounge.get_editor_property("Dynamic")
        lounge.call_method("Toggle")
        yield from frames(4)
        off_mat = lounge.get_editor_property("Screen").get_material(lounge.get_editor_property("ScreenSlot"))
        check("ordinary_toggle", on and not lounge.get_editor_property("Powered") and off_mat == lounge.get_editor_property("OffMaterial"))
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
            u.log_error("LUNDEN_NEW_YEAR_TEST_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_NEW_YEAR_TEST_OK")
