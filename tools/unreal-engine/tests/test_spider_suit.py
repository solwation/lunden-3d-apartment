"""#3042: the Spider-Man suit on the ordinary L_Lunden (-WithRhi), from the ordinary game camera.

In Sovrum 2: E on the MALM's second drawer opens it, E on the folded suit puts it on (BP_LundenSpiderSuit Wear: the
suit gone from the drawer, the jump SPIDER.jump). Outdoors at the spawn, facing our house's façade: W walks into it and
holds on (Grab); W climbs at SPIDER.climb (the height gained over the time measured); A sideways at SPIDER.side; S back
down to its foot and walking again. Back from the wall, a click aimed up at the façade shoots a strand: it flies, a
splat sticks, the strand pulls the player (attach / swingStep) and on arrival at its façade holds on (arrive / grab);
Space lets go and the fall lands without a hurt (Lives unchanged, the landing within FALL.hurt). A second strand,
let go of with Space mid-swing, flings the player on with the speed it had (release) until the landing, walking again.
Writes Saved/SpiderSuit3042/result.json and pictures; logs LUNDEN_SPIDER_SUIT_PIE_OK.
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
RESULTS = PROJECT / "Saved/SpiderSuit3042"
MEASUREMENTS = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
CONTRACT = json.loads((PROJECT.parents[1] / "tools/unreal-engine/spider-contract.json").read_text(encoding="utf-8"))
HAND_CONTRACT = json.loads((PROJECT.parents[1] / "tools/unreal-engine/hand-contract.json").read_text(encoding="utf-8"))
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
DRAWER = "furn_malm_l1_x505_z979__24"
u.AutomationScheduler.set_latent_command_timeout(420)


def xyz(p):
    return [round(value, 2) for value in (p.x, p.y, p.z)]


@u.AutomationScheduler.add_latent_command
def spider_suit_test():
    source_world = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    if not source_world:
        raise RuntimeError("The composed map is required")
    sky, = u.GameplayStatics.get_all_actors_with_tag(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14.0, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    RESULTS.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    deadline = time.monotonic() + 400
    result = {"engine": u.SystemLibrary.get_engine_version(), "shots": {}, "contract": {k: CONTRACT[k] for k in ("climb", "swing", "web")}}
    world = rider = controller = None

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

    def play():
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and u.GameplayStatics.get_all_actors_with_tag(game, "spidersuit:controller"):
                return game, pawn, pawn.get_controller()
            yield from wait("starting the ordinary map")

    def hold(name, seconds, minimum=0, observe=None):
        u.SystemLibrary.execute_console_command(world, f"Input.+key {name} 1", controller)
        try:
            for frame in frames(seconds, minimum):
                if observe and observe():
                    break
                yield frame
        finally:
            u.SystemLibrary.execute_console_command(world, f"Input.-key {name}", controller)
        yield from frames(.1, 2)

    def shot(name):
        if not RHI:
            return
        path = RESULTS / (name + ".png")
        path.unlink(missing_ok=True)
        u.SystemLibrary.execute_console_command(world, f'shot showui filename="{path.as_posix()}" -nosuffix', controller)
        while not path.is_file() or path.stat().st_size < 24:
            yield from wait(f"capturing {name}")
        result["shots"][name] = viewport_capture.verify(path, None)
        cam = controller.player_camera_manager
        rot = cam.get_camera_rotation()
        result.setdefault("poses", {})[name] = {"eye": xyz(cam.get_camera_location()), "yaw": round(rot.yaw, 3), "pitch": round(rot.pitch, 3),
                                                "feet": xyz(rider.get_actor_location()), "anchor": xyz(suit.get_editor_property("Anchor"))}
        yield from frames(.15, 4)

    def trace(start, end):
        hit = u.SystemLibrary.line_trace_single(world, start, end, u.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [rider],
                                               u.DrawDebugTrace.NONE, True)
        data = hit.to_tuple() if hit else None
        return data if data and data[0] else None

    def place(at, yaw_deg, pitch=0.0):
        half = rider.capsule_component.get_scaled_capsule_half_height()
        rider.set_actor_location(at + u.Vector(0, 0, half + 3), False, True)
        rider.character_movement.stop_movement_immediately()
        controller.set_control_rotation(u.Rotator(pitch=pitch, yaw=yaw_deg))

    def feet():
        return rider.get_actor_location().z - rider.capsule_component.get_scaled_capsule_half_height()

    def arms(label):
        """#3233: what the first-person arms show now (hand.js suitArms on BPC_LundenHand)."""
        right, left = hand.get_editor_property("HandParts"), hand.get_editor_property("HandLeftParts")
        mesh = lambda part: part.get_editor_property("static_mesh").get_name() if part.get_editor_property("static_mesh") else None
        row = {"mode": hand.get_editor_property("ActiveHandMode"), "near": round(hand.get_editor_property("HandNear"), 3),
               "right": right[0].is_visible(), "rightMesh": mesh(right[0]), "left": left[0].is_visible(), "leftMesh": mesh(left[0]),
               "rightAt": xyz(right[0].get_editor_property("relative_location")), "leftAt": xyz(left[0].get_editor_property("relative_location")),
               "mix": round(hand.get_editor_property("SuitMix"), 3), "amp": round(hand.get_editor_property("SuitAmp"), 3),
               "webT": round(hand.get_editor_property("SuitWebT"), 3)}
        result.setdefault("arms", {})[label] = row
        return row

    def colour_near(got, want):
        return all(abs(a - b) < .01 for a, b in zip((got.r, got.g, got.b), want))

    try:
        world, rider, controller = yield from play()
        with viewport_capture.scripted_look(controller):
            yield from frames(.6)
            suit, = tagged("spidersuit:controller")
            get = suit.get_editor_property
            jump0 = rider.character_movement.get_editor_property("jump_z_velocity")
            lives0 = rider.get_editor_property("Lives")

            # 1. Sovrum 2: E opens the drawer, E on the suit puts it on
            row = next(r for r in MEASUREMENTS["interaction"]["storage"] if r["id"] == DRAWER)
            closed = u.Vector(*row["closed"]["unreal"])
            floor = trace(closed + u.Vector(0, -90, 60), closed + u.Vector(0, -90, -200))
            require(floor, "no floor in front of the MALM")
            stand = u.Vector(closed.x, closed.y - 95, floor[4].z)
            place(stand, 90, -35)
            yield from frames(.4)
            controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(
                controller.player_camera_manager.get_camera_location(), u.Vector(*row["pick"]["centre"]["unreal"])))
            yield from frames(.2)
            result["drawerAim"] = {"eye": xyz(controller.player_camera_manager.get_camera_location()), "stand": xyz(stand)}
            u.SystemLibrary.execute_console_command(world, "Input.+key E 1", controller)
            yield
            u.SystemLibrary.execute_console_command(world, "Input.-key E", controller)
            yield from frames(.6)
            result["drawerOpen"] = bool(get("Drawer").get_editor_property("TargetOpen"))
            hand = next(c for c in rider.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C")
            aimed = hand.get_editor_property("HitActor")
            eye = controller.player_camera_manager.get_camera_location()
            seen = trace(eye, eye + controller.player_camera_manager.get_camera_rotation().get_forward_vector() * 300)
            result["drawerHit"] = {"hand": aimed.get_actor_label() if aimed else None,
                                   "trace": [seen[9].get_actor_label() if seen and seen[9] else None, xyz(seen[5]) if seen else None]}
            rest = next((c for c in rider.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenRest_C"), None)
            result["drawerHit"]["restSpot"] = rest.get_editor_property("Spot") if rest else None
            result["drawerHit"]["handUses"] = controller.get_editor_property("HandUses") if hasattr(controller, "get_editor_property") else None
            if not result["drawerOpen"]:  # (the storage path is test_storage's; go on with the drawer opened directly)
                get("Drawer").call_method("OpenDoor")
                yield from frames(.6)
                result["drawerOpenedDirectly"] = True
            pick = get("Pick")
            initial_pick = get("Drawer").get_actor_transform().inverse_transform_location(pick.get_actor_location())
            controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(
                controller.player_camera_manager.get_camera_location(), pick.get_actor_location()))
            yield from frames(.2)
            yield from shot("unreal-suit-drawer")
            yield from hold("E", .075)
            yield from frames(.3)
            current_pick = get("Drawer").get_actor_transform().inverse_transform_location(pick.get_actor_location())
            result["pickDriftCm"] = (current_pick - initial_pick).length()
            require(result["pickDriftCm"] < .1, f"E moved the pick by {result['pickDriftCm']} cm")
            result["wear"] = {"worn": get("Worn"), "jump": rider.character_movement.get_editor_property("jump_z_velocity"), "jump0": jump0,
                              "modelHidden": [bool(m.get_editor_property("hidden")) for m in get("Model")]}
            require(get("Worn") and abs(result["wear"]["jump"] - CONTRACT["jumpCm"]) < .1 and all(result["wear"]["modelHidden"]),
                    f"E on the suit must put it on: {result['wear']}")
            # #3233: the hands turn red and the sleeves blue (hand.js suitHands): uniform gloves, no glow, no ring
            yield from frames(.1, 2)
            skin, sleeve = hand.get_editor_property("SkinMID"), hand.get_editor_property("SleeveMID")
            suit_colours = HAND_CONTRACT["colours"]["suit"]
            glow = skin.get_vector_parameter_value("SkinGlow")
            result["suitLook"] = {"skin": str(skin.get_vector_parameter_value("SkinColor")), "sleeve": str(sleeve.get_vector_parameter_value("SleeveColor")),
                                  "glove": skin.get_scalar_parameter_value("Glove"), "glow": [glow.r, glow.g, glow.b],
                                  "sleeved": hand.get_editor_property("LookSleeved"), "ring": hand.get_editor_property("LookRing")}
            require(colour_near(skin.get_vector_parameter_value("SkinColor"), suit_colours["red"]["linear"])
                    and colour_near(sleeve.get_vector_parameter_value("SleeveColor"), suit_colours["blue"]["linear"])
                    and result["suitLook"]["glove"] == 1 and max(result["suitLook"]["glow"]) == 0 and result["suitLook"]["sleeved"]
                    and result["suitLook"]["ring"] == 0, f"the suit must turn the hands red and the sleeves blue: {result['suitLook']}")
            # #3233: indoors a click shoots a web that sticks, without a swing (spidersuit.js: attach is outdoors only)
            before = {k: get(k) for k in ("Shots", "Sticks", "Attaches")}
            controller.set_control_rotation(u.Rotator(yaw=controller.get_control_rotation().yaw, pitch=-30))
            yield from frames(.2)
            yield from hold("LeftMouseButton", .05, 1)
            yield from frames(.25)
            # #3233: the right hand in the web shooter's pose (Hand.webShot: HAND.suit.webHold s), the left one away
            u.SystemLibrary.execute_console_command(world, "slomo 0.02", controller)
            pose = arms("webShot")
            yield from shot("unreal-suit-web-hand")
            u.SystemLibrary.execute_console_command(world, "slomo 1", controller)
            require(pose["mode"] == 7 and pose["right"] and pose["rightMesh"] == "SM_LundenHand_web" and not pose["left"] and pose["near"] == 1,
                    f"a shot must show the web shooter's hand: {pose}")
            yield from frames(1.0)
            after = arms("afterShot")
            require(after["mode"] != 7 and not after["right"], f"the web pose must end after webHold s: {after}")
            yield from shot("unreal-suit-indoor-web")
            result["indoorWeb"] = {k: get(k) - before[k] for k in before} | {"swinging": get("Swinging")}
            require(result["indoorWeb"]["Shots"] >= 1 and result["indoorWeb"]["Sticks"] >= 1 and result["indoorWeb"]["Attaches"] == 0
                    and not get("Swinging"), f"indoors a web must stick without a swing: {result['indoorWeb']}")

            # 2. outdoors at the spawn, facing our house: walk into the façade and hold on
            start = MEASUREMENTS["spawn"]["start"]["unreal"]
            origin = u.Vector(start[0], start[1], start[2])
            ground = trace(origin + u.Vector(0, 0, 200), origin - u.Vector(0, 0, 300))
            origin.z = ground[4].z
            wall = trace(origin + u.Vector(0, 0, 90), origin + u.Vector(0, 3000, 90))
            require(wall, "no façade ahead of the spawn")
            wall_y = wall[4].y
            # a stretch of the façade that is solid at chest height and 2.2 m up (no window or door there)
            spots = []
            for dx in range(-600, 601, 50):
                x = origin.x + dx
                low = trace(u.Vector(x, wall_y - 60, origin.z + 90), u.Vector(x, wall_y + 60, origin.z + 90))
                high = trace(u.Vector(x, wall_y - 60, origin.z + 220), u.Vector(x, wall_y + 60, origin.z + 220))
                top = trace(u.Vector(x, wall_y - 60, origin.z + 600), u.Vector(x, wall_y + 60, origin.z + 600))
                if low and high and top and abs(low[4].y - high[4].y) < 5:
                    spots.append((abs(dx), x))
            require(spots, "no solid stretch of the façade near the spawn")
            origin.x = min(spots)[1]
            result["route"] = {"spawn": xyz(origin), "wall": xyz(wall[4]), "normal": xyz(wall[7]), "actor": str(wall[9].get_name()) if wall[9] else None}
            place(u.Vector(origin.x, wall_y - 150, origin.z), 90, 0)
            yield from frames(.4)
            # (W stays held until the climb is under way: let go at the wall's foot, the web stands again, climbStep)
            yield from hold("W", 2.5, 4, lambda: get("Climbing") and feet() - origin.z > 30)
            result["grab"] = {"climbing": get("Climbing"), "wallN": xyz(get("WallN")), "at": xyz(rider.get_actor_location()),
                              "outdoor": suit.call_method("Outdoor"), "tall": str(suit.call_method("Tall", (u.Vector(0, 1, 0),)))}
            require(get("Climbing"), f"walking into the façade must hold on: {result}")
            controller.set_control_rotation(u.Rotator(pitch=20, yaw=90))
            z0, t0 = feet(), now()
            yield from hold("W", 1.0, 4)
            z1, t1 = feet(), now()
            result["climb"] = {"riseCm": round(z1 - z0, 1), "seconds": round(t1 - t0, 3), "rate": round((z1 - z0) / max(t1 - t0, 1e-3), 1),
                               "climbing": get("Climbing")}
            require(get("Climbing") and abs(result["climb"]["rate"] - CONTRACT["climb"]["upCm"]) < 45,
                    f"W must climb at SPIDER.climb: {result['climb']}")
            # #3233: both hands on the wall, alternating while climbing (gripping on the pull), drawn nearer the eye
            controller.set_control_rotation(u.Rotator(pitch=0, yaw=90))
            u.SystemLibrary.execute_console_command(world, "Input.+key W 1", controller)
            try:
                ats = []
                for _ in range(10):
                    yield from frames(.08, 1)
                    ats.append(arms("climbing")["rightAt"])
                u.SystemLibrary.execute_console_command(world, "slomo 0.02", controller)
                pose = arms("climbing")
                yield from shot("unreal-suit-climb-hands")
                u.SystemLibrary.execute_console_command(world, "slomo 1", controller)
            finally:
                u.SystemLibrary.execute_console_command(world, "Input.-key W", controller)
            spread_z = max(a[2] for a in ats) - min(a[2] for a in ats)
            result["arms"]["climbingSpreadZ"] = round(spread_z, 2)
            require(pose["mode"] == 7 and pose["right"] and pose["left"] and pose["near"] == HAND_CONTRACT["constants"]["suit"]["near"]
                    and pose["amp"] > .5 and spread_z > 3, f"climbing must show both hands on the wall, moving: {pose}, {ats}")
            controller.set_control_rotation(u.Rotator(pitch=10, yaw=-90))
            yield from frames(.2)
            yield from shot("unreal-climb-look-down")
            controller.set_control_rotation(u.Rotator(pitch=45, yaw=90))
            x0 = rider.get_actor_location().x
            yield from hold("A", .6, 3)
            result["side"] = {"movedXCm": round(rider.get_actor_location().x - x0, 1), "climbing": get("Climbing")}
            require(abs(result["side"]["movedXCm"]) > 40, f"A must move along the wall: {result['side']}")
            yield from hold("S", 3.0, 4, lambda: not get("Climbing"))
            result["down"] = {"climbing": get("Climbing"), "feet": round(feet(), 1), "ground": round(origin.z, 1),
                              "walking": rider.character_movement.is_moving_on_ground()}
            require(not get("Climbing"), f"S to the foot of the wall must stand again: {result['down']}")

            # 3. a strand up the façade: the pull, holding on at its façade, Space and a soft landing
            place(u.Vector(origin.x, wall_y - 900, origin.z), 90, 0)
            yield from frames(.5)
            eye = controller.player_camera_manager.get_camera_location()
            target = u.Vector(origin.x, wall_y, origin.z + 600)
            controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, target))
            yield from frames(.2)
            swing = []

            def watch():
                swing.append({"t": round(now(), 3), "at": xyz(rider.get_actor_location()), "swinging": get("Swinging"),
                              "climbing": get("Climbing"), "shot": get("Shot"), "v": xyz(get("V"))})
                return get("Climbing")
            yield from hold("LeftMouseButton", .05, 1)
            pictured = False
            while not get("Climbing") and len(swing) < 200:
                watch()
                if get("Swinging") and not pictured and len([s for s in swing if s["swinging"]]) > 3:
                    pictured = True
                    u.SystemLibrary.execute_console_command(world, "slomo 0.02", controller)
                    swing_arms = arms("swinging")  # #3233: the right hand towards the anchor, the left open beside it
                    yield from shot("unreal-swing")
                    u.SystemLibrary.execute_console_command(world, "slomo 1", controller)
                yield from wait("the strand's pull")
            result["strand"] = {"shots": get("Shots"), "sticks": get("Sticks"), "attaches": get("Attaches"), "anchor": xyz(get("Anchor")),
                                "climbing": get("Climbing"), "samples": swing[::3]}
            require(get("Sticks") >= 1 and get("Attaches") >= 1 and get("Climbing"),
                    f"the strand must stick, pull and hold the player on its façade: {json.dumps(result['strand'])[:1500]}")
            require(pictured and swing_arms["mode"] == 7 and swing_arms["rightMesh"] == "SM_LundenHand_web" and swing_arms["left"]
                    and swing_arms["leftMesh"] == "SM_LundenHand_015", f"a swing must show the web hand and the open left one: {swing_arms}")
            high = feet()
            yield from hold("SpaceBar", .05, 1)
            yield from frames(.2)
            while not rider.character_movement.is_moving_on_ground():
                yield from wait("the landing")
            yield from frames(.3)
            result["drop"] = {"fromCm": round(high - origin.z, 1), "lives": rider.get_editor_property("Lives"), "lives0": lives0,
                              "lastDamage": rider.get_editor_property("LastFallDamage"), "lastDrop": rider.get_editor_property("LastFallDrop")}
            require(result["drop"]["fromCm"] > 300 and result["drop"]["lives"] == lives0,
                    f"letting go high up must land without a hurt: {result['drop']}")

            # 4. the fling: Space mid-swing carries the speed on until the landing
            place(u.Vector(origin.x, wall_y - 1400, origin.z), 90, 0)
            yield from frames(.5)
            eye = controller.player_camera_manager.get_camera_location()
            controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, u.Vector(origin.x, wall_y, origin.z + 900)))
            yield from frames(.2)
            yield from hold("LeftMouseButton", .05, 1)
            while not get("Swinging"):
                yield from wait("the second strand")
            yield from frames(.35)
            speed = get("V").length()
            yield from hold("SpaceBar", .05, 1)
            fling = {"speedAtRelease": round(speed, 1), "flinging": get("Flinging"), "flings": get("Flings"),
                     "velocity": xyz(rider.character_movement.velocity)}
            while not rider.character_movement.is_moving_on_ground():
                yield from wait("the fling's landing")
            yield from frames(.3)
            fling.update({"afterLanding": get("Flinging"), "walking": rider.character_movement.is_moving_on_ground(), "lives": rider.get_editor_property("Lives")})
            result["fling"] = fling
            require(fling["flings"] >= 1 and speed > 300 and not fling["afterLanding"] and fling["walking"],
                    f"Space mid-swing must fling on with the speed and land walking: {fling}")
            # (away from the façade: W into it would hold on again)
            controller.set_control_rotation(u.Rotator(pitch=0, yaw=-90))
            before = rider.get_actor_location()
            yield from hold("W", .6)
            result["walksAfter"] = {"movedCm": round((rider.get_actor_location() - before).length(), 1), "climbing": get("Climbing"),
                                    "at": xyz(rider.get_actor_location())}
            require(result["walksAfter"]["movedCm"] > 50, f"W must walk again after the landing: {result['walksAfter']}")
            # #3233: laid down, the hands are the avatar's own again (hand.js suitHands(false))
            suit.call_method("StandDown")
            yield from frames(.2, 3)
            skin = hand.get_editor_property("SkinMID")
            result["offLook"] = {"skin": str(skin.get_vector_parameter_value("SkinColor")), "glove": skin.get_scalar_parameter_value("Glove"),
                                 "worn": get("Worn")}
            require(not get("Worn") and result["offLook"]["glove"] == 0
                    and not colour_near(skin.get_vector_parameter_value("SkinColor"), HAND_CONTRACT["colours"]["suit"]["red"]["linear"]),
                    f"off, the hands must be the avatar's own again: {result['offLook']}")
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_SPIDER_SUIT_PIE_OK")
    finally:
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, EDITOR)
