"""#2348: the wind on another player's long hair and sweater hem (src/avatarwind.js), on the ordinary L_Lunden (-WithRhi).

In a gale the figure's material gets the downwind direction and the web's eased power, long hair and the hem move in the
picture and the face does not; under a roof the wind fades to nothing. The pictures with and without the wind are taken
with the figure frozen, so that only the wind differs. Logs LUNDEN_PEER_WIND_OK.
"""
import json
import math
from pathlib import Path
import struct
import sys
import time
import zlib

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
PEERS = "/Game/Lunden/Network/BPC_LundenNetworkPeers.BPC_LundenNetworkPeers_C"
SPEC = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["riverFishing"]
LOOK = "012341100177"  # long hair (the style digit, index 5)
OUT = PROJECT / "Saved/PeerWind2348"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)

u.AutomationScheduler.set_latent_command_timeout(600)
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "shots": {}}
failures = []


def check(name, ok, **detail):
    result["checks"][name] = {"ok": bool(ok), **detail}
    u.log(f"LUNDEN_PEER_WIND {name}: {'ok' if ok else 'FAILED'} {detail}")
    if not ok:
        failures.append(f"{name}: {detail}")


def wait_for(action, reason, timeout=30.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        found = action()
        if found:
            return found
        yield
    raise RuntimeError(reason)


def hit_of(response):
    if isinstance(response, tuple):
        response = response[-1] if response[0] else None
    data = response.to_tuple() if response else None
    return data if data and data[0] else None


def pixels(path):
    """(width, height, rows of RGB(A) bytes) of an 8-bit PNG."""
    data, at, parts = path.read_bytes(), 8, []
    width = height = step = 0
    while at < len(data):
        size, kind = struct.unpack(">I4s", data[at:at + 8])
        body = data[at + 8:at + 8 + size]
        if kind == b"IHDR":
            width, height, _, colour = struct.unpack(">IIBB", body[:10])
            step = 4 if colour == 6 else 3
        elif kind == b"IDAT":
            parts.append(body)
        at += 12 + size
    raw, line, rows, prior = zlib.decompress(b"".join(parts)), width * step, [], bytearray(width * step)
    for y in range(height):
        kind, row = raw[y * (line + 1)], bytearray(raw[y * (line + 1) + 1:(y + 1) * (line + 1)])
        for i in range(line):
            a, b, c = row[i - step] if i >= step else 0, prior[i], prior[i - step] if i >= step else 0
            p = a + b - c
            paeth = a if abs(p - a) <= abs(p - b) and abs(p - a) <= abs(p - c) else b if abs(p - b) <= abs(p - c) else c
            row[i] = (row[i] + (0, a, b, (a + b) // 2, paeth)[kind]) & 255
        rows.append(row)
        prior = row
    return width, height, step, rows


def moved(a, b, box):
    """Pixels inside `box` (x0, y0, x1, y1) that differ clearly between the two pictures."""
    _, _, step, ra = pixels(a)
    _, _, _, rb = pixels(b)
    x0, y0, x1, y1 = box
    return sum(1 for y in range(y0, y1) for x in range(x0, x1)
               if sum(abs(ra[y][x * step + i] - rb[y][x * step + i]) for i in range(3)) > 40)


@u.AutomationScheduler.add_latent_command
def run():
    assert "-nullrhi" not in u.SystemLibrary.get_command_line().lower(), "Run with -WithRhi"
    game = pc = None
    editor_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    sky, = u.GameplayStatics.get_all_actors_with_tag(editor_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 13.0, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    original = save_isolation.isolate()
    try:
        OUT.mkdir(parents=True, exist_ok=True)
        LEVELS.editor_request_begin_play()
        game = yield from wait_for(EDITOR.get_game_world, "No PIE world", 60.0)
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(game, 0), "No production pawn")
        pc = pawn.get_controller()
        receiver = pawn.get_component_by_class(u.load_class(None, PEERS))
        live_sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")

        def now():
            return u.GameplayStatics.get_time_seconds(game)

        yield from wait_for(lambda: now() > 3.0, "PIE stopped advancing", 60)

        def ground(where, top=150):
            data = hit_of(u.SystemLibrary.line_trace_single(game, where + u.Vector(0, 0, top), where - u.Vector(0, 0, 400),
                                                            u.TraceTypeQuery.ECC_VISIBILITY, True, [pawn], u.DrawDebugTrace.NONE, True))
            return data[5] if data else where

        stance = u.Vector(*SPEC["castSpotCm"]) - u.Vector(0, 435, -65)
        feet = ground(stance)
        pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_FLYING)
        pawn.set_actor_location(feet + u.Vector(200, 0, 120), False, True)
        peer_class = u.load_class(None, PEER)
        row = ["p-wind", "Blåsig", LOOK, *[f"{v:.2f}" for v in (feet.x, feet.y, feet.z)], "180.00", "0.00", "0", "0", "0", "0.00"]  # (seen from behind: hair and hem)

        def run_for(seconds):
            start, sent = now(), -1.0
            while now() < start + seconds:
                if now() - start >= sent + 0.2 or sent < 0:
                    sent = 0.0 if sent < 0 else sent + 0.2
                    receiver.call_method("ApplyPeers", ("1\tself\n" + "\t".join(row),))
                yield

        def look_of():
            actor = next(a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class) if a.get_editor_property("PeerId") == "p-wind")
            child = next(c for c in actor.get_components_by_class(u.ChildActorComponent) if c.get_name() == "Figure")
            return next(c for c in child.get_editor_property("child_actor").get_components_by_class(u.ActorComponent) if c.get_name() == "Look")

        def state():
            look = look_of()
            mat = look.get_editor_property("Mat")
            wind = mat.get_vector_parameter_value("WindState")
            head = mat.get_vector_parameter_value("WindHead")
            return {"speed": look.get_editor_property("WindSpeed"), "power": round(look.get_editor_property("WindPow"), 3),
                    "on": round(look.get_editor_property("WindOn"), 3), "outdoors": look.get_editor_property("Outdoors"),
                    "wind": [round(v, 3) for v in (wind.r, wind.g, wind.b)], "head": [round(v, 2) for v in (head.r, head.g, head.b)]}

        live_sky.set_editor_properties({"WindSpeed": 24.0, "WindFromDeg": 0.0})  # a gale from the north: blows south (+z)
        yield from run_for(1.0)
        look_of().set_editor_property("IdleAfter", 1000.0, u.PropertyAccessChangeNotifyMode.NEVER)  # (no idle gesture)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(),
                                                                    feet + u.Vector(0, 0, 135)))
        yield from run_for(14.0)  # (the power eases over 4 s)
        s = state()
        # src/windsim.js windPower(24): the soft ceiling under 0.8
        check("a_gale_reaches_the_material", s["outdoors"] and s["on"] > 0.97 and abs(s["power"] - 0.73) < 0.07
              and abs(s["wind"][0]) < 0.01 and s["wind"][1] > 0.99 and abs(s["wind"][2] - s["power"]) < 0.02
              and abs(s["head"][0] - feet.x / 100) < 0.3 and s["head"][2] == 1.0, **s)

        # the figure frozen, its material set by hand: only the wind differs between the pictures
        look = look_of()
        u.SystemLibrary.execute_console_command(game, "fov 44", pc)
        yield from run_for(1.0)
        u.GameplayStatics.set_global_time_dilation(game, 0.0001)
        look.set_component_tick_enabled(False)
        mat = look.get_editor_property("Mat")

        def shot(name, power, side=1.0):
            mat.set_vector_parameter_value("WindState", u.LinearColor(0.0, side, power, 1.0))
            yield
            yield
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            requested = viewport_capture.request(game, path, pc, (1280, 720))
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 24, name, 20)
            result["shots"][name] = viewport_capture.verify(path, requested)
            return path

        calm = yield from shot("unreal-wind-calm", 0.0)
        again = yield from shot("unreal-wind-calm-again", 0.0)
        gale = yield from shot("unreal-wind-gale", 0.8)
        # as far as the caps let it go (AVATAR_WIND max), towards one side and the other: unmistakable in a picture
        left = yield from shot("unreal-wind-max-left", 20.0, -1.0)
        right = yield from shot("unreal-wind-max-right", 20.0, 1.0)
        look.set_component_tick_enabled(True)
        u.GameplayStatics.set_global_time_dilation(game, 1.0)
        u.SystemLibrary.execute_console_command(game, "fov 0", pc)
        width, height = pixels(calm)[:2]
        figure = (width * 3 // 10, height // 8, width * 7 // 10, height)
        noise, blown = moved(calm, again, figure), moved(left, right, figure)
        check("hair_and_hem_move_in_the_picture", blown > 2 * noise + 300, noise=noise, blown=blown,
              gale=moved(calm, gale, figure))

        look.call_method("SetWeatherOverride", (True, False, 0.0, 0.0, False, 15.0))
        yield from run_for(5.0)
        s = state()
        check("under_a_roof_it_dies_down", s["on"] == 0.0 and s["wind"][2] == 0.0, **s)
        look.call_method("SetWeatherOverride", (False, False, 0.0, 0.0, False, 15.0))
    finally:
        if game and pc:
            for name in ():
                u.SystemLibrary.execute_console_command(game, f"Input.-key {name}", pc)
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_PEER_WIND_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_PEER_WIND_OK")
