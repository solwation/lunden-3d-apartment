"""#3232: the jetpack's smoke, the glow at the bottom of the view and its place over a restart (jetpack_smoke.py).

1. On the hook nothing smokes. The chat's `jetpack` puts it on (again: already on). Thrusting in the courtyard: two puffs (one per nozzle) every 0.035 s at most (one pair a
   frame at -FixedFps 20), 60 instances in a ring, each with a first velocity, birth and life inside the web's ranges;
   the glow at 0.85 x k. Let go, the last puff dies and the clock stops;
3. swimming in Höje å with it on: no flight; Space lifts out of the water and it flies on.
2. stood down it is saved with its place; a new game has it there; put on and started again it is on the back (and flies);
   sent home and started again it hangs on its hook.
Run:  copy tools\\unreal-engine\\tests\\test_jetpack_smoke.py unreal\\Lunden\\Content\\Python\\   (untracked copy)
      run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_jetpack_smoke
Writes Saved/JetpackSmoke3232/result.json and pictures; logs LUNDEN_JETPACK_SMOKE_TEST_OK.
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
OUT = PROJECT / "Saved/JetpackSmoke3232"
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
    u.log(f"LUNDEN_JETPACK_SMOKE {name}: {'ok' if ok else 'FAILED'} {detail}")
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
        state = {}

        def start():
            """A game on the saved profile; its pieces in `state`."""
            LEVELS.editor_request_begin_play()
            game = yield from wait_for(EDITOR.get_game_world, "No PIE world", 90.0)
            pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(game, 0), "No production pawn", 90.0)
            control = pawn.get_controller()
            jet = (yield from wait_for(lambda: u.GameplayStatics.get_all_actors_with_tag(game, "jetpack:controller"), "No jetpack"))[0]
            yield from wait_for(lambda: jet.get_editor_property("Loaded"), "The jetpack's save was not read")
            state.update(game=game, pawn=pawn, control=control, jet=jet)

        def stop():
            LEVELS.editor_request_end_play()
            yield from wait_for(lambda: EDITOR.get_game_world() is None, "PIE did not end", 90.0)
            for _ in range(20):
                yield

        yield from start()
        prop = lambda n: state["jet"].get_editor_property(n)  # noqa: E731
        clock = lambda: u.GameplayStatics.get_time_seconds(state["game"])  # noqa: E731

        def seconds(n):
            end = clock() + n
            yield from wait_for(lambda: clock() >= end, "PIE stopped advancing", n * 12 + 60)

        def shot(name):
            if RHI:
                path = OUT / (name + ".png")
                u.SystemLibrary.execute_console_command(state["game"], f'shot showui filename="{path.as_posix()}" -nosuffix', state["control"])
                yield from wait_for(lambda: path.is_file() and path.stat().st_size > 32, "no picture " + name)
                result["shots"][name] = path.name

        store = u.get_default_object(C(SAVE))
        store.call_method("SetLookCode", (LOOK, state["game"]))
        yield from seconds(1.5)
        pawn, control, jet = state["pawn"], state["control"], state["jet"]
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(*SPOT) + u.Vector(0, 0, half + 5), False, True)
        yield from seconds(1.5)
        control.set_control_rotation(u.Rotator(yaw=0, pitch=-4))
        hook = prop("Pack").get_actor_location()
        puff = next(c for c in jet.get_components_by_class(u.InstancedStaticMeshComponent))
        check("still_on_the_hook", prop("State") == 0 and puff.get_instance_count() == 0 and prop("Puffs") == 0)
        room = pawn.get_component_by_class(C("/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"))
        said = lambda line: (room.call_method("RunLine", (line,)), str(room.get_editor_property("ChatNotice")))  # noqa: E731
        first = said("jetpack")
        yield from seconds(.5)
        again = said(" /JETPACK ")
        check("the cheat puts it on", first == (True, "Jetpacken på. Mellanslag ger lyft.") and prop("State") == 1
              and again == (True, "Jetpacken är redan på."), f"{first} {again}")
        glow = lambda: prop("Board").get_editor_property("Glow").get_render_opacity()  # noqa: E731
        check("worn_no_smoke", prop("Puffs") == 0 and glow() < .01, f"{prop('Puffs')} {glow():.3f}")
        key = lambda down: u.SystemLibrary.execute_console_command(state["game"], "Input." + ("+key SpaceBar 1" if down else "-key SpaceBar"), control)  # noqa: E731
        key(True)
        yield from wait_for(lambda: prop("Puffs") > 0, "No smoke")
        n0, t0 = prop("Puffs"), prop("SmokeT")
        yield from seconds(1.0)
        n, t = prop("Puffs") - n0, prop("SmokeT") - t0
        k, shown = prop("K"), glow()
        check("two_puffs_a_time", puff.get_instance_count() == 60 and abs(n - 2 * t / .05) <= 2, f"{n} puffs in {t:.2f} s")
        check("glow", k > .9 and abs(shown - .85 * k) < .02, f"k={k:.3f} glow={shown:.3f}")
        data = list(puff.get_editor_property("per_instance_sm_custom_data"))
        rows = [data[i * 5:i * 5 + 5] for i in range(60)]
        born = [r for r in rows if r[4] > 0]
        result["puffs"] = [[round(v, 2) for v in r] for r in born[:6]]
        check("puffs_as_the_webs", len(born) >= 40 and all(max(abs(r[0]), abs(r[1])) <= 30 and -400 <= r[2] <= -250 and 1 <= r[4] <= 1.6 for r in born)
              and max(r[2] for r in born) - min(r[2] for r in born) > 60, json.dumps(result["puffs"]))
        yield from shot("jetpack-glow")
        control.set_control_rotation(u.Rotator(yaw=0, pitch=-68))
        yield from seconds(.2)
        yield from shot("jetpack-smoke")
        control.set_control_rotation(u.Rotator(yaw=0, pitch=-4))
        key(False)
        yield from wait_for(lambda: prop("SmokeT") >= prop("SmokeUntil"), "The smoke did not end")
        ended, puffs = prop("SmokeT"), prop("Puffs")
        yield from seconds(.6)
        check("smoke_ends", prop("SmokeT") == ended and prop("Puffs") == puffs and glow() < .02, f"glow={glow():.3f}")
        yield from wait_for(lambda: prop("Grounded") and prop("State") == 1 and pawn.character_movement.is_moving_on_ground(), "Not landed")
        yield from seconds(.5)

        # 2. where it was left
        jet.call_method("StandDown")
        yield from seconds(.5)
        at, yaw = prop("Pack").get_actor_location(), prop("Pack").get_actor_rotation().yaw
        values = lambda: {str(a): float(b) for a, b in store.call_method("LoadSave", (state["game"],)).get_editor_property("KitchenValues").items() if str(a).startswith("l1007.jetpack")}  # noqa: E731
        result["saved"] = values()
        check("stood_down_saved", prop("State") == 2 and result["saved"].get("l1007.jetpack.state") == 2 and (at - hook).length() > 500, json.dumps(result["saved"]))

        def again():
            yield from stop()
            yield from start()
            yield from seconds(1.0)
        yield from again()
        there = prop("Pack").get_actor_location()
        check("stands_where_it_was", prop("State") == 2 and (there - at).length() < .1 and abs((prop("Pack").get_actor_rotation().yaw - yaw + 180) % 360 - 180) < .1
              and not prop("Pack").get_editor_property("hidden"), f"{(there - at).length():.3f} cm")
        state["jet"].call_method("PutOn")
        yield from seconds(.5)
        yield from again()
        check("still_worn", prop("State") == 1 and prop("Pack").get_editor_property("hidden") and prop("Board") is not None
              and state["pawn"].get_editor_property("jump_max_count") == 0, f"state {prop('State')}")
        state["jet"].call_method("GoHome")
        yield from seconds(.5)
        check("jumps_again", state["pawn"].get_editor_property("jump_max_count") == 1, str(state["pawn"].get_editor_property("jump_max_count")))
        yield from again()
        check("back_on_the_hook", prop("State") == 0 and (prop("Pack").get_actor_location() - hook).length() < .1)

        # 3. in Höje å: worn while swimming it does not fly; its thrust lifts out of the water (player.js swimStep)
        import math
        spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["site"]["riverSwim"]
        start, end = (u.Vector(*spec[k]) for k in ("startCm", "endCm"))
        cross = u.Vector(*spec["crossStream"])
        bank = start + (end - start) * .38 + cross * (spec["bankOffsetCm"][1] + 45)
        pawn, control, jet = state["pawn"], state["control"], state["jet"]
        station = (yield from wait_for(lambda: u.GameplayStatics.get_all_actors_with_tag(state["game"], "river-swim:local"), "No river"))[0]
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(bank + u.Vector(0, 0, half + 220), False, True)
        yield from wait_for(lambda: pawn.character_movement.is_moving_on_ground(), "Not on the bank")
        jet.call_method("PutOn")
        control.set_control_rotation(u.Rotator(yaw=math.degrees(math.atan2(-cross.y, -cross.x)), pitch=-10))
        u.SystemLibrary.execute_console_command(state["game"], "Input.+key W 1", control)
        yield from wait_for(lambda: station.get_editor_property("Phase") == 1, "Did not swim")
        u.SystemLibrary.execute_console_command(state["game"], "Input.-key W", control)
        z0 = pawn.get_actor_location().z
        yield from seconds(1.0)
        check("swims_with_it", station.get_editor_property("Phase") == 1 and prop("State") == 1 and not pawn.character_movement.is_flying()
              and abs(pawn.get_actor_location().z - z0) < 30 and prop("SwimLifts") == 0, f"dz {pawn.get_actor_location().z - z0:.1f}")
        key(True)
        yield from wait_for(lambda: station.get_editor_property("Phase") == 0, "The thrust did not lift out of the water")
        z1 = pawn.get_actor_location().z
        yield from seconds(1.0)
        rose = pawn.get_actor_location().z - z1
        key(False)
        result["river"] = {"rose": rose, "lifts": prop("SwimLifts")}
        check("lifts_out_of_the_river", prop("SwimLifts") == 1 and rose > 150 and pawn.character_movement.is_flying(), json.dumps(result["river"]))
        yield from shot("jetpack-out-of-the-river")
        if failures:
            raise RuntimeError("; ".join(failures)[:1800])
        u.log("LUNDEN_JETPACK_SMOKE_TEST_OK")
    finally:
        (OUT / "result.json").write_text(json.dumps({**result, "failures": failures}, indent=1), encoding="utf-8")
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
