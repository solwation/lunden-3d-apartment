"""#3039: our car on the ordinary L_Lunden (-WithRhi), from the ordinary game camera.

The car stands in its stall (build_car.py; export-car.js samples the web's routes). In the hall E opens the key
cabinet, and E on the key inside calls the car; it backs out of the stall, opens the garage door and drives round to our door, where it
stops at the web's last point. Outside: E on the passenger door opens it, E on the seat sits down; the key (called here
as another visitor would press it) shuts the door and the car drives back into the stall with the passenger on the seat
the whole way; Space gets up out of the car (beside its door, else behind or in front of it).
#3229: the sounds' state (the test runs -nosound): the key beeps, the hum runs from setting off until it stops with its
whine eased towards move()'s 220 + 70 x speed Hz, and a door sounds as it opens and as the key shuts it.
#3229: the lamps and the steering wheel: by day the reverse lamps while it backs out, the brake lamps on stopping, no
headlights, the blinkers as it stops; the wheel turns in the bends and centres when it stands. At night (after the ride)
the headlights light while it drives out again. Pictures: the wheel turned from the passenger seat, and the car backing out
and driving at night. Writes Saved/Car3039/result.json and pictures; logs LUNDEN_CAR_PIE_OK.
"""

import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation
from pie_input import press_counted  # noqa: E402
import viewport_capture

WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/Car3039"
SPEC = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["car"]
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(1600)


def vec(p):
    return u.Vector(p[0], p[1], p[2])


def xyz(p):
    return [round(value, 1) for value in (p.x, p.y, p.z)]


@u.AutomationScheduler.add_latent_command
def car_test():
    source_world = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    if not source_world:
        raise RuntimeError("The composed map is required")
    sky, = u.GameplayStatics.get_all_actors_with_tag(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14.0, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    RESULTS.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    deadline = time.monotonic() + 1560
    result = {"engine": u.SystemLibrary.get_engine_version(), "shots": {}}
    world = pawn = controller = car = None

    def wait(reason):
        if time.monotonic() > deadline:
            raise RuntimeError(f"Timed out while {reason}: {json.dumps(result)[:1500]}")
        yield

    def now():
        return u.GameplayStatics.get_time_seconds(world)

    def frames(seconds, minimum=0):
        end = now() + seconds
        while minimum > 0 or now() < end:
            minimum -= 1
            yield from wait("waiting for game frames")

    def require(ok, message):
        if not ok:
            raise RuntimeError(message)

    def tagged(tag):
        return u.GameplayStatics.get_all_actors_with_tag(world, tag)

    def prop(name):
        return car.get_editor_property(name)

    def play():
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            who = u.GameplayStatics.get_player_character(game, 0) if game else None
            if who and u.GameplayStatics.get_all_actors_with_tag(game, "car:controller"):
                return game, who, who.get_controller()
            yield from wait("starting the ordinary map")

    def aim(target):
        camera = controller.player_camera_manager
        controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), target))
        yield from frames(.15, 2)

    def press(name, seconds=.1):
        u.SystemLibrary.execute_console_command(world, f"Input.+key {name} 1", controller)
        try:
            yield from frames(seconds, 2)
        finally:
            u.SystemLibrary.execute_console_command(world, f"Input.-key {name}", controller)
        yield from frames(.1, 2)

    def stand_at(location, look):
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(location + u.Vector(0, 0, half + 3), False, True)
        yield from frames(.3, 3)
        yield from aim(look)

    def shot(name):
        if not RHI:
            return
        path = RESULTS / (name + ".png")
        path.unlink(missing_ok=True)
        requested = viewport_capture.request(world, path, controller, (1280, 720))
        while not path.is_file() or path.stat().st_size < 24:
            yield from wait(f"capturing {name}")
        result["shots"][name] = viewport_capture.verify(path, requested)
        yield from frames(.15, 4)

    def rest():
        return next(c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenRest_C")

    def until(check, reason, limit):
        end = now() + limit
        while not check():
            require(now() < end, f"{reason} within {limit} s of game time: {json.dumps(result)[:1500]}")
            yield from wait(reason)

    try:
        world, pawn, controller = yield from play()
        car, = tagged("car:controller")
        yield from frames(.5, 5)
        stall = vec(SPEC["routes"]["garageIn"]["points"][-1])
        result["stallErrorCm"] = round((car.get_actor_location() - stall).length(), 2)
        require(prop("State") == 0 and result["stallErrorCm"] < 1, f"the car must stand in its stall: {result}")

        # the hall (#3229): E opens the key cabinet (the key is not pressed through its shut door), E on the key inside
        # then presses it and calls the car
        key = vec(SPEC["key"]["at"])
        yield from stand_at(u.Vector(key.x, key.y + 75, 0), key)  # (L1007's floor at 0; the cabinet faces +Y)
        result["keyReachShut"] = prop("KeyReach")
        yield from press_counted(world, controller)  # (one press: holding E over a slow frame presses twice, pie_input.py)
        yield from frames(0.9)
        result["cabinetOpened"] = [prop("KeyReach"), prop("Calls")]
        cab = prop("Cabinet")
        result["cabinet"] = cab and {"open": cab.get_editor_property("TargetOpen"), "changes": cab.get_editor_property("ChangeCount"),
                                     "sound": cab.get_editor_property("OpenSound").get_name(),
                                     "at": xyz(cab.get_actor_location()), "yaw": round(cab.get_actor_rotation().yaw, 1),
                                     "openYaw": round(cab.get_editor_property("OpenRotation").yaw, 1)}
        require(not result["keyReachShut"] and result["cabinetOpened"] == [True, 0] and result["cabinet"]["changes"] == 1
                and result["cabinet"]["sound"] == "SW_LundenLidOpen",
                f"E must open the key cabinet first, the key then reachable and not yet pressed: {result}")
        yield from stand_at(u.Vector(key.x - 12, key.y + 42, 0), key)  # (about the web picture's view; the eye is the pawn's)
        yield from shot("key-cabinet-open")
        yield from stand_at(u.Vector(key.x, key.y + 75, 0), key)
        stats_c = next((x for x in controller.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenStats_C"), None)
        called = lambda: int(stats_c.call_method("LoadStats").get_editor_property("Counters").get("car", 0)) if stats_c else -1  # noqa: E731
        called0 = called()
        yield from press_counted(world, controller)
        result["calls"] = prop("Calls")
        result["stateAfterKey"] = prop("State")
        require(result["calls"] == 1 and result["stateAfterKey"] == 1, f"E on the key must call the car out: {result}")
        result["beeps"] = prop("Beeps")
        result["humAfterKey"] = [prop("Humming"), prop("HumStarts")]
        require(result["beeps"] == 1 and result["humAfterKey"] == [True, 1], f"the key must beep and the hum start: {result}")
        yield from press_counted(world, controller)  # (every press counts: the key beeps while the car drives, and nothing else happens)
        yield from frames(.3)
        result["secondPress"] = [prop("Beeps"), prop("State")]
        require(result["secondPress"] == [2, 1], f"the next E must press the key again: {result}")
        result["carCounted"] = called() - called0  # #2876: main.js bumps 'car' on every press of the key
        require(result["carCounted"] == 2, f"each press of the key must count `car` in the statistics: {result}")

        # it backs out, opens the garage door and drives to our door
        gate_opened = []
        control, = tagged("garage-control")

        hum = []
        lamps = {"reverse": 0.0, "brake": 0.0, "head": 0.0, "steer": 0.0}

        def watch_lamps():
            lamps["reverse"] = max(lamps["reverse"], prop("ReverseLevel") if prop("D") < prop("RevEnd") else 0.0)
            lamps["brake"] = max(lamps["brake"], prop("BrakeLevel"))
            lamps["head"] = max(lamps["head"], prop("HeadLevel"))
            lamps["steer"] = max(lamps["steer"], abs(prop("SteerAngle")))

        def gate_seen():
            watch_lamps()
            speed = prop("Speed") / 100
            if speed > 2:  # (the eased whine and tyres near move()'s targets once the speed holds: the closest frame)
                hum.append({"speedMs": round(speed, 2), "humHz": round(prop("HumHz"), 1), "targetHz": round(220 + 70 * speed, 1),
                            "tyreGain": round(prop("TyreGain"), 4), "targetGain": round(0.01 + 0.012 * speed, 4)})
            gate = control.get_editor_property("Gate")
            if gate and gate.get_editor_property("TargetOpen"):
                gate_opened.append(round(prop("D"), 1))
            return prop("State") == 2
        yield from until(gate_seen, "the car arriving at our door", 240)
        end = vec(SPEC["routes"]["garageOut"]["points"][-1])
        result["arrivalErrorCm"] = round((car.get_actor_location() - end).length(), 2)
        result["gateOpenedAtCm"] = gate_opened[0] if gate_opened else None
        require(result["arrivalErrorCm"] < 2 and gate_opened, f"the car must stop at our door after the garage door opened: {result}")
        hum.sort(key=lambda h: abs(h["humHz"] - h["targetHz"]))
        result["humDriving"] = hum[0] if hum else None
        require(hum and abs(hum[0]["humHz"] - hum[0]["targetHz"]) < 3 and abs(hum[0]["tyreGain"] - hum[0]["targetGain"]) < 0.002,
                f"the hum must follow the speed while it drives: {result}")
        result["humParked"] = [prop("Humming"), prop("HumStarts")]
        require(result["humParked"] == [False, 1], f"the hum must stop when it stops: {result}")
        result["blinkAtStop"] = round(prop("BlinkT"), 2)
        result["dayLamps"] = {k: round(v, 3) for k, v in lamps.items()}
        require(result["blinkAtStop"] > 0.5 and lamps["reverse"] > 0.9 and lamps["brake"] > 0.9 and lamps["head"] == 0
                and lamps["steer"] > 10, f"by day: the reverse and brake lamps, the blinkers, no headlights, the wheel turning: {result}")
        yield from frames(2.0)
        result["steerParked"] = round(prop("SteerAngle"), 2)
        require(abs(result["steerParked"]) < 1, f"the wheel must centre when it stands: {result}")

        # the picture pair's view: from the north-east, as the web's ?at=8,0 (yaw and pitch logged for the web capture)
        yield from stand_at(u.Vector(800, 0, end.z), car.get_actor_location() + u.Vector(0, 0, 80))
        view = controller.get_control_rotation()
        pitch = view.pitch - 360 if view.pitch > 180 else view.pitch
        camera = controller.player_camera_manager.get_camera_location()
        result["pairView"] = {"eyeCm": xyz(camera), "unrealYaw": round(view.yaw, 2), "pitch": round(pitch, 2),
                              "webAt": f"{camera.x / 100:.2f},{camera.y / 100:.2f},{(-90 - view.yaw) % 360:.1f},{pitch:.1f}"}
        yield from shot("car-pair-view")

        # the passenger door, then the passenger seat
        seat = next(i for i, s in enumerate(SPEC["seats"]) if not s["driver"])
        door = SPEC["seats"][seat]["door"]
        frame = car.get_actor_transform()
        outside = frame.transform_location(u.Vector(SPEC["doors"][door]["hinge"][0] - 90, SPEC["seats"][seat]["side"] * 190, 0))
        pick, = tagged(f"car:door-pick{door}")
        yield from stand_at(outside, pick.get_actor_location())
        yield from shot("car-at-our-door")
        yield from press_counted(world, controller)
        yield from frames(.8)
        result["doorAngle"] = round(prop("DoorAngle")[door], 3)
        require(prop("DoorTarget")[door] == 1 and result["doorAngle"] > .9, f"E must open the passenger door: {result}")
        result["doorOpenSounds"] = prop("DoorOpenSounds")
        require(result["doorOpenSounds"] == 1, f"the door must sound as it opens: {result}")
        turns = []
        for _ in range(2):  # E shuts it and opens it again: every press counts
            yield from aim(pick.get_actor_location())  # (its box swings with the door)
            yield from press_counted(world, controller)
            yield from frames(.8)
            turns.append(prop("DoorTarget")[door])
        result["doorPresses"] = turns
        require(turns == [0, 1], f"E on the open door must shut it, the next E open it: {result}")
        yield from shot("car-door-open")
        yield from stand_at(u.Vector(800, 0, end.z), car.get_actor_location() + u.Vector(0, 0, 80))
        yield from shot("car-pair-view-door")
        yield from stand_at(outside, pick.get_actor_location())
        eye = SPEC["seats"][seat]["eye"]
        yield from aim(frame.transform_location(u.Vector(eye[0] + 20, eye[1], eye[2])))  # (a little forward: clear of the rear door)
        yield from press_counted(world, controller)
        yield from frames(1.0)
        first = prop("FirstSeat")
        result["spot"] = rest().get_editor_property("Spot")
        result["doorAtSeat"] = prop("DoorTarget")[door]
        require(result["spot"] == first + seat, f"E at the open door must sit in the passenger seat: {result}")
        yield from shot("car-seated")

        # the key again (another visitor): the door shuts and it drives back into the stall, the passenger aboard
        car.call_method("Call")
        drift = []

        def riding():
            spot_eye = car.get_actor_transform().transform_location(vec(SPEC["seats"][seat]["eye"]))
            drift.append((controller.player_camera_manager.get_camera_location() - spot_eye).length())
            return prop("State") == 0
        shots = []

        steer_shot = []

        def ride_check():
            done = riding()
            if not shots and prop("State") == 3 and prop("D") > 2000:
                shots.append(1)
            return done
        yield from until(lambda: prop("State") == 3, "the doors shutting before it leaves", 5)
        result["doorShutSounds"] = prop("DoorShutSounds")
        require(result["doorShutSounds"] == 2 and prop("HumStarts") == 2, f"the key must shut the door with its sound, then hum: {result}")
        midway = False
        end_time = now() + 240
        while not ride_check():
            require(now() < end_time, f"the car must get back to its stall: {result}")
            if shots and not midway:
                midway = True
                yield from shot("car-riding")
            if not steer_shot and abs(prop("SteerAngle")) > 25:  # the wheel turned in a bend, from the passenger seat
                steer_shot.append(round(prop("SteerAngle"), 1))
                yield from aim(car.get_editor_property("SteerPivot").get_actor_location())
                yield from shot("car-steering")
            yield from wait("riding back")
        result["steerShotDeg"] = steer_shot[0] if steer_shot else None
        result["stallErrorAfterCm"] = round((car.get_actor_location() - stall).length(), 2)
        result["seatDriftCm"] = round(max(drift[5:] or [0]), 1)
        result["returns"] = prop("Returns")
        require(result["stallErrorAfterCm"] < 2 and result["returns"] == 1, f"the car must stop in its stall: {result}")
        require(result["seatDriftCm"] < 25, f"the passenger must stay on the seat while it drives: {result}")

        # Space gets up out of the car (in the narrow stall maybe behind it)
        yield from press("SpaceBar")
        yield from frames(1.0)
        result["spotAfter"] = rest().get_editor_property("Spot")
        local = car.get_actor_transform().inverse_transform_location(pawn.get_actor_location())
        result["standLocalCm"] = xyz(local)
        outside_car = abs(local.y) > SPEC["size"][1] / 2 or abs(local.x) > SPEC["size"][0] / 2
        require(result["spotAfter"] == -1 and outside_car, f"Space must get up out of the car: {result}")
        result["humAfterReturn"] = [prop("Humming"), prop("HumStarts")]
        require(result["humAfterReturn"] == [False, 2], f"the hum must stop in the stall: {result}")

        # night: the key again; the reverse and brake lamps backing out, then the headlights driving out
        game_sky, = tagged("lunden:sky")
        game_sky.set_editor_property("Hour", 22.5)
        yield from frames(1.0, 10)
        result["night"] = prop("Night")
        require(result["night"], f"22:30 must be night for the car (daylight < 0.35): {result}")
        frame = car.get_actor_transform()
        yield from stand_at(frame.transform_location(u.Vector(-300, -600, 0)), car.get_actor_location())
        car.call_method("Call")
        night = {"reverse": False, "head": False}
        end_time = now() + 120
        while not (night["reverse"] and night["head"]):
            require(now() < end_time, f"the night lamps must light: {result}")
            if not night["reverse"] and prop("ReverseLevel") > 0.9 and prop("D") < prop("RevEnd"):
                night["reverse"] = True
                yield from shot("car-night-reversing")
            if night["reverse"] and not night["head"] and prop("HeadLevel") > 0.9 and prop("D") > prop("RevEnd") + 300:
                night["head"] = True
            yield from wait("the night drive")
        # at our door, the key once more: off it goes with its headlights, seen from the web picture's car-local view
        yield from until(lambda: prop("State") == 2, "the car arriving at our door at night", 240)
        frame = car.get_actor_transform()
        yield from stand_at(frame.transform_location(u.Vector(700, -400, 0)), car.get_actor_location())
        car.call_method("Call")
        yield from until(lambda: prop("D") > 150 and prop("HeadLevel") > 0.9, "driving off at night with the headlights", 20)
        yield from aim(car.get_actor_location() + u.Vector(0, 0, 60))
        yield from shot("car-night-driving")
        result["nightLamps"] = {"head": round(prop("HeadLevel"), 3), "tail": round(prop("TailStrength"), 3), "led": round(prop("LedStrength"), 3)}
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_CAR_PIE_OK " + json.dumps(result)[:1500])
    finally:
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, EDITOR)
