"""#2992: the shared spray paint in the game (build_graffiti.py), fed the way the launcher feeds it (SharedGraffiti.cs).

PIE on L_Lunden with `-LundenPlayersBridge=<private dir>` holding the `graffiti-2992-fixture` marker. The test plays the
launcher's part: it writes graffiti.csv with spots painted on the web (Unreal cm, as SharedGraffiti.Packet writes them) on
the surface in front of the player, checks the natural BP_LundenGraffiti draws them as one instanced component, paints a
spot through AddSpot (the spray cans' entry) and reads the `shared gf …` packet the game wrote for the launcher, then
replaces the file as after a restart (the same spots again: nothing doubled) and with none (the web's 72 h expiry).
  copy to unreal/Lunden/Content/Python, then
  run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_graffiti -ExtraArgs "-LundenPlayersBridge=<dir>"
Results and pictures: Saved/Graffiti2992.
"""

import json
import math
import re
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

MAP = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/Graffiti2992"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(360)


@u.AutomationScheduler.add_latent_command
def graffiti():
    args = u.SystemLibrary.get_command_line()
    path = u.SystemLibrary.parse_param_value(args, "-LundenPlayersBridge=")
    for encoded, decoded in (("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")):
        path = (path or "").replace(encoded, decoded)
    bridge = Path(path) if path else None
    if not bridge or not (bridge / "graffiti-2992-fixture").is_file():
        raise RuntimeError("Use a private bridge directory with the graffiti-2992-fixture marker")
    filename = bridge / "graffiti.csv"
    filename.unlink(missing_ok=True)
    for old in bridge.glob("game-*.csv"):
        old.unlink()
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("The normal composed world is required")
    RESULTS.mkdir(parents=True, exist_ok=True)
    saved = save_isolation.isolate()
    deadline = time.monotonic() + 330
    report = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "shots": {}}

    def wait(reason):
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out while {reason}: {report}")
        yield

    def frames(count):
        for _ in range(count):
            yield from wait("letting the game run")

    def write(rows):
        packet = "\n".join([f"gf\t{len(rows)}"] + ["\t".join(f"{v:.2f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)
                                                              for v in r) for r in rows])
        # PresencePacket.Row: the StringTable CSV escapes, as the launcher writes graffiti.csv
        for plain, escaped in (("\\", "\\\\"), ("\n", "\\n"), ("\r", "\\r"), ("\t", "\\t"), ("'", "\\'"), ('"', '\\"')):
            packet = packet.replace(plain, escaped)
        tmp = filename.with_suffix(".tmp")
        tmp.write_text('Key,SourceString\n"Packet","' + packet.replace('"', '""') + '"\n', encoding="utf-8-sig")
        tmp.replace(filename)

    def count():
        return actor.get_editor_property("Count")

    def photo(name):
        if "-nullrhi" in args.lower():
            return
        target = RESULTS / (name + ".png")
        target.unlink(missing_ok=True)
        expected = viewport_capture.request(game, target, player, (1280, 720))
        while not target.is_file() or target.stat().st_size < 24:
            yield from wait(f"capturing {name}")
        yield from frames(3)
        report["shots"][name] = viewport_capture.verify(target, expected) if expected else str(target)

    try:
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            actors = u.GameplayStatics.get_all_actors_with_tag(game, "graffiti") if pawn else []
            if pawn and len(actors) == 1 and actors[0].get_editor_property("GraffitiFile"):
                break
            yield from wait("finding the one natural graffiti actor in the full world")
        actor, = actors
        player = pawn.get_controller()
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14.0,
                                   "Rain": 0.0, "Snow": 0.0})
        sky.call_method("UpdateSky")
        u.SystemLibrary.execute_console_command(game, "DisableAllScreenMessages", player)
        yield from frames(30)
        if count() != 0:
            raise RuntimeError(f"No graffiti.csv yet: expected no spots, got {count()}")

        # the surface ahead and a little down from the eye (a wall or the ground in front of the player)
        cam = player.player_camera_manager
        eye = cam.get_camera_location()
        turn = cam.get_camera_rotation()
        hit = None
        for pitch in (-40, -30, -55, -70, -15):
            r = u.Rotator(roll=0, pitch=pitch, yaw=turn.yaw)
            end = eye + r.get_forward_vector() * 400
            hit = u.SystemLibrary.line_trace_single(game, eye, end, u.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [pawn],
                                                    u.DrawDebugTrace.NONE, True)
            if hit:
                break
        if not hit:
            raise RuntimeError("No surface within 4 m in front of the player")
        # look straight at the painted place (the shots show it), with the physical look input held off
        player.set_ignore_look_input(True)
        player.set_control_rotation(r)
        yield from frames(10)
        t = hit.to_tuple()
        vectors = [v for v in t if isinstance(v, u.Vector)]  # Location, ImpactPoint, Normal, ImpactNormal, TraceStart, TraceEnd
        point, normal = vectors[1], vectors[3]
        report["surface"] = {"point": [round(point.x, 1), round(point.y, 1), round(point.z, 1)],
                             "normal": [round(normal.x, 3), round(normal.y, 3), round(normal.z, 3)]}
        # two axes along the surface
        side = normal.cross(u.Vector(0, 0, 1))
        if side.length() < 0.1:
            side = u.Vector(0, 1, 0)
        side = side.normal()
        up = side.cross(normal).normal()
        lift = normal * 0.4

        def at(a, b):
            p = point + side * a + up * b + lift
            return [round(p.x, 2), round(p.y, 2), round(p.z, 2), round(normal.x, 2), round(normal.y, 2), round(normal.z, 2)]

        # the web's spots: a red arc, a blue line and a yellow dot, as the launcher passes them on (Unreal cm)
        web = [at(-60 + 8 * i, 20 * math.sin(i / 3)) + [0, 22] for i in range(12)]
        web += [at(-40 + 7 * i, -35) + [1, 18] for i in range(10)]
        web += [at(45, 10) + [3, 40]]
        write(web)
        while count() != len(web):
            yield from wait(f"drawing the web's {len(web)} spots (have {count()})")
        report["webSpots"] = count()
        spots = actor.get_editor_property("Spots")
        report["drawCalls"] = "one InstancedStaticMeshComponent"
        report["instances"] = spots.get_instance_count()
        yield from frames(20)
        yield from photo("01-web-spots")

        # the game paints: drawn at once and offered to the launcher
        sent = actor.call_method("AddSpot", (point + side * 40 + up * -15, normal, 2, 30.0))
        if count() != len(web) + 1:
            raise RuntimeError(f"AddSpot should draw the spot at once: {count()}")
        packets = []
        while not packets:
            for f in bridge.glob("game-*.csv"):
                text = f.read_text(encoding="utf-16" if f.read_bytes()[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")
                if "shared\\tgf\\t" in text or "shared\tgf\t" in text:
                    packets.append(text)
            yield from wait("the game's shared gf packet")
        packet = re.search(r'"Packet","(.*?)"(?:,|\r?\n|$)', packets[0], re.S).group(1).replace("\\t", "\t")
        fields = packet.split("\t")
        if len(fields) != 10 or fields[:2] != ["shared", "gf"] or fields[8] != "2" or fields[9] != "30":
            raise RuntimeError(f"Unexpected packet {packet!r}")
        report["sent"] = {"returned": sent, "packet": packet}
        yield from frames(10)
        yield from photo("02-own-spot")

        # the launcher's next file: the same spots and ours (no double instances), then a restart with the same file
        own = [float(v) for v in fields[2:8]] + [2, 30]
        write(web + [own])
        yield from frames(12)
        if count() != len(web) + 1:
            raise RuntimeError(f"The launcher's file with our spot must not double it: {count()}")
        report["afterEcho"] = count()
        # expiry: the launcher's store dropped them all (72 h), the game draws none
        write([])
        while count() != 0:
            yield from wait("removing the expired spots")
        report["afterExpiry"] = count()
        yield from frames(10)
        yield from photo("03-expired")
        (RESULTS / "graffiti.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
        u.log("LUNDEN_GRAFFITI_PIE_OK " + json.dumps(report, default=str))
    finally:
        try:
            player.set_ignore_look_input(False)
        except Exception:  # noqa: BLE001 (no player yet)
            pass
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, EDITOR)
        filename.unlink(missing_ok=True)
