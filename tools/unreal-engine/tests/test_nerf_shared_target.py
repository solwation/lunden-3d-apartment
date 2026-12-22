"""#3242: shared room target relocation for BP_LundenNerf over the game's real bridge.

Verifies:
1. Offline single-player AdvanceTarget still moves locally after 50 points.
2. Incoming welcome `tg` row places the target silently at the room's spot/yaw (even when v is lower) and sets points.
3. Connected AdvanceTarget writes the exact `shared tg pts v` command to game-*.csv instead of moving locally.
4. Incoming same-version `tg` row updates points without moving.
5. Incoming higher-version `tg` row moves the target to the new room spot/yaw, updates points, and renders there (RHI shot).
6. Stale/lower non-welcome `tg` row is ignored.
7. Reconnect welcome (`welcomes` rises, lower `v`, `quiet 1`) resets and places silently.

Run:  copy tools\\unreal-engine\\tests\\test_nerf_shared_target.py unreal\\Lunden\\Content\\Python\\
      run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_nerf_shared_target
Writes Saved/NerfSharedTarget3242/result.json and shared-target-moved.png; logs LUNDEN_NERF_SHARED_TARGET_OK.
"""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
P = json.loads((TOOLS / "nerf-params.json").read_text(encoding="utf-8"))
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
OUT = PROJECT / "Saved/NerfSharedTarget3242"
BRIDGE = OUT / "bridge"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "shots": {}}
failures = []
u.AutomationScheduler.set_latent_command_timeout(400)


def check(name, ok, detail=""):
    result["checks"][name] = {"ok": bool(ok), "detail": detail}
    u.log(f"LUNDEN_NERF_SHARED_TARGET {name}: {'ok' if ok else 'FAILED'} {detail}")
    if not ok:
        failures.append(f"{name}: {detail}")


def xyz(v):
    return [round(v.x, 1), round(v.y, 1), round(v.z, 1)]


def wait_for(predicate, reason, timeout=30):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        yield
    raise RuntimeError(f"{reason}: {json.dumps(result, default=str)[:2500]}")


def escape(text):
    for plain, escaped in (("\\", "\\\\"), ("\n", "\\n"), ("\r", "\\r"), ("\t", "\\t"), ("'", "\\'"), ('"', '\\"')):
        text = text.replace(plain, escaped)
    return text.replace('"', '""')


def sent_tg():
    """The game's `shared tg pts v` packets from game-*.csv."""
    packets = []
    for f in sorted(BRIDGE.glob("game-*.csv"), key=lambda p: p.stat().st_mtime):
        text = f.read_text(encoding="utf-8-sig", errors="replace").replace("\\t", "\t")
        at = text.find("shared\ttg\t")
        if at >= 0:
            packets.append(text[at:].split('"')[0].split("\\n")[0].split("\t"))
    return packets


@u.AutomationScheduler.add_latent_command
def run():
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("Could not load L_Lunden")
    saved = save_isolation.isolate()
    OUT.mkdir(parents=True, exist_ok=True)
    BRIDGE.mkdir(parents=True, exist_ok=True)
    for old in [*BRIDGE.glob("game-*.csv"), *BRIDGE.glob("peers.*")]:
        old.unlink()
    try:
        LEVELS.editor_request_begin_play()
        game = yield from wait_for(EDITOR.get_game_world, "No PIE world")
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(game, 0), "No ordinary pawn")
        pc = pawn.get_controller()
        if sky := u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky"):
            sky[0].set_editor_properties({"UseClock": False, "Hour": 13, "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
            sky[0].call_method("UpdateSky")
        network = pawn.get_component_by_class(u.load_class(None, NETWORK))
        hand = pawn.get_component_by_class(u.load_class(None, HAND))
        ctrl = (yield from wait_for(lambda: [c for c in u.GameplayStatics.get_all_actors_with_tag(game, "nerf:controller")
                                             if len(c.get_editor_property("Blasters")) == 3], "No Nerf controller with its blasters"))[0]
        yield from wait_for(lambda: hand.get_editor_property("HomeReady"), "The hand's homes")
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))

        def now():
            return u.GameplayStatics.get_time_seconds(game)

        def frames(seconds):
            end = now() + seconds
            yield from wait_for(lambda: now() >= end, "The PIE clock stalled", seconds + 30)

        def key(name, settle=.25):
            u.SystemLibrary.execute_console_command(game, f"Input.+key {name} 1", pc)
            yield
            u.SystemLibrary.execute_console_command(game, f"Input.-key {name}", pc)
            yield from frames(settle)

        def prop(name):
            return ctrl.get_editor_property(name)

        def look_at(point):
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), point))

        def trace(a, b, ignore):
            hit = u.SystemLibrary.line_trace_single(game, a, b, u.TraceTypeQuery.ECC_VISIBILITY, False, ignore, u.DrawDebugTrace.NONE, True)
            if hit is None:
                return None
            data = hit.to_tuple() if not isinstance(hit, tuple) else (hit[-1].to_tuple() if hit[0] else None)
            return data if data and data[0] else None

        def shot(name):
            if not RHI:
                return
            target = OUT / (name + ".png")
            target.unlink(missing_ok=True)
            requested = viewport_capture.request(game, target, pc, (1280, 720))
            yield from wait_for(lambda: target.is_file() and target.stat().st_size > 24, f"capturing {name}", 30)
            cam = pc.player_camera_manager
            result["shots"][name] = {"size": list(viewport_capture.verify(target, requested)), "camera": {
                "location": xyz(cam.get_camera_location()), "rotation": [round(cam.get_camera_rotation().pitch, 2), round(cam.get_camera_rotation().yaw, 2)],
                "fov": cam.get_fov_angle()}}

        def write_shared(rows):
            shared = "\n".join(["1\tself\t10\t10\t1\t", *rows])
            text = "Key,SourceString\n" + "".join(f'"{k}","{escape(v)}"\n' for k, v in (("Packet", "1\tself"), ("Shared", shared)))
            temp = BRIDGE / "peers.tmp"
            temp.write_text(text, encoding="utf-8-sig")
            temp.replace(BRIDGE / "peers.csv")
            network.call_method("ReadPeers")

        # Hold blaster 0 so the target rises and stays visible (K == 1.0)
        blaster = prop("Blasters")[0]
        home_loc = blaster.get_actor_location()
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        down = trace(u.Vector(home_loc.x + 90, home_loc.y, home_loc.z + 50), u.Vector(home_loc.x + 90, home_loc.y, home_loc.z - 550), [pawn])
        peg_feet = u.Vector(home_loc.x + 90, home_loc.y, down[4].z)
        pawn.set_actor_location(peg_feet + u.Vector(0, 0, half + 3), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(.4)
        look_at(home_loc)
        yield from frames(.3)
        yield from key("E")
        for _ in range(2):
            if hand.get_editor_property("Held") >= 0:
                break
            yield from key("E")
        yield from frames(.8)
        check("blaster_held_target_up", hand.get_editor_property("Held") >= 0 and prop("K") >= 0.999,
              f"held={hand.get_editor_property('Held')} K={prop('K'):.3f}")

        # 1. Offline / single-player AdvanceTarget still moves locally after 50 points
        check("offline_initial", not prop("SharedTargetLive") and prop("TVersion") == 0 and prop("TPoints") == 0,
              f"live={prop('SharedTargetLive')} v={prop('TVersion')} pts={prop('TPoints')}")
        ctrl.call_method("AdvanceTarget", (40, u.Vector(0, 0, 0)))
        check("offline_below_threshold", prop("TPoints") == 40 and not prop("Pending") and prop("TargetHitsSent") == 0,
              f"pts={prop('TPoints')} pending={prop('Pending')} sent={prop('TargetHitsSent')}")
        ctrl.call_method("AdvanceTarget", (10, u.Vector(0, 0, 0)))
        check("offline_moves_locally", prop("Pending") and prop("TVersion") == 1 and prop("TPoints") == 0 and prop("Moves") == 1 and prop("TargetHitsSent") == 0,
              f"pending={prop('Pending')} v={prop('TVersion')} pts={prop('TPoints')} moves={prop('Moves')} sent={prop('TargetHitsSent')}")
        yield from wait_for(lambda: not prop("Pending") and prop("K") >= 0.999, "Offline move did not finish", 10)
        offline_spot = (round(prop("StateX"), 2), round(prop("StateZ"), 2))
        check("offline_arrived", offline_spot != (round(prop("HomeX"), 2), round(prop("HomeZ"), 2)), f"spot={offline_spot}")

        # 2. Incoming welcome row (welcomes=1, lower v=0, quiet=1) places silently at (-4, 64), rot=1.2, points=15
        write_shared(["tg\t1\t0\t-4\t64\t1.2\t15\t1"])
        yield from frames(.15)
        root_loc = prop("TargetRoot").get_actor_location()
        check("welcome_silent_place",
              prop("SharedTargetLive") and prop("LastTargetWelcome") == 1 and prop("TVersion") == 0 and prop("TPoints") == 15
              and abs(prop("StateX") - (-4.0)) < 0.01 and abs(prop("StateZ") - 64.0) < 0.01 and abs(prop("StateRot") - 1.2) < 0.01
              and not prop("Pending") and prop("K") >= 0.999 and prop("Moves") == 1 and prop("QuietPlaces") == 1
              and abs(root_loc.x - (-400.0)) < 1.0 and abs(root_loc.y - 6400.0) < 1.0,
              f"live={prop('SharedTargetLive')} w={prop('LastTargetWelcome')} v={prop('TVersion')} pts={prop('TPoints')} "
              f"state=({prop('StateX')},{prop('StateZ')},{prop('StateRot'):.3f}) pending={prop('Pending')} K={prop('K'):.3f} "
              f"moves={prop('Moves')} quiet={prop('QuietPlaces')} root={xyz(root_loc)}")

        # 3. Connected AdvanceTarget writes exact `shared tg 40 0` to game-*.csv instead of moving locally
        before_tg = len(sent_tg())
        ctrl.call_method("AdvanceTarget", (40, u.Vector(0, 0, 0)))
        yield from frames(.15)
        tg_packets = sent_tg()
        last_tg = tg_packets[-1] if len(tg_packets) > before_tg else []
        check("connected_sends_tg_not_local",
              len(tg_packets) == before_tg + 1 and last_tg == ["shared", "tg", "40", "0"]
              and prop("TargetHitsSent") == 1 and prop("LastTargetSent") == "shared\ttg\t40\t0"
              and not prop("Pending") and prop("Moves") == 1 and prop("TVersion") == 0 and prop("TPoints") == 15
              and abs(prop("StateX") - (-4.0)) < 0.01 and abs(prop("StateZ") - 64.0) < 0.01,
              f"packets={tg_packets} sent={prop('TargetHitsSent')} last={prop('LastTargetSent')!r} pending={prop('Pending')} v={prop('TVersion')} pts={prop('TPoints')}")

        # 4. Same-version `tg` row updates points (15 -> 40) without moving
        write_shared(["tg\t1\t0\t-4\t64\t1.2\t40\t0"])
        yield from frames(.15)
        check("same_version_updates_points",
              prop("TVersion") == 0 and prop("TPoints") == 40 and not prop("Pending") and prop("Moves") == 1
              and abs(prop("StateX") - (-4.0)) < 0.01 and abs(prop("StateZ") - 64.0) < 0.01,
              f"v={prop('TVersion')} pts={prop('TPoints')} pending={prop('Pending')} moves={prop('Moves')}")

        # 5. Higher-version `tg` row (v=1) moves target to (2, 70), rot=-0.75, points=0 (animated)
        write_shared(["tg\t1\t1\t2\t70\t-0.75\t0\t0"])
        yield from frames(.15)
        check("higher_version_starts_move",
              prop("TVersion") == 1 and prop("TPoints") == 0 and prop("Pending") and prop("Moves") == 2,
              f"v={prop('TVersion')} pts={prop('TPoints')} pending={prop('Pending')} moves={prop('Moves')}")
        yield from wait_for(lambda: not prop("Pending") and prop("K") >= 0.999, "Shared target move did not finish", 10)
        root_loc2 = prop("TargetRoot").get_actor_location()
        check("higher_version_arrived",
              abs(prop("StateX") - 2.0) < 0.01 and abs(prop("StateZ") - 70.0) < 0.01 and abs(prop("StateRot") - (-0.75)) < 0.01
              and abs(root_loc2.x - 200.0) < 1.0 and abs(root_loc2.y - 7000.0) < 1.0,
              f"state=({prop('StateX')},{prop('StateZ')},{prop('StateRot'):.3f}) root={xyz(root_loc2)}")

        # Position camera in front of the moved target at (2, 70) for clear RHI verification screenshot
        centre, normal = prop("FaceCentre"), prop("FaceNormal")
        view_spot = centre + normal * 380
        down2 = trace(u.Vector(view_spot.x, view_spot.y, centre.z + 300), u.Vector(view_spot.x, view_spot.y, centre.z - 600), [pawn])
        floor_z = down2[4].z if down2 else prop("Ground")
        pawn.set_actor_location(u.Vector(view_spot.x, view_spot.y, floor_z + half + 3), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(.4)
        look_at(centre)
        yield from frames(2.5)
        yield from shot("shared-target-moved")

        # 6. Stale / lower non-welcome version (welcomes=1, v=0 < 1, quiet=0) is ignored
        write_shared(["tg\t1\t0\t-40\t64\t0.5\t25\t0"])
        yield from frames(.15)
        check("stale_version_ignored",
              prop("TVersion") == 1 and prop("TPoints") == 0 and not prop("Pending") and prop("Moves") == 2
              and abs(prop("StateX") - 2.0) < 0.01 and abs(prop("StateZ") - 70.0) < 0.01,
              f"v={prop('TVersion')} pts={prop('TPoints')} state=({prop('StateX')},{prop('StateZ')}) pending={prop('Pending')} moves={prop('Moves')}")

        # 7. Reconnect welcome (welcomes=2, v=0 < 1, quiet=1) resets and places silently at home
        home_x, home_z, home_rot = prop("HomeX"), prop("HomeZ"), prop("HomeRot")
        write_shared([f"tg\t2\t0\t{home_x}\t{home_z}\t{home_rot:.6f}\t0\t1"])
        yield from frames(.15)
        check("reconnect_welcome_silent_reset",
              prop("LastTargetWelcome") == 2 and prop("TVersion") == 0 and prop("TPoints") == 0
              and abs(prop("StateX") - home_x) < 0.01 and abs(prop("StateZ") - home_z) < 0.01
              and not prop("Pending") and prop("K") >= 0.999 and prop("Moves") == 2 and prop("QuietPlaces") == 2,
              f"w={prop('LastTargetWelcome')} v={prop('TVersion')} pts={prop('TPoints')} state=({prop('StateX')},{prop('StateZ')}) "
              f"pending={prop('Pending')} moves={prop('Moves')} quiet={prop('QuietPlaces')}")

        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
        if failures:
            raise RuntimeError("; ".join(failures))
        u.log("LUNDEN_NERF_SHARED_TARGET_OK " + json.dumps(result["checks"], ensure_ascii=False))
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, EDITOR)
