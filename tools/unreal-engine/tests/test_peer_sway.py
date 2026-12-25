"""#2348: another player's long hair, bun and sweater hem swing from the figure's own motion (src/avatarsway.js), on the
ordinary L_Lunden, in still air. Run with -WithRhi -FixedFps 20: in real time this PC's shared GPU renders the PIE at about
3 FPS, and a frame longer than 4 x AVATAR_SWAY.maxDt (0.2 s) resets the drive as the web's (src/avatarsway.js drive), so
every swing reads 0 mm (#2348: seen at adf9036bb and c2dff204f without -FixedFps; 6/6 with it).

BPC_LundenLook.StepSway drives one damped spring per group from the rendered head and torso; M_LundenLook lays the
offsets on the hair and the hem. Standing still the springs rest, a quick turn, a walk that stops and a jump swing them
inside their walls (AVATAR_SWAY min / max), and they settle again. The pictures are taken with the figure frozen and the
web's offsets at the widest swing after a quick turn (avatar-held.html?key=sway-turn), so only the sway differs from
the resting picture. Logs LUNDEN_PEER_SWAY_OK.
"""
import json
import math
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
SWAY = json.loads((REPO / "tools/unreal-engine/avatar-life.json").read_text(encoding="utf-8"))["sway"]
LOOK = "012341100177"  # long hair (the style digit, index 5)
# the web's offsets (m, bone frame) at the widest swing after its quick turn: capture-avatar-held.cjs sway-turn
WEB_TURN = {"SwayHair": (0.01726, 0.00004, 0.00114), "SwayBun": (0.00176, 0.00002, 0.0002), "SwayHem": (0.01036, 0.0, 0.00048)}
GROUPS = {"SwayHair": "hair", "SwayBun": "bun", "SwayHem": "hem"}
OUT = PROJECT / "Saved/PeerSway2348"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)

u.AutomationScheduler.set_latent_command_timeout(600)
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "shots": {}}
failures = []


def check(name, ok, **detail):
    result["checks"][name] = {"ok": bool(ok), **detail}
    u.log(f"LUNDEN_PEER_SWAY {name}: {'ok' if ok else 'FAILED'} {detail}")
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


def inside(sample):
    """Every group between its walls (a little slack for float rounding)."""
    return all(SWAY[g]["min"][i] - 1e-4 <= sample[n][i] <= SWAY[g]["max"][i] + 1e-4 for n, g in GROUPS.items() for i in range(3))


def size(sample, name):
    return math.hypot(*sample[name])


@u.AutomationScheduler.add_latent_command
def run():
    line = u.SystemLibrary.get_command_line().lower()
    assert "-nullrhi" not in line, "Run with -WithRhi"
    assert "-usefixedtimestep" in line, "Run with -FixedFps 20 (in real time a slow frame resets the sway's drive: 0 mm)"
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
        live_sky.set_editor_properties({"WindSpeed": 0.0, "WindFromDeg": 0.0})  # still air: only the figure's own motion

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
        state = {"at": feet, "yaw": 180.0, "height": 0.0}  # (seen from behind: hair and hem)

        def send():
            at = state["at"]
            row = ["p-sway", "Svängig", LOOK, *[f"{v:.2f}" for v in (at.x, at.y, at.z + state["height"])],
                   f"{state['yaw']:.2f}", "0.00", "0", "0", "0", "0.00"]
            receiver.call_method("ApplyPeers", ("1\tself\n" + "\t".join(row),))

        def look_of():
            actor = next(a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class) if a.get_editor_property("PeerId") == "p-sway")
            child = next(c for c in actor.get_components_by_class(u.ChildActorComponent) if c.get_name() == "Figure")
            return next(c for c in child.get_editor_property("child_actor").get_components_by_class(u.ActorComponent) if c.get_name() == "Look")

        def sample():
            mat = look_of().get_editor_property("Mat")
            s = {}
            for name in GROUPS:
                c = mat.get_vector_parameter_value(name)
                s[name] = [c.r, c.g, c.b]
            return s

        def run_for(seconds, drive=None, samples=None):
            start, sent = now(), -1.0
            while now() < start + seconds:
                t = now() - start
                if t >= sent + 0.2 or sent < 0:
                    sent = 0.0 if sent < 0 else sent + 0.2
                    if drive:
                        drive(sent)
                    send()
                if samples is not None:
                    samples.append(sample())
                yield

        def peak(samples, name, axis=None):
            return max((abs(s[name][axis]) if axis is not None else size(s, name)) for s in samples)

        def brief(s):
            return {n: [round(v * 1000, 2) for v in s[n]] for n in GROUPS}  # (mm)

        yield from run_for(1.0)
        look_of().set_editor_property("IdleAfter", 1000.0, u.PropertyAccessChangeNotifyMode.NEVER)  # (no idle gesture)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(),
                                                                    feet + u.Vector(0, 0, 135)))
        yield from run_for(3.0)
        rest = []
        yield from run_for(1.0, samples=rest)
        check("standing_still_the_springs_rest", max(peak(rest, n) for n in GROUPS) < 0.002,
              peak_mm={n: round(peak(rest, n) * 1000, 2) for n in GROUPS})

        turn = []
        state["yaw"] = 130.0  # a quick half-quarter turn, then stopped
        yield from run_for(2.0, samples=turn)
        check("a_quick_turn_swings_the_hair_and_the_hem_sideways",
              peak(turn, "SwayHair", 0) > 0.004 and peak(turn, "SwayHem", 0) > 0.002 and all(inside(s) for s in turn),
              hair_mm=round(peak(turn, "SwayHair", 0) * 1000, 2), hem_mm=round(peak(turn, "SwayHem", 0) * 1000, 2),
              inside=all(inside(s) for s in turn))
        state["yaw"] = 180.0
        yield from run_for(2.5)

        walk, start = [], state["at"]

        def walking(t):  # 1.5 m/s across the view for 1.2 s, then a dead stop
            state["at"] = start - u.Vector(0, 150.0 * min(t, 1.2), 0)
        yield from run_for(2.4, walking, walk)
        check("a_walk_that_stops_swings_them", max(peak(walk, "SwayHair"), peak(walk, "SwayHem")) > 0.003
              and all(inside(s) for s in walk),
              hair_mm=round(peak(walk, "SwayHair") * 1000, 2), hem_mm=round(peak(walk, "SwayHem") * 1000, 2))
        state["at"] = start
        yield from run_for(2.5)

        jump = []

        def jumping(t):  # 3 m/s up, 0.61 s in the air (cm over the ground)
            state["height"] = max(0.0, 300.0 * t - 490.0 * t * t)
        yield from run_for(2.0, jumping, jump)
        state["height"] = 0.0
        check("a_jump_lifts_the_hair", peak(jump, "SwayHair", 1) > 0.003 and all(inside(s) for s in jump),
              lift_mm=round(max(s["SwayHair"][1] for s in jump) * 1000, 2))

        yield from run_for(4.0)
        settled = []
        yield from run_for(1.0, samples=settled)
        check("and_they_settle_again", max(peak(settled, n) for n in GROUPS) < 0.002,
              peak_mm={n: round(peak(settled, n) * 1000, 2) for n in GROUPS}, last=brief(settled[-1]))

        # the figure frozen, its material set by hand: the resting picture and the web's widest swing after a quick turn
        look = look_of()
        u.SystemLibrary.execute_console_command(game, "fov 44", pc)
        yield from run_for(1.0)
        u.GameplayStatics.set_global_time_dilation(game, 0.0001)
        look.set_component_tick_enabled(False)
        mat = look.get_editor_property("Mat")

        def shot(name, offsets):
            for n in GROUPS:
                v = offsets.get(n, (0.0, 0.0, 0.0))
                mat.set_vector_parameter_value(n, u.LinearColor(v[0], v[1], v[2], 1.0))
            yield
            yield
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            requested = viewport_capture.request(game, path, pc, (1280, 720))
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 24, name, 20)
            result["shots"][name] = viewport_capture.verify(path, requested)
            return path

        calm = yield from shot("unreal-sway-rest", {})
        again = yield from shot("unreal-sway-rest-again", {})
        swung = yield from shot("unreal-sway-turn", WEB_TURN)
        look.set_component_tick_enabled(True)
        u.GameplayStatics.set_global_time_dilation(game, 1.0)
        u.SystemLibrary.execute_console_command(game, "fov 0", pc)
        width, height = pixels(calm)[:2]
        figure = (width * 3 // 10, height // 8, width * 7 // 10, height)
        noise, swing = moved(calm, again, figure), moved(calm, swung, figure)
        check("the_web_swing_moves_hair_and_hem_in_the_picture", swing > 2 * noise + 150, noise=noise, swing=swing)
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_PEER_SWAY_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_PEER_SWAY_OK")
