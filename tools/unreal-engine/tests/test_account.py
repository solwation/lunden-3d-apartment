"""#3483: the shared account in the game (account_sync.py, build_save.py). The test plays the launcher in the folder it was
given; unreal/Launcher.Tests/AccountBridgeTests.cs checks the launcher against the local server.

1. BeginPlay writes a state (visit, player id, name, saved look) before the pawn's place is known, later ones with a place.
2. An answer adds points and counters: TotalScore and a statistics row show own + others, a best value the higher one; the
   slot and OwnScore are unchanged and no "+n" shows.
3. The same answer's look and place are taken: the saved look, its chosen face and the pawn's feet within 1 m.
4. Another answer in the same visit brings points only: the look and the place stay.
Run:  copy tools\\unreal-engine\\tests\\test_account.py unreal\\Lunden\\Content\\Python\\
      run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_account -ExtraArgs "-LundenAccountBridge=<empty dir>"
Logs LUNDEN_ACCOUNT_TEST_OK.
"""
import csv
import io
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

STATS = "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"
SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
LOOK = "112340100"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
FOLDER = next((Path(a.split("=", 1)[1].replace("%20", " ").replace("%25", "%")) for a in u.SystemLibrary.get_command_line().split()
               if a.startswith("-LundenAccountBridge=")), None)
u.AutomationScheduler.set_latent_command_timeout(180)


def library(name, *args):
    """A BFL_LundenSave function; the library's hidden world context is its last parameter."""
    world = EDITOR.get_game_world() or EDITOR.get_editor_world()
    return u.get_default_object(u.load_class(None, SAVE)).call_method(name, (*args, world))


def states():
    """Every state the game has written, oldest first."""
    rows = []
    for file in sorted(FOLDER.glob("state-*.csv"), key=lambda f: f.stat().st_mtime):
        data = file.read_bytes()
        text = data.decode("utf-16" if data[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")
        rows.append(next(csv.DictReader(io.StringIO(text)))["SourceString"].replace("\\t", "\t").split("\t"))
    return rows


def answer(visit, *fields):
    text = "\\t".join(("account", *fields))
    (FOLDER / f"account-{visit}.csv").write_text(f'Key,SourceString\n"Packet","{text}"\n', encoding="utf-8-sig")


def wait_for(predicate, reason, timeout=30):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        yield
    raise RuntimeError(reason)


def need(ok, what, detail=""):
    u.log(f"LUNDEN_ACCOUNT_TEST {what}: {'ok' if ok else 'FAILED'} {detail}")
    if not ok:
        raise RuntimeError(f"{what}: {detail}")


@u.AutomationScheduler.add_latent_command
def run():
    if not FOLDER or not FOLDER.is_dir():
        raise RuntimeError("Give the test an empty -LundenAccountBridge=<dir>")
    for old in FOLDER.glob("*.csv"):
        old.unlink()
    u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
    saved = save_isolation.isolate()
    library("SetPlayerName", "Kontoprov")
    try:
        LEVELS.editor_request_begin_play()
        game = yield from wait_for(EDITOR.get_game_world, "No PIE world")
        first = (yield from wait_for(states, "No state at BeginPlay"))[0]
        need(len(first) == 9 and first[0] == "account" and first[3] == "Kontoprov" and len(first[2]) == 32, "first state", first)
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(game, 0), "No pawn")
        stats = pawn.get_controller().get_component_by_class(u.load_class(None, STATS))
        yield from wait_for(lambda: stats.get_editor_property("AccountHasPlace"), "No place on the ground")
        stats.call_method("Bump", ("doors", 2))
        own = stats.call_method("OwnScore")
        feet = stats.get_editor_property("Feet")
        there = u.Vector(feet.x + 120, feet.y, feet.z)
        answer(first[1], first[2], "700", "doors=40;scooterTopKmh=50;", LOOK, "1", f"{there.x};{there.y};{there.z};45;-10")
        yield from wait_for(lambda: stats.get_editor_property("AccountScore") == 700, "The answer was not read", 10)
        need(stats.call_method("TotalScore") == own + 700 and stats.call_method("OwnScore") == own, "points on top", own)
        rows = str(stats.call_method("Describe")[0])
        slot = stats.call_method("LoadStats").get_editor_property("Counters")
        need("42" in rows and slot["doors"] == 2 and "scooterTopKmh" not in slot, "counters shown, not saved", rows[:300])
        need(stats.call_method("AccountValue", ("scooterTopKmh", 30)) == 50, "a best value is not summed")
        yield from wait_for(lambda: stats.get_editor_property("AccountTaken"), "The look and the place were not taken", 5)
        need(tuple(library("AccountLook")) == (LOOK, True), "look taken", library("AccountLook"))
        for _ in range(20):
            yield
        gap = (stats.get_editor_property("Feet") - there).length()
        need(gap < 100, "place taken", gap)
        answer(first[1], first[2], "900", "doors=41;", "212340100", "0", f"{feet.x + 900};{feet.y};{feet.z};0;0")
        yield from wait_for(lambda: stats.get_editor_property("AccountScore") == 900, "The second answer was not read", 15)
        need(library("AccountLook")[0] == LOOK and (stats.get_editor_property("Feet") - there).length() < 100, "a going visit is left alone")
        later = yield from wait_for(lambda: [s for s in states() if s[8]], "No state with a place", 15)
        need(later[-1][1] == first[1] and len(later[-1][8].split(";")) == 5 and later[-1][4] == LOOK, "later states", later[-1])
        u.log("LUNDEN_ACCOUNT_TEST_OK " + json.dumps({"own": own, "gap": gap}))
    finally:
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, EDITOR)
