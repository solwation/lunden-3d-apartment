"""#2715: shared Nerf over the game's real bridge, on the ordinary map (the launcher side: NerfSharedTests, with the local Worker).

The other player (p-web) reaches the game the way the launcher writes it: the bridge's peers.csv, the figure row with its
weapon ("i" row "nerf") and the room's Shared rows; what the game sends is read from its game-*.csv packets.
1. E takes blaster 0: the game's frame carries the weapon (HeldState "nerf", the launcher sends it as `h`).
2. The other player stands armed in front of us: its figure holds the orange blaster (no lamp).
3. A click at its chest: the dart flies and the game sends ONE `shared a nerf ...` with `to` p-web (the dart's own path
   meets the body); a click past it sends a shot without `to`. Unarmed (its "i" row empty) it is no foe and nothing is sent.
4. The room's rows: its dart (`a`) is drawn from its muzzle and stops at a wall or after COMBAT.shotLife; our `hit` gives
   "Träff!" and the award points once; a `hurt` our flash, and the header's lives (9).
5. E hangs the blaster back: HeldState "".
Run:  copy tools\\unreal-engine\\tests\\test_nerf_shared.py unreal\\Lunden\\Content\\Python\\
      run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_nerf_shared
Writes Saved/NerfShared2715/result.json and pictures; logs LUNDEN_NERF_SHARED_OK.
"""
import json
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
RECEIVER = "/Game/Lunden/Network/BPC_LundenNetworkPeers.BPC_LundenNetworkPeers_C"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
OUT = PROJECT / "Saved/NerfShared2715"
BRIDGE = OUT / "bridge"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "shots": {}}
failures = []
u.AutomationScheduler.set_latent_command_timeout(400)


def check(name, ok, detail=""):
    result["checks"][name] = {"ok": bool(ok), "detail": detail}
    u.log(f"LUNDEN_NERF_SHARED {name}: {'ok' if ok else 'FAILED'} {detail}")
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


def escape(text):  # unreal/Launcher/PlayerBridge.cs PresencePacket.Row
    for plain, escaped in (("\\", "\\\\"), ("\n", "\\n"), ("\r", "\\r"), ("\t", "\\t"), ("'", "\\'"), ('"', '\\"')):
        text = text.replace(plain, escaped)
    return text.replace('"', '""')


def sent_shots():
    """The game's `shared a nerf ...` packets, as the launcher reads them (one per game-N.csv)."""
    shots = []
    for f in sorted(BRIDGE.glob("game-*.csv"), key=lambda p: p.stat().st_mtime):
        text = f.read_text(encoding="utf-8-sig", errors="replace").replace("\\t", "\t")
        at = text.find("shared\ta\tnerf\t")
        if at >= 0:
            shots.append(text[at:].split('"')[0].split("\\n")[0].split("\t"))
    return shots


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
        receiver = pawn.get_component_by_class(u.load_class(None, RECEIVER))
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

        def click(settle):
            asked = prop("Asks")
            yield from key("LeftMouseButton", settle)
            if prop("Asks") == asked:
                result["injectedClickRetries"] = result.get("injectedClickRetries", 0) + 1
                yield from key("LeftMouseButton", settle)

        def look_at(point):
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), point))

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

        def trace(a, b, ignore):
            hit = u.SystemLibrary.line_trace_single(game, a, b, u.TraceTypeQuery.ECC_VISIBILITY, True, ignore, u.DrawDebugTrace.NONE, True)
            if hit is None:
                return None
            data = hit.to_tuple() if not isinstance(hit, tuple) else (hit[-1].to_tuple() if hit[0] else None)
            return data if data and data[0] else None

        room = {"rows": [], "lives": 10, "peer": None, "i": "nerf"}
        local = network.call_method("LocalFrame").split("\n")

        def write():
            lines = packet()
            if room["peer"] is not None:
                lines.append(f"b\tp-web\t{chr(0x2764)} 10\t0 p" if room["i"] == "nerf" else "b\tp-web\t\t0 p")
            shared = "\n".join([f"1\tself\t{room['lives']}\t10\t1\t", *room["rows"]])
            text = "Key,SourceString\n" + "".join(f'"{k}","{escape(v)}"\n' for k, v in (("Packet", "\n".join(lines)), ("Shared", shared)))
            temp = BRIDGE / "peers.tmp"
            temp.write_text(text, encoding="utf-8-sig")
            temp.replace(BRIDGE / "peers.csv")
            network.call_method("ReadPeers")

        def feed(seconds):
            end = now() + seconds
            while now() < end:
                write()
                receiver.call_method("ApplyPeers", ("\n".join(packet()),))
                yield from frames(.2)

        def packet():
            lines = ["1\tself"]
            if room["peer"] is not None:
                feet, yaw = room["peer"]
                f = list(local[:11])
                f[3:6] = [f"{v:.2f}" for v in (feet.x, feet.y, feet.z)]
                f[6], f[7] = f"{yaw:.2f}", "0.00"
                lines.append("\t".join(["p-web", "Webb", *f[2:9], "0", *f[9:11]]))
                lines.append(f"i\tp-web\t{room['i']}")
            return lines

        write()
        yield from feed(1.0)

        # 1. E takes blaster 0 from the pegboard
        blaster = prop("Blasters")[0]
        home = blaster.get_actor_location()
        half = pawn.capsule_component.get_scaled_capsule_half_height()

        def stand(feet_at, target):
            pawn.set_actor_location(feet_at + u.Vector(0, 0, half + 3), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from frames(.4)
            look_at(target)
            yield from frames(.3)

        down = trace(u.Vector(home.x + 90, home.y, home.z + 50), u.Vector(home.x + 90, home.y, home.z - 550), [pawn])
        peg_feet = u.Vector(home.x + 90, home.y, down[4].z)
        yield from stand(peg_feet, home)
        yield from key("E")
        for _ in range(2):  # (an injected key is now and then not seen, as test_nerf.py's clicks; noted)
            if hand.get_editor_property("Held") >= 0:
                break
            result["injectedKeyRetries"] = result.get("injectedKeyRetries", 0) + 1
            yield from key("E")
        index = list(hand.get_editor_property("ItemTags")).index("furn_nerf_blaster_0")
        result["take"] = {"home": xyz(home), "pawn": xyz(pawn.get_actor_location()), "camera": xyz(pc.player_camera_manager.get_camera_location())}
        check("e_takes_blaster", hand.get_editor_property("Held") == index, f"held {hand.get_editor_property('Held')}")
        held_state = network.call_method("HeldState")
        check("frame_carries_weapon", held_state == "nerf", f"HeldState {held_state!r}")

        # 2. the other player armed, in front of us along the longest free line from the room's middle
        centre, normal = prop("FaceCentre"), prop("FaceNormal")
        mid = centre + normal * 250
        down = trace(u.Vector(mid.x, mid.y, centre.z + 100), u.Vector(mid.x, mid.y, centre.z - 500), [pawn])
        floor_z = down[4].z if down else centre.z - 150
        pawn.set_actor_location(u.Vector(mid.x, mid.y, floor_z + half + 3), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(.4)
        eye = pc.player_camera_manager.get_camera_location()
        best = None
        for step in range(12):
            d = u.MathLibrary.get_forward_vector(u.Rotator(roll=0, pitch=0, yaw=step * 30.0))
            chest = eye - u.Vector(0, 0, 40)
            hit = trace(chest, chest + d * 600, [pawn])
            free = (hit[4] - chest).length() if hit else 600.0
            if best is None or free > best[0]:
                best = (free, step * 30.0, d)
        far = min(320.0, best[0] - 70)
        spot = eye + best[2] * far
        feet = u.Vector(spot.x, spot.y, floor_z)
        room["peer"] = (feet, best[1] + 180)
        result["peer"] = {"feet": xyz(feet), "freeCm": round(best[0], 1), "distanceCm": round(far, 1)}
        # (for the web's side, tools/unreal-engine/tests/nerf-shared-web.cjs: where each player stands)
        result["spot"] = {"unrealEye": xyz(eye), "unrealFeet": xyz(pawn.get_actor_location() - u.Vector(0, 0, half)), "webFeet": xyz(feet)}
        yield from feed(1.0)
        figure = (yield from wait_for(lambda: [a for a in u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, PEER))
                                               if a.get_editor_property("PeerId") == "p-web"], "No figure for p-web"))[0]
        parts = {c.get_name(): c for c in figure.get_components_by_class(u.SceneComponent)}
        seen = {n: parts[n].is_visible() for n in ("Blaster", "BlasterBody", "BlasterMuzzle", "Torch")}
        check("peer_holds_blaster", seen["Blaster"] and seen["BlasterBody"] and seen["BlasterMuzzle"] and not seen["Torch"], seen)
        check("one_foe", ctrl.call_method("Foes") == 1, f"Foes {ctrl.call_method('Foes')}")
        look_at(feet + u.Vector(0, 0, 110))
        room["peer"] = (feet, best[1] + 180 - 40)  # (turned a little for the picture: a blaster aimed at the camera is end-on)
        yield from feed(2.5)  # (the lawn's lighting and streaming settle after the jump from the bedroom)
        yield from shot("unreal-sees-web-armed")
        room["peer"] = (feet, best[1] + 180)

        # 3. our shot at its chest: one message with `to`
        before = len(sent_shots())
        look_at(feet + u.Vector(0, 0, 120))
        yield from feed(.3)
        yield from click(.1)
        yield from feed(.5)
        shots = sent_shots()
        last = shots[-1] if len(shots) > before else []
        check("hit_shot_sent_once", len(shots) == before + 1 and len(last) == 11 and last[10] == "p-web" and prop("LastSentTo") == "p-web",
              f"{len(shots) - before} new, last {last}, steps {prop('PredictSteps')}")
        result["sentHit"] = last
        yield from shot("unreal-fires-at-web")
        # a shot past it (90 degrees aside): sent, without `to`
        yield from feed(.4)
        look_at(eye + u.MathLibrary.get_forward_vector(u.Rotator(roll=0, pitch=0, yaw=best[1] + 90)) * 300)
        yield from feed(.2)
        yield from click(.1)
        yield from feed(.4)
        shots = sent_shots()
        check("miss_sent_without_to", len(shots) == before + 2 and shots[-1][10] == "", f"{shots[-1] if shots else None}")
        # unarmed: no foe, nothing sent
        room["i"] = ""
        yield from feed(.6)
        look_at(feet + u.Vector(0, 0, 120))
        yield from feed(.2)
        yield from click(.1)
        yield from feed(.4)
        check("unarmed_no_shot", len(sent_shots()) == before + 2 and ctrl.call_method("Foes") == 0, f"{len(sent_shots()) - before} sent")
        room["i"] = "nerf"
        yield from feed(.6)

        # 4. the room's rows: its dart (from its muzzle, at the target across our view), our hit, its hit on us
        toward = (eye - feet) * u.Vector(1, 1, 0)
        muzzle = feet + u.Vector(0, 0, 140) + toward.normal() * 40  # (the blaster's muzzle, ahead of its body)
        aim = (centre - muzzle).normal()
        remote, target_hits = prop("RemoteShots"), prop("TargetHits")
        look_at((muzzle + centre) * 0.5)
        room["rows"].append("1\ta\tp-web\t" + "\t".join(f"{v:.2f}" for v in (muzzle.x, muzzle.y, muzzle.z)) + "\t"
                            + "\t".join(f"{v:.3f}" for v in (aim.x, aim.y, aim.z)) + "\t30")
        write()
        yield from frames(.05)
        flying = [i for i, r in enumerate(prop("DRemote")) if r and prop("DFlying")[i]]
        result["remoteSlots"] = [{"i": i, "at": xyz(prop("DPos")[i]), "flying": prop("DFlying")[i]} for i, r in enumerate(prop("DRemote")) if r]
        # drawn: one pool dart is the other player's and shows, in flight or already stopped by what it met (at 30 m/s a
        # 0.05 s wait is 1.5 m; the lawn's fence can be nearer)
        mine = [i for i, r in enumerate(prop("DRemote")) if r]
        shown = [i for i in mine if not prop("Darts")[i].get_editor_property("hidden")]
        check("remote_dart_drawn", prop("RemoteShots") == remote + 1 and len(mine) == 1 and shown == mine,
              f"remote {prop('RemoteShots') - remote}, slots {result['remoteSlots']}, shown {shown}")
        result["remoteDart"] = {"from": xyz(muzzle), "at": xyz(prop("DPos")[flying[0]]) if flying else None}
        yield from shot("unreal-sees-web-dart")
        yield from frames(.6)
        stopped = [i for i, r in enumerate(prop("DRemote")) if r]
        check("remote_dart_stops", stopped and not prop("DFlying")[stopped[0]], f"{[xyz(prop('DPos')[i]) for i in stopped]}")
        check("remote_dart_scores_nothing", prop("TargetHits") == target_hits, f"target hits {prop('TargetHits') - target_hits}")
        look_at(feet + u.Vector(0, 0, 110))
        room["rows"].append("2\thit\tp-web\t9\t0\t5\t0")
        write()
        yield from frames(.1)
        check("hit_badge_and_points", prop("HitsConfirmed") == 1 and prop("PvpPoints") == 5 and prop("BadgeText") == "Träff!",
              f"hits {prop('HitsConfirmed')}, points {prop('PvpPoints')}, badge {prop('BadgeText')!r}")
        yield from shot("unreal-hit-receipt")
        write()
        yield from frames(.3)
        check("hit_once", prop("HitsConfirmed") == 1, f"hits {prop('HitsConfirmed')}")
        room["rows"].append("3\thurt\t0\t9\t0")
        room["lives"] = 9
        write()
        yield from frames(.1)
        hurts = prop("HurtsTaken")
        yield from shot("unreal-hurt-flash")
        yield from feed(.8)  # (BPC_LundenSharedRoom reads its rows on its 0.2 s timer)
        shared_room = pawn.get_component_by_class(u.load_class(None, "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom.BPC_LundenSharedRoom_C"))
        lives = shared_room.get_editor_property("RoomLives")
        check("hurt_flash_and_life", hurts == 1 and lives == 9, f"hurts {hurts}, room lives {lives}, pawn lives {pawn.get_editor_property('Lives')}")
        yield from frames(P["combat"]["shotLife"])
        check("remote_dart_expires", not any(prop("DRemote")), f"{list(prop('DRemote'))}")

        # 5. E on the pegboard spot hangs it back: no weapon
        yield from stand(peg_feet, home)
        yield from key("E")
        if hand.get_editor_property("Held") != -1:
            result["injectedKeyRetries"] = result.get("injectedKeyRetries", 0) + 1
            yield from key("E")
        held_state = network.call_method("HeldState")
        check("hung_back_no_weapon", hand.get_editor_property("Held") == -1 and held_state == "", f"held {hand.get_editor_property('Held')}, {held_state!r}")
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
        if failures:
            raise RuntimeError("; ".join(failures))
        u.log("LUNDEN_NERF_SHARED_OK " + json.dumps(result["checks"], ensure_ascii=False))
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, EDITOR)
