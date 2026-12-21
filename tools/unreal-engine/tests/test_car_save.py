"""#3229: our car's place kept across a restart (build_car.py Keep / Restore, the web's car.js saveState / loadState).

Three restarts in one editor (end PIE, begin PIE) on the same save, on the ordinary L_Lunden:
  1. parked at our door with a door open: it stands there with the door open, and the key still shuts it and sends it off;
  2. driving back: it carries on from the same place on its route, towards the garage;
  3. saved in the garage door's opening: it waits before the door instead; then in its stall: the save says so too.
The drives are cut short by setting D. Writes Saved/CarSave3229/result.json; logs LUNDEN_CAR_SAVE_PIE_OK. -NullRHI is enough.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/CarSave3229"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
GARAGE, ARRIVING, PARKED, LEAVING = 0, 1, 2, 3
u.AutomationScheduler.set_latent_command_timeout(800)


@u.AutomationScheduler.add_latent_command
def car_save():
    if not u.EditorLoadingAndSavingUtils.load_map(WORLD):
        raise RuntimeError("The composed map is required")
    RESULTS.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    deadline = time.monotonic() + 740
    result, game, car = {"engine": u.SystemLibrary.get_engine_version()}, None, None

    def wait(reason):
        if time.monotonic() > deadline:
            raise RuntimeError(f"Timed out while {reason}: {json.dumps(result)[:1500]}")
        yield

    def seconds(n):
        end = u.GameplayStatics.get_time_seconds(game) + n
        while u.GameplayStatics.get_time_seconds(game) < end:
            yield from wait("waiting for game time")

    def until(done, reason, limit):
        end = u.GameplayStatics.get_time_seconds(game) + limit
        while not done():
            require(u.GameplayStatics.get_time_seconds(game) < end, f"Not in {limit} s: {reason}")
            yield from wait(reason)

    def require(ok, message):
        if not ok:
            raise RuntimeError(f"{message}: {json.dumps(result)[:1500]}")

    def prop(name):
        return car.get_editor_property(name)

    def state():
        at = car.get_actor_location()
        return {"state": prop("State"), "d": round(prop("D"), 1), "speed": round(prop("Speed"), 1), "olof": prop("Olof"),
                "shut": prop("LeaveWhenShut"), "doors": [round(x, 2) for x in prop("DoorTarget")],
                "at": [round(v, 1) for v in (at.x, at.y, at.z)], "saves": prop("Saves")}

    def play():
        nonlocal game, car
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            cars = u.GameplayStatics.get_all_actors_with_tag(game, "car:controller") if game else []
            if cars and u.GameplayStatics.get_player_character(game, 0) and cars[0].get_editor_property("Loaded"):
                car = cars[0]
                return
            yield from wait("starting the ordinary map")

    def restart(name):
        """End the game and start it again; the state before and after."""
        before = state()
        LEVELS.editor_request_end_play()
        while EDITOR.get_game_world():
            yield from wait("ending PIE")
        yield from play()
        result[name] = {"before": before, "after": state()}
        return before, result[name]["after"]

    def apart(a, b):
        return u.Vector(*a["at"]).distance(u.Vector(*b["at"]))

    try:
        yield from play()
        result["fresh"] = state()
        yield from seconds(3)
        require(result["fresh"]["state"] == GARAGE and prop("Saves") == 0, "A new save has the car in its stall, and writes nothing")

        # 1. parked at our door, a door open
        car.call_method("Call")
        yield from seconds(.5)
        require(prop("State") == ARRIVING, "The key must call the car")
        car.set_editor_property("D", prop("Length") - 300)
        for _ in range(40):
            car.call_method("Place")
        yield from until(lambda: prop("State") == PARKED, "the car stopping at our door", 30)
        doors = list(prop("DoorTarget"))
        doors[1] = 1.0
        car.set_editor_property("DoorTarget", doors)
        yield from seconds(1)
        before, after = yield from restart("parked")
        require(after["state"] == PARKED and after["doors"] == [0, 1, 0, 0] and after["olof"] and apart(before, after) < 1,
                "Parked at our door, its door open")
        car.call_method("Call")
        yield from until(lambda: prop("State") == LEAVING, "the key shutting the door and the car setting off", 10)

        # 2. on its way back (saved every 2 s)
        yield from seconds(5)
        before, after = yield from restart("driving")
        behind = before["d"] - after["d"]
        require(after["state"] == LEAVING and after["d"] > 50 and 0 <= behind <= 900 and apart(before, after) < 1000,
                "Driving back, from (at most 2 s before) the same place")
        yield from seconds(2)
        require(prop("D") > after["d"] + 50, "It must drive on after the restart")

        # 3. in the garage door's opening, then in its stall
        car.set_editor_property("D", prop("Door") + 50)
        car.set_editor_property("NextSave", 0.0)
        yield from seconds(.2)
        door, half = prop("Door"), prop("HalfLength")
        before, after = yield from restart("opening")
        require(after["state"] == LEAVING and abs(after["d"] - (door - half - 150)) < 60, "Saved in the opening, it waits before the door")
        yield from until(lambda: prop("D") > door + half, "the garage door opening for it", 60)
        car.set_editor_property("D", prop("Length") - 100)
        for _ in range(40):
            car.call_method("Place")
        yield from until(lambda: prop("State") == GARAGE, "the car standing in its stall", 30)
        yield from seconds(.5)
        before, after = yield from restart("stall")
        require(after["state"] == GARAGE and not after["olof"] and after["at"] == result["fresh"]["at"], "Back in its stall")
        u.log("LUNDEN_CAR_SAVE_PIE_OK " + json.dumps(result)[:1500])
    finally:
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, EDITOR)
