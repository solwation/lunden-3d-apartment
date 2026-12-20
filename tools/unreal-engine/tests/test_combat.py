"""#3077: the fight's hearts in the HUD and the PvP points in the statistics (BPC_LundenCombat, build_combat.py), over the
game's real bridge on the ordinary map, as test_nerf_shared.py drives it.

1. Offline, a 4.5 m fall onto the target's lawn costs half the lives: the hearts show "❤ 5/10", a life comes back every
   HealSeconds (the test sets 1 s for the web's real minute) and at full lives the hearts go.
2. In the room (the bridge's header), E takes blaster 0: armed, but no one else armed: no hearts.
3. The other player stands armed in front of us: a fight is on, "❤ 10/10" (a "shot showui" picture); unarmed it is no foe.
4. The room's `hit` with award 7: pvpHits + 1 and pvpRangePoints + 2 in the statistics slot, and Statistik's row
   "Träffar på spelare"; a `hurt` with lives 9: penalties.pvpHurt + 1 and "❤ 9/10"; online nothing heals.
5. E hangs the blaster back: the hearts stay while a life is missing (a picture).
Run:  copy tools\\unreal-engine\\tests\\test_combat.py unreal\\Lunden\\Content\\Python\\
      run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_combat
Writes Saved/Combat3077/result.json and pictures; logs LUNDEN_COMBAT_TEST_OK.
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
C = json.loads((TOOLS / "combat-contract.json").read_text(encoding="utf-8"))
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
RECEIVER = "/Game/Lunden/Network/BPC_LundenNetworkPeers.BPC_LundenNetworkPeers_C"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
COMBAT = "/Game/Lunden/Combat/BPC_LundenCombat.BPC_LundenCombat_C"
STATS = "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
OUT = PROJECT / "Saved/Combat3077"
BRIDGE = OUT / "bridge"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
HEART = C["heart"]
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "shots": {}}
failures = []
u.AutomationScheduler.set_latent_command_timeout(400)


def check(name, ok, detail=""):
    result["checks"][name] = {"ok": bool(ok), "detail": detail}
    u.log(f"LUNDEN_COMBAT_TEST {name}: {'ok' if ok else 'FAILED'} {detail}")
    if not ok:
        failures.append(f"{name}: {detail}")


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
        def part(path, owner=None):
            """A component now: an editor recompile while PIE runs (seen on this map after the first seconds) reinstances
            the pawn's components, so a reference kept from the start goes stale."""
            return (owner or pawn).get_component_by_class(u.load_class(None, path))

        combat = pawn.get_component_by_class(u.load_class(None, COMBAT))
        stats = pc.get_component_by_class(u.load_class(None, STATS))
        check("component_on_pawn", combat is not None and stats is not None, f"combat {combat}, stats {stats}")
        if combat is None or stats is None:
            raise RuntimeError("; ".join(failures))
        ctrl = (yield from wait_for(lambda: [c for c in u.GameplayStatics.get_all_actors_with_tag(game, "nerf:controller")
                                             if len(c.get_editor_property("Blasters")) == 3], "No Nerf controller with its blasters"))[0]
        yield from wait_for(lambda: part(HAND).get_editor_property("HomeReady"), "The hand's homes")

        def nerf():
            return [a for a in u.GameplayStatics.get_all_actors_with_tag(game, "nerf:controller")
                    if len(a.get_editor_property("Blasters")) == 3][0]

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

        def comp():
            """The pawn's component now: an editor recompile while PIE runs (seen in this map) reinstances it."""
            return pawn.get_component_by_class(u.load_class(None, COMBAT))

        def c(name):
            return comp().get_editor_property(name)

        def hearts():
            return {"shown": c("HeartsShown"), "text": c("HeartsText"), "active": c("Active"), "armed": c("WeHold"),
                    "foes": c("FoeCount"), "lives": pawn.get_editor_property("Lives"), "max": pawn.get_editor_property("MaxLives"),
                    "widget": str(c("Hearts").get_visibility()) if c("Hearts") else None, "healed": c("Healed"),
                    "healAt": round(c("HealAt"), 2)}

        def counters():
            saved_stats = part(STATS, pc).call_method("LoadStats")
            return {str(k): int(v) for k, v in saved_stats.get_editor_property("Counters").items()}

        def look_at(point):
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), point))

        def shot(name):
            if not RHI:
                return
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            for _ in range(10):
                yield
            u.SystemLibrary.execute_console_command(game, f'shot showui filename="{path.as_posix()}" -nosuffix', pc)
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 32, f"capturing {name}", 30)
            cam = pc.player_camera_manager
            result["shots"][name] = {"size": list(viewport_capture.verify(path, None)), "hearts": hearts(),
                                     "camera": [round(v, 1) for v in (cam.get_camera_location().x, cam.get_camera_location().y,
                                                                      cam.get_camera_location().z)]}

        def trace(a, b, ignore):
            hit = u.SystemLibrary.line_trace_single(game, a, b, u.TraceTypeQuery.ECC_VISIBILITY, True, ignore, u.DrawDebugTrace.NONE, True)
            if hit is None:
                return None
            data = hit.to_tuple() if not isinstance(hit, tuple) else (hit[-1].to_tuple() if hit[0] else None)
            return data if data and data[0] else None

        # 1. offline: a fall of 4.5 m onto the Nerf target's lawn costs ceil(max / 2) lives (#2284's rule)
        yield from frames(.5)
        top = pawn.get_editor_property("MaxLives")
        check("full_offline_no_hearts", not c("HeartsShown") and top == C["lives"], hearts())
        comp().set_editor_property("HealSeconds", 1.0, u.PropertyAccessChangeNotifyMode.NEVER)  # (a notified edit reruns the pawn's construction and replaces its components)
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        centre, normal = nerf().get_editor_property("FaceCentre"), nerf().get_editor_property("FaceNormal")
        mid = centre + normal * 250
        down = trace(u.Vector(mid.x, mid.y, centre.z + 100), u.Vector(mid.x, mid.y, centre.z - 500), [pawn])
        floor_z = down[4].z if down else centre.z - 150
        pawn.set_actor_location(u.Vector(mid.x, mid.y, floor_z + half + 450), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from wait_for(lambda: pawn.get_editor_property("Lives") < top, "The fall cost no life", 20)
        hurt = pawn.get_editor_property("Lives")
        result["fallLives"] = hurt
        yield from frames(.1)
        check("missing_life_shows_hearts", c("HeartsShown") and c("HeartsText") == f"{HEART} {hurt}/{top}", hearts())
        look_at(centre)
        yield from shot("unreal-hearts-offline")
        healed = c("Healed")
        yield from wait_for(lambda: pawn.get_editor_property("Lives") == hurt + 1, "No life back offline", 20)
        yield from wait_for(lambda: pawn.get_editor_property("Lives") == top, "Not back to full offline", 40)
        yield from frames(.2)
        check("offline_heals_to_full", c("Healed") == healed + top - hurt and not c("HeartsShown"), hearts())

        # 2. the room takes us in; E takes blaster 0
        part(NETWORK).call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))
        room = {"rows": [], "lives": top, "peer": None, "i": "nerf"}
        yield from frames(.3)
        local = yield from wait_for(lambda: (lambda f: f if len(f) >= 11 else None)(part(NETWORK).call_method("LocalFrame").split("\n")),
                                    "No local frame", 20)
        result["localFrame"] = local[:11]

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
                lines.append(f"b\tp-web\t{HEART} 10\t0 p" if room["i"] == "nerf" else "b\tp-web\t\t0 p")
            shared = "\n".join([f"1\tself\t{room['lives']}\t{top}\t1\t", *room["rows"]])
            text = "Key,SourceString\n" + "".join(f'"{k}","{escape(v)}"\n' for k, v in (("Packet", "\n".join(lines)), ("Shared", shared)))
            temp = BRIDGE / "peers.tmp"
            temp.write_text(text, encoding="utf-8-sig")
            temp.replace(BRIDGE / "peers.csv")
            part(NETWORK).call_method("ReadPeers")

        def feed(seconds):
            end = now() + seconds
            while now() < end:
                write()
                part(RECEIVER).call_method("ApplyPeers", ("\n".join(packet()),))
                yield from frames(.2)

        write()
        yield from feed(1.0)
        blaster = nerf().get_editor_property("Blasters")[0]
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
        for _ in range(3):
            if part(HAND).get_editor_property("Held") >= 0:
                break
            yield from key("E")
        yield from feed(.4)
        check("armed_alone_no_hearts", c("WeHold") and c("FoeCount") == 0 and not c("Active") and not c("HeartsShown"), hearts())

        # 3. the other player armed in front of us (the Nerf target's lawn, along the longest free line)
        centre, normal = nerf().get_editor_property("FaceCentre"), nerf().get_editor_property("FaceNormal")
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
        room["peer"] = (feet, best[1] + 180 - 40)
        yield from feed(1.0)
        yield from wait_for(lambda: [a for a in u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, PEER))
                                     if a.get_editor_property("PeerId") == "p-web"], "No figure for p-web")
        look_at(feet + u.Vector(0, 0, 110))
        yield from feed(2.0)
        check("fight_shows_hearts", c("Active") and c("HeartsShown") and c("HeartsText") == f"{HEART} {top}/{top}", hearts())
        yield from shot("unreal-hearts-fight")
        room["i"] = ""
        yield from feed(.6)
        check("unarmed_foe_no_hearts", c("FoeCount") == 0 and not c("HeartsShown"), hearts())
        room["i"] = "nerf"
        yield from feed(.6)

        # 4. the room's hit with an award of 7 (5 + 2 for the distance) and its hurt (lives 9)
        before = counters()
        rows_before = (c("CountedHits"), c("CountedRange"), c("CountedHurts"))
        room["rows"].append("2\thit\tp-web\t9\t0\t7\t0")
        yield from feed(.6)
        after = counters()
        delta = {k: after.get(k, 0) - before.get(k, 0) for k in C["counters"].values()}
        check("hit_counts_points", delta[C["counters"]["hits"]] == 1 and delta[C["counters"]["range"]] == 7 - C["hitPoints"]
              and c("CountedHits") == rows_before[0] + 1, f"delta {delta}, nerf hits {nerf().get_editor_property('HitsConfirmed')}")
        described = part(STATS, pc).call_method("Describe")
        text = described[0] if isinstance(described, (tuple, list)) else str(described)
        row = next((line for line in str(text).split("\n") if "Träffar på spelare" in line), "")
        result["statsRow"] = row
        check("stats_row", "Träffar på spelare" in row and "1" in row and "2 avståndspoäng" in row, repr(row))
        room["rows"].append("3\thurt\t0\t9\t0")
        room["lives"] = top - 1
        yield from feed(1.0)
        after = counters()
        delta = {k: after.get(k, 0) - before.get(k, 0) for k in C["counters"].values()}
        check("hurt_counts_penalty", delta[C["counters"]["hurt"]] == 1, f"delta {delta}")
        check("hurt_hearts", c("HeartsText") == f"{HEART} {top - 1}/{top}", hearts())
        healed = c("Healed")
        yield from feed(2.0)
        check("online_no_local_heal", c("Healed") == healed and pawn.get_editor_property("Lives") == top - 1, hearts())

        # 5. the blaster back on its hook: the hearts stay while a life is missing
        yield from stand(peg_feet, home)
        for _ in range(3):
            if part(HAND).get_editor_property("Held") == -1:
                break
            yield from key("E")
        yield from feed(.6)
        check("unarmed_missing_life_hearts", not c("WeHold") and not c("Active") and c("HeartsShown")
              and c("HeartsText") == f"{HEART} {top - 1}/{top}", hearts())
        yield from shot("unreal-hearts-hurt")
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
        if failures:
            raise RuntimeError("; ".join(failures))
        u.log("LUNDEN_COMBAT_TEST_OK " + json.dumps(result["checks"], ensure_ascii=False))
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, EDITOR)
