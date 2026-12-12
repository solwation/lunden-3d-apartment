"""Measure the shared civil clock through the normal game's Sky tick (#2349)."""

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/WorldClock2349"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(420)  # (PIE on a busy editor PC: a contended GPU can take minutes)


def unix_ms(dt):
    return round(dt.timestamp() * 1000)


def sky_stamp(sky):
    year, month, day, hour = (sky.get_editor_property(name) for name in ("Year", "Month", "Day", "Hour"))
    return unix_ms(datetime(year, month, day, tzinfo=timezone.utc) + timedelta(hours=hour))


@u.AutomationScheduler.add_latent_command
def world_clock():
    path = u.SystemLibrary.parse_param_value(u.SystemLibrary.get_command_line(), "-LundenPlayersBridge=")
    if not path:
        raise RuntimeError("The test needs a dedicated -LundenPlayersBridge directory")
    for before, after in (("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")):
        path = path.replace(before, after)
    bridge = Path(path)
    if not (bridge / "world-clock-2349-fixture").is_file():
        raise RuntimeError("Use a private test bridge directory with a world-clock-2349-fixture marker")
    filename = bridge / "world-time.csv"
    RESULTS.mkdir(parents=True, exist_ok=True)
    midnight = unix_ms(datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1))
    outcome = {"engine": u.SystemLibrary.get_engine_version(), "civilMidnightMs": midnight}
    authored_world = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    if not authored_world:
        raise RuntimeError("The normal composed world is required")
    saved = save_isolation.isolate()
    deadline = time.monotonic() + 360

    def write(revision, stamp, paused):
        at = unix_ms(datetime.now(timezone.utc))
        fields = (1, revision, stamp, at, int(paused), 0)
        payload = r"\t".join(map(str, fields))
        pending = filename.with_suffix(".tmp")
        pending.write_text(f'Key,SourceString\n"Packet","{payload}"\n', encoding="utf-8-sig")
        pending.replace(filename)
        return at

    def wait():
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out while measuring the room clock: {outcome}")
        yield

    def close_to(target):
        while abs(sky_stamp(sky) - target) > 2:
            yield from wait()

    def photo(label):
        if not RHI:
            return
        target = RESULTS / (label + ".png")
        target.unlink(missing_ok=True)
        wanted = viewport_capture.request(game, target, player, (1280, 720))
        while not target.is_file() or target.stat().st_size < 24:
            yield from wait()
        outcome[label] = viewport_capture.verify(target, wanted)

    try:
        # The last millisecond of a civil day would roll over on every ordinary frame
        # if the anchor were applied without offsetting Sky's own advance.
        write(40, midnight - 1, True)
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            clocks = u.GameplayStatics.get_all_actors_with_tag(game, "world-time:shared") if pawn else []
            if clocks:
                break
            yield from wait()
        clock, = clocks
        cats = u.GameplayStatics.get_all_actors_with_tag(game, "courtyard-cat:Kanel")
        if len(cats) != 1:
            raise RuntimeError("The same loaded interaction level must still supply Kanel")
        sky, = u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, SKY))
        player = pawn.get_controller()
        if not sky.get_editor_property("UseClock"):
            raise RuntimeError("Verify the normal Sky clock, with no editor fixture override")
        stock_rate = sky.get_editor_property("TimeScale")
        outcome["stockRate"] = stock_rate
        yield from close_to(midnight - 1)
        till = time.monotonic() + .5
        frozen = []
        # The first render of the streamed level can take longer than the whole time window.
        while len(frozen) < 12 or time.monotonic() < till:
            frozen.append(sky_stamp(sky) - midnight)
            yield from wait()
        outcome["pausedRelativeToMidnightMs"] = {"min": min(frozen), "max": max(frozen), "frames": len(frozen)}
        if min(frozen) < -2 or max(frozen) >= 0:
            raise RuntimeError(f"Paused Sky advanced or crossed midnight: {frozen}")
        yield from photo("paused-before-midnight")

        resumed_at = write(41, midnight - 400, False)
        while sky_stamp(sky) < midnight + 100:
            yield from wait()
        actual, now = sky_stamp(sky), unix_ms(datetime.now(timezone.utc))
        expected = midnight - 400 + now - resumed_at
        # (the Sky's stamp is from its last tick and this script runs once a frame afterwards: on a busy editor PC the
        # stamp can trail the wall clock by up to two frames, which the bound allows; a real drift grows past it)
        frame = u.GameplayStatics.get_world_delta_seconds(sky.get_world()) * 1000
        outcome["runningAfterMidnight"] = {"expectedMs": expected, "observedMs": actual, "errorMs": actual - expected,
                                           "frameMs": round(frame, 1)}
        if abs(actual - expected) > 100 + 2 * frame:
            raise RuntimeError(f"Stock Sky drifted from the running room anchor: {outcome['runningAfterMidnight']}")

        # A newer authority may deliberately move the civil clock to a different date/time.
        day = midnight - 10 * 3600000
        write(42, day, True)
        yield from close_to(day)
        outcome["serverSetDaylightMs"] = sky_stamp(sky)
        yield from photo("paused-in-daylight")
        filename.unlink()
        while clock.get_editor_property("HasAnchor"):
            yield from wait()
        start = sky_stamp(sky)
        till = time.monotonic() + .5
        while time.monotonic() < till:
            yield from wait()
        progression = sky_stamp(sky) - start
        outcome["fallbackAdvanceMs"] = progression
        if not 200 <= progression <= 1000 or sky.get_editor_property("TimeScale") != stock_rate:
            raise RuntimeError(f"The stock Sky clock did not resume after bridge loss: {outcome}")
        (RESULTS / "world-clock.json").write_text(json.dumps(outcome, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_WORLD_CLOCK_PIE_OK " + json.dumps(outcome))
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
        filename.unlink(missing_ok=True)
