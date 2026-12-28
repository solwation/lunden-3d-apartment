"""#3033: the parked bicycles' turning wheels and pedals, the jump over a crest and the "no safe place" line, on the
ordinary L_Lunden (-WithRhi).

A yard bike (build_yard_bicycle.py, yard_bicycle_ride.py) is mounted at its rack exit and ridden down its aisle: the
wheels turn by the distance over the wheel radius (bikeride.js stepBikeRide: wheel -= speed / R * dt), the crank turns
while pedalling and both pedals stay level with the frame. Then the bike is set on a test strip high above the map (a
narrow deck with a kicker ramp, spawned for this test only): W from rest up the ramp; over its top the ground falls
away faster than gravity and the bike takes off (bicycleTakeoff: at launchSpeed or more after rising at minLift or
more, with the last ground speed up, capped at maxLift), flies with the frame turning toward its path and lands on the
deck beyond; E in the air keeps the rider on and says "Här finns ingen säker plats att kliva av."; E on the narrow deck
(no ground either side) says it too and keeps the rider on when the place it was mounted from is gone; with that
place back (#2357, Player.bicycleSavePlace) E puts the rider down there, at the yard rack.
#3226: the steering. In the yard, with the bike's tick held, the steering pivot turned to steerMax right: the steered pieces
and the front wheel turn on it and the first-person hands stay on the turned grips (fixed in the steered frame, moved in
the bike's), pictured from above behind and from the saddle. On the test strip, D and then A turning on the spot steer the fork
to +steerMax and -steerMax (stepBikeRide: atan(wheelbase * yawRate / max(1.5, v)), never past steerMax), the pivot and
the front wheel showing SteerAngle, and back to straight once the turn stops. Writes Saved/BicycleMotion3033/result.json and pictures;
logs LUNDEN_BICYCLE_MOTION_PIE_OK.
"""

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/BicycleMotion3033"
MEASUREMENTS = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
CONTRACT = json.loads((PROJECT.parents[1] / "tools/unreal-engine/bicycle-contract.json").read_text(encoding="utf-8"))
NO_STAND = CONTRACT["texts"]["noStand"]
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
ACTORS = u.get_editor_subsystem(u.EditorActorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(420)
# the test strip, high over the map's middle (cm): a deck 0.4 m thick and 1.6 m wide along +x, a kicker ramp on it
STRIP = u.Vector(0, 0, 30000)
DECK = (-1500, 2500)
HALF_WIDTH = 80
RAMP = (0, 300, 45)  # start x, length, rise


def xyz(p):
    return [round(value, 2) for value in (p.x, p.y, p.z)]


def cube(name, centre, size, pitch=0.0):
    mesh = u.load_asset("/Engine/BasicShapes/Cube.Cube")
    actor = ACTORS.spawn_actor_from_class(u.StaticMeshActor, centre, u.Rotator(pitch=pitch))
    actor.set_actor_label(name)
    actor.static_mesh_component.set_static_mesh(mesh)
    actor.set_actor_scale3d(u.Vector(size[0] / 100, size[1] / 100, size[2] / 100))
    actor.tags = [u.Name("test:3033")]
    return actor


def strip():
    """The deck, the kicker and a side camera (editor world, before play; removed after)."""
    top = STRIP.z
    made = [cube("3033 deck", u.Vector((DECK[0] + DECK[1]) / 2, 0, top - 20), (DECK[1] - DECK[0], 2 * HALF_WIDTH, 40))]
    x0, length, rise = RAMP
    angle = math.degrees(math.atan2(rise, length))
    run = math.hypot(length, rise)
    centre_z = top + rise / 2 - 5 / math.cos(math.radians(angle)) + .5
    made.append(cube("3033 kicker", u.Vector(x0 + length / 2, 0, centre_z), (run, 2 * HALF_WIDTH, 10), angle))
    camera = ACTORS.spawn_actor_from_class(u.CameraActor, u.Vector(x0 + 250, 520, top + 120), u.Rotator(pitch=-6, yaw=-90))
    camera.set_actor_label("3033 side camera")
    camera.tags = [u.Name("test:3033"), u.Name("test:3033:camera")]
    camera.camera_component.set_editor_property("field_of_view", 70)
    made.append(camera)
    return made


@u.AutomationScheduler.add_latent_command
def bicycle_motion_test():
    source_world = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    if not source_world:
        raise RuntimeError("The composed map is required")
    sky, = u.GameplayStatics.get_all_actors_with_tag(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14.0, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    RESULTS.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    test_actors = strip()
    deadline = time.monotonic() + 400
    bike = next(b for b in MEASUREMENTS["interaction"]["bicycles"] if b["id"] == "yard-bicycle-0")
    result = {"engine": u.SystemLibrary.get_engine_version(), "bike": bike["id"], "shots": {}, "contract": {
        "motion": CONTRACT["motion"], "turn": CONTRACT["turn"]}}
    world = rider = controller = None

    def wait(reason):
        if time.monotonic() > deadline:
            raise RuntimeError(f"Timed out while {reason}: {json.dumps(result)[:1500]}")
        yield

    def frames(seconds, minimum=0):
        end = u.GameplayStatics.get_time_seconds(world) + seconds
        while minimum > 0 or u.GameplayStatics.get_time_seconds(world) < end:
            minimum -= 1
            yield from wait("waiting for game frames")

    def require(ok, message):
        if not ok:
            raise RuntimeError(message)

    def tagged(tag):
        return u.GameplayStatics.get_all_actors_with_tag(world, tag)

    def play():
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and u.GameplayStatics.get_all_actors_with_tag(game, f"bicycle:{bike['id']}"):
                return game, pawn, pawn.get_controller()
            yield from wait("starting the ordinary map")

    def input_key(name, seconds, minimum=0, observe=None):
        u.SystemLibrary.execute_console_command(world, f"Input.+key {name} 1", controller)
        try:
            for frame in frames(seconds, minimum):
                if observe and observe():
                    break
                yield frame
        finally:
            u.SystemLibrary.execute_console_command(world, f"Input.-key {name}", controller)
        yield from frames(.1, 2)

    def trace_down(point, ignore):
        response = u.SystemLibrary.line_trace_single(world, point + u.Vector(0, 0, 60), point - u.Vector(0, 0, 400),
                                                    u.TraceTypeQuery.ECC_VISIBILITY, False, ignore, u.DrawDebugTrace.NONE, True)
        if isinstance(response, tuple):
            response = response[-1] if response[0] else None
        data = response.to_tuple() if response else None
        return data[4].z if data and data[0] else None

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

    def off_by(a, b):
        """degrees between two rotations' forward vectors"""
        f, g = u.MathLibrary.get_forward_vector(a), u.MathLibrary.get_forward_vector(b)
        return round(math.degrees(math.acos(max(-1.0, min(1.0, f.x * g.x + f.y * g.y + f.z * g.z)))), 3)

    def said():
        tasks = next(c for c in controller.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenTasks_C")
        return [str(s) for s in tasks.get_editor_property("Said")]

    try:
        world, rider, controller = yield from play()
        with viewport_capture.scripted_look(controller):
            yield from frames(.6)
            cycle, = tagged(f"bicycle:{bike['id']}")
            get = cycle.get_editor_property
            pose = get("Bike")
            wheels, crank, pedals = list(get("Wheels")), get("Crank"), list(get("Pedals"))
            require(len(wheels) == 2 and crank and len(pedals) == 2, "the bike has no wheel, crank or pedal pivots")
            copies = list(get("RideParts"))
            result["pieces"] = sorted(str(a.get_actor_label()) for a in copies)
            on_pivot = {p.get_name(): sum(1 for a in copies if a.get_attach_parent_actor() == p) for p in wheels + [crank] + pedals}
            result["piecesOnPivots"] = on_pivot
            require(all(n >= 1 for n in on_pivot.values()), f"every pivot must carry its pieces: {on_pivot}")
            departure, home = u.Vector(*bike["departure"]), u.Vector(*bike["home"])
            out = departure - home
            out.z = 0
            out = out / max(out.length(), 1)
            half = rider.capsule_component.get_scaled_capsule_half_height()
            rider.set_actor_location(departure + out * 45 + u.Vector(0, 0, half + 12), False, True)
            rider.character_movement.stop_movement_immediately()
            yield from frames(.6)
            controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(
                controller.player_camera_manager.get_camera_location(), u.Vector(*bike["pick"])))
            yield from frames(.15)
            yield from input_key("E", .075)
            require(get("Active"), "E did not mount the yard bike")
            ignore = [rider] + list(get("TraceIgnore"))

            # 1. the yard aisle: turning wheels and pedals
            samples = []

            def watch():
                feet, bike_rot = get("Feet"), pose.get_actor_rotation()
                level = [off_by(p.get_actor_rotation(), bike_rot) for p in pedals]
                wheel = u.Rotator(pitch=math.degrees(get("WheelAngle")))
                samples.append({"t": round(u.GameplayStatics.get_time_seconds(world), 3), "feet": xyz(feet), "speed": round(get("Speed"), 1),
                                "wheel": get("WheelAngle"), "crank": get("CrankAngle"), "crankRate": round(get("CrankRate"), 3),
                                "wheelPivotOffDeg": [off_by(w.root_component.get_editor_property("relative_rotation"), wheel) for w in wheels],
                                "pedalOffLevelDeg": level, "airborne": get("Airborne"), "pitch": round(get("Pitch"), 2), "vy": round(get("Vy"), 1)})
            heading = get("Heading")
            side = u.Vector(-out.y, out.x, 0)
            way = side if bike["yaw"] in (0, -180, 180) else out
            controller.set_control_rotation(u.Rotator(pitch=-55, yaw=math.degrees(math.atan2(way.y, way.x))))
            yield from frames(.2)
            yield from input_key("W", 1.6, 4, watch)
            result["view"] = {"bike": xyz(pose.get_actor_location()), "rider": xyz(rider.get_actor_location()),
                              "camera": xyz(controller.player_camera_manager.get_camera_location()),
                              "copies": [[c.get_actor_label(), c.get_editor_property("hidden"), xyz(c.get_actor_location()),
                                          c.get_actor_hidden_in_game() if hasattr(c, "get_actor_hidden_in_game") else None,
                                          str(c.static_mesh_component.get_editor_property("visible"))] for c in copies]}
            yield from shot("unreal-yard-pedals-riding")
            # a side picture of the ridden bike from its right (the chain side), as the web's
            camera, = tagged("test:3033:camera")
            feet, h = get("Feet"), math.radians(get("Heading"))
            spot = u.Vector(feet.x - math.sin(h) * 320, feet.y + math.cos(h) * 320, feet.z + 100)
            camera.set_actor_location_and_rotation(spot, u.MathLibrary.find_look_at_rotation(spot, u.Vector(feet.x, feet.y, feet.z + 45)), False, True)
            # (the first-person hands follow the view: hidden for the outside pictures; no motion blur in them)
            rider.set_actor_hidden_in_game(True)
            u.SystemLibrary.execute_console_command(world, "r.MotionBlurQuality 0", controller)
            controller.set_view_target_with_blend(camera, 0)
            yield from frames(.2, 3)
            yield from shot("unreal-yard-bike-side")
            # #3226: the handlebar turned to steerMax right with the ride's tick held (a still pose for the pictures and the
            # hands' check): the steered pieces and the front wheel on the steering pivot, the hands on the turned grips
            most = math.degrees(CONTRACT["turn"]["steerMax"])
            steer_pivot, steer_frame = get("Steer"), get("SteerFrame")
            require(steer_pivot and steer_frame, "the bike has no steering pivot or steered frame")
            on_steer = sorted(str(a.get_actor_label()) for a in copies if a.get_attach_parent_actor() == steer_pivot)
            front_wheel = wheels[1]
            result["steerPieces"] = {"onSteer": on_steer, "frontWheelParent": str(front_wheel.get_attach_parent_actor().get_actor_label())}
            require(on_steer and front_wheel.get_attach_parent_actor() == steer_pivot,
                    f"the steered pieces and the front wheel must hang on the steering pivot: {result['steerPieces']}")
            hand = next(c for c in rider.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C")
            right_hand = list(hand.get_editor_property("HandParts"))[0]

            def hand_in(actor):
                return xyz(actor.get_actor_transform().inverse_transform_location(right_hand.get_world_location()))
            cycle.set_actor_tick_enabled(False)
            controller.set_view_target_with_blend(rider, 0)
            rider.set_actor_hidden_in_game(False)
            yield from frames(.2, 3)
            straight = {"inSteered": hand_in(steer_frame), "inBike": hand_in(pose)}
            steer_pivot.set_actor_relative_rotation(u.Rotator(roll=0, pitch=0, yaw=most), False, True)
            yield from frames(.2, 3)
            turned = {"inSteered": hand_in(steer_frame), "inBike": hand_in(pose)}
            front_turn = (front_wheel.get_actor_rotation().yaw - pose.get_actor_rotation().yaw + 180) % 360 - 180
            moved = lambda a, b: round(math.dist(a, b), 2)
            result["steerHands"] = {"straight": straight, "turned": turned, "mode": hand.get_editor_property("ActiveHandMode"),
                                    "inSteeredMovedCm": moved(straight["inSteered"], turned["inSteered"]),
                                    "inBikeMovedCm": moved(straight["inBike"], turned["inBike"]), "frontWheelYawDeg": round(front_turn, 2)}
            h3226 = result["steerHands"]
            require(abs(front_turn - most) < .5, f"the front wheel must turn with the steering pivot: {h3226}")
            require(h3226["mode"] == 1 and h3226["inSteeredMovedCm"] < 1.0 and h3226["inBikeMovedCm"] > 6.0,
                    f"the hands must stay on the turned grips: {h3226}")
            cm_ = controller.player_camera_manager
            look = cm_.get_camera_rotation()
            # (the web halves of the pictures: docs/verification/3226/web-shots.cjs)
            result["steerViews"] = {"bike": {"at": xyz(pose.get_actor_location()), "heading": round(get("Heading"), 3),
                                             "pitch": round(get("Pitch"), 3), "steerDeg": round(most, 3)},
                                    "riding": {"camera": xyz(cm_.get_camera_location()), "pitch": round(look.pitch, 3),
                                               "yaw": round(look.yaw, 3), "fov": round(cm_.get_fov_angle(), 2)}}
            yield from shot("unreal-steer-riding")
            rider.set_actor_hidden_in_game(True)
            # (from behind on the left and above: the yard bike faces Hus L's wall)
            ahead = u.Vector(feet.x - math.cos(h) * 140 + math.sin(h) * 120, feet.y - math.sin(h) * 140 - math.cos(h) * 120, feet.z + 190)
            camera.set_actor_location_and_rotation(ahead, u.MathLibrary.find_look_at_rotation(
                ahead, u.Vector(feet.x + math.cos(h) * 35, feet.y + math.sin(h) * 35, feet.z + 55)), False, True)
            controller.set_view_target_with_blend(camera, 0)
            yield from frames(.2, 3)
            look = camera.get_actor_rotation()
            result["steerViews"]["above"] = {"camera": xyz(ahead), "pitch": round(look.pitch, 3), "yaw": round(look.yaw, 3),
                                             "fov": camera.camera_component.get_editor_property("field_of_view")}
            yield from shot("unreal-steer-above")
            cycle.call_method("StraightenSteer")
            cycle.set_actor_tick_enabled(True)
            controller.set_view_target_with_blend(rider, 0)
            camera.set_actor_location_and_rotation(u.Vector(RAMP[0] + 250, 520, STRIP.z + 120), u.Rotator(pitch=-6, yaw=-90), False, True)
            unwrap = lambda a, b: (b - a + math.pi) % (2 * math.pi) - math.pi
            turned = sum(unwrap(a["wheel"], b["wheel"]) for a, b in zip(samples, samples[1:]))
            travelled = sum(math.dist(a["feet"][:2], b["feet"][:2]) for a, b in zip(samples, samples[1:]))
            cranked = sum(unwrap(a["crank"], b["crank"]) for a, b in zip(samples, samples[1:]))
            expected = -travelled / CONTRACT["turn"]["wheelRadiusCm"]
            result["yard"] = {"travelledCm": round(travelled, 1), "wheelTurnedRad": round(turned, 3), "expectedRad": round(expected, 3),
                              "crankTurnedRad": round(cranked, 3), "maxPedalOffLevelDeg": max(max(s["pedalOffLevelDeg"]) for s in samples),
                              "samples": samples[::6]}
            # (stepBikeRide turns the wheels by the frame's end speed, the travel follows the frame's mean speed: a few % apart
            # while speeding up)
            require(travelled > 150 and abs(turned - expected) < .05 * abs(expected) + .05,
                    f"the wheels must turn by the distance over the wheel radius: {result['yard']}")
            require(cranked > 1.0, f"the crank must turn while pedalling: {result['yard']}")
            require(result["yard"]["maxPedalOffLevelDeg"] < .5, f"the pedals must stay level: {result['yard']}")
            # the wheel pivots show the ride's angle (Unreal pitch = the web's wheel angle; the crank turns the wheels' way)
            last = samples[-1]
            require(max(max(s["wheelPivotOffDeg"]) for s in samples) < .5,
                    f"the wheel pivots must turn by WheelAngle: {last}")

            # 1b. #3226: steering on the test strip (open all round): D, then A, turning on the spot, then straight again
            top = STRIP.z
            start = u.Vector(DECK[0] + 150, 0, top)
            rider.set_actor_location(start + u.Vector(0, 0, get("CentreHeight")), False, True)
            require(cycle.call_method("TryRideStep", (start, 0.0, 0.0)), "the bike could not stand on the test deck")
            cycle.set_editor_property("Speed", 0.0)
            cycle.set_editor_property("SteerHeading", get("Heading"))
            controller.set_control_rotation(u.Rotator(pitch=-30, yaw=0))
            yield from frames(.3)
            steering = []

            def watch_steer():
                rel = steer_pivot.root_component.get_editor_property("relative_rotation").yaw
                front_yaw = (front_wheel.get_actor_rotation().yaw - pose.get_actor_rotation().yaw + 180) % 360 - 180
                steering.append({"t": round(u.GameplayStatics.get_time_seconds(world), 3), "steer": round(get("SteerAngle"), 3),
                                 "pivotYaw": round(rel, 3), "frontYaw": round(front_yaw, 3), "heading": round(get("Heading"), 2),
                                 "speed": round(get("Speed"), 1)})
            phases = {}
            for key, label in (("D", "right"), ("A", "left")):
                steering.clear()
                yield from input_key(key, 1.0, 6, watch_steer)
                phases[label] = {"final": steering[-1], "maxAbsSteer": max(abs(s["steer"]) for s in steering),
                                 "maxPivotOff": max(abs(s["pivotYaw"] - s["steer"]) for s in steering),
                                 "maxFrontOff": max(abs(s["frontYaw"] - s["steer"]) for s in steering),
                                 "turnedDeg": round((steering[-1]["heading"] - steering[0]["heading"] + 180) % 360 - 180, 2),
                                 "samples": steering[::3]}
            steering.clear()
            yield from frames(.8, 6)
            watch_steer()
            phases["released"] = steering[-1]
            result["steering"] = {"steerMaxDeg": round(most, 3), **phases}
            for label, sign in (("right", 1), ("left", -1)):
                p3226 = phases[label]
                require(p3226["maxAbsSteer"] <= most + .01 and abs(p3226["final"]["steer"] - sign * most) < 1.0 and sign * p3226["turnedDeg"] > 45,
                        f"turning {label} on the spot must steer the fork to {sign * most:.1f} deg and no further: {json.dumps(p3226)[:1200]}")
                require(p3226["maxPivotOff"] < .1 and p3226["maxFrontOff"] < .5,
                        f"the steering pivot and the front wheel must show SteerAngle: {json.dumps(p3226)[:1200]}")
            require(abs(phases["released"]["steer"]) < 1.0, f"the fork must come back straight once the turn stops: {phases['released']}")

            # 2. the test strip: a crest jump
            start = u.Vector(DECK[0] + 150, 0, top)
            rider.set_actor_location(start + u.Vector(0, 0, get("CentreHeight")), False, True)
            require(cycle.call_method("TryRideStep", (start, 0.0, 0.0)), "the bike could not stand on the test deck")
            cycle.set_editor_property("Speed", 0.0)
            controller.set_control_rotation(u.Rotator(pitch=-10, yaw=0))
            yield from frames(.3)
            samples.clear()
            flight = {"refusedInAir": None}

            def in_air():
                watch()
                s = samples[-1]
                s["clearance"] = None
                ground = trace_down(u.Vector(*s["feet"]), ignore)
                if ground is not None:
                    s["clearance"] = round(s["feet"][2] - ground, 1)
                if s["airborne"] and flight["refusedInAir"] is None:
                    before = len(said())
                    cycle.call_method("Dismount")
                    flight["refusedInAir"] = {"stillRiding": bool(get("Active")), "said": said()[before:]}
                return False
            camera, = tagged("test:3033:camera")
            yield from input_key("W", 4.5, 8, in_air)
            ramp_end = RAMP[0] + RAMP[1]
            # (the kicker's leading edge is a small kink too: the web's rule hops the bike a few millimetres there)
            hops = [s for s in samples if s["airborne"] and s["feet"][0] < ramp_end - 40]
            launch = next((i for i, s in enumerate(samples) if s["airborne"] and s["feet"][0] >= ramp_end - 40), None)
            air = [s for s in samples[launch:] if s["airborne"]] if launch is not None else []
            result["jump"] = {"samples": samples[::2], "airFrames": len(air),
                              "launchSpeedCm": samples[launch]["speed"] if launch is not None else None,
                              "launchVyCm": samples[launch]["vy"] if launch is not None else None,
                              "maxClearanceCm": max((s["clearance"] or 0) for s in air) if air else 0,
                              "maxAirPitch": max((s["pitch"] for s in air), default=0), "minAirPitch": min((s["pitch"] for s in air), default=0),
                              "landedAtX": next((s["feet"][0] for s in samples[launch:] if not s["airborne"]), None) if launch is not None else None,
                              "refusedInAir": flight["refusedInAir"],
                              "hopsBeforeTop": [{"x": s["feet"][0], "clearance": s["clearance"]} for s in hops]}
            j = result["jump"]
            require(launch is not None and j["launchSpeedCm"] >= CONTRACT["motion"]["launchSpeedCm"] - 30,
                    f"the bike must take off over the kicker at launch speed: {json.dumps(j)[:1500]}")
            require(samples[launch]["feet"][0] < ramp_end + 80 and 0 < j["launchVyCm"] <= CONTRACT["motion"]["maxLiftCm"],
                    f"the take-off must be at the ramp's top with the ground's rise: {json.dumps(j)[:1200]}")
            require(j["maxClearanceCm"] > 20 and j["landedAtX"] and j["landedAtX"] > ramp_end + 80,
                    f"the bike must fly clear of the deck and land beyond the ramp: {json.dumps(j)[:1500]}")
            require(j["refusedInAir"] and j["refusedInAir"]["stillRiding"] and NO_STAND in j["refusedInAir"]["said"],
                    f"E in the air must keep the rider on and say the web's line: {j['refusedInAir']}")
            final = samples[-1]
            require(not final["airborne"] and abs(final["feet"][2] - top) < 3, f"the bike must end on the deck: {final}")

            # a side picture of a flight (the same strip, the camera beside the ramp's top)
            rider.set_actor_location(start + u.Vector(0, 0, get("CentreHeight")), False, True)
            cycle.call_method("TryRideStep", (start, 0.0, 0.0))
            cycle.set_editor_property("Speed", 0.0)
            controller.set_control_rotation(u.Rotator(pitch=-10, yaw=0))
            yield from frames(.3)
            controller.set_view_target_with_blend(camera, 0)
            # W stays held through the riding picture so the bike keeps its launch speed
            u.SystemLibrary.execute_console_command(world, "Input.+key W 1", controller)
            try:
                while get("Feet").x < RAMP[0] - 40:
                    yield from wait("riding toward the kicker")
                yield from shot("unreal-strip-riding-side")
                while not (get("Airborne") and get("Feet").x > ramp_end + 30) and get("Feet").x < ramp_end + 400:
                    yield from wait("the pictured flight")
                u.SystemLibrary.execute_console_command(world, "slomo 0.02", controller)
            finally:
                u.SystemLibrary.execute_console_command(world, "Input.-key W", controller)
            if get("Airborne"):
                result["jumpPicture"] = {"feet": xyz(get("Feet")), "pitch": get("Pitch"), "crank": get("CrankAngle")}
                yield from shot("unreal-strip-jump-side")
            u.SystemLibrary.execute_console_command(world, "slomo 1", controller)
            while get("Airborne"):
                yield from wait("landing after the picture")
            controller.set_view_target_with_blend(rider, 0)
            rider.set_actor_hidden_in_game(False)
            yield from frames(.5)

            # 3. E on the narrow deck: no ground either side. With the place the rider got on taken away (#2357:
            # Player.bicycleSavePlace finds no clear ground there) the rider stays on and hears the web's line; with it
            # back, E puts the rider down where they got on at the yard rack (dismountBicycle: bikeStanding() ?? savePlace)
            saved = get("MountFrom")
            saved = u.Vector(saved.x, saved.y, saved.z)  # (a copy: the property's struct reads through to the actor)
            cycle.set_editor_property("MountFrom", u.Vector(saved.x, saved.y, saved.z + 5000))
            before = len(said())
            yield from input_key("E", .075)
            cycle.set_editor_property("MountFrom", saved)
            result["deckDismount"] = {"stillRiding": bool(get("Active")), "said": said()[before:]}
            require(get("Active") and NO_STAND in result["deckDismount"]["said"],
                    f"E with no safe side and no saved place must keep the rider on and say the web's line: {result['deckDismount']}")
            yield from input_key("E", .075)
            stood = rider.get_actor_location()
            result["deckSavedDismount"] = {"dismounted": not get("Active"), "stoodAt": xyz(stood), "savedPlace": xyz(saved),
                                           "fromSavedCm": round(u.Vector(stood.x - saved.x, stood.y - saved.y, 0).length(), 2)}
            d = result["deckSavedDismount"]
            require(d["dismounted"] and d["fromSavedCm"] < 3 and abs(stood.z - saved.z) < 5,
                    f"E with no safe side must put the rider down where they got on (bicycleSavePlace): {d}")
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_BICYCLE_MOTION_PIE_OK")
    finally:
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, EDITOR)
        for actor in test_actors:
            ACTORS.destroy_actor(actor)
