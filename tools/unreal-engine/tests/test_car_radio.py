"""#3229: the car radio (build_car_radio.py) on the ordinary L_Lunden (-WithRhi -WithSound), beside car-radio.json's web numbers.

The sheet is dark in the stall and lights as a door opens. From the passenger seat of the parked car E on the screen plays
(channel, recording and time on it, `carMusic` + 1), the levels and low-pass are the web's inside, through the open door and
through the shut ones, the speakers at home duck meanwhile, E on the arrows changes channel, a finished recording gives the
next, E on the middle stops; a restart plays the same channel without counting; the car setting off stops it. Writes
Saved/CarRadio3229/result.json and pictures; logs LUNDEN_CAR_RADIO_PIE_OK.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOL = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOL / "tests"))
import save_isolation  # noqa: E402
from pie_input import press_counted  # noqa: E402
import viewport_capture  # noqa: E402

RESULTS = PROJECT / "Saved/CarRadio3229"
R = json.loads((TOOL / "car-radio.json").read_text(encoding="utf-8"))
C = json.loads((TOOL / "sonos-contract.json").read_text(encoding="utf-8"))
SPEC = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["car"]
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
SOUND = "-nosound" not in u.SystemLibrary.get_command_line().lower()
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
FULL = R["gain"] * C["masterGain"]
u.AutomationScheduler.set_latent_command_timeout(600)


@u.AutomationScheduler.add_latent_command
def radio_test():
    source = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
    sky, = u.GameplayStatics.get_all_actors_with_tag(source, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14.0, "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    RESULTS.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    deadline = time.monotonic() + 560
    result, game, pawn, controller, car, radio = {"shots": {}}, None, None, None, None, None

    def wait(reason):
        if time.monotonic() > deadline:
            raise RuntimeError(f"Timed out while {reason}: {json.dumps(result)[:1500]}")
        yield

    def seconds(n):
        end = u.GameplayStatics.get_time_seconds(game) + n
        while u.GameplayStatics.get_time_seconds(game) < end:
            yield from wait("waiting for game time")

    def require(ok, message):
        if not ok:
            raise RuntimeError(f"{message}: {json.dumps(result)[:2200]}")

    def get(name):
        return radio.get_editor_property(name)

    def heard():
        return {"level": round(get("Heard") * get("Duck") * FULL, 4), "cutoff": round(get("Cutoff"))}

    def web(way):
        return {"level": round(R[way]["gain"] * FULL, 4), "cutoff": R[way]["cutoff"]}

    def sonos():
        found = [a for a in u.GameplayStatics.get_all_actors_of_class(game, u.Actor.static_class()) if a.get_class().get_name() == "BP_LundenSonos_C"]
        return found[0]

    def songs():
        stats = next(x for x in controller.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenStats_C")
        return {str(k): int(v) for k, v in stats.call_method("LoadStats").get_editor_property("Counters").items()}.get(R["counter"], 0)

    def cabin():
        """The rain's shelter on the player's audio component (weather.js cabinMix's door opening; -1 out of the car)."""
        found = next(x for x in pawn.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenAudio_C")
        return round(found.get_editor_property("CabinOpen"), 2)

    def aim(tag):
        at = u.GameplayStatics.get_all_actors_with_tag(game, tag)[0].get_actor_location()
        controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(controller.player_camera_manager.get_camera_location(), at))
        yield from seconds(.3)

    def press(tag):
        yield from aim(tag)
        yield from press_counted(game, controller)
        yield from seconds(.5)

    def state():
        return {"playing": get("Playing"), "channel": get("Channel"), "wave": get("Wave"), "songs": get("Songs"), "stat": songs(), "line": get("Line")}

    def shot(name):
        if not RHI:
            return
        path = RESULTS / (name + ".png")
        path.unlink(missing_ok=True)
        requested = viewport_capture.request(game, path, controller, (1280, 720))
        while not path.is_file() or path.stat().st_size < 24:
            yield from wait(f"capturing {name}")
        result["shots"][name] = viewport_capture.verify(path, requested)

    def begin():
        nonlocal game, pawn, controller, car, radio
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and u.GameplayStatics.get_all_actors_with_tag(game, "car:radio"):
                break
            yield from wait("starting the ordinary map")
        controller = pawn.get_controller()
        car, = u.GameplayStatics.get_all_actors_with_tag(game, "car:controller")
        radio, = u.GameplayStatics.get_all_actors_with_tag(game, "car:radio")
        while not get("Recalled"):
            yield from wait("the radio reading its save")
        yield from seconds(1)

    def sit():
        """Through the passenger door into the seat (test_car.py's place and aim)."""
        seat = next(i for i, s in enumerate(SPEC["seats"]) if not s["driver"])
        row, t = SPEC["seats"][seat], car.get_actor_transform()
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        at = t.transform_location(u.Vector(SPEC["doors"][row["door"]]["hinge"][0] - 90, row["side"] * 190, 0))
        pawn.set_actor_location(u.Vector(at.x, at.y, car.get_actor_location().z + half + 3), False, True)
        yield from seconds(.4)
        if car.get_editor_property("DoorTarget")[row["door"]] < .5:
            yield from press(f"car:door-pick{row['door']}")
            yield from seconds(.8)
        eye = t.transform_location(u.Vector(row["eye"][0] + 20, row["eye"][1], row["eye"][2]))
        controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(controller.player_camera_manager.get_camera_location(), eye))
        yield from seconds(.2)
        yield from press_counted(game, controller)
        yield from seconds(1)
        require(car.get_editor_property("Aboard"), "E at the open door must sit in the passenger seat")
    try:
        yield from begin()
        result["asleep"] = round(get("Glow"), 3)
        for _ in range(3):  # to our door at once
            if car.get_editor_property("State") == 2:
                break
            car.call_method("Call")
            yield from seconds(1)
            car.set_editor_property("D", car.get_editor_property("Length") - 200)
            for _ in range(40):
                car.call_method("Place")
            while car.get_editor_property("State") == 1:
                yield from wait("the car stopping at our door")
        yield from sit()
        result["awake"] = round(get("Glow"), 3)
        require(result["asleep"] < .01 and result["awake"] > .85, "The screens light as a door opens")
        result["cabinSeated"] = cabin()
        require(result["cabinSeated"] > .98, "Seated beside the open door the rain is let in")
        yield from aim("car:radio-pick-play")
        yield from shot("radio-map")
        yield from press("car:radio-pick-play")
        result["playing"], result["openDoor"] = state(), heard()
        yield from seconds(3)
        yield from shot("radio-playing")
        voice = get("Voice")
        result["voice"] = voice and {"playing": voice.is_playing(), "sound": voice.sound.get_name(), "on": voice.get_attach_parent().get_owner() == radio}
        require(not SOUND or (voice and result["voice"]["playing"] and result["voice"]["on"]), "With sound the car must have a playing voice at its screen")
        result["homeDuck"] = sonos().get_editor_property("CarDuck")
        require(result["playing"]["playing"] and result["playing"]["stat"] == 1 and C["channels"][0]["tracks"][0]["title"] in result["playing"]["line"]
                and result["openDoor"] == web("inside") and abs(result["homeDuck"] - R["duckHouse"]) < 1e-4, "E on the screen must play the first channel, clear inside")
        yield from press("car:radio-pick-next")
        result["next"] = state()
        yield from press("car:radio-pick-prev")
        yield from press("car:radio-pick-prev")
        result["prev"] = state()
        last = len(C["channels"]) - 1
        require(result["next"]["channel"] == 1 and result["prev"]["channel"] == last and result["prev"]["stat"] == 4, "The arrows change channel, round the end")
        yield from seconds(1)
        yield from shot("radio-last-channel")
        # a finished recording: the channel's next one
        wave = get("Wave")
        radio.set_editor_property("Started", get("Started") - get("Durations")[wave])
        yield from seconds(.5)
        result["after"] = [wave, get("Wave")]
        require(get("Wave") != wave or len(C["channels"][last]["tracks"]) == 1, "The channel's next recording must follow")
        # out of the car, the doors open and shut
        u.SystemLibrary.execute_console_command(game, "Input.+key SpaceBar 1", controller)
        yield from seconds(.1)
        u.SystemLibrary.execute_console_command(game, "Input.-key SpaceBar", controller)
        yield from seconds(1)
        result["cabinOutside"] = cabin()
        require(result["cabinOutside"] == -1, "Out of the car the weather is the street's")
        # the rain on its sheet metal by the distance (rainsurface.js metalNearness)
        ears = next(x for x in pawn.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenAudio_C")
        keep, metal = pawn.get_actor_location(), {}
        for away in (30, 100, 200, 300, 450):
            side = car.get_actor_transform().transform_location(u.Vector(0, R["rain"]["half"][1] + away, 0))
            pawn.set_actor_location(u.Vector(side.x, side.y, keep.z), False, True)
            yield from seconds(.15)
            here = car.get_actor_transform().inverse_transform_location(pawn.get_actor_location())
            out = [max(0, abs(v) - h) for v, h in zip((here.x, here.y), R["rain"]["half"])]
            t = min(1, (out[0] ** 2 + out[1] ** 2) ** .5 / R["rain"]["near"])
            metal[away] = [round(ears.get_editor_property("CarMetal"), 3), round(1 - t * t * (3 - 2 * t), 3)]
        pawn.set_actor_location(keep, False, True)
        yield from seconds(.5)
        result["rainMetal"] = metal
        require(all(abs(a - b) < .06 for a, b in metal.values()) and metal[30][0] > .9 and metal[450][0] == 0, f"The rain rings on the car by the distance: {metal}")
        result["outside"] = [car.get_editor_property("Aboard"), heard()]
        require(result["outside"] == [False, web("open")], "Outside it is heard through the open door")
        doors = car.get_editor_property("DoorTarget")
        for i in range(4):
            doors[i] = 0.0
        car.set_editor_property("DoorTarget", doors)
        yield from seconds(1.5)
        result["shut"] = [heard(), round(sonos().get_editor_property("CarDuck"), 3)]
        require(result["shut"] == [web("shut"), 1.0], "The shut doors muffle it, and the speakers at home are back")
        # a new visit: the same channel plays on, nothing counted
        yield from seconds(1)
        before = state()
        LEVELS.editor_request_end_play()
        while EDITOR.get_game_world():
            yield from wait("ending the visit")
        yield from begin()
        result["restored"] = state()
        require(result["restored"]["playing"] and result["restored"]["channel"] == before["channel"] and result["restored"]["songs"] == 0
                and result["restored"]["stat"] == before["stat"], "A new visit plays the same channel and counts nothing")
        yield from sit()
        yield from press("car:radio-pick-play")
        result["stopped"] = [get("Playing"), get("Screen").is_visible()]
        require(result["stopped"] == [False, False], "E on the middle stops the music and shows the map")
        yield from press("car:radio-pick-play")
        require(get("Playing"), "It must play again")
        car.call_method("Call")  # shuts the doors, then drives home
        end = u.GameplayStatics.get_time_seconds(game) + 10
        while get("Playing"):
            require(u.GameplayStatics.get_time_seconds(game) < end, "The music must stop as the car sets off")
            yield from wait("the car setting off")
        result["setsOff"] = car.get_editor_property("State")
        require(result["setsOff"] == 3, "It stops when the car leaves, not before")
        u.log("LUNDEN_CAR_RADIO_PIE_OK " + json.dumps(result)[:1500])
    finally:
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, EDITOR)
