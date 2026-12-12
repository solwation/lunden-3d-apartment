"""#2698 / #3038: kept catches in the room's drop journal, on the ordinary L_Lunden (-WithRhi), through the real receiver.

The room's rows reach the game the way the launcher writes them (unreal/Launcher/SharedFish.cs, checked live against the local
Worker and the web's own SharedFish by SharedFishTests): the players bridge's peers.csv that BPC_LundenNetwork imports and
BP_LundenRiverFishing reads. What the game reports is read back from the bridge's game-*.csv packets.
1. A landed catch has the web's drop id (32 lowercase hex digits) and the game reports it in the hand; put down on the bank
   it reports where it lies (the launcher's put).
2. Its row taken by another player (`dfx`): the catch is let go.
3. A web player's fish lying by the river (`dfo … world 0`) is shown in a free catch with its species, length and pose; taken
   with E the game reports it held (the launcher's take); the room's answer (held, ours) makes it the player's own catch.
4. PIE again with the same profile: the catch comes back with the web fish's drop id.
Writes Saved/RiverDrop2698/result.json and pictures; logs LUNDEN_RIVER_DROP_OK.
"""

import json
from pathlib import Path
import re
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/RiverDrop2698"
BRIDGE = OUT / "bridge"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
WEB_FISH = "5f0c2a9e8b7d4c3fa1e2d3c4b5a69788"
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
WORLDS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(600)


def esc(text):
    for plain, escaped in (("\\", "\\\\"), ("\n", "\\n"), ("\r", "\\r"), ("\t", "\\t"), ("'", "\\'"), ('"', '\\"')):
        text = text.replace(plain, escaped)
    return text.replace('"', '""')


@u.AutomationScheduler.add_latent_command
def run():
    assert "-nullrhi" not in u.SystemLibrary.get_command_line().lower(), "Run with -WithRhi"
    OUT.mkdir(parents=True, exist_ok=True)
    m = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
    spec = m["interaction"]["riverFishing"]
    contract = json.loads((REPO / "tools/unreal-engine/fishing-contract.json").read_text(encoding="utf-8"))
    names = [s["name"] for s in spec["species"]]
    roach_id = next(f["id"] for f in contract["fish"] if f["species"] == "mört")
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": []}
    state = {}
    deadline = time.monotonic() + 540
    u.EditorLoadingAndSavingUtils.load_map(MAP)
    original = save_isolation.isolate()

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("River drop test timed out")
        yield

    def seconds(duration):
        end = u.GameplayStatics.get_time_seconds(state["game"]) + duration
        while u.GameplayStatics.get_time_seconds(state["game"]) < end:
            yield from wait()

    def check(label, ok, **details):
        result["checks"].append({"check": label, "ok": bool(ok), **details})
        u.log(f"LUNDEN_RIVER_DROP_CHECK {label}: {bool(ok)} {details}")
        if not ok:
            raise RuntimeError(f"{label}: {details}")

    def st(name):
        return state["station"].get_editor_property(name)

    def held():
        hand = state["hand"]
        return hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None

    def room(*extra):
        rows = ["1\tself\t10\t10\t0\t", "df\t1", *extra]
        target = BRIDGE / "peers.csv"
        tmp = target.with_suffix(".tmp")
        tmp.write_text("Key,SourceString\n" + "".join(f'"{k}","{esc(v)}"\n' for k, v in (("Packet", "1\tself"), ("Shared", "\n".join(rows)))),
                       encoding="utf-8-sig")
        tmp.replace(target)
        state["network"].call_method("ReadPeers")

    def reports():
        out = []
        for f in sorted(BRIDGE.glob("game-*.csv"), key=lambda f: f.stat().st_mtime_ns):
            raw = f.read_bytes()
            text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", errors="replace").replace("\\t", "\t")
            if "shared\tdf\ts\t" in text:
                out.append(text[text.index("shared\tdf\ts\t"):].split('"')[0].split("\t")[3:])
        return out

    def catches(report):
        n = int(report[0])
        return [report[1 + 14 * i: 15 + 14 * i] for i in range(n)]

    def until(condition, reason, wait_s=6):
        end = u.GameplayStatics.get_time_seconds(state["game"]) + wait_s
        while not condition():
            if u.GameplayStatics.get_time_seconds(state["game"]) > end:
                last = reports()[-1:] if reports() else []
                raise RuntimeError(f"{reason}: last report {last}")
            yield from wait()

    def play():
        LEVELS.editor_request_begin_play()
        while True:
            game = WORLDS.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            station = u.GameplayStatics.get_all_actors_with_tag(game, "river-fishing:station") if game else []
            if pawn and station:
                hands = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C"]
                if hands and hands[0].get_editor_property("HomeReady") and station[0].get_editor_property("KeepLoaded"):
                    break
            yield from wait()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pawn.get_controller(), station=station[0],
                     network=pawn.get_component_by_class(u.load_class(None, NETWORK)))
        for old in BRIDGE.glob("*.csv"):
            old.unlink()
        state["network"].call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))
        yield from seconds(.4)

    def stop():
        LEVELS.editor_request_end_play()
        while WORLDS.get_game_world():
            yield from wait()

    def press(key="E"):
        pc, game = state["pc"], state["game"]
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", pc)
        yield
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", pc)
        yield from seconds(.6)

    def look(point):
        pc = state["pc"]
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), point))
        yield from seconds(.2)

    def ground(where):
        hit = u.SystemLibrary.line_trace_single(state["game"], where + u.Vector(0, 0, 150), where - u.Vector(0, 0, 400),
                                              u.TraceTypeQuery.ECC_VISIBILITY, False, [state["pawn"]], u.DrawDebugTrace.NONE, True)
        hit = hit[-1] if isinstance(hit, tuple) else hit
        return hit.to_tuple()[4]

    def stand(where):
        pawn = state["pawn"]
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        z = ground(where).z
        pawn.set_actor_location(u.Vector(where.x, where.y, z + half + 3), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(.4)

    def picture(name):
        target = OUT / (name + ".png")
        target.unlink(missing_ok=True)
        size = viewport_capture.request(state["game"], target, state["pc"])
        while not target.is_file():
            yield from wait()
        result.setdefault("pictures", {})[target.name] = viewport_capture.verify(target, size)

    try:
        BRIDGE.mkdir(parents=True, exist_ok=True)
        yield from play()
        sky = u.GameplayStatics.get_all_actors_with_tag(state["game"], "lunden:sky")
        if sky:
            sky[0].set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Hour": 13.0, "Rain": 0.0, "Snow": 0.0})
            sky[0].call_method("UpdateSky")
        room()
        spot = u.Vector(*spec["castSpotCm"]) - u.Vector(0, 435, -65)
        yield from stand(spot)
        # 1. a landed catch has the web's drop id and is reported in the hand, then where it lies
        state["station"].call_method("Keep", (roach_id,))
        yield from seconds(.6)
        kept = list(st("Kept"))
        roach = held()
        r = kept.index(roach)
        drop = st("KeptDrop")[r]
        check("the landed catch has the web's drop id", re.fullmatch("[a-f0-9]{32}", drop) is not None, drop=drop)
        yield from until(lambda: any(c[:5] == [drop, "1", "0", "mört", "14"] for rep in reports()[-1:] for c in catches(rep)),
                         "the catch in the hand is reported")
        pawn = state["pawn"]
        yield from seconds(.6)
        # (away from the water: aimed at the river it would go back into it, #2696)
        yield from look(pawn.get_actor_location() - pawn.get_actor_forward_vector() * 150 - u.Vector(0, 0, 90))
        yield from press()
        hand = state["hand"]
        check("put down on the bank", held() is None and st("KeptUsed")[r], notice=st("Notice"), spot=hand.get_editor_property("SpotDistance"),
              hit=hand.get_editor_property("HitDistance"), ahead=str(hand.get_editor_property("Ahead")), fresh=st("KeepFresh"),
              taken=list(st("KeptTaken")), now=u.GameplayStatics.get_time_seconds(state["game"]))
        at = roach.get_actor_location()
        yield from until(lambda: any(c[0] == drop and c[1] == "0" and abs(float(c[8]) - at.x) < 1 and abs(float(c[9]) - at.y) < 1
                                     for rep in reports()[-1:] for c in catches(rep)), "the lying catch is reported with its pose")
        result["reported"] = reports()[-1]
        # 2. taken by somebody else in the room: let go
        room(f"dfo\t{drop}\theld\t0\tmört\t14\t0\tgrill\t0\t{at.x:g}\t{at.y:g}\t{at.z:g}\t0\t0\t0", f"dfx\t{drop}")
        yield from until(lambda: not st("KeptUsed")[r], "the catch is let go")
        yield from seconds(.3)
        check("taken by another player: let go and hidden", roach.get_editor_property("hidden"))
        # 3. a web player's fish lying on the bank is shown, then taken into the hand
        fwd = pawn.get_actor_forward_vector()
        place = ground(pawn.get_actor_location() - u.Vector(fwd.x, fwd.y, 0) * 100) + u.Vector(0, 0, 1)
        room(f"dfo\t{WEB_FISH}\tworld\t0\tabborre\t23\t0\tgrill\t0\t{place.x:g}\t{place.y:g}\t{place.z:g}\t0\t30\t0")
        yield from until(lambda: WEB_FISH in list(st("KeptDrop")), "the web fish is shown")
        w = list(st("KeptDrop")).index(WEB_FISH)
        fish = st("Kept")[w]
        check("the web fish lies where its row says, with its species and length",
              st("KeptForeign")[w] and st("KeptSpecies")[w] == names.index("abborre") and st("KeptCm")[w] == 23
              and (fish.get_actor_location() - place).length() < 1 and not fish.get_editor_property("hidden")
              and abs(fish.get_actor_rotation().yaw - 30) < .5, at=str(fish.get_actor_location()))
        yield from look(fish.get_actor_location())
        yield from picture("unreal-web-fish-on-bank")
        for lift in (0, 5, 10):
            yield from look(fish.get_actor_location() + u.Vector(0, 0, lift))
            yield from press()
            if held() == fish:
                break
        check("E takes the web fish", held() == fish)
        yield from until(lambda: any(c[:3] == [WEB_FISH, "1", "1"] for rep in reports()[-1:] for c in catches(rep)),
                         "the held web fish is reported (the launcher's take)")
        room(f"dfo\t{WEB_FISH}\theld\t1\tabborre\t23\t0\tgrill\t0\t{place.x:g}\t{place.y:g}\t{place.z:g}\t0\t30\t0")
        yield from until(lambda: not st("KeptForeign")[w], "the room's answer makes it ours")
        check("ours now: an identity of our own and saved", st("KeptId")[w] > 0 and st("KeptUsed")[w])
        yield from picture("unreal-web-fish-in-hand")
        yield from seconds(1.2)
        # 4. the same profile again: the catch keeps the web fish's drop id
        yield from stop()
        yield from play()
        again = list(st("KeptDrop"))
        check("after a restart the catch has the same drop id", again[w] == WEB_FISH and st("KeptUsed")[w] and not st("KeptForeign")[w]
              and st("KeptSpecies")[w] == names.index("abborre"), drops=again)
        used = [d for d, on in zip(again, st("KeptUsed")) if on]
        check("the let-go catch stays gone", drop not in used, used=used)
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_RIVER_DROP_OK " + json.dumps(result, ensure_ascii=False))
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, WORLDS)
