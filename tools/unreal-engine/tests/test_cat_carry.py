"""#2656: pet, carry and put down the indoor cat in the composed game world, and another player's carried cat.

PIE on L_Lunden with rendering. A real door opened from one side pins the cat to its floor spot (the #2655 test hooks), and
every use is the ordinary E key (Input.+key E, the same press the keyboard gives) aimed with the player's view:
1. E on the cat pets it (src/cat.js pet: PET_TIME, the Look clip); a second E while it purrs takes it into the arms
   (it rides in the camera at MIELE.held) and the presence frame carries its look as the web's `cat` field.
2. E aimed at a table refuses it (src/main.js `softOnly`: "Katten får inte vara på bordet"); it stays in the arms.
3. E aimed at the sofa puts it down there (it sits; later it turns away where it is); petted and taken up again, E aimed at
   the floor puts it down there: it looks at the player for MIELE.linger s, then walks off.
4. While the hand holds something (UseCat's HasHeld, BPC_LundenHand's Held) E only pets it, never takes it up.
#2956: petted it plays the Pet clip (eyes shut), in the arms Held; a click (the left mouse) hugs it (the Hug clip, the squeeze,
the hearts), and it is Held again after the hug; aiming carried shows the ring on the sofa and says the web's words at the
table (the HUD's focus label, BPC_LundenUI.Hud, #3097); put down on the floor it stands (Stand); a rare breed petted has its stars.
5. With -LundenPlayersBridge=<dir> (a private directory holding the `cat-carry-2656-fixture` marker) the test writes the
   launcher's peers.csv itself, the rows unreal/Launcher.Tests/HeldCatTests.cs checks the launcher writes from the room:
   another player carrying a cat ("k" row), the snapshot after the socket closed, and the fresh welcome after reconnecting.
"""

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/CatCarry2656"
ARGS = u.SystemLibrary.get_command_line()
RHI = "-nullrhi" not in ARGS.lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(900)
WALK, LOOK, WASH, SLEEP = range(4)
PET, HELD, HUG, STAND = range(13, 17)  # #2956: build_indoor_cats.py's care clips
HUD_UI = "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C"


def hidden(actor):
    return actor.get_editor_property("hidden")


def xyz(p):
    return [round(p.x, 1), round(p.y, 1), round(p.z, 1)]


def bridge_dir():
    path = u.SystemLibrary.parse_param_value(ARGS, "-LundenPlayersBridge=")
    for encoded, decoded in (("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")):
        path = (path or "").replace(encoded, decoded)
    if path and not (Path(path) / "cat-carry-2656-fixture").is_file():
        raise RuntimeError("Use a private bridge directory with the cat-carry-2656-fixture marker")
    return Path(path) if path else None


@u.AutomationScheduler.add_latent_command
def cat_carry():
    m = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
    spec = m["interaction"]["indoorCats"]
    carry = spec["carry"]
    tops = [{"min": t["min"]["unreal"], "max": t["max"]["unreal"]} for t in m["interaction"]["carry"]["surfaces"]]
    floor0 = m["interaction"]["carry"]["floors"][0]["unreal"][2]
    scenes = json.loads((TESTS / "indoor-cats-scenes.json").read_text(encoding="utf-8"))
    doors = {d["id"]: (i, d) for i, d in enumerate(spec["doors"])}
    bridge = bridge_dir()
    if bridge:
        (bridge / "peers.csv").unlink(missing_ok=True)
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": {}, "shots": {}}
    world = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    if not world:
        raise RuntimeError("The composed world is required")
    authored_sky, = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, SKY))
    authored_sky.set_editor_properties({"UseClock": False, "Hour": 12.0, "Month": 7, "Day": 15, "TimeScale": 0.0,
                                       "Rain": 0.0, "Snow": 0.0, "Wet": 0.0, "WeatherOvercast": 0.0})
    saved = save_isolation.isolate()
    until = time.monotonic() + 840

    def wait(reason="the cat carry test"):
        if time.monotonic() > until:
            raise RuntimeError("Timed out in " + reason)
        yield

    def check(name, ok, detail):
        result["checks"][name] = {"ok": bool(ok), **detail}
        if not ok:
            raise RuntimeError(f"{name}: {detail}")

    try:
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and pawn.get_controller() and u.GameplayStatics.get_all_actors_with_tag(game, "indoor-cat"):
                hand = pawn.get_component_by_class(u.load_class(None, HAND))
                if hand and hand.get_editor_property("HomeReady"):
                    break
            yield from wait("starting the game")
        control = pawn.get_controller()
        camera = control.player_camera_manager
        cat, = u.GameplayStatics.get_all_actors_with_tag(game, "indoor-cat")
        figures = cat.get_editor_property("FigureActors")
        u.SystemLibrary.execute_console_command(game, "DisableAllScreenMessages", control)

        def get(name):
            return cat.get_editor_property(name)

        def game_time():
            return u.GameplayStatics.get_time_seconds(game)

        def frames(seconds):
            end = game_time() + seconds
            while game_time() < end:
                yield from wait()

        def press(key="E"):
            u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", control)
            yield from wait()
            u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", control)
            yield from frames(0.3)

        def stand(at):
            half = pawn.capsule_component.get_scaled_capsule_half_height()
            pawn.set_actor_location(u.Vector(at.x, at.y, at.z + half + 3), False, True)
            pawn.character_movement.stop_movement_immediately()

        def aim(target):
            control.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), target))

        def trace(a, b):
            hit = u.SystemLibrary.line_trace_single(game, a, b, u.TraceTypeQuery.ECC_VISIBILITY, False, [pawn], u.DrawDebugTrace.NONE, True)
            if isinstance(hit, tuple):
                hit = hit[-1] if hit[0] else None
            hit = hit.to_tuple() if hit else None
            return hit if hit and hit[0] else None

        def vantage(target, floor_z, distances=(120, 150, 95, 175)):
            """A place on the floor `floor_z` from which the eye sees `target` with nothing in between."""
            for d in distances:
                for k in range(8):
                    a = math.radians(45 * k + 22.5)
                    x, y = target.x + d * math.cos(a), target.y + d * math.sin(a)
                    ground = trace(u.Vector(x, y, floor_z + 120), u.Vector(x, y, floor_z - 40))
                    eye = u.Vector(x, y, floor_z + 160)
                    seen = trace(eye, target)
                    result.setdefault("vantage", []).append([round(x), round(y), round(ground[5].z, 1) if ground else None,
                                                             round(seen[3]) if seen else None, round((target - eye).length())])
                    if not ground or abs(ground[5].z - floor_z) > 12:
                        continue
                    if not seen or seen[3] >= (target - eye).length() - 25:  # (furniture tops may have no Visibility collision)
                        return u.Vector(x, y, floor_z)
            return None

        def photograph(name, target=None):
            if target is not None:
                aim(target)
            yield from frames(0.5)
            if not RHI:
                return
            RESULTS.mkdir(parents=True, exist_ok=True)
            path = RESULTS / (name + ".png")
            path.unlink(missing_ok=True)
            expected = viewport_capture.request(game, path, control)
            while not path.is_file() or path.stat().st_size < 32:
                yield from wait("capturing " + name)
            view = camera.get_camera_rotation()
            result["shots"][name] = {"size": viewport_capture.verify(path, expected), "eyeCm": xyz(camera.get_camera_location()),
                                     "yaw": round(view.yaw, 2), "pitch": round(view.pitch, 2), "fov": round(camera.get_fov_angle(), 2),
                                     "catCm": xyz(figure().get_actor_location()) if get("Figure") >= 0 else None}

        def figure():
            return figures[get("Figure")]

        # the cat on the floor behind a real door, opened by the player from one side (#2655's hooks pin the draw)
        scene = next(s for s in scenes["scenes"] if s["set"] == 0)
        index, door = doors[scene["door"]]
        leaf, = u.GameplayStatics.get_all_actors_with_tag(game, "interact:" + scene["door"])
        leaf.call_method("CloseDoor")
        yield from frames(0.2)
        sign = 1 if scene["side"] == 0 else -1
        c, n = door["centreCm"], door["normal"]
        stand(u.Vector(c[0] + n[0] * 90 * sign, c[1] + n[1] * 90 * sign, c[2]))
        yield from frames(0.3)
        # (#2956: no kitten instead of the scene's cat: since #2937 a forced figure still became a kitten at KITTEN.chance)
        cat.set_editor_properties({"KittenChance": 0.0, "KittenNext": False})
        cat.set_editor_properties({"ForceRoll": 0.0, "ForceSet": 0, "ForceSpot": scene["spot"], "ForceFigure": scene["figure"]})
        leaf.call_method("OpenDoor")
        yield from frames(0.4)
        check("cat-on-the-floor", get("Visible") and get("Figure") == scene["figure"], {"spot": get("LastSpot")})
        cat.set_editor_properties({"ForceRoll": -1.0, "ForceSet": -1, "ForceSpot": -1, "ForceFigure": -1, "IgnoredSeconds": 600.0})
        at = figure().get_actor_location()
        web = spec["cats"][scene["figure"]]["web"]
        result["cat"] = {"name": spec["cats"][scene["figure"]]["name"], "web": web, "atCm": xyz(at)}

        # 1. pet with E, then take it up with a second E (a free hand)
        # on the line back to the doorway the cat was seen from (as test_indoor_cats.py's wake), 110 cm from it
        door_at = u.Vector(c[0] + n[0] * 90 * sign, c[1] + n[1] * 90 * sign, c[2])
        towards = u.Vector(door_at.x - at.x, door_at.y - at.y, 0)
        gap = max(towards.length(), 1.0)
        place = u.Vector(at.x + towards.x / gap * min(110.0, gap), at.y + towards.y / gap * min(110.0, gap), door_at.z)
        pet_place = place
        stand(place)
        yield from frames(0.3)
        aim(at + u.Vector(0, 0, 18))
        yield from frames(0.2)
        yield from press()
        check("pet", get("Pets") == 1 and get("PetT") > 0 and get("Clip") == PET and not get("Carried"),
              {"pets": get("Pets"), "petT": round(get("PetT"), 2), "clip": get("Clip")})
        yield from photograph("01-pet", at + u.Vector(0, 0, 18))
        yield from press()
        attached = figure().get_attach_parent_actor()
        check("take-up", get("Carried") and get("PickUps") == 1 and attached == camera and hand.get_editor_property("Held") < 0
              and get("Clip") == HELD,
              {"carried": get("Carried"), "parent": attached.get_name() if attached else None, "held": hand.get_editor_property("Held"),
               "clip": get("Clip")})
        state = cat.call_method("HeldCatState")
        check("held-cat-state", state == f"{web[0]},{web[1]},0", {"state": state})
        net = pawn.get_component_by_class(u.load_class(None, NETWORK))
        frame = net.call_method("LocalFrame") if net else None
        rows = (frame or "").split("\n")
        check("presence-frame", len(rows) >= 15 and rows[11] == state, {"rows": len(rows), "cat": rows[11] if len(rows) >= 12 else None})  # (#2704 ride, #2698 rod, #2713 held rows)
        aim(camera.get_camera_location() + u.Vector(math.cos(math.radians(camera.get_camera_rotation().yaw)) * 100,
                                                    math.sin(math.radians(camera.get_camera_rotation().yaw)) * 100, -10))
        yield from photograph("02-carrying")

        # #2956: a click hugs it: the Hug clip (eyes shut), squeezed, hearts; then Held again
        purrs = get("PurrCount")
        yield from press("LeftMouseButton")
        hearts = [h for h in get("Hearts") if not hidden(h)]
        scale = figure().get_actor_relative_scale3d()
        check("hug", get("Hugs") == 1 and get("Clip") == HUG and get("HeartsLive") and get("HeartBursts") == 1 and hearts
              and get("PurrCount") == purrs + 1 and get("Carried") and get("PickUps") == 1,
              {"hugs": get("Hugs"), "clip": get("Clip"), "hearts": len(hearts), "hugT": round(get("HugT"), 2),
               "scale": [round(scale.x, 3), round(scale.y, 3), round(scale.z, 3)], "purrs": get("PurrCount") - purrs})
        yield from photograph("02b-hug")
        yield from frames(get("HugSeconds") + 0.2)
        scale = figure().get_actor_relative_scale3d()
        check("hug-over", get("Clip") == HELD and get("HugT") >= 1 and abs(scale.x - 1) < 1e-3 and abs(scale.y - 1) < 1e-3,
              {"clip": get("Clip"), "hugT": get("HugT"), "scale": [round(scale.x, 3), round(scale.y, 3), round(scale.z, 3)]})

        # 2. a table refuses it
        def area(t):
            return (t["max"][0] - t["min"][0]) * (t["max"][1] - t["min"][1])
        refused = None
        for t in sorted(tops, key=area, reverse=True):
            if not 60 <= t["min"][2] - floor0 <= 100 or not (0 <= t["min"][0] and 0 <= t["min"][1]):  # a table in the flat
                continue
            centre = u.Vector((t["min"][0] + t["max"][0]) / 2, (t["min"][1] + t["max"][1]) / 2, t["min"][2])
            place = vantage(centre, floor0)
            if not place:
                continue
            # (#2956: and the hand's own view reaches it: an open cupboard's use box near a vantage stopped the view ray)
            stand(place)
            yield from frames(0.3)
            aim(centre)
            yield from frames(0.2)
            seen = hand.get_editor_property("HitDistance")
            result.setdefault("handView", []).append([xyz(place), round(seen, 1), round((centre - camera.get_camera_location()).length(), 1)])
            if seen >= (centre - camera.get_camera_location()).length() - 25:
                refused = (centre, place)
                break
        check("vantage-table", refused is not None, {"tops": len(tops), "tried": result.get("vantage", [])[-24:], "hand": result.get("handView")})
        centre, place = refused
        # #2956: aimed at the table the ring is gone and the web's words come up (src/main.js blockedText)
        row = spec["cats"][get("Figure")]
        words = ("Miele" if row.get("miele") else "Kattungen" if row.get("kitten") else "Katten") + " får inte vara på bordet"
        ui = control.get_component_by_class(u.load_class(None, HUD_UI)).get_editor_property("Hud")

        def label():
            """The focus label as it stands by the crosshair (build_ui.py UpdateUsePrompt), or None."""
            ui.call_method("UpdateUsePrompt", (0.1,))
            return str(ui.get_editor_property("UsePromptLabel").get_content().get_text()) if ui.get_editor_property("UsePromptVisible") else None
        check("table-words", get("AimOn") == -1 and not get("RingShown") and label() == words and hidden(get("Ring")),
              {"aimOn": get("AimOn"), "ring": get("RingShown"), "label": label(), "want": words, "topAlong": get("TopAlong"),
               "floorAlong": get("FloorAlong"), "softAlong": get("SoftAlong"), "limit": get("Limit"),
               "hitDistance": hand.get_editor_property("HitDistance"), "spotTop": hand.get_editor_property("SpotTop"),
               "spotDistance": hand.get_editor_property("SpotDistance"),
               "hit": hand.get_editor_property("HitActor").get_actor_label() if hand.get_editor_property("HitActor") else None,
               "eyeCm": xyz(camera.get_camera_location()), "tableCm": xyz(centre)})
        before = get("Refusals")
        yield from press()
        yield from photograph("03-table-refused", centre)
        result["tableAim"] = {"hitDistance": hand.get_editor_property("HitDistance"), "spotTop": hand.get_editor_property("SpotTop"),
                              "spotDistance": hand.get_editor_property("SpotDistance"), "topAlong": get("TopAlong"), "floorAlong": get("FloorAlong")}
        check("table-refused", get("Carried") and get("Refusals") == before + 1 and get("PlaceOn") == -1 and label() == words,
              {"refusals": get("Refusals"), "placeOn": get("PlaceOn"), "tableCm": xyz(centre), "label": label(), **result["tableAim"]})

        # 3a. the sofa takes it (a soft place, src/main.js `soft`): it sits there
        soft = sorted(carry["soft"], key=lambda b: b["min"][2])
        sofa = None
        for b in soft:
            if b["min"][2] - floor0 > 120:
                continue
            centre = u.Vector((b["min"][0] + b["max"][0]) / 2, (b["min"][1] + b["max"][1]) / 2, b["min"][2])
            place = vantage(centre, floor0)
            if place:
                sofa = (centre, place, b)
                break
        check("vantage-sofa", sofa is not None, {"soft": len(soft)})
        centre, place, box = sofa
        stand(place)
        yield from frames(0.3)
        aim(centre)
        yield from frames(0.2)
        # #2956: the ring lies on the sofa where E puts it down
        ring = get("Ring").get_actor_location()
        check("ring-on-the-sofa", get("AimOn") == 1 and get("RingShown") and not hidden(get("Ring")) and abs(ring.z - box["min"][2] - 0.5) < 1.5
              and box["min"][0] - 1 <= ring.x <= box["max"][0] + 1 and box["min"][1] - 1 <= ring.y <= box["max"][1] + 1,
              {"aimOn": get("AimOn"), "ringCm": xyz(ring), "softZ": box["min"][2]})
        yield from photograph("03b-ring-on-the-sofa", centre)
        yield from press()
        got = figure().get_actor_location()
        check("on-the-sofa", not get("Carried") and get("PlaceOn") == 1 and get("On") == 1 and abs(got.z - box["min"][2]) < 2
              and figure().get_attach_parent_actor() is None,
              {"placeOn": get("PlaceOn"), "atCm": xyz(got), "softZ": box["min"][2], "name": box.get("name")})
        yield from photograph("04-on-the-sofa", got + u.Vector(0, 0, 15))
        # (#2937: wait for the turn itself; the photograph's capture time used to eat into the 1.7 s before it fades out)
        end = u.GameplayStatics.get_time_seconds(game) + carry["lingerSeconds"] + 1.0
        while not get("Leaving") and u.GameplayStatics.get_time_seconds(game) < end:
            yield from frames(0.05)
        check("sofa-turns-away", get("Leaving") and get("LeaveD") == 0, {"leaving": get("Leaving"), "leaveD": get("LeaveD")})

        # petted on its way it stays; taken up again
        aim(got + u.Vector(0, 0, 18))
        yield from frames(0.2)
        yield from press()
        yield from press()
        check("take-up-again", get("Carried") and get("PickUps") == 2 and not get("Leaving"),
              {"pickUps": get("PickUps"), "pets": get("Pets"), "petT": get("PetT"), "visible": get("Visible"), "leaving": get("Leaving"),
               "held": hand.get_editor_property("Held")})

        # 3b. the floor: it looks at the player, then walks off
        spot = None
        for k in range(48):
            if k == 0 or k == 24:  # from the sofa's vantage first, then from the hall where the cat was petted
                if k == 24:
                    stand(pet_place)
                    yield from frames(0.3)
                eye = camera.get_camera_location()
                yaw = math.radians(camera.get_camera_rotation().yaw)
            a = yaw + math.radians(45 * (k % 8))
            d = (90, 115, 140)[(k % 24) // 8]
            target = u.Vector(eye.x + d * math.cos(a), eye.y + d * math.sin(a), floor0)
            hit = trace(eye, target - u.Vector(0, 0, 5))

            def crosses(boxes):
                # the view ray meets a top's plane inside its box before the floor (src/main.js: a top is always above the floor)
                for b in boxes:
                    k = (eye.z - b["min"][2]) / max(eye.z - target.z, 1e-3)
                    if 0 < k < 1:
                        x, y = eye.x + (target.x - eye.x) * k, eye.y + (target.y - eye.y) * k
                        if b["min"][0] - 10 <= x <= b["max"][0] + 10 and b["min"][1] - 10 <= y <= b["max"][1] + 10:
                            return True
                return False
            if crosses(carry["soft"]) or crosses(tops):
                continue
            if hit and abs(hit[5].z - floor0) < 4 and hit[3] >= (target - eye).length() - 10:
                spot = target
                break
        check("floor-in-view", spot is not None, {"eye": xyz(eye)})
        aim(spot)
        yield from frames(0.2)
        yield from press()
        got = figure().get_actor_location()
        check("on-the-floor", not get("Carried") and get("PlaceOn") == 2 and get("Released") and abs(got.z - floor0) < 3
              and get("Clip") == STAND and hidden(get("Ring")),
              {"placeOn": get("PlaceOn"), "atCm": xyz(got), "clip": get("Clip")})
        yield from photograph("05-put-down", got + u.Vector(0, 0, 15))
        yield from frames(carry["lingerSeconds"] + 0.3)
        check("walks-off", get("Leaving") and not get("Released"), {"leaving": get("Leaving"), "leaveD": round(get("LeaveD"), 1)})

        # 4. something in the hand: E only pets (the hook passes the hand's Held >= 0 as HasHeld)
        mid = figure().get_actor_location() + u.Vector(0, 0, 18)
        eye = camera.get_camera_location()
        ahead = (mid - eye)
        ahead.normalize()
        reach = hand.get_editor_property("Reach")
        for _ in range(2):
            used = cat.call_method("UseCat", (True, eye, ahead, (mid - eye).length() + 10, max(reach, (mid - eye).length() + 10)))
        check("busy-hand-pets-only", used and not get("Carried") and get("PetT") > 0 and get("PickUps") == 2,
              {"used": used, "carried": get("Carried"), "pickUps": get("PickUps")})

        # #2956: a rare breed petted has its stars round it (src/cat.js updateStars)
        back, view = pawn.get_actor_location(), control.get_control_rotation()  # (#2957: section 5 is seen from here)
        rare = next(i for i, c in enumerate(spec["cats"]) if c.get("rare") and not c.get("miele") and not c.get("kitten"))
        cat.call_method("HideCat")
        leaf.call_method("CloseDoor")
        yield from frames(0.3)
        stand(door_at)
        yield from frames(0.3)
        cat.set_editor_properties({"ForceRoll": 0.0, "ForceSet": 0, "ForceSpot": scene["spot"], "ForceFigure": rare, "KittenNext": False})
        leaf.call_method("OpenDoor")
        yield from frames(0.4)
        cat.set_editor_properties({"ForceRoll": -1.0, "ForceSet": -1, "ForceSpot": -1, "ForceFigure": -1})
        check("rare-cat", get("Visible") and get("Figure") >= 0 and get("FigureRare")[get("Figure")], {"figure": get("Figure"), "want": rare})
        at = figure().get_actor_location()
        stand(pet_place)
        yield from frames(0.3)
        aim(at + u.Vector(0, 0, 18))
        yield from frames(0.2)
        yield from press()
        yield from frames(0.6)
        shown = [s for s in get("Stars") if not hidden(s)]
        check("rare-stars", get("PetT") > 0 and get("StarsOn") and len(shown) == len(get("Stars")) and get("Clip") == PET,
              {"stars": len(shown), "petT": round(get("PetT"), 2), "cat": spec["cats"][get("Figure")]["name"]})
        yield from photograph("05b-rare-stars", at + u.Vector(0, 0, 25))
        yield from frames(get("PetT") + 0.3)
        check("stars-gone", not get("StarsOn") and all(hidden(s) for s in get("Stars")), {"starsOn": get("StarsOn")})
        pawn.set_actor_location(back, False, True)
        control.set_control_rotation(view)
        yield from frames(0.3)

        # 5. another player's carried cat, as the launcher writes it (rows checked in HeldCatTests.cs)
        if bridge:
            filename = bridge / "peers.csv"
            peer_class = u.load_class(None, PEER)

            def write(packet):
                text = packet.replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t").replace('"', '""')
                tmp = filename.with_suffix(".tmp")
                tmp.write_text(f'Key,SourceString\n"Packet","{text}"\n', encoding="utf-8-sig")
                tmp.replace(filename)

            def peers():
                return {a.get_editor_property("PeerId"): a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class)}

            def held(actor):
                comp, = [x for x in actor.get_components_by_class(u.SkeletalMeshComponent) if x.get_name() == "HeldCat"]
                return comp

            cat.call_method("HideCat")
            yaw = control.get_control_rotation().yaw
            half = pawn.capsule_component.get_scaled_capsule_half_height()
            feet = pawn.get_actor_location() - u.Vector(0, 0, half)
            dirv = u.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0)
            to = feet + dirv * 200
            row = "\t".join(map(str, ("asa", "Åsa", "", to.x, to.y, to.z, yaw + 180, 0, 0, 0, 0, 0)))
            other = 1 if scene["figure"] != 1 else 2  # another breed / coat than the one just carried
            look = spec["cats"][other]["web"]

            def snapshot(cat_row):
                return "\n".join(["1\tself", row, "b\tasa\t\t0 p", f"k\tasa\t{cat_row}"])

            def shown(want):
                found = peers().get("asa")
                if not found:
                    return False
                comp = held(found)
                mesh = comp.get_skeletal_mesh_asset() if comp.is_visible() else None
                return mesh == want

            want = figures[other].skeletal_mesh_component.get_skeletal_mesh_asset()
            write(snapshot(f"{look[0]}\t{look[1]}\t0"))
            while not shown(want):
                yield from wait("showing the other player's carried cat")

            def clip_name(comp):
                for read in (lambda: comp.get_editor_property("animation_data").get_editor_property("anim_to_play"),
                             lambda: comp.get_anim_instance().get_animation_asset()):
                    try:
                        asset = read()
                    except Exception:  # (the Python binding of the single-node player varies)
                        continue
                    if asset:
                        return asset.get_name()
                return ""

            def cradle():
                """#2957: the figure's look component (BPC_LundenLook) and its arms round the cat."""
                found = peers()["asa"]
                child, = [c for c in found.get_components_by_class(u.ChildActorComponent) if c.get_name() == "Figure"]
                avatar_look = child.get_editor_property("child_actor").get_editor_property("Look")
                body = avatar_look.get_editor_property("Figure")
                mid = held(found).get_world_location()
                hands = [body.get_socket_location(s) for s in ("handL", "handR")]
                return avatar_look, {"carryCat": avatar_look.get_editor_property("CarryCat"), "alphaL": round(avatar_look.get_editor_property("HandLAlpha"), 2),
                                     "alphaR": round(avatar_look.get_editor_property("HandRAlpha"), 2),
                                     "handsToCatCm": [round((h - mid).length(), 1) for h in hands], "apartCm": round((hands[0] - hands[1]).length(), 1),
                                     "clip": clip_name(held(found))}
            yield from frames(0.6)
            _, arms = cradle()
            result["cradle"] = arms
            # the cat's Held clip; both IK weights up; each hand within 25 cm of the cat's origin (between the palms), apart
            check("peer-cradle", arms["carryCat"] == 1 and arms["alphaL"] > 0.95 and arms["alphaR"] > 0.95 and arms["clip"].endswith("_Held")
                  and max(arms["handsToCatCm"]) < 25 and arms["apartCm"] > 15, arms)
            aim(to + u.Vector(0, 0, 110))
            yield from photograph("06-other-player-carries", to + u.Vector(0, 0, 110))
            write("1\t")  # the launcher's snapshot after the socket closed
            while peers():
                yield from wait("clearing the figures while offline")
            write(snapshot(f"{look[0]}\t{look[1]}\t0"))  # the fresh welcome after reconnecting
            while not shown(want):
                yield from wait("showing the carried cat again after reconnecting")
            yield from photograph("07-after-reconnect", to + u.Vector(0, 0, 110))
            write(snapshot("-1\t-1\t0"))
            while not shown(None):
                yield from wait("hiding the cat once it is put down")
            yield from frames(0.4)
            _, arms = cradle()
            check("peer-arms-down", arms["carryCat"] == 0 and arms["alphaL"] == 0 and arms["alphaR"] == 0, arms)
            # #2937: every web breed has a model now (Miele too): a breed index past BREEDS shows none
            unknown = spec["carry"]["webBreeds"]
            write(snapshot(f"{unknown}\t0\t0"))
            yield from frames(0.5)
            check("peer-cat", shown(None), {"look": look, "cat": spec["cats"][other]["name"], "noModelBreed": unknown})
            write("1\t")
        RESULTS.mkdir(parents=True, exist_ok=True)
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_CAT_CARRY_PIE_OK " + json.dumps(result["checks"], ensure_ascii=False))
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
