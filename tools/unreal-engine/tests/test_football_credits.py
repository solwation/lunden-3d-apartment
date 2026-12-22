"""#2876: per-profile football goal credits on BPC_LundenStats (football_credits.py, src/footballcredit.js).

Play In Editor on L_Lunden with isolated saves (save_isolation) and a temporary players bridge folder:
1. Profile A joins a shared room in epoch `match01` as connection `c1` with empty credits, then `webb` scores 2
   (ignored), then `c1` scores 1 and rises to 3 (deltas +1, +2 -> 3), while a repeated row and a lower count add 0.
2. Profile A disconnects and reconnects in the SAME epoch `match01` with a new connection ID `c2`:
   - `c1: 3` is NOT double-counted (still 3).
   - A late credit on former own ID `c1: 4` adds +1 (-> 4).
   - A goal on new own ID `c2: 1` adds +1 (-> 5).
3. New match epoch `match02` arrives as `c2`:
   - Resets `FootballEpoch`, `FootballOwnIds`, `FootballCounts`.
   - Former ID `c1` from `match01` is NOT credited in `match02`; `c2: 2` adds +2 (lifetime total 7).
4. Switch profile to B (offline before switch, map restarts): B starts at 0 `footballGoals` and gets its own credit
   `b1: 1` (-> 1).
5. Switch back to A: A persisted `footballGoals == 7`, `FootballEpoch == "match02"`, `FootballOwnIds == ["c2"]`,
   `FootballCounts == {"c2": 2}`, and re-receiving `match02 / c2: 2` adds 0 (no double-count after reload).
6. Open the Statistik window (`WBP_LundenStats`) via the pause menu and check `Fotbollsmål   7` is shown; with
   `-WithRhi`, capture a UI screenshot (`shot showui`) to Saved/FootballCredits2876/stats-football-goals.png.

Run: copy tools\\unreal-engine\\tests\\test_football_credits.py unreal\\Lunden\\Content\\Python\\
     run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_football_credits
Writes Saved/FootballCredits2876/result.json (+ stats-football-goals.png with RHI); logs LUNDEN_FOOTBALL_CREDITS_OK.
"""
import json
from pathlib import Path
import sys
import time
import traceback

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
import save_isolation  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
NETWORK = u.load_class(None, "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C")
SHARED = u.load_class(None, "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom.BPC_LundenSharedRoom_C")
STATS_COMP = u.load_class(None, "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C")
STATS_WIDGET = u.load_class(None, "/Game/Lunden/Stats/WBP_LundenStats.WBP_LundenStats_C")
PLAYERS_WIDGET = u.load_class(None, "/Game/Lunden/Save/WBP_LundenPlayers.WBP_LundenPlayers_C")
LIBRARY = u.get_default_object(u.load_class(None, "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"))
OUT = PROJECT / "Saved/FootballCredits2876"
BRIDGE = OUT / "bridge"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()

result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "shots": {}}
failures = []


def check(name, ok, detail=""):
    result["checks"][name] = {"ok": bool(ok), "detail": detail}
    u.log(f"LUNDEN_FOOTBALL_CREDITS {name}: {'ok' if ok else 'FAILED'} {detail}")
    if not ok:
        failures.append(f"{name}: {detail}")


def wait_for(predicate, reason, timeout=30):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        val = predicate()
        if val:
            return val
        yield
    raise RuntimeError(reason)


def wait_ticks(n=5):
    for _ in range(n):
        yield


def escape(text):
    for plain, encoded in (("\\", "\\\\"), ("\n", "\\n"), ("\r", "\\r"), ("\t", "\\t"), ("'", "\\'"), ('"', '\\"')):
        text = text.replace(plain, encoded)
    return text.replace('"', '""')


def write_room(network, room, own, rows):
    shared = "\n".join([f"1\t{own}\t3\t3\t\t", *rows]) if own else "0\t\t3\t3\t\t"
    text = "Key,SourceString\n" + "".join(
        f'"{k}","{escape(v)}"\n' for k, v in (("Packet", ("1\t" + own) if own else "0\t"), ("Shared", shared))
    )
    temp = BRIDGE / "peers.tmp"
    temp.write_text(text, encoding="utf-8-sig")
    temp.replace(BRIDGE / "peers.csv")
    network.call_method("ReadPeers")
    room.call_method("RefreshShared")


def clear_bridge():
    for old in [*BRIDGE.glob("game-*.csv"), *BRIDGE.glob("peers.*")]:
        old.unlink()


def read_state(stats):
    sg = stats.call_method("LoadStats")
    counters = {str(k): int(v) for k, v in sg.get_editor_property("Counters").items()}
    epoch = str(sg.get_editor_property("FootballEpoch"))
    own = [str(x) for x in sg.get_editor_property("FootballOwnIds")]
    counts = {str(k): int(v) for k, v in sg.get_editor_property("FootballCounts").items()}
    return counters.get("footballGoals", 0), epoch, own, counts


def call_save(name, *args):
    world = EDITOR.get_game_world() or EDITOR.get_editor_world()
    return LIBRARY.call_method(name, (*args, world))


def component_by_name(actor, cls_name):
    return next((c for c in actor.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == cls_name), None)


def open_menu_window(world, pc, cls, ext_name):
    ui = component_by_name(pc, "BPC_LundenUI_C")
    menu = ui.get_editor_property("Menu")
    menu.call_method("Open", (False,))
    yield
    menu.get_editor_property("Ext" + ext_name).get_editor_property("on_clicked").broadcast()
    yield from wait_ticks(4)
    made = [w for w in u.ObjectIterator(cls) if w.get_world() == world and w.is_in_viewport()]
    if len(made) != 1:
        raise RuntimeError(f"{ext_name} made {len(made)} windows")
    return made[0]


def bind_world(previous_world=None):
    world = yield from wait_for(
        lambda: EDITOR.get_game_world() if EDITOR.get_game_world() != previous_world else None,
        "No PIE world", 40,
    )
    pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(world, 0), "No player pawn")
    pc = yield from wait_for(lambda: pawn.get_controller(), "No player controller")
    network = yield from wait_for(lambda: pawn.get_component_by_class(NETWORK), "No network component")
    room = yield from wait_for(lambda: pawn.get_component_by_class(SHARED), "No shared room component")
    stats = yield from wait_for(lambda: pc.get_component_by_class(STATS_COMP), "No stats component")
    network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))
    yield from wait_ticks(10)
    ui = component_by_name(pc, "BPC_LundenUI_C")
    menu = ui.get_editor_property("Menu") if ui else None
    if menu and menu.get_editor_property("IsOpen"):
        menu.call_method("Close")
    u.GameplayStatics.set_game_paused(world, False)
    yield from wait_ticks(2)
    return world, pawn, pc, network, room, stats


def switch_profile(world, pc, network, room, index):
    write_room(network, room, "", [])
    clear_bridge()
    w = yield from open_menu_window(world, pc, PLAYERS_WIDGET, "Players")
    w.call_method("Pick", (index,))
    return (yield from bind_world(previous_world=world))


u.AutomationScheduler.set_latent_command_timeout(300)


@u.AutomationScheduler.add_latent_command
def run():
    saved = save_isolation.isolate()
    OUT.mkdir(parents=True, exist_ok=True)
    BRIDGE.mkdir(parents=True, exist_ok=True)
    clear_bridge()

    first = str(call_save("ListPlayers")[2])
    call_save("SetPlayerName", "Spelare A")
    second = str(call_save("CreatePlayer", "Spelare B"))
    call_save("SelectPlayer", first)
    result["players"] = {"A": first, "B": second}

    loaded = u.EditorLoadingAndSavingUtils.load_map(MAP)
    if not loaded:
        raise RuntimeError("Could not load L_Lunden")
    loaded.get_world_settings().set_editor_property(
        "default_game_mode", u.load_class(None, "/Game/Lunden/Player/BP_LundenGameMode.BP_LundenGameMode_C")
    )
    try:
        LEVELS.editor_request_begin_play()
        world, pawn, pc, network, room, stats = yield from bind_world()
        yield from wait_ticks(6)
        check("two_profiles_ready", bool(first) and bool(second) and first != second, f"A={first} B={second}")

        # 1. Welcome with empty credits -> remembers epoch + own ID `c1`, 0 goals
        write_room(network, room, "c1", ["football-credits\tmatch01\tc1"])
        yield from wait_for(lambda: read_state(stats)[1] == "match01", "Welcome epoch did not arrive", 10)
        goals, epoch, own, counts = read_state(stats)
        check("welcome_records_own_id", goals == 0 and epoch == "match01" and own == ["c1"] and counts == {},
              f"paused={u.GameplayStatics.is_game_paused(world)} joined={room.get_editor_property('Joined')} goals={goals} epoch={epoch} own={own} counts={counts}")

        # Other player scores -> ignored
        write_room(network, room, "c1", ["football-credits\tmatch01\tc1\twebb\t2"])
        yield from wait_ticks(6)
        goals, epoch, own, counts = read_state(stats)
        check("other_player_ignored", goals == 0 and counts == {}, f"goals={goals} counts={counts}")

        # Own goal 1, then rises to 3 (delta +1, then +2)
        write_room(network, room, "c1", ["football-credits\tmatch01\tc1\twebb\t2\tc1\t1"])
        yield from wait_ticks(6)
        g1, _, _, _ = read_state(stats)
        write_room(network, room, "c1", ["football-credits\tmatch01\tc1\twebb\t2\tc1\t3"])
        yield from wait_ticks(6)
        g3, _, _, _ = read_state(stats)
        # Repeat same row and stale lower count -> no double count
        write_room(network, room, "c1", ["football-credits\tmatch01\tc1\twebb\t2\tc1\t3"])
        yield from wait_ticks(6)
        write_room(network, room, "c1", ["football-credits\tmatch01\tc1\twebb\t2\tc1\t2"])
        yield from wait_ticks(6)
        g_after, _, _, c_after = read_state(stats)
        check("delta_and_dedup", g1 == 1 and g3 == 3 and g_after == 3 and c_after == {"c1": 3},
              f"g1={g1} g3={g3} g_after={g_after} counts={c_after}")

        # 2. Disconnect & reconnect in SAME match with new connection ID `c2`
        write_room(network, room, "", [])
        yield from wait_ticks(6)
        write_room(network, room, "c2", ["football-credits\tmatch01\tc2\twebb\t2\tc1\t3"])
        yield from wait_ticks(6)
        g_reconn, epoch, own, counts = read_state(stats)
        check("reconnect_no_double_count", g_reconn == 3 and epoch == "match01" and own == ["c1", "c2"] and counts == {"c1": 3},
              f"goals={g_reconn} own={own} counts={counts}")

        # Late credit on former own ID `c1` (3 -> 4) + goal on new own ID `c2` (0 -> 1) -> +2 total (3 -> 5)
        write_room(network, room, "c2", ["football-credits\tmatch01\tc2\twebb\t3\tc1\t4\tc2\t1"])
        yield from wait_ticks(6)
        g_both, _, own, counts = read_state(stats)
        check("reconnect_former_and_new_id_deltas", g_both == 5 and counts == {"c1": 4, "c2": 1},
              f"goals={g_both} own={own} counts={counts}")

        # 3. New match epoch `match02`: resets own IDs & counts; `c1` is no longer own, `c2: 2` adds +2 (-> 7)
        write_room(network, room, "c2", ["football-credits\tmatch02\tc2\tc1\t5\tc2\t2"])
        yield from wait_ticks(6)
        g_new, epoch, own, counts = read_state(stats)
        check("new_match_resets_and_credits", g_new == 7 and epoch == "match02" and own == ["c2"] and counts == {"c2": 2},
              f"goals={g_new} epoch={epoch} own={own} counts={counts}")

        # 4. Switch to Profile B -> isolated at 0, then gets own 1 goal
        world, pawn, pc, network, room, stats = yield from switch_profile(world, pc, network, room, 1)
        yield from wait_ticks(6)
        gb0, eb0, ob0, cb0 = read_state(stats)
        write_room(network, room, "b1", ["football-credits\tmatch02\tb1\tc2\t2\tb1\t1"])
        yield from wait_ticks(6)
        gb1, eb1, ob1, cb1 = read_state(stats)
        check("profile_b_isolated", gb0 == 0 and eb0 == "" and gb1 == 1 and eb1 == "match02" and ob1 == ["b1"] and cb1 == {"b1": 1},
              f"before=({gb0},{eb0}) after=({gb1},{eb1},{ob1},{cb1})")

        # 5. Switch back to Profile A -> persisted state reloaded, re-receiving same snapshot adds 0
        world, pawn, pc, network, room, stats = yield from switch_profile(world, pc, network, room, 0)
        yield from wait_ticks(6)
        ga0, ea0, oa0, ca0 = read_state(stats)
        write_room(network, room, "c2", ["football-credits\tmatch02\tc2\tc2\t2"])
        yield from wait_ticks(6)
        ga1, ea1, oa1, ca1 = read_state(stats)
        check("profile_a_persisted_no_double_count",
              ga0 == 7 and ga1 == 7 and ea1 == "match02" and oa1 == ["c2"] and ca1 == {"c2": 2},
              f"before=({ga0},{ea0},{oa0},{ca0}) after=({ga1},{ea1},{oa1},{ca1})")

        # 6. Stats window shows `Fotbollsmål   7` (+ UI screenshot with RHI)
        w = yield from open_menu_window(world, pc, STATS_WIDGET, "Stats")
        rows_text = str(w.get_editor_property("Rows").get_content().get_text())
        check("stats_window_shows_football_goals", "Fotbollsmål   7" in rows_text,
              next((line for line in rows_text.splitlines() if "Fotboll" in line), rows_text[:160]))
        if RHI:
            for sb in u.ObjectIterator(u.ScrollBox):
                if sb.get_name() == "RowScroll" and sb.get_world() == world:
                    sb.scroll_to_end()
                    break
            yield from wait_ticks(20)
            shots = PROJECT / "Saved/Screenshots/WindowsEditor"
            before = {f.name for f in shots.glob("*.png")} if shots.exists() else set()
            u.SystemLibrary.execute_console_command(world, "shot showui")
            yield from wait_ticks(40)
            new = [f for f in shots.glob("*.png") if f.name not in before] if shots.exists() else []
            if new:
                dest = OUT / "stats-football-goals.png"
                dest.write_bytes(max(new, key=lambda f: f.stat().st_mtime).read_bytes())
                result["shots"]["stats"] = str(dest)
        w.remove_from_parent()
    except Exception as e:
        failures.append(f"exception: {e!r} at line {traceback.extract_tb(e.__traceback__)[-1].lineno}")
        raise
    finally:
        LEVELS.editor_request_end_play()
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        yield from save_isolation.restore_after_play(saved, EDITOR)
        if failures:
            u.log_error("LUNDEN_FOOTBALL_CREDITS_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_FOOTBALL_CREDITS_OK")
