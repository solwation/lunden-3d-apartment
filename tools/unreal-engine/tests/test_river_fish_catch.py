"""#2965: a caught fish is out of Höje å until it comes back (river_fish_catch.py).

The test is the launcher here: it feeds BPC_LundenSharedRoom packets with an `rfg` row (unreal/Launcher/SharedRiverFish.cs
writes them from the room's gone list; SharedRiverFishTests drives that side through a local Worker with a web player):
1. near the river the first fish says so (TellNear);
2. a fish the row has gone is hidden and far from every float; the others swim on;
3. back when the row's time has run out, where the loop has it, and not taken for a catch of ours;
4. the rod's own catch (the station's LandCatch, as a struck bite calls it) takes the landed fish out of the river for
   RIVER_FISH.sync.respawn[0] s and counts as our catch (OwnCatches; the launcher asks the room for it).
No pictures: what changes is a fish under the water that is no longer there."""

import json
from pathlib import Path
import time

import sys

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "RiverFishCatch2965"
MAP = "/Game/Lunden/Maps/L_Lunden"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
HEADER = "1\tX\t10\t10\t7\t"
COUNT = 18
FAR_CM = 1.0e6

TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
import save_isolation  # noqa: E402

u.AutomationScheduler.set_latent_command_timeout(400)


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def one(world, tag):
    actors = u.GameplayStatics.get_all_actors_with_tag(world, tag)
    return actors[0] if len(actors) == 1 else None


def await_value(action, timeout, message):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        value = action()
        if value:
            return value
        yield
    raise RuntimeError(message)


def seconds(world, count):
    end = u.GameplayStatics.get_time_seconds(world) + count
    yield from await_value(lambda: u.GameplayStatics.get_time_seconds(world) >= end, 60, "The PIE world clock stalled")


def row(left):
    return "rfg\t" + "\t".join(f"{left.get(i, 0):g}" for i in range(COUNT))


@u.AutomationScheduler.add_latent_command
def run():
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    need(source_world, "Could not load the normal player map")
    sky = one(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 7, "Day": 15, "Hour": 13,
                               "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    OUT.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": []}
    problems = []

    def say(name, ok, **extra):
        result["checks"].append({"check": name, "ok": bool(ok), **extra})
        u.log(f"LUNDEN_RIVER_FISH_CATCH {'ok' if ok else 'FAIL'} {name} {json.dumps(extra)}")
        if not ok:
            problems.append(name)

    try:
        LEVELS.editor_request_begin_play()
        world = yield from await_value(EDITOR.get_game_world, 35, "The normal map did not start PIE")
        pawn = yield from await_value(lambda: u.GameplayStatics.get_player_character(world, 0), 25, "No normal player")
        station = yield from await_value(lambda: one(world, "river-fishing:station"), 30, "No fishing station")
        loops = []
        for i in range(COUNT):
            loop = yield from await_value(lambda: one(world, f"river-fish-loop:{i}"), 30, f"River fish {i} did not stream")
            need(loop.get_editor_property("Id") == i, f"River fish loop {i} lacks its id")
            loops.append(loop)
        fish = [loop.get_editor_property("Fish") for loop in loops]
        # stand above fish 3's stretch (within RIVER_FISH.sync.enter of the river's fish)
        home = loops[3].get_editor_property("Home")
        pawn.set_actor_location(u.Vector(home.x, home.y, home.z + 400), False, True)
        comps = {x.get_class().get_name(): x for x in pawn.get_components_by_class(u.ActorComponent)}
        room = comps["BPC_LundenSharedRoom_C"]
        u.SystemLibrary.clear_timer(room, "RefreshShared")  # this script is the launcher's table now

        def packet(text):
            room.call_method("ReceiveShared", (HEADER + "\n" + text,))
            need(room.get_editor_property("Joined"), "The room component did not take the packet")

        def now():
            return u.GameplayStatics.get_time_seconds(world)

        packet(row({}))
        yield from seconds(world, 1.5)
        say("the first fish says the player is near the river", loops[0].get_editor_property("Near")
            and loops[0].get_editor_property("NearCm") < 7000, nearCm=loops[0].get_editor_property("NearCm"))
        say("every fish in the river", all(not l.get_editor_property("IsGone") and not f.get_editor_property("hidden") for l, f in zip(loops, fish)))
        # 2. Fish 3 caught by somebody (2 s left in the room's list).
        packet(row({3: 2}))
        yield from seconds(world, .8)
        at3 = fish[3].get_actor_location()
        say("a fish the room has gone is out of the river", loops[3].get_editor_property("IsGone") and fish[3].get_editor_property("hidden")
            and at3.x > FAR_CM, at=[at3.x, at3.y, at3.z])
        say("the others swim on", not loops[4].get_editor_property("IsGone") and not fish[4].get_editor_property("hidden"))
        # 3. Back when the time has run out (the room's row says 0 now), at the loop's place, not our catch.
        packet(row({}))
        yield from seconds(world, 2.5)
        at3 = fish[3].get_actor_location()
        say("back in the river", not loops[3].get_editor_property("IsGone") and not fish[3].get_editor_property("hidden")
            and abs(at3.x) < FAR_CM and loops[3].get_editor_property("OwnCatches") == 0, at=[at3.x, at3.y, at3.z])
        # 4. The rod lands fish 5: out of the river for respawn[0] s, our catch.
        station.set_editor_property("Hooked", 5)
        station.call_method("LandCatch")
        yield from seconds(world, .5)
        left = loops[5].get_editor_property("GoneUntil") - now()
        at5 = fish[5].get_actor_location()
        say("the landed fish leaves the river", loops[5].get_editor_property("IsGone") and fish[5].get_editor_property("hidden") and at5.x > FAR_CM
            and loops[5].get_editor_property("OwnCatches") == 1 and 290 < left <= 300, left=left)
        say("only that fish", sum(1 for l in loops if l.get_editor_property("IsGone")) == 1)
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        u.log("LUNDEN_RIVER_FISH_CATCH_TEST " + json.dumps(result))
        if problems:
            raise RuntimeError("LUNDEN_RIVER_FISH_CATCH_TEST failed: " + "; ".join(problems))
        u.log("LUNDEN_RIVER_FISH_CATCH_TEST_OK")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
