"""#3232: the other players' jetpacks, and our own told to the room, on the ordinary L_Lunden (jetpack_peers.py).

Three players arrive through the production receiver (BPC_LundenNetworkPeers.ApplyPeers) with the launcher's `jp` rows:
1. mode 2: a pack on the figure's back where the web has it (0.8 size, on the torso bone, behind and above the hips), its
   flames shown, the roar in bursts; mode 1: the pack without flames; mode 0: nothing. It follows the figure's walk and
   its lean; a changed mode changes the flames; without the rows (or the player) everything is hidden;
2. at most SOUNDS.jetNearest are heard, none beyond SOUNDS.range.jet;
3. our own: worn, the frame's seventeenth row is 1, thrusting with flames 2, with a dance beside it nineteen rows, off
   sixteen rows as before.
Run:  copy tools\\unreal-engine\\tests\\test_jetpack_peers.py unreal\\Lunden\\Content\\Python\\   (untracked copy)
      run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_jetpack_peers
Writes Saved/JetpackPeers3232/result.json and pictures; logs LUNDEN_JETPACK_PEERS_TEST_OK.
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

MAP = "/Game/Lunden/Maps/L_Lunden"
C = lambda p: u.load_class(None, f"{p}.{p.rsplit('/', 1)[1]}_C")  # noqa: E731
PEER, NETWORK, PEERS = ("/Game/Lunden/Network/" + n for n in ("BP_LundenPeer", "BPC_LundenNetwork", "BPC_LundenNetworkPeers"))
SAVE, STATS = "/Game/Lunden/Save/BFL_LundenSave", "/Game/Lunden/Stats/BPC_LundenStats"
LOOK = "012340100177"
SPOT = (-2500.0, 2250.0, 40.0)  # cm: the courtyard, open overhead (test_jetpack.py)
OUT = PROJECT / "Saved/JetpackPeers3232"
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
    u.log(f"LUNDEN_JETPACK_PEERS {name}: {'ok' if ok else 'FAILED'} {detail}")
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
                u.SystemLibrary.execute_console_command(game, f'shot showui filename="{path.as_posix()}" -nosuffix', control)
                yield from wait_for(lambda: path.is_file() and path.stat().st_size > 32, "no picture " + name)
                result["shots"][name] = path.name

        jet = (yield from wait_for(lambda: u.GameplayStatics.get_all_actors_with_tag(game, "jetpack:controller"), "No jetpack"))[0]
        prop = lambda n: jet.get_editor_property(n)  # noqa: E731
        store = u.get_default_object(C(SAVE))
        store.call_method("SetLookCode", (LOOK, game))
        yield from seconds(1.5)
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(*SPOT) + u.Vector(0, 0, half + 5), False, True)
        yield from seconds(1.5)
        control.set_control_rotation(u.Rotator(yaw=0, pitch=-6))
        feet = pawn.get_nav_agent_location()
        result["feet"] = [round(v, 1) for v in (feet.x, feet.y, feet.z)]
        network.call_method("RefreshProfile")
        frame = network.call_method("LocalFrame").rstrip("\n").split("\n")
        check("sixteen_rows_without", len(frame) <= 16 and int(network.get_editor_property("JetCode")) == 0, f"{len(frame)} rows")
        spots = {"p-fly": feet + u.Vector(260, -110, 130), "p-worn": feet + u.Vector(260, 0, 0), "p-none": feet + u.Vector(260, 110, 0)}

        def packet(modes, at=None, yaw=20.0):
            rows = ["1\tself"]
            for pid, spot in {**spots, **(at or {})}.items():
                f = list(frame) + [""] * (11 - len(frame))
                f[2:7] = [LOOK, *(f"{v:.2f}" for v in (spot.x, spot.y, spot.z)), f"{yaw:.2f}"]
                f[7:11] = ["0", "0", "0", "0"]
                rows.append("\t".join([pid, pid, *f[2:9], "0", *f[9:11]]))
            return "\n".join(rows + [f"jp\t{pid}\t{m}" for pid, m in modes.items()])

        send = lambda *a, **k: receiver.call_method("ApplyPeers", (packet(*a, **k),))  # noqa: E731
        send({p: 0 for p in spots})
        figures = yield from wait_for(lambda: (lambda d: d if len(d) == 3 else None)(
            {a.get_editor_property("PeerId"): a for a in u.GameplayStatics.get_all_actors_of_class(game, C(PEER))}), "No players")
        yield from wait_for(lambda: all(a.call_method("FigureMesh") for a in figures.values()), "No figures")
        yield from seconds(1.5)
        packs, flames = list(prop("PeerPacks")), list(prop("PeerFlames"))
        seen = lambda actors: [not a.get_editor_property("hidden") for a in actors]  # noqa: E731
        check("none_hidden", not any(seen(packs)) and not any(seen(flames)) and prop("PeerBursts") == 0)
        modes = {"p-fly": 2, "p-worn": 1, "p-none": 0}
        send(modes)
        yield from seconds(1.2)

        def worn():
            """Per wearer: the pack's place on the torso bone (cm, its frame), its size, whether its flames show."""
            found = {}
            for pid, figure in figures.items():
                mesh = figure.call_method("FigureMesh")
                for a, f in zip(packs, flames):
                    if a.get_attach_parent_actor() and a.root_component.get_attach_parent() == mesh and not a.get_editor_property("hidden"):
                        bone = mesh.get_socket_transform("torso", u.RelativeTransformSpace.RTS_WORLD)
                        at = bone.inverse_transform_location(a.get_actor_location())
                        ahead = bone.inverse_transform_direction(a.get_actor_transform().transform_direction(u.Vector(0, 1, 0)))
                        found[pid] = {"at": [round(v, 2) for v in (at.x, at.y, at.z)], "scale": round(a.root_component.relative_scale3d.x, 3),
                                      "back": round(ahead.y, 3), "flames": not f.get_editor_property("hidden"),
                                      "flamesApart": round((f.get_actor_location() - a.get_actor_location()).length(), 3)}
            return found
        now = worn()
        result["worn"] = now
        check("packs_on_backs", set(now) == {"p-fly", "p-worn"} and all(
            max(abs(p - q) for p, q in zip(v["at"], (0, -9, 10))) < .1 and v["scale"] == .8 and v["back"] < -.99 and v["flamesApart"] < .01
            for v in now.values()), json.dumps(now))
        lit = [round(f.static_mesh_component.get_editor_property("custom_primitive_data").get_editor_property("data")[0], 2) for f in flames]
        check("flames_have_their_opacity", lit == [.9] * len(flames), str(lit))
        check("flames_only_thrusting", now["p-fly"]["flames"] and not now["p-worn"]["flames"] and sum(seen(flames)) == 1, str(seen(flames)))
        begun, t0 = prop("PeerBursts"), clock()
        yield from seconds(2.1)
        bursts, passed = prop("PeerBursts") - begun, clock() - t0
        far = (packs[0].get_actor_location() - control.player_camera_manager.get_camera_location()).length()
        result["roar"] = {"bursts": bursts, "seconds": round(passed, 2), "gain": round(prop("PeerGain"), 4)}
        check("roar_bursts", abs(bursts - passed / .35) <= 2 and .5 < prop("PeerGain") < .7, json.dumps({**result["roar"], "cm": round(far)}))
        yield from shot("jetpacks")
        # the pack goes with the figure
        send(modes, {"p-worn": spots["p-worn"] + u.Vector(90, 0, 0)})
        worst = 0.0
        end = clock() + 1.0
        while clock() < end:
            v = worn().get("p-worn")
            worst = max(worst, max(abs(p - q) for p, q in zip(v["at"], (0, -9, 10))) if v else 99)
            yield
        check("follows_the_figure", worst < .1, f"{worst:.3f} cm")
        send({"p-fly": 1, "p-worn": 2, "p-none": 2})
        yield from seconds(.6)
        now = worn()
        check("modes_change", {k: v["flames"] for k, v in now.items()} == {"p-fly": False, "p-worn": True, "p-none": True}, json.dumps(now))
        send({p: 2 for p in spots})
        yield from seconds(.5)
        begun, t0 = prop("PeerBursts"), clock()
        yield from seconds(2.1)
        three = prop("PeerBursts") - begun
        check("only_the_two_nearest_heard", abs(three - 2 * (clock() - t0) / .35) <= 3, f"{three} bursts")
        away = {p: s + u.Vector(3700, 0, 0) for p, s in spots.items()}
        send({p: 2 for p in spots}, away)
        yield from seconds(1.5)
        begun = prop("PeerBursts")
        yield from seconds(1.0)
        check("none_beyond_the_range", prop("PeerBursts") == begun and sum(seen(packs)) == 3, f"{prop('PeerBursts') - begun} bursts")
        receiver.call_method("ApplyPeers", ("1\tself",))
        yield from seconds(.5)
        check("gone_with_the_players", not any(seen(packs)) and not any(seen(flames)) and all(u.SystemLibrary.is_valid(a) for a in packs))

        # our own
        rows = lambda: network.call_method("LocalFrame").split("\n")  # noqa: E731
        jet.call_method("PutOn")
        yield from seconds(.5)
        check("own_worn", int(network.get_editor_property("JetCode")) == 1 and len(rows()) == 17 and rows()[16] == "1", str(rows()[11:]))
        booth = u.GameplayStatics.get_all_actors_with_tag(game, "dj:booth")[0]
        booth.call_method("SetDance", (2,))  # (out here the booth stops it again the next frame)
        check("with_a_dance", len(rows()) == 19 and rows()[16:] == ["1", "", "2"], str(rows()[11:]))
        booth.call_method("SetDance", (0,))
        u.SystemLibrary.execute_console_command(game, "Input.+key SpaceBar 1", control)
        yield from seconds(.7)
        up = [int(network.get_editor_property("JetCode")), rows()[16:], round(prop("K"), 2)]
        u.SystemLibrary.execute_console_command(game, "Input.-key SpaceBar", control)
        # (#3363: while thrusting the frame also carries row 22, the air state am = 1 of #3233, after rows 17-21 left empty)
        check("own_thrusting", up[:2] == [2, ["2", "", "", "", "", "1"]], str(up))
        yield from seconds(3.0)
        check("own_landed", int(network.get_editor_property("JetCode")) == 1, str(network.get_editor_property("JetCode")))
        jet.call_method("GoHome")
        yield from seconds(.4)
        check("own_off", int(network.get_editor_property("JetCode")) == 0 and len(rows()) == 16, f"{len(rows())} rows")
        if failures:
            raise RuntimeError("; ".join(failures)[:1800])
        u.log("LUNDEN_JETPACK_PEERS_TEST_OK " + json.dumps(result["roar"]))
    finally:
        (OUT / "result.json").write_text(json.dumps({**result, "failures": failures}, indent=1), encoding="utf-8")
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
