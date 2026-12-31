"""#2348: the flyaway hairs (src/avatarflyaway.js) on another player, on the ordinary L_Lunden (-WithRhi).

avatar-parts.mjs exports the web's strands a hair's breadth wide (Unreal drops zero-area triangles); M_LundenLook takes
them back onto their centre line, lets the tips follow the hair's spring and opens them towards the camera to their real
width (FlyOn 0 closes them all). Checks: the beard's strand piece has vertices; up close the strands change the crown's
silhouette at the chin (FlyOn 1 against 0, beyond the noise of two equal pictures; #3482: the grown hairstyles have no
flyaways, so the beard's are looked at); from 12 m (past AVATAR_FLYAWAY.fade) they are
gone. The close pictures match avatar-held.html?key=fly-on / fly-off. Logs LUNDEN_PEER_FLYAWAY_OK.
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
BEARD_STRANDS = "/Game/Lunden/Avatar/Looks/Pieces/SKM_LundenLookPiece_011"  # (the full beard's flyaways only)
SPEC = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["riverFishing"]
FLY = json.loads((REPO / "tools/unreal-engine/avatar-life.json").read_text(encoding="utf-8"))["flyaway"]
LOOK = "012341101177"  # long hair and a full beard (capture-avatar-held.cjs fly-on)
OUT = PROJECT / "Saved/PeerFlyaway2348"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)

u.AutomationScheduler.set_latent_command_timeout(600)
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "shots": {}}
failures = []


def check(name, ok, **detail):
    result["checks"][name] = {"ok": bool(ok), **detail}
    u.log(f"LUNDEN_PEER_FLYAWAY {name}: {'ok' if ok else 'FAILED'} {detail}")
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
    verts = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem).get_num_verts(u.EditorAssetLibrary.load_asset(BEARD_STRANDS), 0)
    check("the_strands_survive_the_import", verts > 0, beard_strand_vertices=verts)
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
        live_sky.set_editor_properties({"WindSpeed": 0.0, "WindFromDeg": 0.0})

        def now():
            return u.GameplayStatics.get_time_seconds(game)

        yield from wait_for(lambda: now() > 3.0, "PIE stopped advancing", 60)
        stance = u.Vector(*SPEC["castSpotCm"]) - u.Vector(0, 435, -65)
        data = hit_of(u.SystemLibrary.line_trace_single(game, stance + u.Vector(0, 0, 150), stance - u.Vector(0, 0, 400),
                                                        u.TraceTypeQuery.ECC_VISIBILITY, True, [pawn], u.DrawDebugTrace.NONE, True))
        feet = data[5] if data else stance
        pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_FLYING)
        pawn.set_actor_location(feet + u.Vector(300, 0, 120), False, True)
        peer_class = u.load_class(None, PEER)
        row = ["p-fly", "Lockig", LOOK, *[f"{v:.2f}" for v in (feet.x, feet.y, feet.z)], "180.00", "0.00", "0", "0", "0", "0.00"]

        def frames(n):
            for _ in range(n):
                receiver.call_method("ApplyPeers", ("1\tself\n" + "\t".join(row),))
                yield

        yield from frames(40)
        actor = yield from wait_for(lambda: next((a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class)
                                                  if a.get_editor_property("PeerId") == "p-fly"), None), "No peer")
        child = next(c for c in actor.get_components_by_class(u.ChildActorComponent) if c.get_name() == "Figure")
        look = next(c for c in child.get_editor_property("child_actor").get_components_by_class(u.ActorComponent) if c.get_name() == "Look")
        look.set_editor_property("IdleAfter", 1000.0, u.PropertyAccessChangeNotifyMode.NEVER)
        start = now()
        while now() < start + 3.0:
            yield from frames(1)
        figure = look.get_editor_property("Figure")
        head = figure.get_socket_location("head") + u.Vector(0, 0, 4)  # (#3482: the beard round the chin)

        def view_from(offset, fov):
            """The camera at head + offset (cm), looking at the head, `fov` degrees wide."""
            for _ in range(2):
                cam = pc.player_camera_manager.get_camera_location()
                pawn.set_actor_location(pawn.get_actor_location() + (head + offset - cam), False, True)
                yield from frames(2)
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), head))
            u.SystemLibrary.execute_console_command(game, f"fov {fov}", pc)
            yield from frames(4)

        mat = look.get_editor_property("Mat")
        look.set_component_tick_enabled(False)  # (the figure frozen: only FlyOn differs between the pictures)
        u.GameplayStatics.set_global_time_dilation(game, 0.0001)

        def shot(name, on):
            mat.set_scalar_parameter_value("FlyOn", on)
            for _ in range(12):  # (the temporal AA settles on the strands)
                yield
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            requested = viewport_capture.request(game, path, pc, (1280, 720))
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 24, name, 20)
            result["shots"][name] = viewport_capture.verify(path, requested)
            return path

        # close: from the front and to the side, 1 m away, 16 degrees high on a 3:4 canvas
        yield from view_from(u.Vector(-60, -80, 5), 2 * math.degrees(math.atan(math.tan(math.radians(8)) * 16 / 9)))
        on = yield from shot("unreal-fly-on", 1.0)
        again = yield from shot("unreal-fly-on-again", 1.0)
        off = yield from shot("unreal-fly-off", 0.0)
        width, height = pixels(on)[:2]
        box = (width // 5, 0, width * 4 // 5, height * 3 // 4)  # (the head and the sky round it, not the grass)
        noise, strands = moved(on, again, box), moved(on, off, box)
        check("up_close_the_strands_show", strands > 2 * noise + 60, noise=noise, strands=strands)
        # far: 12 m away (beyond the fade's end, AVATAR_FLYAWAY.fade), zoomed in so a strand would still be wide enough
        far_m = FLY["fade"][1] + 2.0
        yield from view_from(u.Vector(-60 * far_m, -80 * far_m, 5 * far_m), 1.6)
        far_on = yield from shot("unreal-fly-far-on", 1.0)
        far_again = yield from shot("unreal-fly-far-on-again", 1.0)
        far_off = yield from shot("unreal-fly-far-off", 0.0)
        far_noise, far_strands = moved(far_on, far_again, box), moved(far_on, far_off, box)
        check("beyond_the_fade_they_are_gone", far_strands <= 2 * far_noise + 20, noise=far_noise, strands=far_strands)
        mat.set_scalar_parameter_value("FlyOn", 1.0)
        look.set_component_tick_enabled(True)
        u.GameplayStatics.set_global_time_dilation(game, 1.0)
        u.SystemLibrary.execute_console_command(game, "fov 0", pc)
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_PEER_FLYAWAY_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_PEER_FLYAWAY_OK")
