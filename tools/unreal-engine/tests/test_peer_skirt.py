"""#2348: another player's skirt flares out with the hem's spring (src/avatarskirt.js skirtGLSL), on the ordinary
L_Lunden (-WithRhi), in still air.

avatar-parts.mjs marks the skirt's vertices (COLOR_0.b 0.5, the torso garment's hem keeps 1); M_LundenLook lays
SwayHem on them by the square of the thighs' share, only outwards. The figure is frozen and its material set by hand:
at rest, at the web's widest hem swing after a quick turn (avatar-held.html?key=skirt-turn: 12 mm towards the figure's
left) and at the same swing mirrored. The swing changes the skirt in the picture, on one side only, and the mirrored
one on the other side. Logs LUNDEN_PEER_SKIRT_OK.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402
from png_moved import moved, pixels  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
PEERS = "/Game/Lunden/Network/BPC_LundenNetworkPeers.BPC_LundenNetworkPeers_C"
SPEC = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["riverFishing"]
LOOK = "310231011177v6p273"  # avatar-looks.json "brows, skirt and makeup": the A-line skirt (legs 3)
# the web's hem offset (m, torso frame) at its widest swing after the quick turn: capture-avatar-held.cjs skirt-turn
WEB_HEM = (0.011758, 0.0, 0.000802)
GROUPS = {"SwayHair": "hair", "SwayBun": "bun", "SwayHem": "hem"}
OUT = PROJECT / "Saved/PeerSkirt2348"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)

u.AutomationScheduler.set_latent_command_timeout(600)
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "shots": {}}
failures = []


def check(name, ok, **detail):
    result["checks"][name] = {"ok": bool(ok), **detail}
    u.log(f"LUNDEN_PEER_SKIRT {name}: {'ok' if ok else 'FAILED'} {detail}")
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


@u.AutomationScheduler.add_latent_command
def run():
    assert "-nullrhi" not in u.SystemLibrary.get_command_line().lower(), "Run with -WithRhi"
    game = None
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
        live_sky.set_editor_properties({"WindSpeed": 0.0, "WindFromDeg": 0.0})  # still air: only the set offsets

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
        pawn.set_actor_location(feet + u.Vector(200, 0, 80), False, True)
        peer_class = u.load_class(None, PEER)

        def send():  # (seen from behind, as the web's shot)
            row = ["p-skirt", "Kjolig", LOOK, *[f"{v:.2f}" for v in (feet.x, feet.y, feet.z)], "180.00", "0.00", "0", "0", "0", "0.00"]
            receiver.call_method("ApplyPeers", ("1\tself\n" + "\t".join(row),))

        def look_of():
            actor = next(a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class) if a.get_editor_property("PeerId") == "p-skirt")
            child = next(c for c in actor.get_components_by_class(u.ChildActorComponent) if c.get_name() == "Figure")
            return next(c for c in child.get_editor_property("child_actor").get_components_by_class(u.ActorComponent) if c.get_name() == "Look")

        def run_for(seconds):
            start, sent = now(), -1.0
            while now() < start + seconds:
                if now() - start >= sent + 0.2 or sent < 0:
                    sent = max(0.0, sent + 0.2)
                    send()
                yield

        yield from run_for(1.0)
        look = look_of()
        look.set_editor_property("IdleAfter", 1000.0, u.PropertyAccessChangeNotifyMode.NEVER)  # (no idle gesture)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(),
                                                                    feet + u.Vector(0, 0, 70)))
        u.SystemLibrary.execute_console_command(game, "fov 40", pc)
        yield from run_for(4.0)
        u.GameplayStatics.set_global_time_dilation(game, 0.0001)
        look.set_component_tick_enabled(False)
        mat = look.get_editor_property("Mat")

        def shot(name, hem):
            for n in GROUPS:
                v = hem if n == "SwayHem" else (0.0, 0.0, 0.0)
                mat.set_vector_parameter_value(n, u.LinearColor(v[0], v[1], v[2], 1.0))
            yield
            yield
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            requested = viewport_capture.request(game, path, pc, (1280, 720))
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 24, name, 20)
            result["shots"][name] = viewport_capture.verify(path, requested)
            return path

        calm = yield from shot("unreal-skirt-rest", (0.0, 0.0, 0.0))
        again = yield from shot("unreal-skirt-rest-again", (0.0, 0.0, 0.0))
        swung = yield from shot("unreal-skirt-turn", WEB_HEM)
        mirrored = yield from shot("unreal-skirt-turn-mirrored", (-WEB_HEM[0], WEB_HEM[1], WEB_HEM[2]))
        look.set_component_tick_enabled(True)
        u.GameplayStatics.set_global_time_dilation(game, 1.0)
        u.SystemLibrary.execute_console_command(game, "fov 0", pc)
        width, height = pixels(calm)[:2]
        left, right = (width // 5, 0, width // 2, height), (width // 2, 0, width * 4 // 5, height)
        noise = moved(calm, again, (width // 5, 0, width * 4 // 5, height))
        a = (moved(calm, swung, left), moved(calm, swung, right))
        b = (moved(calm, mirrored, left), moved(calm, mirrored, right))
        check("the_web_hem_swing_flares_the_skirt", max(a) > 2 * noise + 150, noise=noise, left=a[0], right=a[1])
        check("only_outwards_on_one_side", max(a) > 4 * min(a) + 50, left=a[0], right=a[1])
        check("the_mirrored_swing_flares_the_other_side",
              max(b) > 2 * noise + 150 and (a[0] > a[1]) != (b[0] > b[1]) and max(b) > 4 * min(b) + 50,
              left=b[0], right=b[1])
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_PEER_SKIRT_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_PEER_SKIRT_OK")
