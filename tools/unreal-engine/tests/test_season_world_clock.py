"""Verify shipped seasonal actors against the web calendar through the normal shared Sky clock (#2359)."""

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import save_isolation
import viewport_capture

MAP = "/Game/Lunden/Maps/L_Lunden"
SEASONS = "/Game/Lunden/Seasons/BPC_LundenSeasons.BPC_LundenSeasons_C"
RESULTS = PROJECT / "Saved/SeasonWorldClock2359"
TABLE = json.loads((TESTS / "season-dates.json").read_text(encoding="utf-8"))
DATES = {row["date"]: row for row in TABLE["dates"]}
GROUPS = {
    "season:christmas": "christmas", "season:outsideChristmas": "corner",
    "season:patioCushions": "cushions", "season:snowman": "snowman", "season:patioBeers": "beers",
}
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(145)


def ms(value):
    return round(value.timestamp() * 1000)


def sky_date(sky):
    return datetime(*(sky.get_editor_property(name) for name in ("Year", "Month", "Day")), tzinfo=timezone.utc)


def calendar(sky):
    return sky_date(sky) + timedelta(hours=sky.get_editor_property("Hour"))


def state(pair, visible):
    expected = {(not visible, visible)}
    observed = {(actor.get_editor_property("hidden"), actor.get_actor_enable_collision()) for actor in pair}
    if observed != expected:
        raise RuntimeError(f"Expected visible={visible} for {pair[0].tags[0]}, received {observed}")
    return {"visible": visible, "collision": visible, "count": len(pair)}


@u.AutomationScheduler.add_latent_command
def season_world_clock():
    bridge = u.SystemLibrary.parse_param_value(u.SystemLibrary.get_command_line(), "-LundenPlayersBridge=")
    if not bridge:
        raise RuntimeError("The test needs a dedicated -LundenPlayersBridge directory")
    for encoded, decoded in (("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")):
        bridge = bridge.replace(encoded, decoded)
    bridge = Path(bridge)
    if not (bridge / "season-world-clock-2359-fixture").is_file():
        raise RuntimeError("Use a private bridge directory with the season-world-clock-2359-fixture marker")
    packet = bridge / "world-time.csv"
    if packet.exists():
        raise RuntimeError("The dedicated season bridge must start empty")
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("The ordinary composed world is required")
    RESULTS.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "samples": [], "shots": {}}
    deadline = time.monotonic() + 130
    revision = 0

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
            raise RuntimeError(f"Timed out while {reason}: {result}")
        yield

    def play():
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                clocks = u.GameplayStatics.get_all_actors_with_tag(game, "world-time:shared")
                cameras = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
                components = pawn.get_controller().get_components_by_class(u.load_class(None, SEASONS))
                if len(clocks) == len(cameras) == len(components) == 1:
                    assert cameras[0].get_editor_property("UseClock"), "The test needs the ordinary Sky clock"
                    return game, pawn, cameras[0], components[0]
            yield from wait("opening the ordinary map")

    def read(target, stage, running=False):
        key = target.year * 10000 + target.month * 100 + target.day
        while True:
            actual = calendar(sky)
            if (abs((actual - target).total_seconds()) < (2 if running else .005)
                    and seasons.get_editor_property("CalendarDate") == key
                    and seasons.get_editor_property("Hour") == target.hour):
                break
            yield from wait(f"waiting for Sky and the seasonal consumer at {target}")
        date = DATES[target.date().isoformat()]
        expected = {**date, "corner": not date["christmas"], "beers": beer_expected}
        groups = {name: u.GameplayStatics.get_all_actors_with_tag(game, tag) for tag, name in GROUPS.items()}
        for name, actors in groups.items():
            if not actors:
                raise RuntimeError(f"Missing authored seasonal group {name}")
        # The corner: armchair, ottoman, floor lamp, side table and the book on it (a loose thing goes with its piece).
        for name, roots in (("christmas", 1), ("corner", 5)):
            actors = groups[name]
            root_count = sum(actor.actor_has_tag("kind:furniture") for actor in actors)
            lamp_count = sum(any(str(tag).startswith("lamp:") for tag in actor.tags) for actor in actors)
            if (root_count, lamp_count) != (roots, 1):
                raise RuntimeError(f"{name} lost an imported root or the matching light: {root_count}, {lamp_count}")
        states = {name: state(actors, expected[name]) for name, actors in groups.items()}
        result["samples"].append({"stage": stage, "anchor": target.isoformat(), "sky": actual.isoformat(), "groups": states})

    def photo(label):
        if "-nullrhi" in u.SystemLibrary.get_command_line().lower():
            return
        player = pawn.get_controller()
        # Same fixed eye as the original L1007 Christmas coverage check, through the actual PIE view.
        eye = player.player_camera_manager.get_camera_location()
        if not pawn.set_actor_location(pawn.get_actor_location() + u.Vector(290, 1100, 162) - eye, False, True):
            raise RuntimeError("Could not position the fixed living-room view")
        player.set_control_rotation(u.Rotator(yaw=-100, pitch=-6))
        for _ in range(10):
            yield from wait("settling the living-room view")
        img = RESULTS / (label + ".png")
        img.unlink(missing_ok=True)
        wanted = viewport_capture.request(game, img, player, (1280, 720))
        while not img.is_file() or img.stat().st_size < 24:
            yield from wait(f"capturing {label}")
        result["shots"][label] = viewport_capture.verify(img, wanted)

    def winter(date, hour=12):
        return datetime.fromisoformat(date).replace(hour=hour, tzinfo=timezone.utc)

    try:
        before = winter("2026-11-30")
        write(before)
        game, pawn, sky, seasons = yield from play()
        beer_expected = False
        yield from read(before, "initial-off")
        yield from photo("before-season")

        start = winter("2026-12-01")
        write(start)
        yield from read(start, "season-opens")
        yield from photo("first-day")
        midnight = winter("2027-01-01", 0)
        new_year_eve = midnight - timedelta(milliseconds=450)
        write(new_year_eve)
        yield from read(new_year_eve, "paused-before-year-rollover")
        write(new_year_eve, paused=False)
        yield from read(midnight, "running-across-year", running=True)
        finish = winter("2027-01-06")
        write(finish)
        yield from read(finish, "last-day")

        LEVELS.editor_request_end_play()
        while EDITOR.get_game_world():
            yield from wait("closing the first visit")
        game, pawn, sky, seasons = yield from play()
        yield from read(finish, "last-day-after-reopen")
        off = winter("2027-01-07")
        write(off)
        yield from read(off, "season-closes")
        yield from photo("after-season")

        for row in TABLE["beerTimes"]:
            if row["date"] != "2026-06-21" or row["hour"] not in (11, 12, 23):
                continue
            target = winter(row["date"], row["hour"])
            beer_expected = row["beers"]
            write(target)
            yield from read(target, "patio-hour-regression")

        (RESULTS / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_SEASON_WORLD_CLOCK_OK " + json.dumps(result))
    finally:
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, EDITOR)
        packet.unlink(missing_ok=True)
