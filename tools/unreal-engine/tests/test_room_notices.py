"""Verify the stock game HUD reads the room notice bridge without taking input (#2365)."""

import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

MAP = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/RoomNotices2365"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(90)


@u.AutomationScheduler.add_latent_command
def room_notices():
    args = u.SystemLibrary.get_command_line()
    path = u.SystemLibrary.parse_param_value(args, "-LundenPlayersBridge=")
    for encoded, decoded in (("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")):
        path = (path or "").replace(encoded, decoded)
    if not path or not (Path(path) / "room-notices-2365-fixture").is_file():
        raise RuntimeError("Use a private bridge directory with the room-notices-2365-fixture marker")
    filename = Path(path) / "room-notices.csv"
    if filename.exists():
        raise RuntimeError("The notice bridge fixture must start empty")
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("The normal composed world is required")
    RESULTS.mkdir(parents=True, exist_ok=True)
    saved = save_isolation.isolate()
    deadline = time.monotonic() + 60
    report = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "shots": {}}

    def wait(reason):
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out while {reason}: {report}")
        yield

    def frames(count):
        for _ in range(count):
            yield from wait("letting the game process input")

    def send(text):
        # The stock launcher uses the same percent escapes before its StringTable CSV serialization.
        for value, encoded in (("%", "%25"), ("\\", "%5C"), ("'", "%27"), ('"', "%22")):
            text = text.replace(value, encoded)
        tmp = filename.with_suffix(".tmp")
        tmp.write_text(f'Key,SourceString\n"Packet","{text}"\n', encoding="utf-8-sig")
        tmp.replace(filename)

    def shown():
        view = actor.get_editor_property("Badge")
        return view if view and view.is_visible() else None

    def label(view):
        return str(view.get_editor_property("Notice").get_content().get_text())

    def photo(name):
        if "-nullrhi" in args.lower():
            return
        target = RESULTS / (name + ".png")
        target.unlink(missing_ok=True)
        cmd = f'shot showui filename="{target.as_posix()}" -nosuffix'
        u.SystemLibrary.execute_console_command(game, cmd, player)
        while not target.is_file() or target.stat().st_size < 24:
            yield from wait(f"capturing {name} with the live viewport UI")
        report["shots"][name] = viewport_capture.verify(target, (1280, 720))

    try:
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            actors = u.GameplayStatics.get_all_actors_with_tag(game, "room-notices") if pawn else []
            if pawn and len(actors) == 1 and actors[0].get_editor_property("NoticeFile"):
                break
            yield from wait("finding the one natural room notice in the full world")
        actor, = actors
        player = pawn.get_controller()
        for tag in ("world-time:shared", "courtyard-cat:Kanel"):
            if len(u.GameplayStatics.get_all_actors_with_tag(game, tag)) != 1:
                raise RuntimeError(f"The normal world lost {tag}")
        # Let the offscreen viewport switch from the editor scene to the real, presented game.
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Year": 2026,
                                   "Month": 6, "Day": 15, "Hour": 14.0, "Rain": 0.0, "Snow": 0.0})
        sky.call_method("UpdateSky")
        u.SystemLibrary.execute_console_command(game, "DisableAllScreenMessages", player)
        until = time.monotonic() + 2.0
        yield from frames(36)
        while time.monotonic() < until:
            yield from wait("presenting the settled game viewport")
        if shown() or player.get_editor_property("show_mouse_cursor"):
            raise RuntimeError("Initial or standalone play should show no arrival badge or cursor")
        yield from photo("01-before")

        arrival = 'Åsa, Bo och Cia kom in i spelet'
        send(arrival)
        while not shown():
            yield from wait("showing the first received notice")
        view = shown()
        if label(view) != arrival or view.get_visibility() != u.SlateVisibility.HIT_TEST_INVISIBLE:
            raise RuntimeError(f"Expected a passive visible plain-text badge, got {label(view)}")
        report["arrival"] = label(view)
        yield from photo("02-arrival")

        departure = "Åsa lämnade spelet"
        send(departure)
        while not shown() or label(shown()) != departure:
            yield from wait("updating the same badge to the new departure")
        if shown() != view:
            raise RuntimeError("The new message must reuse the badge")
        report["departure"] = label(view)
        yield from photo("03-departure")
        before = pawn.get_actor_location()
        u.SystemLibrary.execute_console_command(game, "Input.+key W 1", player)
        try:
            yield from frames(15)
        finally:
            u.SystemLibrary.execute_console_command(game, "Input.-key W", player)
        report["worldMovementCm"] = round((pawn.get_actor_location() - before).length(), 3)
        if report["worldMovementCm"] < 10 or player.get_editor_property("show_mouse_cursor"):
            raise RuntimeError("The passive badge must leave ordinary stock movement and mouse focus alone")

        filename.unlink()
        while shown():
            yield from wait("clearing the badge after bridge removal")

        sentinel = 'Åsa "Prov" \\ %22 kom in i spelet'
        send(sentinel)
        while not shown():
            yield from wait("decoding the public display name")
        if label(shown()) != sentinel:
            raise RuntimeError(f"Misread the CSV escaping for a public name: {label(shown())}")
        while shown():
            yield from wait("hiding a notice independently of the launcher")
        yield from frames(12)
        if shown():
            raise RuntimeError("An unchanged retained packet must not reappear after expiry")
        report["offlineRemoval"] = True
        report["localExpiry"] = True
        (RESULTS / "room-notices.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_ROOM_NOTICE_PIE_OK " + json.dumps(report))
    finally:
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, EDITOR)
        filename.unlink(missing_ok=True)
