"""#2693: every clubhouse computer in Unreal, on the ordinary L_Lunden (-WithRhi), from the ordinary game camera.

For each station of `interaction.clubhouseBlocks.stations` (Lime, Turkos, Rosa, Guld), the player stands at its approach
point looking at the screen:
1. Size: the screen plane against the web's monitor (COMPUTER_MEDIA.desk monitorWidth × monitorHeight at monitorY) and
   its own picture on its own canvas; a picture of the first screen from where one stands (`standing-<id>`).
2. Access, local: E opens this station's Klossar and no other station's; Space plays; E leaves.
3. Power, access and app choice through the room (the launcher's rows as SharedComputers.cs writes them, through the
   players bridge's peers.csv): off: E asks to switch on this station; on and free: E claims it; in control: the game
   starts there, 1 asks for the start page; every request names this station only.
4. #3025: Klossar's "Nästa" preview draws the next piece's four cells (read back from the monitor's canvas).
Writes Saved/ClubStations2693/result.json and pictures; logs LUNDEN_CLUB_STATIONS_OK.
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
OUT = PROJECT / "Saved/ClubStations2693"
BRIDGE = OUT / "bridge"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(600)


def esc(text):
    for plain, escaped in (("\\", "\\\\"), ("\n", "\\n"), ("\r", "\\r"), ("\t", "\\t"), ("'", "\\'"), ('"', '\\"')):
        text = text.replace(plain, escaped)
    return text.replace('"', '""')


@u.AutomationScheduler.add_latent_command
def run():
    measurements = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
    spec = measurements["interaction"]["clubhouseBlocks"]
    stations = spec["stations"]
    w, h = spec["canvas"]
    rules = spec["rules"]
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": [], "stations": {}}
    deadline = time.monotonic() + 560
    isolation = save_isolation.isolate()

    def check(name, passed, **details):
        result["checks"].append({"name": name, "pass": bool(passed), **details})
        if not passed:
            raise RuntimeError(f"{name}: {details}")

    def frames(count):
        for _ in range(count):
            if time.monotonic() > deadline:
                raise RuntimeError("The club stations PIE test timed out")
            yield

    def seconds(s):
        end = u.GameplayStatics.get_time_seconds(game) + s
        while u.GameplayStatics.get_time_seconds(game) < end:
            yield from frames(1)

    def press(key, hold=4):
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", pc)
        yield from frames(hold)
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", pc)
        yield from seconds(.3)

    def capture(name):
        if not RHI:
            return
        yield from seconds(1.2)  # (the monitor's new picture: let the temporal history settle)
        target = OUT / (name + ".png")
        target.unlink(missing_ok=True)
        expected = viewport_capture.request(game, target, pc, (1280, 720))
        while not target.exists():
            yield from frames(1)
        yield from frames(3)
        viewport_capture.verify(target, expected)

    def room(rows):
        shared = "\n".join(["1\tself\t10\t10\t0\t", *rows])
        target = BRIDGE / "peers.csv"
        tmp = target.with_suffix(".tmp")
        tmp.write_text("Key,SourceString\n" + "".join(f'"{k}","{esc(v)}"\n' for k, v in (("Packet", "1\tself"), ("Shared", shared))),
                       encoding="utf-8-sig")
        tmp.replace(target)
        network.call_method("ReadPeers")

    def packets():
        out = []
        for f in sorted(BRIDGE.glob("game-*.csv"), key=lambda f: f.stat().st_mtime_ns):
            text = f.read_text(encoding="utf-8-sig", errors="replace").replace("\\t", "\t")
            if "shared\tpc\t" in text:
                out.append(text[text.index("shared\tpc\t"):].split('"')[0])
        return out

    def ahead():
        """What the ordinary use ray meets (the diagnosis of a missed E)."""
        camera = pc.player_camera_manager
        eye = camera.get_camera_location()
        end = eye + u.MathLibrary.get_forward_vector(camera.get_camera_rotation()) * 250
        hit = u.SystemLibrary.line_trace_single(game, eye, end, u.TraceTypeQuery.ECC_VISIBILITY, False, [pawn],
                                               u.DrawDebugTrace.NONE, True)
        if isinstance(hit, tuple):
            hit = hit[-1] if hit[0] else None
        fields = hit.to_tuple() if hit else None
        actor = fields[9] if fields and fields[0] else None
        return actor.get_actor_label() if actor else None

    def until(condition, reason, wait=4):
        end = u.GameplayStatics.get_time_seconds(game) + wait
        while not condition():
            if u.GameplayStatics.get_time_seconds(game) > end:
                raise RuntimeError(f"{reason}: packets={packets()[-4:]} ahead={ahead()} at={pawn.get_actor_location()}")
            yield from frames(1)

    def stand(station):
        """At the station's approach point, a little back, looking at the screen as one does standing."""
        centre = u.Vector(*station["screen"]["centre"])
        approach = u.Vector(*station["screen"]["approach"])
        away = approach - centre
        away.z = 0
        away = away.normal()
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(approach + away * 45 + u.Vector(0, 0, half + 20), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(.8)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), centre))
        yield from frames(8)

    def pixel(receiver, x, y):
        c = u.RenderingLibrary.read_render_target_pixel(game, receiver.get_editor_property("RenderTarget"), int(x), int(y))
        return (c.r, c.g, c.b)

    try:
        BRIDGE.mkdir(parents=True, exist_ok=True)
        for old in BRIDGE.glob("*.csv"):
            old.unlink()
        if not u.EditorLoadingAndSavingUtils.load_map(MAP):
            raise RuntimeError("Could not load L_Lunden")
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and len(u.GameplayStatics.get_all_actors_with_tag(game, "clubhouse-blocks:receiver")) == 1:
                break
            yield from frames(1)
        pc = pawn.get_controller()
        network = pawn.get_component_by_class(u.load_class(None, NETWORK))
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Year": 2026, "Month": 6, "Day": 15,
                                   "Hour": 13.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
        sky.call_method("UpdateSky")
        parts = {}
        for station in stations:
            ident = station["station"]
            tagged = u.GameplayStatics.get_all_actors_with_tag(game, "computer:" + ident)
            receiver = next(a for a in tagged if a.get_class().get_name().startswith("BP_LundenLime") and a.get_editor_property("Station") == ident)
            surface = receiver.get_editor_property("Surface")
            parts[ident] = (receiver, surface)
        check("one station actor per clubhouse computer", len(parts) == 4 and len({id(r) for r, _ in parts.values()}) == 4,
              stations=list(parts))

        # 1. sizes and the first picture from where one stands
        desk = {"monitorWidth": 65.0, "monitorHeight": 38.0, "monitorY": 100.0}  # COMPUTER_MEDIA.desk (cm), see sizes.json
        for station in stations:
            ident = station["station"]
            receiver, surface = parts[ident]
            origin, extent = surface.get_actor_bounds(False)
            across = round(2 * max(extent.x, extent.y), 1)
            tall = round(2 * extent.z, 1)
            result["stations"][ident] = {"screenCm": [across, tall], "centreZ": round(origin.z, 1)}
            check(f"{ident}: the screen is the web's monitor", abs(across - desk["monitorWidth"]) < .6 and abs(tall - desk["monitorHeight"]) < .6
                  and abs(origin.z - desk["monitorY"]) < .6, measured=result["stations"][ident])
            check(f"{ident}: its own canvas", receiver.get_editor_property("RenderTarget") is not None
                  and receiver.get_editor_property("Label") == station["label"])
            yield from stand(station)
            yield from capture("standing-" + ident)

        # 2. local access: E opens this station alone
        for station in stations:
            ident = station["station"]
            receiver, _ = parts[ident]
            yield from stand(station)
            yield from press("E")
            yield from until(lambda: receiver.get_editor_property("Session"), f"E did not open {ident}")
            others = [i for i, (r, _) in parts.items() if i != ident and r.get_editor_property("Session")]
            check(f"{ident}: E opens this station only", not others, others=others)
            yield from press("SpaceBar")
            yield from until(lambda: receiver.get_editor_property("Running"), f"Space did not play on {ident}")
            if ident == stations[1]["station"]:
                yield from capture("playing-" + ident)
            # 4. #3025: the "Nästa" preview: the next piece's four cells on the canvas
            cell = int(h * .92 / rules["rows"])
            bw, bh = cell * rules["cols"], cell * rules["rows"]
            ox, oy = round(w * .36 - bw / 2), round((h - bh) / 2)
            sidebar = ox + bw + round(w * .05)
            small = round(cell * .8)
            nxt = receiver.get_editor_property("Next")
            shape = rules["pieces"][nxt]["turns"][0]
            lit = [pixel(receiver, sidebar + x * small + small / 2 - 1, oy + round(h / 12) + y * small + small / 2 - 1) for x, y in shape]
            check(f"{ident}: Nästa shows the next piece's four cells", all(max(c) > 60 for c in lit), piece=rules["pieces"][nxt]["id"], lit=lit)
            yield from press("E")
            if receiver.get_editor_property("Session"):  # (a press the ordinary controller did not pass on: once more, recorded)
                result.setdefault("leaveRetries", []).append(ident)
                yield from seconds(.4)
                yield from press("E")
            yield from until(lambda: not receiver.get_editor_property("Session"), f"E did not leave {ident}")

        # 3. power, access and app choice through the room, one station at a time
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))
        for n, station in enumerate(stations):
            ident = station["station"]
            receiver, _ = parts[ident]
            q = 10 * n
            others = [f"pc\t{s['station']}\t3\t0\t0\tmenu\t" for s in stations if s["station"] != ident]
            yield from stand(station)
            room([f"pc\t{ident}\t{q}\t0\t0\tmenu\t", *others])
            yield from until(lambda: receiver.get_editor_property("Shared") and not receiver.get_editor_property("RoomPower"), f"{ident} row")
            before = len(packets())
            yield from press("E")
            yield from until(lambda: packets()[before:] == [f"shared\tpc\t{ident}\tpower\t{q}\t1"], f"E must switch {ident} on")
            room([f"pc\t{ident}\t{q + 1}\t0\t1\tmenu\t", *others])
            yield from until(lambda: receiver.get_editor_property("RoomPower"), f"{ident} power")
            yield from seconds(1.1)  # (one request per room state: past the repeat guard)
            yield from press("E")
            yield from until(lambda: packets()[before + 1:] == [f"shared\tpc\t{ident}\tclaim\t{q + 1}"], f"E must claim {ident}")
            room([f"pc\t{ident}\t{q + 2}\t1\t1\tmenu\tKlara", *others])
            yield from until(lambda: receiver.get_editor_property("Session"), f"in control of {ident}")
            yield from until(lambda: packets()[-1] == f"shared\tpc\t{ident}\tapp\t{q + 2}\tblocks", f"{ident} opens Klossar")
            room([f"pc\t{ident}\t{q + 3}\t1\t1\tblocks\tKlara", *others])
            yield from until(lambda: receiver.get_editor_property("RoomApp") == "blocks", f"{ident} Klossar")
            yield from press("One")
            yield from until(lambda: packets()[-1] == f"shared\tpc\t{ident}\tapp\t{q + 3}\tmenu", f"1 must ask {ident} for the start page")
            room([f"pc\t{ident}\t{q + 4}\t1\t1\tmenu\tKlara", *others])
            yield from until(lambda: receiver.get_editor_property("RoomApp") == "menu", f"{ident} start page")
            if n == 2:
                yield from capture("startsida-" + ident)
            yield from press("E")
            yield from until(lambda: packets()[-1] == f"shared\tpc\t{ident}\trelease\t{q + 4}", f"E must leave {ident}")
            room([f"pc\t{ident}\t{q + 5}\t0\t1\tmenu\t", *others])
            mine = [p for p in packets()[before:] if f"\t{ident}\t" not in p]
            check(f"{ident}: power, access and app choice name this station only", not mine, others=mine)
        result["packets"] = packets()
        u.log("LUNDEN_CLUB_STATIONS_OK")
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, editor)
