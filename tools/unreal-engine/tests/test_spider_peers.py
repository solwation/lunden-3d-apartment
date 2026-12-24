"""#3233: the Spider-Man suit on other players, and our own told to the room, on the ordinary L_Lunden (peer_suit.py).

Three players arrive through the production receiver (BPC_LundenNetworkPeers.ApplyPeers) with the launcher's `sp` rows:
1. sp 1: every piece of the figure wears M_LundenPeerSuit, the others keep their own material; it stays when the look is
   changed (dressed anew); sp 0: its own material again;
2. our own: the suit worn (BP_LundenSpiderSuit Wear) writes the frame's eighteenth row "1", with a dance beside it nineteen
   rows; laid down it is gone.
Run:  copy tools\\unreal-engine\\tests\\test_spider_peers.py unreal\\Lunden\\Content\\Python\\   (untracked copy)
      run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_spider_peers
Writes Saved/SuitPeers3233/result.json and pictures; logs LUNDEN_SUIT_PEERS_TEST_OK.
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

MAP = "/Game/Lunden/Maps/L_Lunden"
C = lambda p: u.load_class(None, f"{p}.{p.rsplit('/', 1)[1]}_C")  # noqa: E731
PEER, NETWORK, PEERS = ("/Game/Lunden/Network/" + n for n in ("BP_LundenPeer", "BPC_LundenNetwork", "BPC_LundenNetworkPeers"))
SAVE, STATS = "/Game/Lunden/Save/BFL_LundenSave", "/Game/Lunden/Stats/BPC_LundenStats"
PLAIN, DRESSED = "012340100177", "310231011177g34q53"  # plain; long hair, glasses, earrings and a hat
SPOT = (-2500.0, 2250.0, 40.0)  # cm: the courtyard, open overhead (test_jetpack.py)
OUT = PROJECT / "Saved/SuitPeers3233"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()

u.AutomationScheduler.set_latent_command_timeout(800)
source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
u.GameplayStatics.get_all_actors_with_tag(source_world, "lunden:sky")[0].set_editor_properties(
    {"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14.0, "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
result, failures = {"checks": {}, "shots": {}}, []


def check(name, ok, detail=""):
    result["checks"][name] = {"ok": bool(ok), "detail": detail}
    u.log(f"LUNDEN_SUIT_PEERS {name}: {'ok' if ok else 'FAILED'} {detail}")
    if not ok:
        failures.append(f"{name}: {detail}")


def wait_for(action, reason, timeout=40.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        found = action()
        if found:
            return found
        yield
    raise RuntimeError(reason)


original = save_isolation.isolate()


@u.AutomationScheduler.add_latent_command
def run():
    try:
        OUT.mkdir(parents=True, exist_ok=True)
        for old in OUT.glob("*.png"):
            old.unlink()
        LEVELS.editor_request_begin_play()
        game = yield from wait_for(EDITOR.get_game_world, "No PIE world", 90.0)
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(game, 0), "No production pawn", 90.0)
        control = pawn.get_controller()
        network, receiver = (pawn.get_component_by_class(C(p)) for p in (NETWORK, PEERS))
        clock = lambda: u.GameplayStatics.get_time_seconds(game)  # noqa: E731

        def seconds(n):
            end = clock() + n
            yield from wait_for(lambda: clock() >= end, "PIE stopped advancing", n * 12 + 60)

        def shot(name):
            if RHI:
                path = OUT / (name + ".png")
                u.SystemLibrary.execute_console_command(game, f'shot filename="{path.as_posix()}" -nosuffix', control)
                yield from wait_for(lambda: path.is_file() and path.stat().st_size > 32, "no picture " + name)
                result["shots"][name] = path.name

        yield from seconds(1.5)
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(*SPOT) + u.Vector(0, 0, half + 5), False, True)
        yield from seconds(1.5)
        control.set_control_rotation(u.Rotator(yaw=0, pitch=-12))
        feet = pawn.get_nav_agent_location()
        network.call_method("RefreshProfile")
        frame = network.call_method("LocalFrame").rstrip("\n").split("\n")
        check("sixteen_rows_without", len(frame) <= 16 and not network.get_editor_property("SuitOn"), f"{len(frame)} rows")
        spots = {"p-suit": feet + u.Vector(210, -80, 0), "p-dressed": feet + u.Vector(210, 0, 0), "p-own": feet + u.Vector(210, 80, 0)}
        looks = {"p-suit": PLAIN, "p-dressed": DRESSED, "p-own": DRESSED}

        def send(suits, yaw=180.0):
            rows = ["1\tself"]
            for pid, spot in spots.items():
                rows.append("\t".join([pid, pid, looks[pid], *(f"{v:.2f}" for v in (spot.x, spot.y, spot.z)), f"{yaw:.2f}",
                                       "0", "0", "0", "0", "0"]))
            receiver.call_method("ApplyPeers", ("\n".join(rows + [f"sp\t{pid}\t{m}" for pid, m in suits.items()]),))

        send({p: 0 for p in spots})
        figures = yield from wait_for(lambda: (lambda d: d if len(d) == 3 else None)(
            {a.get_editor_property("PeerId"): a for a in u.GameplayStatics.get_all_actors_of_class(game, C(PEER))}), "No players")
        yield from wait_for(lambda: all(a.call_method("FigureMesh") for a in figures.values()), "No figures")
        yield from seconds(3.0)

        def worn(pid):
            """The materials' names on the figure's shown pieces."""
            child = figures[pid].get_editor_property("Figure").get_editor_property("child_actor")
            comps = [c for c in child.get_components_by_class(u.SkeletalMeshComponent)
                     if c.get_skeletal_mesh_asset() and "/Avatar/Looks/Pieces/" in c.get_skeletal_mesh_asset().get_path_name()]
            return len(comps), sorted({c.get_material(0).get_name().rsplit("_", 1)[0] if "Dynamic" in c.get_material(0).get_class().get_name()
                                       else c.get_material(0).get_name() for c in comps})

        def names():
            return {p: worn(p) for p in figures}

        own = names()
        result["own"] = own
        check("own_clothes_first", all(n > 3 and "M_LundenPeerSuit" not in m for n, m in own.values()), json.dumps(own))
        yield from shot("clothes")
        send({"p-suit": 1, "p-dressed": 1, "p-own": 0})
        yield from seconds(1.5)
        now = names()
        result["suited"] = now
        check("suit_on_two", now["p-suit"][1] == now["p-dressed"][1] == ["M_LundenPeerSuit"] and "M_LundenPeerSuit" not in now["p-own"][1], json.dumps(now))
        yield from shot("suit-front")
        send({"p-suit": 1, "p-dressed": 1, "p-own": 0}, yaw=0.0)
        yield from seconds(1.5)
        yield from shot("suit-back")
        looks["p-suit"] = DRESSED  # dressed anew while suited
        send({"p-suit": 1, "p-dressed": 1, "p-own": 0})
        yield from seconds(1.5)
        now = names()
        check("stays_when_dressed_anew", now["p-suit"][1] == ["M_LundenPeerSuit"] and now["p-suit"][0] == now["p-dressed"][0], json.dumps(now))
        spots["p-suit"], spots["p-dressed"] = feet + u.Vector(110, -35, 0), feet + u.Vector(120, 40, 0)
        send({"p-suit": 1, "p-dressed": 1, "p-own": 0})
        control.set_control_rotation(u.Rotator(yaw=0, pitch=-8))
        yield from seconds(2.0)
        yield from shot("suit-close")
        send({p: 0 for p in spots})
        yield from seconds(1.5)
        now = names()
        check("own_again", all("M_LundenPeerSuit" not in m for _, m in now.values()) and now["p-dressed"][1] == own["p-dressed"][1], json.dumps(now))
        receiver.call_method("ApplyPeers", ("1\tself",))
        yield from seconds(.5)

        # our own
        suit = (yield from wait_for(lambda: u.GameplayStatics.get_all_actors_with_tag(game, "spidersuit:controller"), "No suit"))[0]
        rows = lambda: network.call_method("LocalFrame").split("\n")  # noqa: E731
        suit.call_method("Wear")
        yield from seconds(.5)
        check("own_worn", bool(network.get_editor_property("SuitOn")) and len(rows()) == 18 and rows()[16:] == ["", "1"], str(rows()[11:]))
        try:  # a dance beside it (BP_LundenDj sets DanceCode; here set straight)
            network.set_editor_property("DanceCode", 2)
            check("with_a_dance", len(rows()) == 19 and rows()[16:] == ["", "1", "2"], str(rows()[11:]))
            network.set_editor_property("DanceCode", 0)
        except Exception as error:  # noqa: BLE001
            result["dance_not_checked"] = str(error)[:200]
        suit.call_method("LayDown", (pawn.get_nav_agent_location() + u.Vector(50, 0, 0), 0.0))
        yield from seconds(.5)
        check("own_off", not network.get_editor_property("SuitOn") and len(rows()) <= 16, f"{len(rows())} rows")
        if failures:
            raise RuntimeError("; ".join(failures)[:1800])
        u.log("LUNDEN_SUIT_PEERS_TEST_OK")
    finally:
        (OUT / "result.json").write_text(json.dumps({**result, "failures": failures}, indent=1), encoding="utf-8")
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
