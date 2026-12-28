"""#2720: the other players' name tags with score (and life only in an armed encounter) in the normal game map.

Hidden D3D12 PIE on L_Lunden with a private bridge directory holding the `peer-badges-2720-fixture` marker
(see docs/verification/2720/README.md for the command). The test writes the launcher's peers.csv itself: two
synthetic roles, the same rows that unreal/Launcher.Tests/PeerBadgeTests.cs checks the launcher writes for the same
room messages, a score change with one player away, an offline snapshot (the socket closed) and a fresh welcome.
"""

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

MAP = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/PeerBadges2720"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
NBSP = "\u00a0"
u.AutomationScheduler.set_latent_command_timeout(170)


@u.AutomationScheduler.add_latent_command
def peer_badges():
    args = u.SystemLibrary.get_command_line()
    path = u.SystemLibrary.parse_param_value(args, "-LundenPlayersBridge=")
    for encoded, decoded in (("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")):
        path = (path or "").replace(encoded, decoded)
    if not path or not (Path(path) / "peer-badges-2720-fixture").is_file():
        raise RuntimeError("Use a private bridge directory with the peer-badges-2720-fixture marker")
    filename = Path(path) / "peers.csv"
    filename.unlink(missing_ok=True)
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("The normal composed world is required")
    peer_class = u.load_class(None, PEER)
    RESULTS.mkdir(parents=True, exist_ok=True)
    saved = save_isolation.isolate()
    deadline = time.monotonic() + 150
    report = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "shots": {}, "tags": {}}

    def wait(reason):
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out while {reason}: {report}")
        yield

    def frames(count):
        for _ in range(count):
            yield from wait("letting the game run")

    def write(packet):
        # PresencePacket.Write: the stock StringTable CSV escapes; tabs and line breaks as \t and \n.
        text = packet.replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t").replace('"', '""')
        tmp = filename.with_suffix(".tmp")
        tmp.write_text(f'Key,SourceString\n"Packet","{text}"\n', encoding="utf-8-sig")
        tmp.replace(filename)

    def figures():
        return {a.get_editor_property("PeerId"): a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class)}

    def text(actor, name):
        tag, = [c for c in actor.get_components_by_class(u.TextRenderComponent) if c.get_name() == name]
        return str(tag.get_editor_property("text"))

    def tags():
        return {i: [text(a, "LifeTag"), text(a, "NameTag"), text(a, "ScoreTag")] for i, a in sorted(figures().items())}

    def until(expected, reason):
        while tags() != expected:
            yield from wait(reason + f" (shown {tags()})")

    def settle():
        # Temporal anti-aliasing blends a changed text into its old pixels for a moment; wait it out.
        until_at = time.monotonic() + 2.0
        yield from frames(30)
        while time.monotonic() < until_at:
            yield from wait("letting the changed tags settle")

    def photo(name):
        if "-nullrhi" in args.lower():
            return
        target = RESULTS / (name + ".png")
        target.unlink(missing_ok=True)
        u.SystemLibrary.execute_console_command(game, f'shot showui filename="{target.as_posix()}" -nosuffix', player)
        while not target.is_file() or target.stat().st_size < 24:
            yield from wait(f"capturing {name}")
        report["shots"][name] = viewport_capture.verify(target, (1280, 720))

    try:
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and pawn.get_controller():
                break
            yield from wait("starting the normal game")
        player = pawn.get_controller()
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Year": 2026,
                                   "Month": 6, "Day": 15, "Hour": 14.0, "Rain": 0.0, "Snow": 0.0})
        sky.call_method("UpdateSky")
        u.SystemLibrary.execute_console_command(game, "DisableAllScreenMessages", player)
        # Let the offscreen viewport switch from the editor scene to the presented game (as test_room_notices.py).
        until_at = time.monotonic() + 2.0
        yield from frames(36)
        while time.monotonic() < until_at:
            yield from wait("presenting the settled game viewport")

        # Two figures 3.2 m ahead of the camera, 0.8 m apart, facing it.
        yaw = player.get_control_rotation().yaw
        half = pawn.get_component_by_class(u.CapsuleComponent).get_scaled_capsule_half_height()
        feet = pawn.get_actor_location() - u.Vector(0, 0, half)
        ahead = u.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0)
        side = u.Vector(-ahead.y, ahead.x, 0)

        def row(key, name, offset, away=0):
            at = feet + ahead * 320 + side * offset
            return "\t".join(map(str, (key, name, "", at.x, at.y, at.z, yaw + 180, 0, 0, away, 0, 0)))

        def snapshot(rows, badges):
            return "\n".join(["1\tself", *rows, *(f"b\t{key}\t{life}\t{score}" for key, life, score in badges)])

        asa, bo = row("asa", "Åsa", -80), row("bo", "Bo", 80)
        # Welcome: Åsa armed with ten lives, Bo from an older room without score or life. Windows is unarmed.
        write(snapshot([asa, bo], [("asa", "", "12 p"), ("bo", "", "0 p")]))
        yield from until({"asa": ["", "Åsa", "12 p"], "bo": ["", "Bo", "0 p"]}, "showing the welcome tags")
        report["tags"]["welcome"] = tags()
        yield from settle()
        yield from photo("01-welcome")

        write(snapshot([asa, row("bo", "Bo", 80, away=1)], [("asa", "", f"1{NBSP}234 p"), ("bo", "", "3 p")]))
        yield from until({"asa": ["", "Åsa", f"1{NBSP}234 p"], "bo": ["", "Bo (borta)", "3 p"]}, "updating score and away")
        report["tags"]["update"] = tags()
        yield from settle()
        yield from photo("02-score-and-away")

        write("1\t")  # the launcher's snapshot after the socket closed
        while figures():
            yield from wait("clearing the figures while offline")
        write(snapshot([asa, bo], [("asa", "", "20 p"), ("bo", "", "3 p")]))
        yield from until({"asa": ["", "Åsa", "20 p"], "bo": ["", "Bo", "3 p"]}, "showing the fresh welcome after reconnection")
        report["tags"]["reconnected"] = tags()
        yield from settle()
        yield from photo("03-reconnected")

        # #3081: an armed encounter's life row ("❤ 10", PlayerRoom.cs PeerBadge) shows its heart: the row's own font has it
        heart = "\u2764 10"  # (the row's font draws the heart on ¤, life_font.py)
        write(snapshot([asa, bo], [("asa", heart, "20 p"), ("bo", "", "3 p")]))
        yield from until({"asa": ["\u00a4 10", "Åsa", "20 p"], "bo": ["", "Bo", "3 p"]}, "showing Åsa's life row")
        life, = [c for c in figures()["asa"].get_components_by_class(u.TextRenderComponent) if c.get_name() == "LifeTag"]
        font = life.get_editor_property("font")
        report["lifeFont"] = font.get_path_name() if font else None
        if not font or font.get_name() != "F_LundenPeerLife":
            raise RuntimeError(f"The life row does not use the heart font: {report['lifeFont']}")
        report["tags"]["life"] = tags()
        yield from settle()
        yield from photo("04-life")

        # A launcher from before #2720 sends no tag rows: name and away only, as before.
        write("1\tself\n" + row("old", "Cia", 0))
        yield from until({"old": ["", "Cia", ""]}, "showing an older launcher's name-only tag")
        report["tags"]["olderLauncher"] = tags()
        (RESULTS / "peer-badges.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_PEER_BADGES_PIE_OK " + json.dumps(report, ensure_ascii=False))
    finally:
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, EDITOR)
        filename.unlink(missing_ok=True)
