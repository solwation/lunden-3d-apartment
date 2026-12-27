"""#3079: the other weapons in shared fights over the game's real bridge, on the ordinary map (the launcher side:
WeaponsSharedTests, with the local Worker; the web side: weapons-shared-web.cjs).

The other player (p-web) reaches the game the way the launcher writes it: the bridge's peers.csv, the figure row with its
weapon (its "i" row) and the room's Shared rows; what the game sends is read from its game-*.csv packets.
1. E takes wand 0: the game's frame carries the weapon (HeldState "wand"), the figure armed with a wand holds one (Foes 1).
2. A click waves it at the figure's chest: ONE `shared a wand ...` with `to` p-web (the view's ray meets the body); looking
   away, a wave without `to`.
3. The saber's, the rifle's and the basketball's own counters (a swing, a shot along LastDir, a throw: not a free throw) and
   the bow's loose each send their weapon's shot with `to` (the saber from closer, within its reach); each figure prop shows.
4. The room's rows with the weapon: the wand's streak and sparkles, the rifle's streak, the bow's arrow (ARemote: no score),
   the ball, the saber's cut (SwingProp); a `hit` with the weapon gives "Träff!" and its points without sfx.playerHit; a hurt.
5. E hangs the wand back: HeldState "".
6. #3233: the Spider-Man suit on with empty hands is the weapon "web" (HeldState); a figure armed with it is a foe; a strand
   (the suit's Shots, fed to BPC_LundenHand.SuitShots) sends ONE `shared a web ...` with `to`; the room's web shot is a
   white streak with the web's life (0.6 s, longer than the wand's).
Run:  copy tools\\unreal-engine\\tests\\test_weapons_shared.py unreal\\Lunden\\Content\\Python\\
      run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_weapons_shared
Writes Saved/WeaponsShared3079/result.json and pictures; logs LUNDEN_WEAPONS_SHARED_OK.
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
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
RECEIVER = "/Game/Lunden/Network/BPC_LundenNetworkPeers.BPC_LundenNetworkPeers_C"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
SABER = "/Game/Lunden/Saber/BP_LundenSaber.BP_LundenSaber_C"
RIFLE = "/Game/Lunden/Rifle/BP_LundenRifle.BP_LundenRifle_C"
BASKET = "/Game/Lunden/Basketball/BP_LundenBasketball.BP_LundenBasketball_C"
OUT = PROJECT / "Saved/WeaponsShared3079"
BRIDGE = OUT / "bridge"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "shots": {}, "sent": {}}
failures = []
u.AutomationScheduler.set_latent_command_timeout(500)


def check(name, ok, detail=""):
    result["checks"][name] = {"ok": bool(ok), "detail": detail}
    u.log(f"LUNDEN_WEAPONS_SHARED {name}: {'ok' if ok else 'FAILED'} {detail}")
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
    """The game's `shared a <weapon> ...` packets, as the launcher reads them (one per game-N.csv)."""
    shots = []
    for f in sorted(BRIDGE.glob("game-*.csv"), key=lambda p: p.stat().st_mtime):
        text = f.read_text(encoding="utf-8-sig", errors="replace").replace("\\t", "\t")
        at = text.find("shared\ta\t")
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
                                             if len(c.get_editor_property("Wands")) == 3], "No Nerf controller with its wands"))[0]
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

        room = {"rows": [], "lives": 10, "peer": None, "i": "wand"}
        local = network.call_method("LocalFrame").split("\n")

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

        def write():
            lines = packet()
            if room["peer"] is not None:
                lines.append(f"b\tp-web\t{chr(0x2764)} 10\t0 p" if room["i"] else "b\tp-web\t\t0 p")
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

        write()
        yield from feed(1.0)
        half = pawn.capsule_component.get_scaled_capsule_half_height()

        def stand(feet_at, target):
            pawn.set_actor_location(feet_at + u.Vector(0, 0, half + 3), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from frames(.4)
            look_at(target)
            yield from frames(.3)

        # 1. E takes wand 0
        wand = prop("Wands")[0]
        at = wand.get_actor_location() + u.Vector(0, 0, 20)
        down = trace(u.Vector(at.x - 90, at.y, at.z + 30), u.Vector(at.x - 90, at.y, at.z - 500), [pawn])
        wand_feet = u.Vector(at.x - 90, at.y, down[4].z)
        yield from stand(wand_feet, at)
        index = list(hand.get_editor_property("ItemTags")).index("furn_wand_0")
        for _ in range(3):
            yield from key("E")
            if hand.get_editor_property("Held") == index:
                break
            result["injectedKeyRetries"] = result.get("injectedKeyRetries", 0) + 1
        check("e_takes_wand", hand.get_editor_property("Held") == index, f"held {hand.get_editor_property('Held')}")
        held_state = network.call_method("HeldState")
        check("frame_carries_wand", held_state == "wand", f"HeldState {held_state!r}")

        # the other player on the lawn by the Nerf target, armed with a wand, in front of us along the longest free line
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
        feet = u.Vector((eye + best[2] * far).x, (eye + best[2] * far).y, floor_z)
        near = u.Vector((eye + best[2] * 170).x, (eye + best[2] * 170).y, floor_z)  # (within the saber's reach)
        room["peer"] = (feet, best[1] + 180)
        result["spot"] = {"unrealEye": xyz(eye), "unrealFeet": xyz(pawn.get_actor_location() - u.Vector(0, 0, half)), "webFeet": xyz(feet),
                          "webNear": xyz(near), "yaw": best[1]}
        yield from feed(1.0)
        figure = (yield from wait_for(lambda: [a for a in u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, PEER))
                                               if a.get_editor_property("PeerId") == "p-web"], "No figure for p-web"))[0]
        parts = {c.get_name(): c for c in figure.get_components_by_class(u.SceneComponent)}

        def shown(group):
            return {n: parts[n].is_visible() for n in ("Blaster", "Wand", "Saber", "Bow", "Rifle", "Ball") if n in parts} | {"group": group}

        seen = shown("Wand")
        check("peer_holds_wand", seen.get("Wand") and not seen.get("Blaster") and not seen.get("Saber"), seen)
        check("one_foe", ctrl.call_method("Foes") == 1, f"Foes {ctrl.call_method('Foes')}")
        look_at(feet + u.Vector(0, 0, 110))
        room["peer"] = (feet, best[1] + 180 - 40)
        yield from feed(2.5)
        yield from shot("unreal-sees-web-wand")
        room["peer"] = (feet, best[1] + 180)

        # 2. a wave at its chest: one `shared a wand` with `to`; looking away: without `to`
        before = len(sent_shots())
        look_at(feet + u.Vector(0, 0, 120))
        yield from feed(.3)
        yield from key("LeftMouseButton", .1)
        yield from feed(.5)
        shots = sent_shots()
        last = shots[-1] if len(shots) > before else []
        check("wand_hit_sent_once", len(shots) == before + 1 and len(last) == 11 and last[2] == "wand" and last[10] == "p-web",
              f"{len(shots) - before} new, last {last}")
        result["sent"]["wand"] = last
        yield from shot("unreal-wand-at-web")
        yield from feed(float(prop("WandCooldown")) + .1)
        look_at(eye + u.MathLibrary.get_forward_vector(u.Rotator(roll=0, pitch=0, yaw=best[1] + 90)) * 300)
        yield from feed(.2)
        yield from key("LeftMouseButton", .1)
        yield from feed(.4)
        shots = sent_shots()
        check("wand_miss_without_to", len(shots) == before + 2 and shots[-1][10] == "", f"{shots[-1] if shots else None}")

        # 3. the saber (closer), the rifle, the ball and the bow through their own counters / loose
        def counted(weapon, fire, where):
            room["i"] = weapon
            room["peer"] = (where, best[1] + 180)
            yield from feed(.8)
            look_at(where + u.Vector(0, 0, 120))
            yield from feed(.3)
            n = len(sent_shots())
            fire()
            yield from feed(.6)
            s = sent_shots()
            got = s[-1] if len(s) > n else []
            check(f"{weapon}_hit_sent_once", len(s) == n + 1 and len(got) == 11 and got[2] == weapon and got[10] == "p-web",
                  f"{len(s) - n} new, last {got}")
            result["sent"][weapon] = got
            vis = shown(weapon.capitalize())
            check(f"peer_holds_{weapon}", vis.get(weapon.capitalize()) and not vis.get("Wand"), vis)

        saber = u.GameplayStatics.get_actor_of_class(game, u.load_class(None, SABER))
        rifle = u.GameplayStatics.get_actor_of_class(game, u.load_class(None, RIFLE))
        basket = u.GameplayStatics.get_actor_of_class(game, u.load_class(None, BASKET))

        def swing():
            saber.set_editor_property("Swings", saber.get_editor_property("Swings") + 1)

        def fire_rifle():
            cam = pc.player_camera_manager
            rifle.set_editor_property("LastDir", u.MathLibrary.get_forward_vector(cam.get_camera_rotation()))
            rifle.set_editor_property("Shots", rifle.get_editor_property("Shots") + 1)

        def throw():  # (Basketball.onUse as BP_LundenBasketball.ShootHeld sets it: from the hand spot, at 8 m/s along the view)
            cam = pc.player_camera_manager
            d = u.MathLibrary.get_forward_vector(cam.get_camera_rotation())
            basket.set_editor_properties({"C": cam.get_camera_location() + d * 40 - u.Vector(0, 0, 20), "V": d * 800, "ShotFree": False,
                                          "LastShot": u.GameplayStatics.get_time_seconds(game)})

        def loose():
            ctrl.call_method("BowLoose", (1.0,))

        yield from counted("saber", swing, near)
        yield from shot("unreal-sees-web-saber")
        yield from counted("rifle", fire_rifle, feet)
        yield from shot("unreal-sees-web-rifle")
        yield from counted("ball", throw, feet)
        yield from counted("bow", loose, feet)
        yield from shot("unreal-sees-web-bow")
        # a free throw is no shot
        n = len(sent_shots())
        basket.set_editor_properties({"ShotFree": True, "LastShot": u.GameplayStatics.get_time_seconds(game)})
        yield from feed(.5)
        check("free_throw_not_shared", len(sent_shots()) == n, f"{len(sent_shots()) - n} sent")

        # 4. the room's rows with the weapon: its shots drawn, our hit, our hurt
        toward = (eye - feet) * u.Vector(1, 1, 0)
        muzzle = feet + u.Vector(0, 0, 140) + toward.normal() * 40
        aside = (centre - muzzle).normal()
        seq = [10]

        def row(text):
            seq[0] += 1
            room["rows"].append(f"{seq[0]}\t{text}")
            write()

        def remote(weapon, speed, aim):
            v = "\t".join(f"{x:.2f}" for x in (muzzle.x, muzzle.y, muzzle.z)) + "\t" + "\t".join(f"{x:.3f}" for x in (aim.x, aim.y, aim.z))
            row(f"a\tp-web\t{v}\t{speed}\t{weapon}")

        room["peer"] = (feet, best[1] + 180)
        look_at((muzzle + centre) * 0.5)
        for weapon, speed in (("wand", 0), ("rifle", 0)):
            room["i"] = weapon
            yield from feed(.6)
            look_at((muzzle + centre) * 0.5)
            n = prop("RemoteWeapons")
            remote(weapon, speed, aside)
            yield from frames(.05)
            lives = list(prop("StreakLife"))
            lit = [i for i, a in enumerate(prop("Streaks")) if not a.get_editor_property("hidden")]
            check(f"remote_{weapon}_streak", prop("RemoteWeapons") == n + 1 and prop("LastRemoteWeapon") == weapon and len(lit) >= 1,
                  f"remote {prop('RemoteWeapons') - n}, lit {lit}, lives {[round(x, 2) for x in lives if x > 0]}, end {xyz(prop('LastStreakEnd'))}")
            if weapon == "wand":
                yield from shot("unreal-sees-web-wand-streak")
        room["i"] = "bow"
        yield from feed(.6)
        look_at((muzzle + centre) * 0.5)
        target_hits = prop("ArrowTargetHits")
        remote("bow", 30, aside)
        yield from frames(.05)
        remote_arrows = [i for i, r in enumerate(prop("ARemote")) if r]
        check("remote_bow_arrow", len(remote_arrows) == 1 and not prop("Arrows")[remote_arrows[0]].get_editor_property("hidden"),
              f"remote arrows {remote_arrows}")
        yield from shot("unreal-sees-web-arrow")
        yield from frames(1.0)
        check("remote_arrow_scores_nothing", prop("ArrowTargetHits") == target_hits, f"{prop('ArrowTargetHits') - target_hits}")
        room["i"] = "ball"
        yield from feed(.6)
        look_at((muzzle + centre) * 0.5)
        remote("ball", 8, (aside + u.Vector(0, 0, 0.4)).normal())
        yield from frames(.15)
        balls = [i for i, b in enumerate(prop("RemoteBalls")) if not b.get_editor_property("hidden")]
        check("remote_ball_flies", len(balls) == 1 and prop("RBFlying")[balls[0]], f"balls {balls}, at {[xyz(prop('RBPos')[i]) for i in balls]}")
        yield from shot("unreal-sees-web-ball")
        room["i"] = "saber"
        room["peer"] = (near, best[1] + 180)
        yield from feed(.6)
        look_at(near + u.Vector(0, 0, 110))
        swings = prop("RemoteSwings")
        remote("saber", 0, (eye - muzzle).normal())
        yield from frames(.12)
        check("remote_saber_cut", prop("RemoteSwings") == swings + 1 and figure.get_editor_property("SwingT") > 0,
              f"swings {prop('RemoteSwings') - swings}, SwingT {figure.get_editor_property('SwingT')}")
        yield from shot("unreal-sees-web-saber-cut")
        hits, sounds = prop("HitsConfirmed"), prop("PvpPoints")
        row("hit\tp-web\t9\t0\t5\t0\twand")
        yield from frames(.1)
        check("hit_with_weapon", prop("HitsConfirmed") == hits + 1 and prop("PvpPoints") == sounds + 5 and prop("BadgeText") == "Träff!",
              f"hits {prop('HitsConfirmed') - hits}, points {prop('PvpPoints') - sounds}, badge {prop('BadgeText')!r}")
        yield from shot("unreal-hit-receipt-wand")
        hurts = prop("HurtsTaken")
        row("hurt\t0\t9\t0")
        room["lives"] = 9
        write()
        yield from frames(.1)
        check("hurt_by_weapon", prop("HurtsTaken") == hurts + 1, f"hurts {prop('HurtsTaken') - hurts}")
        yield from frames(4.5)
        check("remote_shots_go", not any(not b.get_editor_property("hidden") for b in prop("RemoteBalls"))
              and not any(not a.get_editor_property("hidden") for a in prop("Streaks")), "balls and streaks hidden after COMBAT.shotLife")

        # 5. E hangs the wand back
        room["i"] = ""
        yield from stand(wand_feet, at)
        for _ in range(3):
            yield from key("E")
            if hand.get_editor_property("Held") == -1:
                break
            result["injectedKeyRetries"] = result.get("injectedKeyRetries", 0) + 1
        held_state = network.call_method("HeldState")
        check("hung_back_no_weapon", hand.get_editor_property("Held") == -1 and held_state == "", f"held {hand.get_editor_property('Held')}, {held_state!r}")

        # 6. #3233: the suit's web
        suit = (yield from wait_for(lambda: u.GameplayStatics.get_all_actors_with_tag(game, "spidersuit:controller"), "No suit"))[0]
        suit.call_method("Wear")
        yield from frames(.3)
        held_state = network.call_method("HeldState")
        check("suit_hands_are_web", held_state == "web", f"HeldState {held_state!r}")
        room["i"] = "web"
        room["peer"] = (feet, best[1] + 180)
        yield from stand(u.Vector(eye.x, eye.y, floor_z), feet + u.Vector(0, 0, 120))
        yield from feed(1.0)
        check("web_foe", ctrl.call_method("Foes") == 1, f"Foes {ctrl.call_method('Foes')}")
        look_at(feet + u.Vector(0, 0, 120))
        yield from feed(.3)
        n = len(sent_shots())
        suit.set_editor_property("Shots", suit.get_editor_property("Shots") + 1)
        yield from feed(.6)
        s = sent_shots()
        got = s[-1] if len(s) > n else []
        check("web_hit_sent_once", len(s) == n + 1 and len(got) == 11 and got[2] == "web" and got[10] == "p-web", f"{len(s) - n} new, last {got}")
        result["sent"]["web"] = got
        look_at((muzzle + centre) * 0.5)
        yield from feed(.3)
        n = prop("RemoteWeapons")
        remote("web", 0, aside)
        yield from frames(.05)
        lives = [x for x in prop("StreakLife") if x > 0]
        check("remote_web_streak", prop("RemoteWeapons") == n + 1 and prop("LastRemoteWeapon") == "web" and lives and max(lives) > 0.45,
              f"remote {prop('RemoteWeapons') - n}, lives {[round(x, 2) for x in lives]}, end {xyz(prop('LastStreakEnd'))}")
        yield from shot("unreal-sees-web-web-streak")
        suit.call_method("LayDown", (pawn.get_nav_agent_location() + u.Vector(50, 0, 0), 0.0))
        yield from frames(.3)
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
        if failures:
            raise RuntimeError("; ".join(failures))
        u.log("LUNDEN_WEAPONS_SHARED_OK " + json.dumps(result["checks"], ensure_ascii=False))
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, EDITOR)
